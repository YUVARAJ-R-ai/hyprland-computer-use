import json
import os
import shutil
import pathlib
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

TOOL = pathlib.Path(__file__).resolve().parents[1] / "cockpit-mcp"
BASH = shutil.which("bash")

FAKES = {
    # hyprctl: canned JSON for reads; every call is logged.
    "hyprctl": """
        echo "hyprctl $*" >> "$LOG"
        case "$*" in
          "clients -j") echo '[{"address":"0xa","class":"kitty","title":"nvim","workspace":{"id":2},"at":[0,30],"size":[960,1050]}]' ;;
          "workspaces -j") echo '[{"id":1,"windows":1},{"id":2,"windows":1}]' ;;
          "activewindow -j") echo '{"address":"0xa","class":"kitty","title":"nvim","at":[0,30],"size":[960,1050]}' ;;
          *) echo ok ;;
        esac""",
    # qs: the cockpit's IPC. The approval answer comes from $DECISION ("approved"/"denied"/"pending-then-approved").
    "qs": """
        echo "qs $*" >> "$LOG"
        case "$*" in
          *"agents actOn"*) echo "${ACT_ON:-desktop}" ;;
          *"agents request"*) if [ "$DECISION" = approved-direct ]; then echo approved; else echo pending; fi ;;
          *"agents withdraw"*) echo "${LAST:-unknown}" ;;
          *"agents decision"*)
             n=$(cat "$STATE" 2>/dev/null || echo 0); echo $((n+1)) > "$STATE"
             case "$DECISION" in denied) echo denied ;; never) echo pending ;; *) [ "$n" -ge 1 ] && echo approved || echo pending ;; esac ;;
          *"notifs recent"*) echo '[{"appName":"Mail","summary":"hi"}]' ;;
          *) echo ok ;;
        esac""",
    "grim": """echo "grim $* WAYLAND_DISPLAY=$WAYLAND_DISPLAY" >> "$LOG"; printf '\\x89PNG\\r\\n\\x1a\\nfake' > "${@: -1}" """,
    "wtype": """echo "wtype $* WAYLAND_DISPLAY=$WAYLAND_DISPLAY" >> "$LOG" """,
    "wl-paste": """echo "wl-paste" >> "$LOG"; echo secret-clip""",
    "xdg-open": """echo "xdg-open $* WAYLAND_DISPLAY=$WAYLAND_DISPLAY" >> "$LOG" """,
}


class CockpitMcp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        self.bin, self.log, self.rt = d / "bin", d / "log", d / "rt"
        self.bin.mkdir(); self.rt.mkdir()
        for name, body in FAKES.items():
            p = self.bin / name
            p.write_text(f"#!{BASH}\n" + textwrap.dedent(body) + "\n")   # no /usr/bin/env in the Nix sandbox
            p.chmod(0o755)
        self.env = {"PATH": f"{self.bin}:{os.environ['PATH']}", "LOG": str(self.log), "STATE": str(d / "state"),
                    "XDG_RUNTIME_DIR": str(self.rt), "HOME": str(d), "OS_RISE_APPROVAL_POLL": "0.05", "WAYLAND_DISPLAY": "wayland-1"}

    def tearDown(self):
        self.tmp.cleanup()

    def session(self, calls, **env):
        msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "claude-code"}, "capabilities": {}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}]
        for i, (name, args) in enumerate(calls, 1):
            msgs.append({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}})
        r = subprocess.run([sys.executable, str(TOOL)], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, env=dict(self.env, **env), timeout=30)
        out = [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
        return {m["id"]: m for m in out if "id" in m}, r

    def logged(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_initialize_and_list(self):
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "x"}, "capabilities": {}}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        r = subprocess.run([sys.executable, str(TOOL)], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, env=self.env, timeout=30)
        out = {m["id"]: m for m in map(json.loads, r.stdout.splitlines())}
        self.assertEqual(out[1]["result"]["serverInfo"]["name"], "os-rise-cockpit")
        names = {t["name"] for t in out[2]["result"]["tools"]}
        for n in ["list_windows", "list_workspaces", "focused_window", "notifications", "clipboard_read", "battery_network",
                  "screenshot", "focus_window", "move_window", "close_window", "switch_workspace", "open", "type_text",
                  "press_keys", "click", "hud_message", "browser_open"]:
            self.assertIn(n, names)
        for t in out[2]["result"]["tools"]:
            self.assertEqual(t["inputSchema"]["type"], "object")

    def test_reads_need_no_approval_and_light_up_blue(self):
        res, _ = self.session([("list_windows", {}), ("notifications", {"limit": 5})])
        self.assertIn("kitty", res[1]["result"]["content"][0]["text"])
        self.assertIn("Mail", res[2]["result"]["content"][0]["text"])
        log = self.logged()
        self.assertFalse(any("agents request" in l for l in log))
        self.assertTrue(any("agents activity" in l and "list_windows" in l for l in log))   # blue + flight log

    def test_typing_on_desktop_waits_for_approval(self):
        res, _ = self.session([("type_text", {"text": "hello"})], DECISION="pending-then-approved")
        self.assertFalse(res[1]["result"].get("isError"), res[1])
        log = self.logged()
        self.assertTrue(any("agents request" in l and "type_text" in l for l in log))
        self.assertTrue(any(l.startswith("wtype -s 150 -- hello") for l in log))

    def test_denied_does_nothing(self):
        res, _ = self.session([("type_text", {"text": "rm -rf"}), ("clipboard_read", {})], DECISION="denied")
        self.assertTrue(res[1]["result"]["isError"])
        self.assertTrue(res[2]["result"]["isError"])
        log = self.logged()
        self.assertFalse(any(l.startswith("wtype") for l in log))
        self.assertFalse(any(l.startswith("wl-paste") for l in log))

    def test_own_screen_needs_no_approval_and_targets_it(self):
        (self.rt / "os-rise").mkdir()
        (self.rt / "os-rise/agent-display").write_text("wayland-9\n")
        res, _ = self.session([("type_text", {"text": "x"}), ("open", {"target": "https://nixos.org"})], ACT_ON="own")
        log = self.logged()
        self.assertFalse(any("agents request" in l for l in log))
        self.assertTrue(any(l.startswith("wtype -s 150 -- x") and "WAYLAND_DISPLAY=wayland-9" in l for l in log), log)
        self.assertTrue(any(l.startswith("xdg-open https://nixos.org") and "wayland-9" in l for l in log), log)

    def test_own_screen_missing_is_an_error(self):
        res, _ = self.session([("type_text", {"text": "x"})], ACT_ON="own")
        self.assertTrue(res[1]["result"]["isError"])
        self.assertIn("agent-screen", res[1]["result"]["content"][0]["text"])

    def test_screenshot_half_scale_image(self):
        res, _ = self.session([("screenshot", {"window": "0xa"})])
        c = res[1]["result"]["content"][0]
        self.assertEqual(c["type"], "image")
        self.assertEqual(c["mimeType"], "image/png")
        self.assertTrue(any(l.startswith("grim -s 0.5 -g 0,30 960x1050") for l in self.logged()), self.logged())

    def test_close_window_needs_approval(self):
        res, _ = self.session([("close_window", {"address": "0xa"})], DECISION="approved-direct")
        log = self.logged()
        self.assertTrue(any("agents request" in l and "close_window" in l for l in log))
        self.assertTrue(any("dispatch closewindow address:0xa" in l for l in log))

    # Closing, moving and focusing windows and switching desktops can only happen on the owner's desktop.
    DESKTOP = [("close_window", {"address": "0xa"}), ("move_window", {"address": "0xa", "workspace": 3}), ("focus_window", {"address": "0xa"}), ("switch_workspace", {"id": 3})]

    def test_own_screen_mode_still_asks_before_touching_the_desktop(self):
        for call in self.DESKTOP:
            self.log.unlink(missing_ok=True)
            res, _ = self.session([call], ACT_ON="own", DECISION="denied")
            self.assertTrue(res[1]["result"].get("isError"), call)
            log = self.logged()
            self.assertTrue(any("agents request" in l and call[0] in l for l in log), log)
            self.assertFalse(any("dispatch" in l for l in log), log)
        res, _ = self.session(self.DESKTOP, ACT_ON="own", DECISION="approved-direct")
        self.assertEqual(sum("dispatch" in l for l in self.logged()), 4)

    def test_opening_on_the_desktop_needs_approval(self):
        for call in (("open", {"target": "poweroff"}), ("open", {"target": "https://nixos.org"}), ("browser_open", {"url": "https://nixos.org"})):
            res, _ = self.session([call], DECISION="denied", OS_RISE_AGENT_BROWSER="true")
            self.assertTrue(res[1]["result"].get("isError"), call)
        self.assertFalse(any("dispatch" in l or l.startswith("xdg-open") for l in self.logged()), self.logged())

    def test_the_question_says_what_and_where(self):
        self.session([("type_text", {"text": "rm -rf notes\n"}), ("press_keys", {"keys": ["ctrl+c", "Return"]}), ("click", {"x": 5, "y": 7, "button": "right"}),
                      ("close_window", {"address": "0xa"}), ("move_window", {"address": "0xa", "workspace": 3}), ("switch_workspace", {"id": 3}),
                      ("open", {"target": "poweroff"}), ("clipboard_read", {}), ("type_text", {"text": "a" * 500 + "; evil"})], DECISION="denied")
        asked = [re.sub(r"^qs .*agents request \S+ claude-code-\w+ ", "", l) for l in self.logged() if "agents request" in l]
        self.assertEqual(asked[:8], ["type_text “rm -rf notes⏎” into nvim (kitty) false", "press_keys ctrl+c, Return in nvim (kitty) false", "click with the right button at 5, 7 false",
                                     "close_window nvim (kitty) false", "move_window nvim (kitty) to desktop 3 false", "switch_workspace desktop 3 false", "open poweroff false", "clipboard_read  false"])
        self.assertIn("; evil” (506 letters) into nvim", asked[8])   # the end is never cut off without a word
        self.assertLess(len(asked[8]), 260)
        self.assertFalse(any("agents activity" in l and "rm -rf" in l for l in self.logged()))   # typed words stay out of the log

    def test_no_answer_takes_the_question_back(self):
        res, _ = self.session([("type_text", {"text": "x"})], DECISION="never", OS_RISE_APPROVAL_TIMEOUT="0.3")
        self.assertIn("no answer", res[1]["result"]["content"][0]["text"])
        self.assertTrue(any("agents withdraw" in l for l in self.logged()), self.logged())
        res, _ = self.session([("type_text", {"text": "x"})], DECISION="never", LAST="approved", OS_RISE_APPROVAL_TIMEOUT="0.3")   # yes in the very last moment
        self.assertFalse(res[1]["result"].get("isError"))

    def test_bad_requests_get_an_error_and_the_server_lives_on(self):
        bad = [("notifications", {"limit": "x"}), ("notifications", {"limit": None}), ("screenshot", {"scale": "big"}), ("screenshot", {"scale": None}), ("press_keys", {"keys": None}),
               ("press_keys", {"keys": 5}), ("click", {"x": 1, "y": 1, "button": ["left"]}), ("type_text", {"text": 5}), ("open", [1]), (["x"], {})]
        res, r = self.session(bad + [("list_windows", {})], DECISION="approved-direct")
        for i, call in enumerate(bad, 1):
            self.assertTrue("error" in res[i] or res[i]["result"].get("isError"), (call, res[i]))
        self.assertIn("kitty", res[len(bad) + 1]["result"]["content"][0]["text"], r.stderr)
        r = subprocess.run([sys.executable, str(TOOL)], input='[1]\n5\n{"id":1,"method":"tools/call","params":[1]}\n{"id":2,"method":"ping"}\n', capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual([m["id"] for m in map(json.loads, r.stdout.splitlines())], [1, 2], r.stderr)

    def test_bad_arguments(self):
        res, _ = self.session([("switch_workspace", {"id": "1; rm"}), ("nope", {})])
        self.assertTrue(res[1]["result"]["isError"])
        self.assertIn("error", res[2])


if __name__ == "__main__":
    unittest.main()


class AgentScreen(unittest.TestCase):
    """tools/agent-screen with a fake cage that runs its child with its own WAYLAND_DISPLAY."""

    def test_start_status_stop(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "bin").mkdir()
            cage = d / "bin/cage"
            cage.write_text(f'#!{BASH}\nwhile [ "$1" != "--" ]; do shift; done; shift\nWAYLAND_DISPLAY=wayland-77 exec "$@"\n')
            cage.chmod(0o755)
            env = {"PATH": f"{d / 'bin'}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(d), "HOME": str(d)}
            tool = str(pathlib.Path(__file__).resolve().parents[1] / "agent-screen")
            r = subprocess.run(["bash", tool, "start"], capture_output=True, text=True, env=env, timeout=20)
            try:
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual((d / "os-rise/agent-display").read_text(), "wayland-77")
                pid = (d / "os-rise/agent-screen.pid").read_text().strip()
                self.assertTrue((d / f"os-rise/agent-pids/{pid}.pid").exists())
                self.assertIn("running on wayland-77", subprocess.run(["bash", tool, "status"], capture_output=True, text=True, env=env).stdout)
            finally:
                s = subprocess.run(["bash", tool, "stop"], capture_output=True, text=True, env=env, timeout=20)
            self.assertEqual(s.returncode, 0)
            self.assertFalse((d / "os-rise/agent-display").exists())
            self.assertNotEqual(subprocess.run(["bash", tool, "status"], capture_output=True, text=True, env=env).returncode, 0)
