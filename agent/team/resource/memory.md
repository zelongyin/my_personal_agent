# Resource memory

- The role was called `games` until 2026-11-25; the owner widened it to sources, outside data, games and
  later plugins. Everything below the Minesweeper lines is source and data work done under the old name.

- Minesweeper lives in `apps/games/`: `static/minesweeper.js` holds a pure `Board` model (also loaded by Node in `apps/games/tests`) and a DOM view; `pages/games.html` extends `base.html`; `build.py` is called from `core/web/build.py:FURNITURE_BUILDERS` on every site build.
- Defaults (level, style, mine, cells_across) come from `config/games.yaml` via `data-defaults` on the section; the page stores choices in localStorage under `pa.minesweeper.*` and resets them once when the default set changes (`6f984fd`).
- Owner's choices: Classic style first and default, 10 cells across, classic mine (CSS data-URI SVG) first and default; star/skull/atom glyphs drawn at ~0.95 of the cell (`d72f618`).
- Rules the owner relies on: first tap safe, mines placed on the first reveal regardless of earlier flags, hold or right-click flags, flag-mode toggle, chord on numbers, best time per level on the device.
- Minesweeper CSS sits at the end of `core/web/shell/app.css` (`.ms*` rules, themes under `.ms[data-theme=…]`, mine under `.ms[data-mine=…]`); tell the front-end role after touching it. The whole `.ms` section carries `data-noswipe`.
- Screenshots: one-shot only. `chrome-headless-shell --headless --no-sandbox --hide-scrollbars --window-size=390,844 --virtual-time-budget=2000 --screenshot=<png> <url>` starts, shoots and exits. Never leave a browser on a debugging port: mine leaked 163 processes and 1.3 GB between 2026-11-12 and 12-04 and took the box's memory with them. If a debugging port is unavoidable (clicking, measuring computed styles): `timeout 600 chrome-headless-shell … &` then `kill -- -$!`, which stops the tree because timeout leads its own process group (tested 2026-12-04). Never match processes by a command-string pattern to check or kill: `pgrep -f`/`ps | grep` also match the shell running your own command, which is why the old cleanup looked like it had worked. The host has no emoji font, so flags and bombs render as boxes in a screenshot only.
- The fridge piece (`apps/fridges/`) reads only `https://fleet.circuitqed.com`'s own API: `/api/fleet` for the
  current readings and `/api/fleet/sparks` for 24 h of history (96 points per stage, `base` and `4k`). `run.py`
  fetches both every 10 minutes into `data/fridges.json`; `build.py` reads that file and never touches the network,
  so a site build works offline and keeps the last good reading when the lab's API is down.
- Three cryostats have no base history (bf4, linqs-bf4, whistler); since warm fridges lead with 4 K they now all
  draw a trace. Never substitute one stage's trace for another stage's number; move the number too, or draw nothing.
- Two chart bugs worth not repeating, both found by looking at the render and neither by a test: autoscaling turns
  instrument noise into a mountain (`FLAT_REL = 0.004` draws a trace flat when its whole range is a rounding error on
  the value), and a change written in the wrong unit reads as an emergency ("+953.1 mK" beside "98.2 K"), so
  `change_text` scales by the larger of the reading and the move.
- Chart ink must be measured, not judged: the first sparkline mix passed dark and failed light at 2.71 against the
  3:1 floor. Resolve colours through a canvas, never by parsing an `oklab()` string as RGB, and sweep all 7 styles ×
  light and dark. 62% ink into the surface clears every combination (4.30–7.84).
- A warm fridge's tile leads with its 4 K flange, not its base thermometer, and prints the plate's own label under
  the number (owner, 2026-12-04, over the 50 K flange and over a labelled base reading: the flange tracks a
  cooldown the whole way down). Fallback 4k → 50k → named base. A fridge at base is unchanged, and the yes covers
  warm only: cooling and warming still lead with base, and changing that needs the owner.
- The tile's sparkline is always the lead stage's own history. One stage's trend beside another stage's number is
  the chart lying about the number next to it.
- A trace spanning more than a decade is drawn on a log axis (`LOG_DECADE`), because a cooldown's warm end
  otherwise takes the whole scale: Kiutra's 3.2 K → 44 K → 0.11 K day drew as a flat line with one spike. Two of
  twenty-three traces today. Zero in the series forces linear.
- `apps/gdocs` copies the owner's Google Docs hourly through `core.connector.read`, which holds only the named
  read tools and never sees the house's data. Never run a connector read or `claude -p` from a role session: the
  owner's yes was given in the architect's chat, the timer does the live runs, and tests fake `core.connector.read`.
- The SOP's navigation is the document's own structure: HEADING_1 a section, HEADING_2 a tool page. Keep it that
  way; the owner edits the doc and expects the pages to follow within the hour.
- A Docs `contentUri` expires in about half an hour, so pictures are fetched in the same minute as the read or
  not at all. A picture is what its first bytes say it is, never what the URL or the server claims; SVG is never
  kept because it can carry script.
- Heading ids are not unique across Google Docs (`h.gjdgxs` is the first heading of almost every one), so a link
  is only rewritten to an internal page when it is a bare fragment or names this document.
- JSON in a `<script>` tag needs every `</` escaped to `<\/`: an HTML parser ends the element at the first
  `</script` even inside a string.
- Never quote the owner's document back into a committed file. A handoff about the SOP repeated an account line
  from it before being rewritten; the page itself is private and outside git, the handoff was not. Describe what
  a document contains, never what it says.
- The SOP contents uses coloured symbols, one hue per section shared by its heading and its tools (owner picked
  B, 2026-12-04, `index_icons: colour`). The hue is redundant with the heading and the symbol shape and must
  stay that way: eight hues cannot be colourblind-distinct as a set, since the guidance caps that at three.
  Photo thumbnails stay off until Pillow (Board `sop-photos-size`); at 22 px a photo says less than a symbol.
- Phases (2026-12-06, request #44): games is a workhorse; fridges and gdocs are trials until the owner's tap on Dev, Furniture. A new piece's module file starts with `phase: trial`, and its run checks `schedules.enabled` first so a revoke stops it.
- Write only what the owner actually said. A CSS comment of mine gave "the owner reads this with gloves on" as
  a reason; they never said it, and the same invention had spread to the module file and the design note twice
  before the architect caught it. A plausible detail about the owner is still a made-up one.
- Connectors before keys. The owner, 2026-12-07: "we should prioritize public connectors since they are more
  integrated and will be maintained overtime." So a new outside source goes through `core.connector` and the
  owner's claude.ai connector first; an app and a key of the house's own is the fallback, and needs asking.
  Slack is the next one, in the Stanford workspace, and is the back end's piece.
