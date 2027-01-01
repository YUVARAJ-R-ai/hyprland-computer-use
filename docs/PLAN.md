# The plan: `see` and `do`

Goal, in the owner's words: Claude should be as capable on Linux as it is on Windows, built for Hyprland and Wayland, with few tokens and small, efficient steps.

## What was measured (1 January 2027, hidden desktop, `tryout/`)

- Apps describe their windows over AT-SPI (accessibility). A whole window was read in 0.02 s (Thunar, 95 parts) and 0.04 s (Chrome with a small test page, 145 parts), with a D-Bus client of about 90 lines and no dependencies.
- As a short numbered list that was 96 and 99 tokens (letters / 3.5, an estimate). A picture of the screen is about 770 (half size) to 2050 (width x height / 750).
- Clicking by number (`Action.DoAction`) ticked a box and pressed a button without the mouse. The answer, only what changed, was 14 and 66 tokens, after about 0.2 s.
- Places inside the window come from `Component.GetExtents` (1 = relative to the window); add the window's place from `hyprctl clients -j`.
- **Didn't work:** `EditableText.SetTextContents` in Chrome changed nothing. Focus the field and type instead (untested).
- Real pages are much bigger than the test page. Not measured yet.

## What it must do

1. **Two tools.** `see(app)`: the numbered list. `do(steps)`: several steps in one call, for example `click 23; type Madan Gowri; key Return; wait "results"`. It stops at the first step that fails and says which. Today's 17 tools cost about 1000 tokens in every chat just to be listed.
2. **Answer with changes only**, never the whole window again.
3. **Pictures only when asked**, of one part of one window. Some apps (games, some terminals) describe nothing.
4. **Permission for each app**, asked once for a session: "May Claude see and use Spotify?" No answer means no. Never the whole screen. **The owner has not yet said yes to pictures or text of their windows going to the AI: ask before the first real use.**
5. **A sign on screen** while the agent acts, and the stop key Super+Escape.
6. **Mouse** as the last resort: the virtual pointer in `headless-hyprland` (`class Mouse`) needs no system change, unlike ydotool.

## Known traps

- NixOS sets `NO_AT_BRIDGE=1` and `GTK_A11Y=none` unless `services.gnome.at-spi2-core.enable = true`. Chrome also needs `--force-renderer-accessibility` (or `GNOME_ACCESSIBILITY=1`) to describe pages. The cost in memory and battery is not measured.
- Keys sent right after a virtual keyboard appears get lost: wait 150 ms (`wtype -s 150`).
- Keys go to the window in front. Check that it is still the right one before every step; the owner may have switched.
- Letters typed while no field has the focus are shortcuts: on YouTube, M mutes.
- The hidden desktop shares XDG_RUNTIME_DIR with the real one: give the accessibility bus a folder of its own there.

## How to prove it is better

The same five tasks with a tool that only uses pictures, with Orca's `orca computer` (it needs python3-gi and AT-SPI here) and with this one: tokens, time and mistakes. Claim nothing before that.
