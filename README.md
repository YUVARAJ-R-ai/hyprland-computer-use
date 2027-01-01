# Hyprland Computer Use

Lets an AI agent (Claude Code, Codex or any other MCP client) see and use a Hyprland desktop, and asks you first.

> **Early work.** What is here works as a part of Enma. A much smaller and faster version is planned in [docs/PLAN.md](docs/PLAN.md). Without Enma, everything that needs your permission is refused, because the question is shown by Enma.

## What an agent can do today

`cockpit-mcp` is an MCP server with 17 tools:

| | Tools | Needs your yes |
|---|---|---|
| Look | windows, workspaces, the window in front, notifications, battery and network, screenshots at half size | no |
| Type | text, keys, clipboard | on your desktop: yes |
| Windows | focus, move, close, switch workspace | yes |
| Start | open an app or a file, open a browser with a profile of its own | on your desktop: yes |

Clicking with the mouse needs `ydotoold` and isn't tested. The browser tool isn't tested either.

## How it asks

- One question for each agent session, which says exactly what would happen: *May it type "ls" into nvim (kitty)?*
- No answer within a minute means no.
- Super+Escape stops the agent. Press it twice to kill it.
- An agent can have a **screen of its own**, in a window (`agent-screen start`). There it may type and open apps without asking, and your keyboard stays yours.

**Know this first:** reading windows, notifications and screenshots needs no permission in this version, and what the agent reads goes to the company that runs the AI. The plan changes that to a permission for each app.

## Install

```bash
git clone https://github.com/YUVARAJ-R-ai/hyprland-computer-use
claude mcp add --scope user cockpit -- "$PWD/hyprland-computer-use/cockpit-mcp"
claude mcp remove --scope user cockpit     # undo
```

For Codex, in `~/.codex/config.toml`:

```toml
[mcp_servers.cockpit]
command = "/path/to/hyprland-computer-use/cockpit-mcp"
```

It needs Python 3 (nothing to install with pip), Hyprland, `wtype`, `grim` and `wl-clipboard`. The agent's own screen also needs `cage`.

## What comes next

Two tools instead of 17: `see` and `do`. Windows are read as a short numbered list instead of a picture, several steps go in one call, and the answer holds only what changed. First measurements, in `docs/PLAN.md`:

| | Size for the AI |
|---|---|
| a small window as text | about 100 tokens (estimate) |
| the answer after ticking a box | about 14 tokens (estimate) |
| a picture of the screen | about 770 to 2050 tokens |

Real web pages are much bigger than the test page and haven't been measured yet. The code of these first trials is in `tryout/`.

## Files

- `cockpit-mcp`: the server. `agent-screen`: the agent's own screen.
- `docs/agents.md`: more about permissions and setup. `docs/PLAN.md`: the new design and known traps.
- Tests: `python3 -m unittest discover -s tests`.

## Part of Enma

This is one part of [Enma](https://github.com/YUVARAJ-R-ai/enma-hyprland), a complete Hyprland desktop. Enma takes new versions from here once its own tests pass. Its other parts: [lock screen](https://github.com/YUVARAJ-R-ai/hyprland-horror-lockscreen), [dock and themes](https://github.com/YUVARAJ-R-ai/hyprland-animated-dock), [invisible desktop for tests](https://github.com/YUVARAJ-R-ai/headless-hyprland), [fingerprint driver](https://github.com/YUVARAJ-R-ai/elan-04f3-0903-linux-driver).

## Licence

No licence is chosen yet. Until then you may read and try the code, but not reuse or republish it.
