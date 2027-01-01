"""The little of D-Bus that reading an app's buttons needs. Standard library only."""
import os,re,socket,struct
def one(sig,i):
    c=sig[i]
    if c=="a": return one(sig,i+1)
    if c in "({":
        i+=1
        while sig[i] not in ")}": i=one(sig,i)
        return i+1
    return i+1
def parts(sig):
    o,i=[],0
    while i<len(sig): j=one(sig,i); o.append(sig[i:j]); i=j
    return o
SIZE={"y":1,"b":4,"n":2,"q":2,"i":4,"u":4,"x":8,"t":8,"d":8,"s":4,"o":4,"g":1,"a":4,"(":8,"{":8,"v":1,"h":4}
NUM={"y":"B","b":"I","n":"h","q":"H","i":"i","u":"I","x":"q","t":"Q","d":"d","h":"I"}
def put(b,t,v):
    b+=b"\0"*(-len(b)%SIZE[t[0]]); c=t[0]
    if c in NUM: b+=struct.pack("<"+NUM[c],v)
    elif c in "so": e=v.encode(); b+=struct.pack("<I",len(e))+e+b"\0"
    elif c=="g": e=v.encode(); b+=bytes([len(e)])+e+b"\0"
    elif c=="v": put(b,"g",v[0]); put(b,v[0],v[1])
    elif c in "({":
        for x,y in zip(parts(t[1:-1]),v): put(b,x,y)
    elif c=="a":
        at=len(b); b+=b"\0"*4; b+=b"\0"*(-len(b)%SIZE[t[1]]); st=len(b)
        for x in v: put(b,t[1:],x)
        b[at:at+4]=struct.pack("<I",len(b)-st)
def get(d,p,t):
    c=t[0]; p+=-p%SIZE[c]
    if c in NUM: f="<"+NUM[c]; return struct.unpack_from(f,d,p)[0],p+struct.calcsize(f)
    if c in "so": n=struct.unpack_from("<I",d,p)[0]; return d[p+4:p+4+n].decode(errors="replace"),p+5+n
    if c=="g": n=d[p]; return d[p+1:p+1+n].decode(),p+2+n
    if c=="v": s,p=get(d,p,"g"); return get(d,p,s)
    if c in "({":
        o=[]
        for x in parts(t[1:-1]): v,p=get(d,p,x); o.append(v)
        return o,p
    n=struct.unpack_from("<I",d,p)[0]; p+=4; p+=-p%SIZE[t[1]]; e=p+n; o=[]
    while p<e: v,p=get(d,p,t[1:]); o.append(v)
    return o,p
class Bus:
    def __init__(s,addr):
        s.k=socket.socket(socket.AF_UNIX); s.k.settimeout(4); s.k.connect(re.search(r"path=([^,;]+)",addr)[1]); s.n=0; s.buf=b""; s.got={}
        s.k.sendall(b"\0AUTH EXTERNAL "+str(os.getuid()).encode().hex().encode()+b"\r\n"); s.k.recv(256); s.k.sendall(b"BEGIN\r\n")
        s.call("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","Hello")
    def send(s,dest,path,iface,member,sig="",*a):
        s.n+=1; body=bytearray()
        for t,v in zip(parts(sig),a): put(body,t,v)
        h=bytearray(struct.pack("<BBBBII",108,1,0,1,len(body),s.n)); f=[(1,("o",path)),(2,("s",iface)),(3,("s",member)),(6,("s",dest))]+([(8,("g",sig))] if sig else [])
        put(h,"a(yv)",f); h+=b"\0"*(-len(h)%8); s.k.sendall(bytes(h)+bytes(body)); return s.n
    def wait(s,n):
        while n not in s.got:
            while True:
                if len(s.buf)>=16:
                    bl,_,fl=struct.unpack_from("<III",s.buf,4); hl=16+fl+(-(16+fl)%8)
                    if len(s.buf)>=hl+bl: break
                c=s.k.recv(262144)
                if not c: raise OSError("bus closed")
                s.buf+=c
            kind=s.buf[1]; f=dict(get(s.buf,12,"a(yv)")[0]); body=s.buf[hl:hl+bl]; s.buf=s.buf[hl+bl:]
            if kind in (2,3):
                o,p=[],0
                for t in parts(f.get(8,"")): v,p=get(body,p,t); o.append(v)
                s.got[f[5]]=(kind==2,o,f.get(4))
        ok,o,e=s.got.pop(n); return o if ok else None
    def call(s,*a): return s.wait(s.send(*a))
    def many(s,calls):   # all questions first, then all answers: one round trip instead of hundreds
        ids=[s.send(*c) for c in calls]; return [s.wait(i) for i in ids]
