# Hyprland Computer Use

Lets an AI agent (Claude Code, Codex, any MCP client) see and use a Hyprland desktop, with your permission. Part of [Enma](https://github.com/YUVARAJ-R-ai/enma-hyprland).

**Status: being rebuilt.** What is here works, but uses 17 tools and can't click. `docs/PLAN.md` describes the new version: two tools, text instead of pictures, permission for each app.

- `cockpit-mcp`: the tool server of today (stdio). Its permission question is shown by Enma, so without Enma it refuses everything that needs a yes.
- `agent-screen`: a screen of its own for the agent, in a window.
- `tryout/`: the small D-Bus client and the window reader the new version starts from.

## Licence

Not chosen yet, so for now all rights are reserved.
