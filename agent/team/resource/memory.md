# Resource memory

- Minesweeper lives in `apps/games/`: a pure `Board` model in `static/minesweeper.js` (Node loads it in the
- Minesweeper CSS is at the end of `core/web/shell/app.css` (`.ms*`, `data-noswipe`); tell the front end.
- Screenshots: one-shot only, `chrome-headless-shell --headless --no-sandbox --hide-scrollbars --window-size=390,844 --virtual-time-budget=2000 --screenshot=<png> <url>`, which starts, shoots and exits. The binary is under `~/.cache/ms-playwright/chromium_headless_shell-*/`. Never leave one on a debugging port: mine leaked 163 processes and 1.3 GB over three weeks. If a port is unavoidable, `timeout 600 … &` then `kill -- -$!`, since timeout leads its own process group. Never check or kill by command-string pattern: `pgrep -f` and `ps | grep` match the shell running your own check, which is why the old cleanup looked like it worked; count with `ps -eo comm | grep -c chrome`. The host has no emoji font. A page served over file:// will not load its images; use the local server.
- The fridge piece (`apps/fridges/`) reads only `https://fleet.circuitqed.com`'s own API: `/api/fleet` for the
  current readings and `/api/fleet/sparks` for 24 h of history (96 points per stage, `base` and `4k`). `run.py`
  fetches both every 10 minutes into `data/fridges.json`; `build.py` reads that file and never touches the network,
  so a site build works offline and keeps the last good reading when the lab's API is down.
- Two chart bugs worth not repeating, both found by looking at the render and neither by a test: autoscaling turns.
- Chart ink must be measured, not judged: the first sparkline mix passed dark and failed light at 2.71 against
  the 3:1 floor. Resolve colours through a canvas, never by parsing `oklab()` as RGB, and sweep all 7 styles in
  both schemes.
- A warm fridge's tile leads with its 4 K flange, not its base thermometer, and prints the plate's own label under
  the number (owner, 2026-12-04, over the 50 K flange and over a labelled base reading: the flange tracks a
  cooldown the whole way down). Fallback 4k → 50k → named base. A fridge at base is unchanged, and the yes covers
  warm only: cooling and warming still lead with base, and changing that needs the owner.
- The tile's sparkline is always the lead stage's own history. One stage's trend beside another stage's number is
  the chart lying about the number next to it.
- A trace spanning more than a decade is drawn on a log axis (`LOG_DECADE`), because a cooldown's warm end.
- `apps/gdocs` copies the owner's Google Docs hourly through `core.connector.read`, which holds only the named
  read tools and never sees the house's data. Never run a connector read or `claude -p` from a role session: the
  owner's yes was given in the architect's chat, the timer does the live runs, and tests fake `core.connector.read`.
- The SOP's navigation is the document's own structure: HEADING_1 a section, HEADING_2 a tool page. Keep it that
  way; the owner edits the doc and expects the pages to follow within the hour.
- JSON in a `<script>` tag needs every `</` escaped to `<\/`: the parser ends the element at the first `</script`.
- Never quote the owner's document back into a committed file. A handoff about the SOP repeated an account line
  from it before being rewritten; the page itself is private and outside git, the handoff was not. Describe what
  a document contains, never what it says.
- The SOP contents uses coloured symbols, one hue per section shared by its heading and its tools (owner picked
- Write only what the owner actually said. A CSS comment of mine gave "the owner reads this with gloves on" as
  a reason; they never said it, and the same invention had spread to the module file and the design note twice
  before the architect caught it. A plausible detail about the owner is still a made-up one.
- Connectors before keys. The owner, 2026-12-07: "we should prioritize public connectors since they are more
  integrated and will be maintained overtime." So a new outside source goes through `core.connector` and the
  owner's claude.ai connector first; an app and a key of the house's own is the fallback, and needs asking.
  Slack is the next one, in the Stanford workspace, and is the back end's piece.
- Slack, the owner's shape (2026-12-07): every channel is received by default and they mute the noisy ones
  (`receive_default: on`, their pick from four options); sending is allowed everywhere but waits for review.
  The owl may mute a feed too, which goes in the piece's table with a reason, never in the owner's yaml.
  `config/slack.yaml` is mine, in `feeds.yaml`'s shape; the piece and its table are the back end's.
- Plans the owner is still working out live in `agent/plans/`, one file per change, named by start date. Their
  rules (2026-12-11): short bullets, plain words, 40 lines and 12 words a bullet, split it if it will not fit.
- cdb describes itself: `GET /api/v1/schema` (process and measurement types with their fields),
  `/api/v1/catalog` (the tool and location names), `list_process_templates`, `list_recent`. Read those rather
  than writing any list of lab operations. `GET /api/v1/skill` is the whole manual, in Markdown.
- When several things write into one shared folder, gather what to keep across all of them and prune once,
  after the loop. Pruning inside it made each gdocs document delete the others' pictures, and the site served
  39 broken links until I noticed.
- Before rewriting a shared file, check `git status` for another session's staged work in it. Mine cut the
  front end's staged CSS out of `chips.css`; `git checkout -- <file>` restored it from the index. Better still,
  a widget's styles go in its own file so there is nothing to share.
- Never let `raise_for_status` swallow a service's error body: cdb says what was wrong in `{"error": ...}`,
  and losing it left the owner with "400 Bad Request" and no way to tell that their entry was refused for an
  empty field. Never send "" for a field a service picks from a catalogue; leave it out.
- A new route does not exist for the page until `pa-api` restarts:
  `sudo -n /usr/bin/systemctl restart pa-api.service` is allowed without a password (the exact path and the
  `.service` suffix are required). Symptom: the button does nothing and the route 404s.
- The owner's "KATS02 Fabrication" Google Doc is the wafer cdb calls `KATS01_v2` (n-0c1h99), whose own note
  says so: "S128 wafer from Mihir (SLAC) ... KATS01 v2 (KATS02 Fabrication doc), diced into quadrants". A
  search for KATS02 in cdb finds nothing; look for KATS01_v2 and its quadrants A to D.
- A sort puzzle must be dealt by pouring backwards from the finished position, never by shuffling: a shuffle
  is often unsolvable. `apps/games/static/bottles.js` does it that way and the tests check forty deals.
