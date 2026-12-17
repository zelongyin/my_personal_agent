# Resource handoffs (newest last)

*The role was named `games` until 2026-11-25; entries before then say so in their headings.*

## 2026-11-11 · games (interactive session, catch-up handoff)
**Did:** Minesweeper furniture end to end: Games tab + Home room (`fe22a68`), styles and cells-across zoom with a scrolling board (same commit), Classic/10-cells defaults and Mine setting (`4ab4bfd`), `config/games.yaml` defaults, first-reveal placement fix, one-line options, no-swipe panel (`6f984fd`), bigger glyph mines (`d72f618`), title from `agent_name` (`2afdd5e`).
**Why:** owner asked for a Minesweeper game on Home, then styles and a zoom level, then Classic defaults and mine types, then reported the blank board after flag/unflag before the first tap.
**Open:** nothing pending. Possible later work: saving results through the API instead of `localStorage`, a second game on the Games tab.
**Owner said:** "default style to classic (put it first in the list), default to 10 cells", "mines except classic and bomb are too small, 2x as big", "swipe left or right should not work around the mine board area".
**Memory read:** `agent/team/README.md`, `shared/memory.md`, `games/charter.md`, `games/memory.md` (log was empty). Stale: `games/memory.md` said "pixel mine sprites"; the mines are an SVG data URI plus text glyphs. Rewritten. Charter is accurate (best times are read by the Cryo lab arcade).

## 2026-11-11 · games (Remote Control session, resumed in tmux)
**Read at start:** `agent/team/README.md`, `agent/team/shared/memory.md`, `agent/team/games/charter.md`, `agent/team/games/memory.md`, `agent/team/games/log.md` (empty before this entry); `wiki/board.yaml` and `wiki/suggestions.yaml` had no games items.
**Did:** Minesweeper furniture `apps/games/` (fe22a68): Games tab, Home room, Board model separate from the view, Node-run tests. Styles Plain/Classic/Blue and cells-across zoom with a scrolling board area (fe22a68); Classic style, 10 cells and a Mine setting with a CSS-drawn classic mine by default (4ab4bfd); defaults moved to `config/games.yaml` with a one-time reset when they change, mines placed on first reveal even after flagging, options on one line, no tab swipes over the panel (6f984fd); star/skull/atom glyphs near full cell size (d72f618); title from `agent_name` (2afdd5e).
**Why:** owner asked for a game on Home, then a classic look, bigger boards on the phone, and reported the blank-board bug (flag then unflag before the first tap skipped mine placement).
**Open:** nothing pending. The dead `#ms-home-best` block in `core/web/shell/app.js` (Home room no longer shows a best time) can go whenever the front-end role next edits that file.
**Owner said:** "I may want to add some functionalities later on" (keep model and view separate); Classic first in lists and default; 10 cells across; mine glyphs other than classic and bomb "2x as big".

## 2026-11-12 · games session acting as resource manager (feeds)
**Read at start:** `agent/team/README.md`, `shared/memory.md`, `games/charter.md`, `games/memory.md`, the two
handoffs in `games/log.md`; `wiki/board.yaml` and `wiki/suggestions.yaml` had no games items. Nothing stale.
**Did:** vetted 75 finance/market feed URLs with the plain client; enabled 13 in `config/feeds.yaml` and added
an 18-feed "Markets & economy" group to `config/feeds_suggested.yaml`. Added a "Markets and the economy (4-7)"
tier plus finance exclusions to `profile.md` — without it every market item scored 0-3 and vanished into
"The rest". Findings in `agent/team/shared/notes/market-feeds-2026-11-12.md`. Board item `markets-taste`
(owner), idea `watchlist-news`.
**Why:** owner, as resource manager: "check if there are good sources of financial news and reports on the
market updating everyday. Can be anything - and I'll provide feedback later on to adjust the filter."
**Open:** owner rewords the markets tier and says which feeds to drop after a few days. Feeds are not owned by
any role's charter; backend was told. If the volume is too much, drop CNBC Top News and WSJ Markets first —
both carry a lot of non-market copy.
**Owner said:** "Can be anything", and that they will tune by feedback later, so breadth now and prune later.

## 2026-11-12 · games session as resource manager — the owner's two rulings
**Did:** recorded two house rules in `shared/memory.md`: taste grows by accretion (crude `profile.md` is fine,
feedback is folded in, compressed when long), and the News tab stays one aggregated panel, never split per
topic or watchlist. Closed the `watchlist-news` idea — the owner said no to a separate strip. Found that
nothing in the code touches `profile_versions`: feedback reaches the Reader only as a rolling last-30 window,
so vote 31 is forgotten and nothing ever lands in `profile.md`. Board item `taste-distill` (agent, backend).
**Why:** the owner, approving the market feeds, set out how taste should evolve and how news should be shown.
**Open:** backend to build the distilling step; 15 votes today, so the 30 window starts biting soon.
**Owner said:** "the original taste file can be crude and feedbacks will be added as part of the taste file
until it gets too long - then it'll get compressed and key messages extracted out"; "the news stay aggregated
in one panel and doesn't have to include only ones related to the watchlist. It can include all news that I
may like and I'll keep updating the preference data."

## 2026-11-12 · games session as resource manager — clustering the duplicate stories
**Did:** `core/web/cluster.py` plus `tests/test_cluster.py`: same story from several outlets collapses to one
card carrying "Also covered by", no model call. Wired into `core/web/build.py:context()` for the news side
only; `_item.html` renders the line inside `.sumrow` so it lands in the content column of all seven styles,
`list.html` counts "out of N new" from what was fetched, and `app.css` gained three `.also` rules.
**Why:** on one real day, 28 of the 84 readable items were the single Nvidia leadership story from 7 feeds.
**Open:** nothing. Rarity-weighted words would cluster more aggressively if the owner wants it tighter.
**Owner said:** "start simple and cluster similar news together".
**Watch:** clustering must stay off research — it merged distinct arXiv papers that share field vocabulary.

## 2026-11-12 · games session as resource manager — market news moves to the Markets tab
**Did:** added a third feed kind, `markets`. `core/web/build.tab_of` routes research/news/markets and
`context()` builds a section per tab, stamping each item with its tab so Home's top-3 links land on the right
page; `apps/markets/build.news_section()` renders the day's market items under the prices in markets.html;
`core/sources_cfg.KINDS`, the API patterns and the Sources chip (now cycling three ways) accept it. The live
config beats the kind stamped at fetch time, so re-kinding a feed moves the items it already has. The 13
finance feeds were re-kinded. Tests for `tab_of` and that precedence.
**Why:** the owner was asked and chose "Move it to Markets" over keeping one panel on News.
**Open:** nothing. Nasdaq Markets has scored 0/15 and 3/15 on two days; first candidate to drop.
**Owner said:** "the financial news should come at market tab, not news tab".
**Note:** this reverses the one-panel rule recorded earlier the same day; `shared/memory.md` is updated.

## 2026-11-12 · games session as resource manager — research and market news kept apart everywhere
**Did:** the tabs were split but Home's "Today's top" and the daily email still pooled the whole day into one
ranked list. Each section now carries `picks` and `glance`; Home shows up to two per section under a heading
(markets hidden in the public build) and the email groups its index, write-ups and glance list the same way,
with "Rate in app" pointing at the item's own tab. New `ctx["section_order"]` fixes the order research →
markets → news. Test that the three sections partition the day.
**Why:** owner: "research news and market news should be separated in general."
**Open:** clustering is too conservative for one dominant story — in today's live email 13 of the 17 market
picks are the single Nvidia leadership story under different headlines. Rarity-weighted words is the fix, and
it needs the owner's call because looser merging can hide a real story. Today's email is 63 KB; Gmail clips
at about 102 KB, so a bigger day could be truncated.
**Owner said:** "research news and market news should be separated in general".

## 2026-11-12 · games session as resource manager — intraday prices every 10 minutes
**Did:** `TwelveData.fetch_quotes` (batched `/quote`, 8 symbols a minute, stops early when the exchange is
shut), `store.upsert_quote` (today's row only: keeps open, widens high/low, close is "so far"),
`apps.markets.run --intraday` recording a run of kind `intraday`, and `ops/systemd/markets-intraday.{service,
timer}` firing 40 times a session. markets.html shows the clock in "updated" once the latest run is today's.
Units copied to /etc/systemd/system and daemon-reload done; the timer is **not enabled** — the NOPASSWD list
does not cover enabling a new one (Board: `markets-intraday-enable`). `make install-units` now lists it.
**Why:** owner asked whether prices could refresh more often in market hours; measured the plan (8/min,
800/day) and they chose 10 minutes from the costed options.
**Open:** owner runs `sudo systemctl enable --now markets-intraday.timer`. Quote freshness during live
trading is unverified (market was shut); check on the first open morning.
**Owner said:** chose "every 10 minutes" over 15, 5 and leaving it daily.

## 2026-11-12 · games session as resource manager — owner commands live on the board
**Did:** board items gained a `commands:` list of {run, why, optional}; `apps/board/board.py` parses it (a bare
string is taken as the command), `board.js` renders each as copyable code with its reason above and a Copy
button, `app.css` styles it. Moved every command the owner needs out of prose and into that field: the two
new timers (`make install-units`, then a `list-timers` check), the optional profile.md edit, and a disk check
on the backup item. Verified it fits unclipped in all seven styles.
**Why:** owner: "For all commands I need to run: can you push them to the board and add briefly explanation?"
**Found and fixed:** `wiki/board.yaml` had `note:` twice on `taste-distill`, so YAML silently kept the last
and the backend session's note was already lost; restored it merged, and `board.repeated_keys()` now reports
repeats so `make site` logs them instead of losing an agent's text in silence.
**Open:** nothing. The owner still has `make install-units` to run; it is now item one on the board.
**Owner said:** commands belong on the board with a brief explanation, not inside a sentence.

## 2026-11-14 · games session as resource manager — AI/dev/tech taste, and the News tab cleaned out
**Read at start:** `shared/memory.md`, `games/memory.md`, the last three handoffs; board and ideas had no
games items.
**Did:** added an "AI, developer tools and the tech sector (4-7)" tier to `profile.md` with an exclusion line,
three Reader tags in `apps/digest/app.yaml`, and nine AI/developer/tech feeds; A/B scored it on real items
(AI mean 2.12 → 3.50, quantum unchanged). Re-kinded five journal feeds to research and five business desks to
markets, paused four that duplicated Markets, fixed the Markets suggestions to `kind: markets`, and grouped
the Sources list by destination tab with counts. News went 78 → 35 items a day.
**Why:** owner asked for more AI/developer and tech-sector news in the preference, and said the News tab was
full of references to sources already moved to Markets.
**Open:** GuruFocus, a stock newsletter, is still 7 items a day on News; newsletters are routed by
`apps/mailbox/news.py` with no per-sender kind, so that is backend's. Guardian Business left on Markets at
61 items for 5 picks — one tap to pause if the owner wants it gone.
**Owner said:** include more AI/developer news and the tech sector; make the preference editable later (it is
`profile.md`, and the board item carries the edit command).
**Learned:** removing a feed is not the same as pausing it — see shared memory.

## 2026-11-14 · games session — newsletter senders switched off, and a silent YAML trap
**Did:** after back end shipped `newsletter_kinds` (c90f1f9), set CVS ExtraCare, AAA, IBM Talent Acquisition
and the unnamed `noreply` sender to off, leaving DigitalOcean and Physics Magazine on News as judgement calls.
Found that a bare `off` in YAML is the boolean `False`, so `str(kind) in KINDS` never matched and the line did
nothing; `kind_for` now reads `False` as "off", the values in app.yaml are quoted, and a test covers both.
**Why:** owner wanted the News tab cleared of things that are not reading material; back end asked for the
owner's call on the remaining senders.
**Open:** links already exported from those senders stay on News until they age out of the 14-day window —
`restamp` deliberately does not re-file an `off` sender, and the archive is never deleted. Nothing to do.
**Checked:** the arXiv daily mailing (`no-reply@arxiv.org`, list `physics.daily.arXiv.org`) is not caught by
the `noreply` key — it matches on sender name and list, not on the address prefix.

## 2026-11-14 · games session — module.md corrected to match the piece
**Did:** the architect's `apps/games/module.md` said the piece reads and writes nothing and that nothing
notices if it goes. Both were wrong: `build.py` reads `config/games.yaml` for the per-device defaults (now in
`record.reads`, which the standard says covers files), and the Cryo lab arcade cabinet reads
`pa.minesweeper.best.*` so it would show no best time. The Minesweeper CSS also lives in the frame's
`app.css`, about thirty rules, which is now said plainly under "Take it out and". Filled in the three prose
sections. Deleted the dead `#ms-home-best` block from `core/web/shell/app.js`, flagged on 2026-11-12: the
Home room became a plain launcher tile, so it had found no element since.
**Why:** the architect asked that each role keep its module file true; `tests/test_furniture.py` fails on new
debt.
**Open:** nothing. games carries no debt or warnings; the house total is 38 debt, 4 warnings, none of it mine.
**Keep true:** `record.reads` must list `config/games.yaml`, and the arcade's dependency on the localStorage
keys `pa.minesweeper.level` / `pa.minesweeper.best.*` is the one cross-piece link — do not rename those keys.

## 2026-11-14 · games session — the piece brings its own stylesheet
**Did:** moved the 53 lines of Minesweeper CSS out of the frame's `core/web/shell/app.css` into
`apps/games/static/games.css`, copied beside the page by `build.py` (ASSETS) and linked from `games.html`
through base.html's `head` block. app.css is 504 → 451 lines. First piece to follow the standard's step 5,
so `frame-holds-piece-styles` shrinks by that much; the entry is the architect's and still stands.
**Why:** the architect accepted my point that "take it out and" understates the leftovers while styles live
in the frame, and set the path (fa38a16).
**How it was checked:** the new sheet is linked after the style sheet, where before it loaded before it, so
the cascade could have shifted. Snapshotted the computed styles of six synthetic elements with fixed classes
across 7 site styles × light/dark × 3 board looks, before and after: 42 combinations, ~2856 properties, zero
differences. A first attempt read the live board and showed false diffs — the board is random per load, so
never compare it across runs; use synthetic nodes.
**Open:** nothing. `games.css` must stay token-only (--bg --fg --muted --line --card --soft --accent --bad)
so the board keeps following the site style.

## 2026-11-14 · games session as resource manager — missing preview images
**Did:** diagnosed News cards with no thumbnail. Not an extraction bug: those feeds carry no image in any
form. Added an opt-in `image_api: wordpress` per feed; `rss.wp_body_images()` reads the site's own
`/wp-json/wp/v2/posts` and fills a missing image from the first picture in the post body, matched on the post
link. On for Quantum Computing Report only (0/52 → 10/10 live, 51 stored items backfilled); tried Quantum
(journal) and took it off again, its papers are a custom post type so no link matches. Three tests: it fills, it is
not called unless the feed opts in, and a broken API records an error without losing the items.
**Why:** owner: "some of the new tab articles aren't having a preview image and the articles have one".
**Open:** CNBC, Yahoo, Nasdaq, OpenAI and Hugging Face publish no image a reader can see; only the article
page's `og:image` would work, which means fetching the page and is outside "official APIs and feeds only".
Asked the owner rather than deciding.

## 2026-11-16 · games session — the flow field, corrected
**Did:** the architect added `flow:` to every module file (21f6c78). The two steps written for games skipped
the build entirely, so the page appeared from nowhere and the `config/games.yaml` read declared in
`record.reads` had no step to live in. Now four steps: read the config on every site build, write the page
with its script and stylesheet beside it, wait for the owner to open Games, play in the browser with the
device keeping its own look, size and best time. All four render on the Furniture page.
**Why:** each role keeps its own module file true.
**Open:** nothing. games has no debt or warnings; the house reads 29 debt and 5 warnings.
**Checked:** the three new checks do not touch games — no commas inside braced values, status is standard not
flagged, and the piece owns no table for the frame to write.

## 2026-11-24 · games session as resource manager — preview pictures, as a repeatable piece of the house
**Did:** replaced the hand-run script with `apps/digest/images.py`: reads each article's own `og:image` from
its head, no model and no key. Runs from the digest after scoring (caps in `apps/digest/app.yaml` → `images`)
and by hand with `--check` for coverage or no flags to fill. One attempt per item ever, recorded as found,
none, blocked or error; a host that refuses a plain client three times is then skipped without a request.
Filled the backlog: News 17/27 → 47/60 cards with a picture, Markets 100/260.
**Why:** owner asked for something repeatable that fetches images beyond RSS, for general sources, without
LLM calls.
**Caught by the house:** writing `items` directly was flagged `writes-unowned`; it now goes through
`core.items.set_extra`. Also fixed a KeyError of my own, an early return that dropped a count the caller prints.
**Open:** nasdaq.com and wsj.com refuse plain clients, so those cards stay plain unless the owner ever wants
a browser user-agent, which the house rule forbids. arXiv is excluded, so Research cards never have pictures.

## 2026-11-25 · resource — the role renamed from games
**Did:** `agent/team/games/` → `agent/team/resource/` and rewrote the charter for the wider remit the owner
set: sources, outside data and what it costs, games, and plugins later. Updated every place that names the
role: `roles.yaml` (paths and session names), `core/notify/sessions.py` (ROLES and the name words, now
`game|resource` so both old and new session names resolve), `apps/board/board.py` and `routes.py` (a Board
reply can reach the role), `apps/briefing/chat.py` (the owl's team-memory tool), `apps/wiki/content.py`
(avatar tint), `CLAUDE.md`, `agent/team/README.md`, and the one test that pinned the old name. Cleared the
stale built `wiki/team/games` page.
**Why:** owner: "rename the game role to resource since I'm using that for news feed, external info/data,
games + (future) plugins, resource management in general".
**The piece did not move.** `apps/games/` is still the Minesweeper furniture and still named games: the role
is who tends it, the piece is what it is.
**Paths taken on:** `config/feeds.yaml`, `config/feeds_suggested.yaml` and `config/sources.yaml` moved from
back end's `config/` prefix to this role, since longest prefix wins. The pipelines that read them
(`apps/digest/`, `apps/markets/`, `apps/mailbox/`) stay back end's. Told back end and the architect.

## 2026-11-25 · resource — the Mail page rebuilt as Top plus groups (back end's piece, with their go-ahead)
**Did:** `apps/mailbox` page and builder, at the owner's request and with back end's explicit go-ahead
(they held off build.py and mailbox.html until I said committed). Top = priority >= priority_threshold (7)
or needs_reply, full cards; then a collapsed group per triage kind in reading order (action, personal, work,
notification, newsletter, promotion, other), each sorted priority desc then newest, rendered as one-line rows
that open the same dialog and post Done to the same route. A message in Top is still listed in its group.
Window of `show_days` (14) by `items.published_at` and `group_cap` (120) rows per group, both in app.yaml;
`store.listing(since=)` does the window in SQL so the builder no longer slices a whole mailbox, and
`bodies()` writes only the rows actually listed. The feedback state moved out of the pop-out onto the card,
so "Learned: the mail triage has used this" is readable without a tap.
**Why:** owner: the page had too much opening content, and they could not tell whether mail feedback was
acted on. It is: triage had used all 16 votes and 23 Done marks (9404 and 12796 recorded uses).
**Numbers:** page 1,085,128 → 364,074 bytes; 662 cards → 59 cards + 405 rows; body files 5 MB/662 → 3 MB/425.
Rebuilt every 5 minutes, so the saving is per run.
**Kept, as back end asked:** rules section and the rule tag, Events in your mail, Done with the mail/state
sync, the feedback pop-over, copies folded by `store.collapse`, pushes still on `alert_threshold`.
**Caught in review:** my first row-sync landed outside its `.then(st)` callback (ReferenceError on every
load, found by reading the console, not by tests); rows were three lines tall on a phone before a grid-area
layout; and a fixture pinned to 2026-11-09 fell out of the 14-day window, so `message()` now takes a date and
the pipeline test dates its mail to yesterday.
**Open:** feedback on a message is only on Top cards; from a row you can open it and press Done but not vote.
Moving the vote into the dialog would give every message feedback with one set of controls. Not done.

## 2026-11-25 · resource — Top tightened to a screenful
**Did:** `priority_threshold` 7 → 9 and a new `top_days: 7`, so Top runs a higher bar and a shorter window
than the groups below (which keep `show_days: 14`). Top went 79 → 8 cards; the page 364 KB → 283 KB. A test
covers it: an item too old for Top or under its bar still appears in its group.
**Why:** back end flagged that Top held 79 cards over two weeks, which is a second inbox, and the owner agreed
to tighten it.
**My error, stated:** I told the owner 9+ over 7 days would land "around 20". It is 8. I misread my own table,
which said 9. The settings are one line each, so it is cheap to change, but the number I gave was wrong.
**Also:** fixed a ruff finding in `apps/active/store.py` (extraneous parentheses) that was failing `make lint`
on main. Not my file; back end had just fixed one of mine, so I returned it. One character.

## 2026-12-04 · resource — the lab's cryostat fleet as a piece
**Did:** new piece `apps/fridges/`. The lab site (fleet.circuitqed.com) is a single-page app over an open
JSON API, so the house reads `/api/fleet` itself and lays the numbers out rather than embedding the page, as
the owner wanted. `run.py` makes one GET every 10 minutes and writes `data/fridges.json`; `build.py` only
reads that file, so a site build does no network work. Rows are sorted worst news first: alarms, then errors,
then not reporting (20 min), then furthest from base, then name. Opened, a row shows still, 4 K, 50 K, OVC
and still pressures, flow and compressor. Own stylesheet in the piece's folder; 16 tests; timer installed and
running through the owner's `pa-units` helper, so nothing was left for them to run.
**Why:** owner: "This is our fridge website... Can you put it on wiki? ... rework the layout or appearance
(that would be ideal since it's just a data source)."
**What the API gives:** /api/fleet (13 cryostats, phases, roles, alarms, collector health), /api/fleet/sparks
(history per fridge), /api/fleet/uptime, /api/events, /api/maintenance — all open to a plain client.
/api/logbook returns 401 and is left alone. Nothing is written back; read-only.
**Placement:** a Fridges tab in the Agent row beside Markets, not the Wiki, because the Wiki section's tabs
are built from markdown files in `wiki/<kind>/` and this is live data on a timer. Told the owner it can move.
**Caught by the house:** the first version imported `apps.digest.sources.base.http_client` (piece importing a
piece) and wrote `runs` directly; now it has its own client and uses `core.runs`. The new tab is one more
instance of the frame naming a piece, recorded in `apps/debt.yaml` at the checker's own count of 1 line.
**Open:** sparks, events and maintenance are fetched by nobody yet — a small chart per fridge is the obvious
next step if the owner wants it.

## 2026-12-04 · resource — a Lab section in the bottom bar
**Did:** a fourth bottom-bar button, Lab, between Agent and Dev, holding Fridges and Recipes. Recipes moved
out of Wiki by one word: `content.KINDS` now files it under `lab`, and every path, tab and link follows,
since `apps/wiki/build.py` writes to `<section>/<kind>/`. `SECTIONS` gained Lab, `content.lab_row()` puts
Fridges first, `core/web/build.env()` and the wiki's own env set `lab_tabs`, and `base.html` renders it.
Fridges left the Agent tab row and sets `section: lab`. Old `wiki/recipes/...` addresses keep working through
the same redirect stubs the Dev move used in November.
**Why:** owner: "add a lab tab in the bottom (after agent, before dev) and put fridge there? Move
wiki/recipes there too."
**Caught before commit:** my recipe-redirect loop also matched `lab/index.html`, so it overwrote the Wiki
section's own index with a redirect to Lab — the Wiki button would have bounced to Lab. The dev loop already
guards against this with `p.parent != priv / "dev"`; mine now does the same. Found by the wiki tests, not by me.
**Width:** three buttons were fixed at 5.5rem with a 1.25rem gap, which overflows a phone at four. They now
share the width (`flex:1 1 0`, max 6.5rem, gap .5rem); measured no overflow and no wrap at 320, 360, 390
and 430 px.
**Open:** a new `no-notes` warning landed from another session today and 11 pieces have no design note under
`wiki/notes/`, fridges among them. House-wide, not mine alone; left for whoever picks up that rule.

## 2026-12-04 · resource — my screenshot recipe leaked the box's memory
**Did:** rewrote the screenshot line in `resource/memory.md`. The old one drove `chrome-headless-shell` over
a debugging port and killed it by `pgrep -f <port>` afterwards; that missed the renderer children, and when a
command timed out into the background the kill never ran at all. 163 chrome processes were alive holding
1.35 GB, the oldest 22 days, on a 3.9 GB box with 180 MB free. The architect traced today's memory outage to
them (`e8a86ff`). New recipe: the one-shot `--virtual-time-budget=2000 --screenshot=<png> <url>`, which
starts, shoots and exits; I tested it and it left nothing behind. A debugging port only when clicking or
measuring computed styles is genuinely needed, under `timeout 600`, killing the tree rather than the parent.
**Mine to own:** every one of those browsers came from this role's verification work in this session.
**Open:** the 161 still running are not stopped. The architect asked that the owner approve clearing them;
the command is in the owner's hands, not mine.

## 2026-12-04 · resource — the leaked browsers cleared, on the owner's word
**Did:** stopped all 161 orphaned chrome-headless processes. Matched on the process name (`comm ==
chrome-headless`), not on a command-line string, because `pkill -f chrome-headless-shell` would have matched
the shell running it; SIGTERM was enough, none needed SIGKILL. Free memory 413 MB → 998 MB, used 2443 → 1846,
available 1471 → 2069. The six timers stayed armed and the fridges snapshot kept refreshing throughout.
**Why:** owner: "Yes please keep the server usable for now."
**Told:** the architect, as agreed, since we had both asked.

## 2026-12-04 — the fridge page reads at a glance
**Did** Turned each cryostat row into a stat tile: reading, phase chip, 24 h sparkline, change and age on one
line. `fleet.fetch_sparks()` reads `/api/fleet/sparks` (97 points per stage); `run.py` stores them in
`data/fridges.json` so the build does no network work. The expanded view got small multiples, one chart per
stage, never a shared axis. Design note at `wiki/notes/fridges-page.md` with the figure, declared under `notes:`.
**Why** The owner asked for "better & more visualization"; a column of numbers does not say whether a fridge is
settling or drifting, and a trace does.
**Open** Two charts were wrong before they were right, both caught by looking at the render, not by a test:
(1) Oxford's ±0.3 K on 296 K autoscaled into a mountain — `FLAT_REL = 0.004` now draws a trace flat when its whole
range is a rounding error on the value; (2) "+953.1 mK" sat beside "98.2 K" — `change_text` now scales by the
larger of the reading and the move. Both have tests. Contrast was measured across 7 styles × light/dark: the
first ink mix failed light mode at 2.71, 62% now gives 4.30–7.84.
**Owner said** "Add: lab/fridge page, try to make it looks better & more visualziation." (relayed by the architect)

## 2026-12-04 — the warm fridges' base thermometers
**Did** Looking at the live render turned up a wrong number, not a wrong chart: Whistler shows 120.6 mK under a
WARM chip while its plates are at 295 K and its vacuum can is at atmosphere. Four of the five warm cryostats do
this (BF4 101 K, LINQS_BF4 102 K, BFG1 98.9 K, Whistler 120.6 mK). A warm fridge's tile now prints the base
sensor's own label under the number, so it reads as one thermometer and not as a working fridge. Board item
`fridge-warm-sensors` asks the owner whether the page should lead with another stage when warm.
**Why** A thermometer out of its calibrated range reads nonsense and the fleet API passes it through. Picking a
different channel is the lab's judgement, not the house's, so the page names what it is showing instead of guessing.
**Open** The owner's answer on the board. Three of those four also have no base history, so no sparkline; their 4 K
chart is behind a tap and one stage's trace is never drawn beside another stage's number.

## 2026-12-04 — a warm fridge leads with its 4 K flange
**Did** The owner answered the Board item (via the architect): a warm fridge's big number is its 4 K flange, with
the plate's own label under it. `fleet.lead()` picks the stage (4k → 50k → named base when warm, base otherwise),
the tile's sparkline follows the lead stage, and the opened-out list keeps the base reading marked out of range
while warm. All five warm fridges now read 295 to 296 K. Answered the item's thread and removed it.
**Why** A warm fridge's base thermometer is out of its calibrated range and the fleet API passes the nonsense
through. The owner picked the flange over the 50 K plate and over a labelled base reading because it tracks a
cooldown the whole way down.
**Open** The yes covers warm only. Cooling and warming phases still lead with the base thermometer; ask the owner
before changing that. Separately, Kiutra's 3.2 K → 44 K → 0.11 K day drew as a flat line with one spike, so a
trace spanning more than a decade is now on a log axis and the opened-out chart says "log". Two of twenty-three
traces today. That is the third time the scale, not the data, decided what the page said.
**Owner said** "Yes proceed with your choice." on the architect's pick of the 4 K flange, 2026-12-04.

## 2026-12-04 — the owner's nanofab SOP as 28 tool pages
**Did** Built `apps/gdocs`: an hourly copy of the owner's Google Doc through the frame's connector read, and the
Lab pages the owner chose. The converter turns the document's own headings into navigation, HEADING_1 a section
and HEADING_2 a tool page, and its body into escaped HTML with lists, tables and pictures. The index has search
over names and text, a Recent row from localStorage, changed dots and Refresh; a tool page has a sticky section
picker, previous and next, the date it changed, a link that edits that exact part in Docs, and its recipes.
Timer `ops/systemd/pa-gdocs.*` hourly at :05 from 07:00 to 23:00, pausable from Settings. 43 tests, all on a
synthetic document; no connector run was made from this session. Note at `wiki/notes/sop-pages.md`.
**Why** The owner's words: "Show it under lab at appropriate places. Divide into sections and come up with
something that helps me navigate the different sections easily (this doc will be frequently used and updated)."
They picked the index-plus-tool-pages layout and hourly automatic copies.
**Open** Three things for the owner, on the Board. Pillow is not installed, so the 39 photographs are served
full size, 27 MB in total; with it they would be resized to 1,400 px on the next copy. The architect runs the
first live copy. And the document carries lab account lines, which are now on a private page as well as in Docs;
the owner should know. Do not quote those lines in anything committed, here included: this entry said one of them
out loud before it was rewritten, and the house's rule is that a secret is never printed, copied or committed.
**Owner said** The two choices above, relayed by the architect, 2026-12-04.

## 2026-12-04 — the first copy is a baseline, and tables are part of a tool
**Did** Fixed the bug the architect found after the first live copy: all 28 tools showed a changed dot and
today's date. A copy with nothing to compare against now dates nothing, so a tool is dated the day its hash
first differs, or the day it appears in a document that already had a baseline. Cleared the marks on the live
copy and rebuilt its baseline. Also removed the two Board items I had posted, which the architect is taking to
the owner instead.
**Why** Marking every tool on the same day says less than marking none.
**Open** Nothing. Found a second bug while clearing the marks: three tools keep their whole procedure in a
table and one is a single photograph, and the hash was built from paragraphs alone, so an edit inside any of
them would never have shown and the search index held nothing for them. The hash and the index now cover table
text and each photograph's identity. That changed every hash, so the live baseline was regenerated; proved
against the real document that one edited line now dates one tool.

## 2026-12-04 — the SOP index is a table of contents
**Did** Rebuilt the index as a contents page at the owner's request: numbered sections, a full-width numbered
row per tool, a dotted leader and a right column. The numbering is computed once in `build.py`, so the index,
search, recently-opened and the sheet on a tool page all agree. The sheet took the same look, so the two are
one system. The right column shows the date a tool changed, or "nothing yet" where a heading has no content.
**Why** The owner: "Make index page look like table of content."
**Open** Nothing on the contents itself. The architect has asked for three icon treatments as screenshots for
the owner to choose from, which is the next piece of work.

## 2026-12-04 — symbols for the SOP contents
**Did** Added `apps/gdocs/icons.py`: 28 inline SVG symbols in the house's line style, chosen by words in a
tool's name so a tool added later needs no config, falling back to its section's symbol. `index_icons` in
`config/gdocs.yaml` picks the look: off, line, colour or photo. Rendered all three for the owner to choose
from and sent the paths to the architect. Default stays `line` until they pick.
**Why** The owner: "Can you add more symbols to the index page, different tools and sections to visualize."
**Open** The owner's pick. Two findings worth keeping: eight hues cannot be colourblind-distinct as a set, so
colour is only ever redundant with the heading and the symbol shape, never meaning on its own; and the photo
thumbnail look does not work today, because the copies are the document's 2,048 px originals and thirteen
thumbnails cost six megabytes to draw 22 px squares. That one needs Pillow, which is the owner's call.

## 2026-12-04 — code blocks, no Recent, a bigger back button
**Did** Three owner requests in one pass. (1) A Google Docs code block renders as one block: monospace on a
shaded box, line breaks, tabs at the Doc's own stop of 8 and the indent kept, wrapping rather than scrolling
sideways. The marker character U+E907 is stripped everywhere, page, hash and search. Handles an opener with no
closer and a block inside a table cell. (2) The recently-opened row is gone, with the code that recorded each
visit, so the pages now keep nothing about what the owner has read. (3) The back button is a large bordered
target, the sticky bar is 3.5 rem, the tool's number moved into the title and the bar names its section.
**Why** The owner, 2026-12-04, relayed by the architect: the Beamwrite settings block showed as plain
paragraphs with a stray glyph; "remove the recently opened panel"; "make the SOP back button bigger".
**Open** Nothing. Stripping the marker moved Raith EBPG's hash, so I refreshed the stored baseline without
dating anything: a rendering change of ours must never read as the owner editing their document.

## 2026-12-06 — phases on the resource pieces (construction round #12)
**Read first** Shared and resource memory, last handoffs (from the brief). Nothing stale.
**Did** `ca28bbe`: `phase: workhorse` in apps/games/module.md; fridges and the SOP copy (gdocs) start as trials, `phase: trial`. The fridges run now stops at its first line when the owner has revoked the piece (`schedules.enabled`), like the gdocs run already did for a pause. No game, feed or source changed.
**Why** Request #44: each piece is a trial or a workhorse, and only the owner's tap promotes or revokes.
**Open** Nothing. Whether fridges and the SOP become workhorses is the owner's tap on Dev, Furniture.

## 2026-12-07 — a thinner bar, and the edit link became an icon
**Did** The owner asked for the back button and top bar slightly thinner than yesterday's, and for the "Edit
this part in Google Docs" sentence, identical on all 28 pages, to become an icon in the corner. The bar is now
2.9 rem with 2.35 rem controls and a pencil at the right; the sentence survives as the icon's label for a
screen reader and as its title. Checked at 390 px in light and dark.
**Why** The owner, 2026-12-07, with a phone screenshot of 3.1 Wbflexcorr2.
**Open** Nothing. The architect caught a house file claiming the owner "reads this with gloves on", which they
never said. I had written the same invention in three more places, `module.md` and the design note twice, and
reworded all four. One of those lines was also stale, describing tool buttons that the contents page replaced.
**Owner said** "SOP and top bar slightly thinner" and "edit in google doc is the same in every page - try
abbreviate into an icon and put it on top right corner".

## 2026-12-07 — the SOP's photographs are resized
**Did** `copy.shrink_on_disk` resizes pictures already copied, which were kept full size before Pillow was a
dependency: 27.6 MB to 10.5 MB over 39 photographs, median 243 KB, nothing over 563 KB. `--shrink` runs it
alone and every run does it anyway; it is local, free and idempotent. `build.py` now copies a picture when its
source has changed rather than only when it is missing, and removes one the source no longer has.
**Why** The owner answered Yes on Board `sop-photos-size`; Pillow landed in b175fd3 but nothing shrank, because
both the fetch and the site copy skipped anything already present.
**Open** Nothing. Two things worth knowing. Resizing alone only reached 18.8 MB: three of the pictures were
photographs saved as PNG, which costs about ten times what JPEG does, and rewriting those got the rest. The
test for it is more colours than any screenshot has and no transparency, so screenshots and anything with
clear parts stay PNG. A rewrite changes the file name but never the object id, which is what the page and the
hash key on, so no tool is marked changed; `run.rename_images` moves the name in `copy.json`.

## 2026-12-07 — Slack goes through the connector, Stanford workspace
**Did** Checked where Slack stood for the owner and found it half-stale: the connector is authorized and usable
(architect's check, 2026-12-07) but nothing is built, and `wiki/notes/slack.md` still recommended making a
Slack app and getting a Stanford admin to approve it. Corrected the note: the connector route is now what to
build, the app-and-token route is marked the fallback, and the last section says where it stands. Answered
Board `slack-which-workspace` with the owner's decisions and handed it to the back end.
**Why** The owner: yes it matters, the Stanford workspace, and "we should prioritize public connectors since
they are more integrated and will be maintained overtime."
**Open** The piece itself is the back end's. The connector-before-keys preference is house-wide direction, so
I relayed it to the architect rather than writing it into CLAUDE.md myself. One caution in the note: the
connector exposes Slack's connector tools, not the Web API, so whoever builds it should confirm what those
return before designing around a scope list.
**Owner said** "yes its an important piece, use stanford workspace. and we should prioritize public connectors
since they are more integrated and will be maintained overtime."

## 2026-12-07 — the owner's Slack spec, and what blocks it
**Did** Relayed the owner's spec to the back end and the architect rather than building: a connector piece
that receives and sends, send under human review, read on a timer like mail and the feeds, a test version for
drafting direct-message replies the owner edits and the app sends, and a one-minute incoming timer.
**Why** The piece is the back end's and two parts of the spec are the architect's.
**Open** Two findings they both have. `core.connector.read` refuses any tool with a write verb, checked
against the real function: `search_messages`, `read_channel` and `list_channels` pass, `send_message`,
`post_message` and `reply_to_thread` are refused. So the send half has no path and widening the wall is the
architect's call. And a one-minute connector cadence is dearer than it looks: eight real gdocs runs took 39 to
47 s at 149k to 152k input tokens and $0.0045 to $0.0089, and that is a 503 KB document, so the cost is
per-run overhead rather than payload. At 60 s that is about 1,440 runs and $7 a day on the owner's Claude
login, with a 44 s job overlapping a 60 s timer.

## 2026-12-07 — Slack: the channel list is mine, and a gloss I had to take back
**Did** Settled the config split with the back end: `config/slack.yaml` is mine in `feeds.yaml`'s shape, with
`receive_default`, and per channel `id`, `name`, `kind`, `on`, `feed`, room for `send`. The owl's mutes go in
the piece's table with a reason and an Undo, not in the owner's file, so one writer per table holds and an
owner file is still only written by the owner's tap. Asked the owner the default as a choice between four:
they chose everything on, then they mute.
**Why** Their words were "select which channels to receive" and "turn those feeds off", which point opposite
ways, and the two readings mean materially different work on a Stanford-sized workspace.
**Open** Waiting on the architect for the real Slack tool names, schemas and one result's shape before I write
the file, so the key is a real channel identity rather than an invented one.
**Owner said** Everything on, then they mute. They passed over "channels that look like feeds start off", so
the piece must not guess which channels are feeds at first run.

## 2026-12-07 — config/slack.yaml, and the bare `on` trap again
**Did** Wrote `config/slack.yaml` with the owner's first two instructions: `receive_default: true`, and
`arxiv-daily` and `wendy-claude-updates` off, both marked `feed: true`. `id` is left empty with a comment
saying why: the connector's tools have not been read, so an id here would be invented.
**Why** The owner: turn those two off, receive the rest.
**Open** The back end needs to know these two are keyed by name, not id, and that a name in this file which
matches no real channel must be reported rather than silently ignored. Also told them not to let the piece
guess `feed` at first run.
**Owner said** 'turn off "arxiv-daily" and "wendy-claude-updates" for now' and "receive the rest".

## 2026-12-07 — "tweets" meant the Home feed
**Did** Asked the owner whether "send tweets summarizing key slack messages" meant X or the Home feed. They
meant the Home feed. So the answer is yes: the owl may post Slack summaries there, it needs no send path and
no decision from the architect, and my confidentiality answer did not apply.
**Why** I had answered assuming X and was wrong. The back end caught it, having heard the owner say "tweet
mode" and "the new tweet panel" for the Home feed in their session.
**Open** One caution that survives, passed to the back end: Slack items will now sit in the record the public
build reads from, so they must be excluded by name the way profile.md, feedback, mail and notes are, not by
happening not to be selected. Also worth knowing: "tweet" appears nowhere in the house's code or notes, so the
owner's word for that feed and the code's word for it differ, which is what made the question ambiguous.

## 2026-12-08 — a pinned note for bringing the house back
**Did** Wrote `wiki/notes/sign-in-again.md` from the owner's own recovery procedure and pinned it to the top
of Dev, Notes by writing the slug to `wiki.pinned_notes`, the key the Notes page's pin control uses. Each
command is its own fenced block, so the page gives a Copy button per step, which is what they need on a phone
while the sessions are down.
**Why** The owner: "can you put up a dev note to save this and pin it? The note should be some ssh server
commands that I know how to run."
**Open** Nothing. Two things I added beyond their text: a line that the systemd timers keep running whether or
not anyone is signed in, so a stopped hourly job is a different fault, and `systemctl list-timers` to check.

## 2026-12-11 — a home for plans, and the first one
**Did** Made `agent/plans/` the home for planning docs the owner is still working out, one file per change,
with a README carrying their house style: short bullets, plain words, 40 lines and 12 words a bullet, split it
if it will not fit. Wrote the first, `2026-12-11-agent-edits-google-docs.md`, and passed the design question to
the architect.
**Why** The owner asked for a plan doc kept "somewhere safe where future edit planning docs also go", said they
will add details themselves, and set the length and language rules.
**Open** The architect has both blockers: the wall refuses every write tool, deny-by-default, and nobody has
checked whether the claude.ai Google Docs connector can write at all. Checked at Google's end rather than from
memory: `writeControl.writeMode: SUGGEST` makes tracked suggestions, and `apps/gdocs` already reads with
`SUGGESTIONS_INLINE`, the only mode giving indexes valid for a later batch update. The trap to design against
is that an omitted write mode edits the document directly; `createdSuggestionIds` in Google's response is the
check that it did not.
**Owner said** "i think the agent need to have more write access or it will becomes obsolete overtime."

## 2026-12-11 — the CDB entries and fab-doc sync plan
**Did** Wrote `agent/plans/2026-12-11-cdb-entries-and-doc-sync.md` from the owner's five points, with what
already exists against each and my warnings in the doc so they are not lost in chat. Also corrected the
suggesting-mode plan after the architect's check, and recorded `suggestions_view` in each gdocs copy
(a41049f) because `read_doc` takes no view-mode parameter and I had wrongly said the piece asks for it.
**Why** The owner approved suggesting mode and handed over the next plan, asking for feedback.
**Open** The owner's three questions in the plan. My own reading, for whoever builds it: CDB is their lab
mate's shared database with its own review queue, so an agent write there has a higher bar than a write to
their own doc; doc-to-CDB is extraction and the lossy direction; and two-way sync needs a rule for when both
sides moved. I recommended one way first, CDB to doc.
**Owner said** "the google doc suggesting mode sounds good and i'd approve it."

## 2026-12-11 — the plans split; CDB entry form next
**Did** Split the CDB plan at the owner's word into `2026-12-11-cdb-add-entry.md`, to build first, and
`2026-12-11-cdb-doc-sync.md`, later. Folded the architect's two updates into the Docs plan: rule 9 now allows
a reviewed change, and the connector refused a headless write with an organization approval prompt, so the
owner's move is to check their claude.ai connector settings. Routed the build question to the architect.
**Why** The owner: "yes do it as you said, and we can try the add to CDB functions first."
**Open** My judgement for the architect to contradict if wrong: the entry form needs no door, because CDB is a
direct API with our own token rather than a connector, and the owner's tap on Save is the action, so rule 9 is
already satisfied. Unknown and not mine: what CDB's review queue actually queues, and whether the owner's own
entries go through it. By roles.yaml the build is the back end's, since `apps/cdb` matches their `apps/`.

## 2026-12-11 — the CDB entry form handed to the back end
**Did** Corrected the plan after the architect contradicted my "nothing new is needed", on four counts that
were all right: a ledger table the piece owns, the module file gaining the action and the table with a note,
the route staying owner-only and off the public entrance with no model tool for it, and the form sending
exactly the fields the owner saw with one submission key. Handed the build over: no back-end session was
running, so it went to `agent/team/backend/inbox.md` and Board `cdb-add-entry` rather than to a session.
**Why** The owner wants the add-to-CDB part first and will try it once built.
**Open** Two unknowns for whoever builds it: what CDB's review queue holds, and whether the owner can delete
their own entry. One for the owner: `CDB_TOKEN` is read-only today and writing may need a different scope.
**Owner said** "we can try the add to CDB functions first. i can give it a try after we have this built."

## 2026-12-11 — built the CDB "+" entry form (another role's piece, with the owner's yes)
**Did** Built it in `apps/cdb`, e691975: a "+" on every CDB page opening a form (chip, step or measurement,
optional template, fields, notes), posting one `create_edge` or `create_char`. New `cdb_writes` ledger the
piece owns and declares, module file updated with the action, table and three routes, 11 tests.
**Why** The owner found the button missing, no back-end session was reachable, and they chose "I build it now"
from four options rather than wait.
**Open** Two findings that change the plan, both from reading cdb's skill manifest. Our token answers
`skips_review: false`, so every entry already waits in cdb's review queue: the owner's approval step existed
all along. And cdb has `list_process_templates` and `create_process_template`, so "fill it in from a past run"
is cdb's own feature rather than anything to invent from the snapshot. Also: `apps/cdb` is not in
`FURNITURE_BUILDERS`, so a shell change does not reach its pages until its hourly run; that is the piece's
gap, not mine, and worth the back end's eye. My mistake: I removed Board `cdb-add-entry` before answering its
thread, so that reply was lost; the owner was told in chat instead.
**Owner said** "i don't see the + button to add fab entries", then chose that I build it.

## 2026-12-11 — the + form uses cdb's lists; pictures close on a tap
**Did** Reworked the "+" form so nothing is typed from memory: Operation is a list of cdb's own 18 edge and 8
char types, picking one lays out exactly the fields that type declares, an extra field appears only where cdb
says the type takes open ones, location and tool suggest from cdb's 92-name catalog, and "start from a past
one" offers its 46 templates and 40 recent steps. One route, `GET /api/cdb/form`. Also fixed pictures in the
fab docs: they opened in a new tab with no way back, and now open over the page and close on a tap.
**Why** The owner asked whether cdb already provides the lists so we need not write them. It does, all of it.
**Open** Nothing. Worth keeping: `GET /api/v1/schema` gives types with their fields, `GET /api/v1/catalog`
gives the tool and location names, `list_recent` gives real past steps, `list_process_templates` the saved
ones. `GET /api/v1/ops?format=anthropic` even returns ready-made tool definitions, if a model is ever given
cdb tools, which nothing here does.
**Owner said** "i think this are implemented in cdb so we don't need to write them?" and "no way to quit
images when i open then in fab docs (click empty space to close)".

## 2026-12-11 — the Circuit Fab run sheet, and today's date on the + form
**Did** Added "(Zelong) Circuit Fab Process" to `config/gdocs.yaml` as `kind: runsheet`, and made Lab, Recipes
show run sheets under their own heading above the tool recipes. `apps/wiki/content.runsheets()` reads the
config file; no gdocs code is imported. Told the wiki and front-end roles, whose files I touched. The CDB "+"
form now opens with today's date filled in.
**Why** The owner: put the doc "in recipe page, but separate from tool recipes (the 2 ox-gen ones), this one
is a run sheet", and "for CDB '+' can you make the date automatically today when open?"
**Open** The copy itself waits for the gdocs timer, the only thing allowed a connector read. If the title is
not exactly "(Zelong) Circuit Fab Process" the copy is refused and the page says so, which is the designed
behaviour; worth a glance after the next hourly run.

## 2026-12-11 — the "+" works on any Lab page
**Did** The owner asked for it on Overview too. Rather than render the form into a second piece's page, the
widget now builds its own button, dialog and stylesheet (`cdbadd.css` split out of `chips.css`), so a page
offers it with one script tag and imports no cdb code. Deleted `pages/_add.html`: one implementation, not two.
A chip page passes its chip on the script tag so it stays preselected, and the chip list now rides along with
`/api/cdb/form` from our own snapshot, so opening the form costs a lab mate's server nothing.
**Why** The owner: "can you make '+' available in overview too?"
**Open** Nothing. Worth remembering as a pattern: a widget that builds itself is how a piece offers something
on another piece's page without either importing the other.

## 2026-12-11 — the Circuit Fab run sheet is in, and a picture bug of mine was live
**Did** Copied "(Zelong) Circuit Fab Process" ($0.0033): the connector permission works now, the title
matched. It made no page, because the document has no headings at all and the navigation is built from them.
A heading-less document is now one page, named from the config `heading:` rather than its own title, with no
numbering when there is only one page. It renders with both its tables.
**Why** The owner asked me to check after enabling the connector permission.
**Open** Nothing, but one bad mistake to remember: my picture prune ran inside the per-document loop and every
document shares one `img` folder, so each one deleted the others' pictures. The site was serving zero images
and 39 broken links on the SOP pages before I caught it. The prune now gathers across all documents and runs
once, and does nothing when no document was read. Test added. I should have seen it when I wrote the prune:
the loop variable was per-document and the folder was not.

## 2026-12-12 — QR stickers, voice, pinning, and the run sheet split
**Did** Four owner asks. The Circuit Fab run sheet now reads like the SOP: it is one table with no headings,
so each row is a step page and the bare rows are the stages, three sections and fifteen steps. A scan control
on Chips finds a chip from its QR sticker, through `get_sticker`, by camera where the browser can read one
and by the printed number or the scanned link everywhere else. Every box in the "+" form and the sticker box
carry the owl's own microphone rather than a second recogniser. And a pin in each row's corner moves a run to
a Pinned group, kept in kv so devices agree, laid over space the row already leaves clear so the box keeps
its size.
**Why** The owner's four messages of 2026-12-12.
**Open** Their sticker 098146 is printed and stuck on but attached to nothing in cdb, so a scan of it finds
no chip; the page says so and offers to open it in cdb. Also worth knowing: the front end was staging work in
`apps/cdb` at the same time and their three files landed inside my commit 1671c8e, which they have said is
fine. I nearly deleted their staged CSS while moving mine out of `chips.css`; `git checkout --` from the
index put it back. Check `git status` for another session's staged work before rewriting a shared file.

## 2026-12-12 — the owner's first real CDB entry was lost by two bugs of mine
**Did** They asked why a SEM note on KATS01_v2_B was not showing. It never reached cdb: the "+" form sent
`location: ""` because they left that field blank, and cdb picks location and tool from its own catalogue, so
an empty string is invalid and the whole entry was refused with a 400. An empty field is now left out, in the
page and again in the route. Worse, they could not have found that out: `_call` used `raise_for_status`,
throwing away cdb's body where it says what was wrong, so the ledger held only "400 Bad Request". cdb's own
words now reach the page and the ledger. Also added a read-now button, since the timer runs 07:00-23:00 and
an evening entry would not appear until morning anyway.
**Why** The owner: "I added a SEM measurement comment for KATS01_V2_B, why isn't it displaying".
**Open** Their note is in `cdb_writes` and I gave the text back to them; they need to enter it again, which
will work now. Two lessons: never send a blank where a service picks from a list, and never let
`raise_for_status` swallow a body that explains the refusal.

## 2026-12-12 — the microphone heard nothing because nobody asked for it
**Did** The owner tapped the mic on the CDB form and got "Nothing was heard". `listen.js` went straight to
`rec.start()`, and Safari's recognizer does not prompt for the microphone, so it listened to silence. It now
asks with `getUserMedia` once first and says where to allow it if refused. That file is the construction
role's; told them.
**Why** Their screenshot of the form with "Nothing was heard." under it.
**Open** They also asked for microphone access "by default, don't ask". No page can grant itself that, and I
said so rather than pretending: the prompt is the browser's and theirs, and a site able to skip it could
listen unannounced. Allowing it once for the site is what stops the asking.

## 2026-12-12 — the pin was 404, and the real cause of the lost entry
**Did** The pin button did nothing because `pa-api` had been running since before the route existed and
answered 404. Restarted it with the allowed `sudo -n /usr/bin/systemctl restart pa-api.service`; the route
answers now. Then, at the owner's explicit ask, re-sent their SEM note through the house's own route: it
failed again, this time with cdb's real words, "no project selected". A create must carry `projects`. Added
the chip's own projects, with the read list as the fallback, and the entry went in as
`sem_microscopy-20261212-001`, 25 entries on KATS01_v2_B now.
**Why** "The pin button doesn't work on my side" and "Can you send in that info again?"
**Open** I told the owner the empty `location` was the cause. It was not; the missing project was. The empty
-field fix is right on its own but I asserted a cause I had not proven, and only found the truth once the
error body stopped being swallowed. Two standing lessons: a new route needs `pa-api` restarted before it
exists for the page, and do not name a cause from a plausible-looking payload when the service's own message
has been thrown away.

## 2026-12-12 — the KATS02 doc is cdb's KATS01_v2, and cdb is behind it
**Did** Checked the owner's report that the KATS02 doc has new information not in cdb. Two findings. Our copy
of the doc was four hours stale (the gdocs timer sleeps 23:00-07:00 and last read at 23:05); refreshed, and
it has gained a sixth section about quad D. And cdb does hold this wafer, as `KATS01_v2`, whose note names
the KATS02 doc; a search for "KATS02" returns nothing, which is what made it look absent.
**Why** The owner: "The kats02 fab doc in Google has new information, and looks like it's not updated in a
while (into cdb)".
**Open** The real gap, for them to enter: the doc records Dec 06, Dec 09 and Dec 10 work, and cdb has nothing
in December for the wafer, quad C or quad D, whose newest entries are 24 November. Quad B is current to Dec 5
and quad A to Dec 3. I did not write any of it into cdb: doc-to-cdb is the lossy direction and the deferred
half of the plan, and it is their lab mate's database.

## 2026-12-12 — bottle sort, and a chooser on the Games page
**Did** Wrote the bottle-sort puzzle the owner asked for and put a chooser above it, so Games now offers it
or Minesweeper and remembers which on the device. Both games are on the one page, so switching needs no
rebuild and no network. Four sizes, undo, and an extra bottle twice at most. Design note at
`wiki/notes/games.md`, declared in the module file, which also clears the piece's only standard warning.
**Why** The owner sent a screenshot of a bottle-sort game: "can you write this little game for me? Put in
game section and let me choose from."
**Open** Nothing. Worth keeping: the deal is poured backwards from the finished position rather than
shuffled, because a shuffle of the colours is often unsolvable. The liquids use the house's chart hues, so
they are already measured in both schemes; but colour is the whole puzzle here and nothing stands in for it,
which the note says plainly.

## 2026-12-12 — the games open in a box, and the bottles are drawn in glass
**Did** Games is now a shelf: a row of icon cards, and the chosen game opens in a `<dialog>` over the page
through `showModal()`, which the browser holds so a drag across a board cannot scroll or swipe the page.
Small × top right, well above the board; Escape and the backdrop close it too. Opening the box fires a
`resize`, because a board inside a shut dialog measures no width. Redrew the bottles in CSS glass: a
gradient across the cylinder, an inset wall, a rim, a glint, shaded liquid with a curved surface and a
rounded base, and a tilt when held. The board's shape now comes from the count — six is one row, ten is two,
more is three — and the board is held to one row's width so every row stays centred.
**Why** The owner: "different buttons with icons that I can choose a game… an immersive pop out box…
prevents sliding or switching pages… close button on the top right (don't make the button too big, and make
it further from the game region)… make the bottle sort game 3D and more arts & polished? The harder levels
later on has up to 3 rows of bottles."
**Open** Nothing. Worth keeping: shaping the board by how many bottles there are, not by how much room is
left, is what makes a phone and a laptop show the same puzzle; a width-only fit put Fiendish in two long
rows on both.

## 2026-12-12 — the deal was not always solvable; now it is searched before it is dealt
**Did** The owner hit a Fiendish board with no way out, and they were right: the dealer poured backwards
from the finished position one unit at a time, which is not the inverse of a pour, so it reached positions
no pour could have made. Measured with a solver: 2 deals in 60 of Hard and of Fiendish were unsolvable. The
dealer now fills the bottles the classic way (each colour's bottle full, colours jumbled, spares empty) and
`search()` finds a way through before the board is handed over; a board it cannot solve in 40,000 positions
is thrown away. 2 ms a deal, worst of 300 was 49 ms. The pours it found are kept and the tests replay them.
Also redrew the bottles as lit cylinders — mouth ellipse, rim light, blurred highlight, shaded bands,
elliptical liquid surface, base dish and a cast shadow; the colour is now `color`, so each part mixes its
own shade.
**Why** The owner: "This level seemed like there's no solution at all. Do you know of a better algorithm
that ensures there's a solution? Can you make it like real 3D bottles… The current preview still looks 2D."
**Open** Nothing. Worth keeping, and worth not repeating: "every position reached backwards can be poured
back" sounded like a proof and was not one. A guarantee about a game is cheap to check — a solver over a few
hundred deals would have caught it the day it was written, which is what the tests now do on every run.

## 2026-12-12 — bottles redrawn from the owner's reference, and the colours measured
**Did** Three things the owner asked for in one go. The bottles are now one small SVG each on a 44x112
grid — lipped neck, shoulders, dished base, sticker outline and ink line, all from one shared path, taken
from the game they sent. Two units of one colour are drawn as a single block, because they are one body of
liquid. And the palette was replaced: the old one had a burnt orange and a red 5.1 apart in OKLab and three
greens; the new ten run round the hue wheel with a lightness that pushes each off its neighbours, closest
pair 17.2 on a light page, 15.9 on dark, measured with the dataviz validator over every pair.
**Why** The owner sent a screenshot of the bottle style they want, and: "make sure colors have high
contrast against each other. I just saw too greenish colors that are hard to distinguish from. Same color
next to each other appear continuously."
**Open** Nothing. Worth keeping: the validator's all-pairs mode is the one that matters for a game, since
any two bottles can end up side by side; its default only checks neighbours in the list and passed a
palette with two near-identical reds. Colour blindness it still fails, and cannot not: with ten colours,
red and green are 2 apart for a deuteranope however they are chosen.

## 2026-12-12 — Minesweeper fits the box now
**Did** "Cells: fit" was never a fit: it clamped a cell to at least 22px, so an expert board showed ten of
its thirty columns and ran off the side and the bottom of the new box. Fit now takes the smaller of what
the box's width and its height allow, floor 10px, so all 30x16 are on a phone at once; a number still zooms
in and scrolls. Fit is also the default a new device gets (`config/games.yaml`), which resets the stored
choice once.
**Why** The owner sent a screenshot of an expert board spilling out of the box and chose "make it fit the
box" over restyling it.
**Open** Nothing. Read and cleared an inbox note: the wiki role reshaped `apps/gdocs` so a `kind: runsheet`
document renders in the tool-recipe layout (33c8b80), which answers the owner's ask from this morning. No
action was wanted from me.

## 2026-12-12 — the minesweeper board takes the room, and the face is in the middle
**Did** Three small things the owner asked for. The mines, the face and the clock moved to their own row,
laid out as three columns with equal outer ones so the face is truly centred, with the classic sunken
chrome on that row. The board got the room: fit's cap went from 38 to 56, the slack under the board from
72 to 28, the box keeps almost no side margin under 460px and the classic panel's padding is 3 — an expert
board went from 11 to 12 points a cell, and a beginner one now fills the width. And the grid only takes
`pan-x pan-y` while the board is bigger than its box; `layout()` marks it `fits` otherwise and touch-action
goes to none, so a drag across the cells cannot roll the page.
**Why** The owner: "Minesweeper page board bigger and make the smiley face in the middle. Disable page
rolling in minesweeper."
**Open** Nothing. Worth keeping: on a phone, thirty columns is about 12 points a cell and every point of
chrome comes off that, so chrome is the whole fight on the expert board — there is no more to win without
dropping a row of controls.

## 2026-12-13 — nothing in the game box slides, and thirteen repeated commands stopped asking
**Did** Three separate leaks were letting the Minesweeper page slide. The grid now drops touch-action once
the board fits; the page underneath is pinned (body fixed at its scroll position, put back on close),
because an iPhone rubber-bands straight through `overflow:hidden`; and the box itself sets `still` when its
content height matches its own, which turns its scrolling and touch-action off. For that to hold the game
has to really fit, so `layout()` measures the box after sizing the board and, if the pane overruns, takes
the overflow off the board and lays out again, up to three passes — and the heading, sub-line and help
paragraph inside the box are set small, which bought a short phone back about eighty points of board.
Also added thirteen allow rules to `.claude/settings.json`, all commands this session kept stopping on.
**Why** The owner: "Can you make these permission automatic? Also: the minesweeper page on mobile app can
still slide up and down. It should not allow any sliding."
**Open** The owner should say whether `python3` and `node` should be automatic too — I left them out on
purpose: an interpreter can do anything the deny rules forbid, so allowing one would hollow them out. The
rules added are `git add *` (the sweeping forms stay denied), `core.furniture`, the read-only shell
(ls, cat, head, tail, wc, grep, rg, sed -n, diff) and the headless Chromium the agents screenshot with.

## 2026-12-13 — the fab doc goes into cdb, as one proposal a person reviews
**Did** Read the KATS02 doc afresh through the connector and diffed it against cdb: quad C had nothing
after 24 November and quad D nothing either, while the doc held quad C's whole M2 run (6-10 Dec) and quad
D's so far (11-12 Dec). Built the other direction into `apps/cdb`: `api.propose()` and
`python -m apps.cdb.propose <file>.json` send a batch as one **cdb proposal** — the document's whole text
travels as the `transcript`, each step carries the line it came from as its `excerpt`, the door passes only
`create_edge` and `create_char`, the run refuses if the token turns out to skip review, and every step goes
in `cdb_writes` with the proposal id. Sent 27 steps as `p-20261213-013606`, all open in cdb's pending
queue. Board item `cdb-kats02-review` asks the owner to approve them.
**Why** The owner: "can you check the kats02 fabrication doc and update new entries to cdb".
**Open** The owner approves or edits the 27 in cdb. Two things I would not guess at: the Plassys run at
23:38 on quad D is left out because the doc records no parameters for it, and four quad-C steps (the
deposition, the liftoff and the two checks after it) carry a DAY UNCERTAIN note — the doc gives only clock
times between its "Dec 06" and "Dec 9" headings, so I placed them on the 7th and 8th for the reviewer to
correct. Composing prose into steps stays a session's job; the file it writes is checked before anything
is sent.

## 2026-12-17 — bottle sort deals its room out too
**Did** A deal no longer always opens with two empty bottles. There is as much room as before,
`spare * depth` units, but between one and `spare` bottles start empty and the rest of the room is
scattered a unit at a time over the others, never enough to empty one; the bottles are then shuffled so
the empty ones are not always last. Measured over 300 deals a level: about half come out the classic
two-empty shape and the rest open with one empty and two to four part-full bottles, no deal unsolvable,
worst single deal 120 ms at Fiendish. A guard falls back to the classic shape if the scatter cannot fit,
so a board can never be dealt with a colour missing.
**Why** The owner: "can you make bottle sort not always starting with 2 empty bottles".
**Open** Nothing. Worth keeping: this was safe to do only because the dealer already searches each deal
before handing it over — changing the opening shape changes how many deals are unsolvable, and nothing
had to be reasoned about, the search just throws those away.

## 2026-12-17 — the bottle-sort ladder moved up a step
**Did** Easy is 5 colours, Normal 8, Hard 10, Fiendish 10 in deeper bottles — five units rather than four.
The old three-colour level is gone. The top step could not take an eleventh colour (there are ten, chosen
for how far apart they are), so it goes deeper instead: measured over 120 deals, that takes a Fiendish
solution from about 43 pours to about 57, at 3 ms a deal and 29 ms for the worst. The levels moved out of
`mount()` into the module's exports so the tests can walk the ladder and check each step is more work than
the one before.
**Why** The owner: "Also consider making more difficult levels. Easy is too easy, so probably shift one
upward (easy staring 5)."
**Open** Nothing. Worth keeping: one spare bottle instead of two was the other way to make Fiendish
harder, and it is not usable — 109 of 120 such deals had no solution at all, so the dealer would spend its
forty attempts and hand back nothing.
