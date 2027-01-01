# Letting agents use the desktop

`tools/cockpit-mcp` is the cockpit's tool server (spec 6.2). Any agent in Orca can use it: Claude Code, Codex and others.
- **Transport:** stdio. It starts when an agent calls it and exits when the agent is done.
- **Visibility:** every action lights the HUD blue and goes to the Flight Log.

| Where the agent acts | What it may do |
|---|---|
| Reads (windows, workspaces, focused app, notifications, battery and Wi-Fi, screenshots at half scale) | always |
| Its own screen (`tools/agent-screen start`, setting **Agents act on: own screen**, the default) | typing, keys, opening apps and its own clipboard |
| Your desktop | typing, keys, clicks, opening anything and clipboard reads need **one approval per agent session**: Super+` (backtick) allows, Super+Shift+` denies, and no answer in a minute means no |
| Your windows and desktops: closing, moving, focusing, switching | the same approval, **in both settings**: they only exist on your desktop |

The question says exactly what would happen, such as "May it type “ls⏎” into nvim (kitty)?".

Browser tasks use `browser_open`. It starts Chrome with its own profile and remote debugging on `:9333`, which the agent drives through Playwright or CDP. It never uses your Zen profile.

The **abort key** (Super+Escape; press twice to kill) also stops:
- the agent screen
- apps and browsers started through these tools

They register their process IDs in `$XDG_RUNTIME_DIR/os-rise/agent-pids`.

## Register it (you do this; nothing was changed for you)

The path after the cockpit is installed: `~/.nix-profile/bin/os-rise-cockpit-mcp`. Until then: `tools/cockpit-mcp in the folder`.

**Claude Code** (user scope, so it applies in every Orca worktree):

```bash
claude mcp add --scope user cockpit -- os-rise-cockpit-mcp
claude mcp list          # check
claude mcp remove --scope user cockpit   # undo
```

**Codex**: add to `~/.codex/config.toml`:

```toml
[mcp_servers.cockpit]
command = "os-rise-cockpit-mcp"
```

**Orca**: Orca launches Claude Code and Codex with their own configs, so the two entries above are enough. Check with `orca agent-context` that the agent sees a `cockpit` server.

## The agent screen

```bash
tools/agent-screen start    # a cage window appears; agents' apps open inside it
tools/agent-screen status
tools/agent-screen stop
```

Typing and keys on the agent screen use `wtype` against cage's own Wayland socket, so your cursor and keyboard stay yours. Clicks there aren't supported: agents use keys or the CDP browser instead.
