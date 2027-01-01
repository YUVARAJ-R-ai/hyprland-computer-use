import sys,time
A="org.a11y.atspi."; P="org.freedesktop.DBus.Properties"
def tree(bus,name,cap=4000):
    """Whole levels at a time. -> [(depth, path, role, name, states, ifaces)] in reading order"""
    info={}; kids={}; level=["/org/a11y/atspi/accessible/root"]; root=level[0]
    while level and len(info)<cap:
        q=[]
        for p in level: q+=[(name,p,A+"Accessible","GetRoleName"),(name,p,P,"Get","ss",A+"Accessible","Name"),(name,p,A+"Accessible","GetState"),(name,p,A+"Accessible","GetChildren"),(name,p,A+"Accessible","GetInterfaces")]
        r=bus.many(q); nxt=[]
        for i,p in enumerate(level):
            ro,na,st,ch,fa=[x[0] if x else None for x in r[i*5:i*5+5]]
            bits=(st[0]|st[1]<<32) if st else 0
            info[p]=(ro or "?",na or "",bits,[f.rsplit(".",1)[1] for f in fa or []]); kids[p]=[c[1] for c in ch or [] if c[0]==name]
            if bits>>25&1 or p==root or ro in("application","frame"): nxt+=kids[p]   # 25: showing
        level=nxt
    out=[]
    def walk(p,d):
        if p not in info: return
        out.append((d,p)+info[p]); [walk(c,d+1) for c in kids[p]]
    walk(root,0); return out
