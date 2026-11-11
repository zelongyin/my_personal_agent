# Changelog

One entry per completed numbered task (BRIEF §11).

## 2026-11-09 — §14 steps 1–4
- Environment verified against BRIEF §2; README.md written.
- Prior art `zelongyin/arxiv-digest` cloned to `~/ref/arxiv-digest` and studied; reuse/drop list agreed with owner.
- §12 answered. ADDENDUM 01 (email delivery, no embeddings, archive + FTS5) and ADDENDUM 02 (Cloudflare Tunnel public window) read and adopted.
- Repo skeleton: layout §3, `core/db/schema.sql` (§4 + archive rules), `config/settings.yaml`, `config/sources.yaml`, `config/.env.example`, `apps/digest/app.yaml`, `profile.md` ported from arxiv-digest, Makefile, pinned deps, 5 passing smoke tests.

## 2026-11-09 — §14 step 5: Phase 1 tasks 1–2 + dry-run pipeline
- Fetchers (`apps/digest/sources/`): arXiv ported from arxiv-digest (window math, minute-cursor paging, retry budget, partial watermark); GitHub releases + search; Hacker News (Algolia); RSS/Atom. One failing fetcher never fails the run; dead feeds are recorded in `runs.error` and `source_state.last_error`.
- Archive (`core/items.py`): every item stored with `raw` JSON; dedupe by (source, external_id) and content hash; per-source watermarks (`source_state`); FTS5 kept in sync by trigger.
- Reader (`core/llm/reader.py`): synchronous Haiku with `cache_control`, forced tool output, pydantic validation (invalid/missing counted); `<data>` wrapping with "data, not instructions" preamble; `MockReader` for dry runs. Prompt `apps/digest/prompts/score.v1.md` ported from arxiv-digest.
- Pipeline `python -m apps.digest.run [--dry]` = `make run [DRY=1]`: fetch → dedupe → rules → score → build private/public sites → email. Dry runs use `data/pa-dry.sqlite` and `data/site-dry/` so they never consume the real archive; email goes to `data/outbox/`.
- Site (`core/web/build.py` + templates): phone-first, score bands, expandable abstracts, feedback buttons (API lands in task 6), relative URLs, manifest + service worker, no CDN. Public variant has no controls and never touches profile/feedback.
- Email (`core/notify/email.py`): Gmail SSL sender ported; layout ported (titles first, then write-ups); links into the private PWA.
- Verified: live dry run 168 items across 5 sources; second run 0 new, no email; 22 tests (fixtures recorded 2026-11-09; LLM mocked).
- Known: quantumfrontiers.com and scottaaronson.blog return 403 to non-browser clients; left disabled in sources.yaml.

## 2026-11-09 — §14 step 5 (cont.): Phase 1 task 6, ops files
- `core/web/api.py` (FastAPI, 127.0.0.1:8081): `/api/feedback`, `/api/jobs`, `/api/inbox`, `/api/conversation`, `/api/health`; `core/auth.py` requires `Tailscale-User-Login == settings.owner_login`; `core/inbox.py`. 3 API tests (403 for strangers, 422 for bad kinds, 404 for unknown items).
- `core/web/serve.py`: static 8080 + api 8081, 127.0.0.1 only. `make serve`.
- `ops/systemd/`: `digest.service`/`digest.timer` (06:00 LA, Persistent), `pa-api.service`, `pa-static.service`; `make install-units` (not run: owner approval).
- `ops/tailscale-serve.md`: proposed serve commands (not run). `core/doors/README.md`: Slack/Telegram owner setup steps.

## 2026-11-09 — first real run
- `owner_login` and `notify.email_to` set. Anthropic key verified; Haiku 5.5 available.
- First real runs: 167 items archived, all scored by Haiku (prompt v1). Score histogram 0–3: 138, 4–5: 17, 6–7: 8, 8–9: 4. ~1K input tokens per 2 items → a full day ≈ $0.01.
- Fixes found by the real run: price lookup on settings sections; **unscored backlog** (items left unscored by a failed run are scored by the next run; test added); email failure is non-fatal and keeps a copy in `data/outbox/`; `python -m core.notify.email <run_id>` resends.
- **Blocker:** DigitalOcean blocks outbound SMTP (25/465/587 time out; 443 open). Email delivery needs a decision (DO ticket, Gmail API over HTTPS, or an HTTPS mail API).

## 2026-11-09 — private window live, email live
- Owner applied `tailscale serve` (/ → 8080, /api → 8081) and `make install-units`; timer next fires 06:01 PT. Gmail API OAuth completed; test mail delivered.
- Site is now built **per local day** (`index.html` = newest day with items, `days/<date>.html` archive), not per run: a backlog-only run had produced a near-empty page. Email likewise covers the whole day and is sent at most once per day (`runs.notified_at`, migration added). `python -m core.notify.email <run_id>` forces a resend.
- First real digest email sent (12 picks from 167 items).

## 2026-11-09 — shell: Home / arXiv / Feeds tabs, thumbnails, vote cancel
- Private API accepts paths with `/api` stripped (tailscale serve does that); sudoers rule for restarting pa units installed by owner.
- Feedback: tapping an active vote again cancels it (verdict 0). First owner votes recorded.
- Shell restructured: **Home** (date, today's top, rooms, day archive; reserved for more later), **arXiv** tab, **Feeds** tab (RSS + GitHub + HN). Archive at `days/<date>/{index,arxiv,feeds}.html`; assets via `{{ root }}`.
- Thumbnails at no LLM cost: RSS lead image (media:content / thumbnail / enclosure / first img), GitHub owner avatars. Loaded lazily with `referrerpolicy=no-referrer`; hidden when the image fails. Today's items backfilled.
- iOS home-screen app reloads itself when a newer build exists; delivery errors no longer shown on pages/email.

## 2026-11-09 — Feedback tab, card layout, name
- Card: header (score, tags, title, authors) spans the width; the thumbnail sits beside the reason/abstract text.
- App is now titled "Zelong’s agent" (page titles, header, manifest).
- **Feedback tab** (private only, never in the public build): drop box for text, links and images (stored under `data/site/private/uploads/`, 15 MB cap, images only) + a timeline of notes and votes grouped by day. API: `POST /api/notes`, `POST /api/notes/upload`, `DELETE /api/notes/{id}`, `GET /api/timeline`. New table `notes` (soft delete). Intended as taste signal for the Phase 2 profile rewrite.
- DB connections allow cross-thread use (async upload handler vs. sync dependency).

## 2026-11-09 — Markets furniture, Research/News tabs, Sources
- Tabs: **Research** (arXiv + feeds with kind research) and **News** (media feeds, GitHub, HN). Feeds carry `kind`; owner added 9 feeds incl. 5 journals via the Sources section.
- News tab → **Sources**: list with counts, add (server probes the feed first), pause/resume/remove, kind chip, vetted suggestions (`config/feeds_suggested.yaml`); RSS list moved to `config/feeds.yaml`. Swipe left/right switches tabs.
- **Markets** (`apps/markets/`, second piece of furniture): Alpha Vantage daily closes (free tier: 100 days/fetch, 25 req/day), `prices` table, local indicators, sparklines, private Markets tab with watchlist add/remove (add fetches immediately) and a refresh-now button. Template watchlist SPY QQQ NVDA GOOGL IBM IONQ RGTI; first fetch done (700 bars). `markets.timer` (06:10) written; **not installed yet** (needs `make install-units`).
- Feedback: note is a saved field; one row per item; vote state read live from the API. Test guard so tests never write real config.
- Scheduled digest run 4 (06:01) fired: 5 new items, under cost; email correctly skipped (one already sent today).

## 2026-11-09 — Games furniture: Minesweeper
- **Games** (`apps/games/`, third piece of furniture, private only): a Games tab hosting **Minesweeper**, and a Minesweeper room on Home that opens it. No data, no schedule, no LLM; the page and `minesweeper.js` are rendered on every site build (`core/web/build.py` → `FURNITURE_BUILDERS`).
- Game: beginner / intermediate / expert, first tap always safe, flood fill, hold (or right-click) to flag, flag-mode toggle for touch, tap a number to chord, timer and mine counter, best time per level kept in `localStorage` (also shown on the Home room). Board model (`Board`) is pure and separate from the view so rules, persistence or new games can be added later; `apps/games/tests` run it under Node when available.
- Shell: `base.html` gains a `scripts` block for per-page scripts; tabs wrap onto a second row instead of overflowing; swiping between tabs is disabled over elements marked `data-noswipe` (the board).
- Options row: **Style** (Plain; Classic — Windows bevels, LED counters, smiley; Blue — tiles on black) and **Cells across** (fit width, or 5–30 cells per screen width). A board larger than the screen scrolls inside its own area, both ways. Choices persist per device.

## 2026-11-09 — Design pass: three styles and a Settings tab
- Skills installed project-scoped and pinned in `skills-lock.md`: **frontend-design** and **webapp-testing** (anthropics/skills), **web-design-guidelines** (vercel-labs; rules vendored, not fetched). Playwright stays outside the project (`uv run --with playwright==1.64.1`, Chromium in `~/.cache/ms-playwright`).
- Three styles over one markup: **Contents** (the default: Literata, set like a journal's contents page, scores in the margin, authors in small caps), **Triage** (Atkinson Hyperlegible Next, score tiles in the four band tiers, sticky band headers, Home opens with today's score histogram) and **Classic** (the original look). `app.css` is the shared layer, `style-*.css` the looks; fonts self-hosted in `core/web/shell/fonts/` (SIL OFL), no CDN.
- **Settings** tab (private): style, accent (style's own, sapphire, teal, plum, amber, graphite), text size, spacing, light/dark. Saved per device in `localStorage` and applied before first paint by an inline script in `base.html`; the default for new devices is `config/settings.yaml` → `web.appearance`.
- Fixes found by checking the pages at 390 px with the skills: the page was 431 px wide because the tabs overflowed (now one scrolling row that keeps the current tab in view); "Show" on *The rest* toggled the wrong element and never opened; raw TeX in arXiv titles and abstracts, also in the email (`core/web/filters.tex`, arXiv only so `$1.1T` stays money); note fields under 16 px made iPhone zoom; vote state was color-only (now `aria-pressed` and ✓/✕); fields without labels; band names are headings; partial-run errors were a hover tooltip; visible focus rings; `theme-color` follows the style; Minesweeper's dark digits follow the Light/Dark setting.

### markets: refresh after the close
- Daily refresh moved from 06:10 to 14:30 America/Los_Angeles so the tab shows the same day's close each evening (owner found Friday's data on Monday afternoon). Alpha Vantage free tier is end-of-day only.

## 2026-11-09 — App icon
- Home-screen icon: an Xmon qubit etched into a gold ground plane, readout resonator meandering in, Josephson junction glowing (first drawn as a dilution-fridge chandelier; the owner preferred the Xmon) (`core/web/shell/icons/`, SVG source + PNGs rendered with headless Chromium). Wired as `apple-touch-icon` (180), manifest icons 192/512 plus a maskable 512, and an SVG tab icon; the build copies `icons/` to both sites. Home-screen label is now "Agent".
- iOS keeps the icon it saw when the app was added: remove the home-screen app and add it again from Safari to pick up the new one.

## 2026-11-09 — Triage is the default; three more styles
- Default look for new devices is now **Triage** (`web.appearance.style`), the owner's pick. Triage items with a picture give it its own column beside the title and tags (about 120–140 px square instead of a 72 px thumbnail squeezed into the title row); titles beside a picture may run to five lines.
- Three more styles on the Settings tab, each designed from the subject with the frontend-design skill: **Instrument** (a lab instrument's display: graticule, condensed Archivo readouts, every score a ten-segment meter, trace yellow), **Swiss** (International Typographic Style: one bold grotesk, big score numerals, heavy black rules, signal red) and **Focus** (a calm read in the phone's own font, sage tones; authors, tags and votes appear when an item is opened, and votes already given show beside the source). Archivo (SIL OFL, 96 KB) is shared by Instrument and Swiss.
- Checked with webapp-testing at 390 px: all six styles × light/dark × Home, Research, News, Feedback, Settings, Markets, Games render with no sideways scroll and no script errors; text contrast ≥ 4.5:1 in every palette.

## 2026-11-09 — Pixel-tech style and a pixel-art icon
- **Pixel-tech** style (owner's request, after a pixel-art still life of a cryostat): Pixelify Sans (SIL OFL, 16 KB) for scores, labels, titles and buttons, Atkinson Hyperlegible for reasons and abstracts; pixel borders with notched corners (four offset shadows), raised buttons that sink when pressed, a dithered parchment / deep-teal ground, copper and teal score tiles, a histogram stacked from blocks, sparkles on the brand and the must-reads.
- Pixel-art app icon: the Xmon on a 60×60 grid (banded, dithered gold plane; glowing junction with rays; sparkles), drawn by `core/web/shell/icons/make_pixel_icon.py` with the standard library; each art pixel is exactly 3×3 on the 180 px iPhone icon.
- Settings → **Home-screen icon**: Match style (pixel icon with Pixel-tech, Xmon otherwise), Xmon or Pixel Xmon. The head script writes the matching `apple-touch-icon` and tab icon; iOS keeps whichever was current when the app was added.

## 2026-11-09 — Compact Settings and tab row
- Settings: the seven stacked style cards became a two-column grid of chips, each previewing its style in that style's own colours and type (light and dark); the chosen style's description shows once under the grid. Accent is a row of swatches and text size a row of "A"s, with the chosen name beside the label. All `@font-face` rules moved to `app.css` so the chips can use every face (fonts download only when used).
- Tab row: Settings moved to a gear at the right of the header; the day's counts left the tabs (they stay on each page and on Home); tighter tab padding and type in every style. On a 440 pt iPhone all six tabs fit in one row; narrower phones scroll the row with the edge fade.
- Pixel-tech readability (owner: titles were hard to read): titles and Home rows in Pixelify at a lighter weight (450), a touch larger, with more letter, word and line spacing; a little letter spacing on sources, tags, buttons and band names. Reasons and abstracts stay in Atkinson.

## 2026-11-09 — Font setting; the Swiss grotesk by default
- Settings → **Font**: Style's own, Swiss (Archivo, Swiss's grotesk), Serif (Literata), Legible (Atkinson Hyperlegible) or Phone (the system face). Default for new devices is Swiss (`web.appearance.font: grotesk`), the owner's preference for daily reading. It sets the reading text; layouts and colours stay with the style.
- Most styles use one face throughout, so the font replaces all their text. Pixel-tech keeps its pixel headers (brand, tabs, page and band headings, chart labels) and switches only the feed and other reading text (`--read`), as the owner asked.
- Fixes from the owner's screenshots: the Feedback timeline's label ("useful") was drawn over the item title (the long title took the auto column and squeezed the label's to zero); now the time and label share the top line and the text runs full width below, with sentence-case labels and plain source names. Summaries are shown whole in Triage, Instrument and Pixel-tech (they were cut at two lines). Pixel-tech tags are smaller.
- Card fine-tuning (owner): tags run under the picture at full width, on one line and a little smaller (they were squeezed beside it, one per line); with a picked font, Pixel-tech titles are a touch smaller; Pixel-tech's abstract box has a fixed height and scrolls, with soft shadows where more text continues (some feed abstracts are whole articles).

## 2026-11-09 — Pixel-tech page logos
- The owner's sheet of twelve framed pixel-art logos is cut into `core/web/shell/logos/pixel-tech/` (one square WebP each, ~30 KB, the dark ground outside each gold frame made transparent; the sheet kept as lossless `sheet.webp`; `logos/cut_sheet.py` re-cuts it or a new sheet). Logos: home, research, news, markets, games, feedback, plus agent, quantum-lab, code, entanglement, orbit and quantum-owl kept for later.
- Pixel-tech only: each tab's page shows its logo left of the page heading, heading and subtitle beside it (`body[data-tab]`). The build publishes `logos/<style>/*.webp`, not the sheet.
- Quick edits (owner): Pixel-tech's abstract box is twice as tall before it scrolls (27rem); research items show their PDF and arXiv links at the bottom all the time instead of only inside the expanded part (a `links` row added to every style's item grid).
- Page tops kept to one simple line (owner): Home's per-source counts and failed-source note, Markets' symbol count and update date, the full Minesweeper instructions, Feedback's note on keeping and Settings' device note moved to a small `.stats` block at the foot of each page. Pixel-tech: the logo panel sits closer to the tabs with a clear gap below it, and the agent's summary is a touch smaller.
- Home (owner): Today's top shows the top 3 in smaller type, two lines at most each. Rooms became a launcher: Research, News, Markets, Games and a wide Feedback tile, each with one short line ("Fresh off the arXiv", "Signals from the field", "Read the tape", "Defuse a board", "Teach the agent") in the accent colour instead of small grey counts; in Pixel-tech each room is its pixel logo with that line. The Minesweeper mini-board and best-time line left the Home room.
- Picture cards (owner): source and title run the full width; the picture moved down beside the authors, tags and summary; once an item is opened its summary and abstract take the full width under the picture (`:has(details[open])`). Applies to Triage, Instrument, Swiss, Focus and Pixel-tech.
- Settings: Pixel-tech and Swiss lead the style list; style buttons now look like every other Settings button in the current style (same background, border and inverted selected state), keeping each one's preview tile.
- Item cards (owner: opening an item made the summary jump): the agent's summary is now plain text that always shows, and the abstract opens from its own "Abstract" bar below the summary and picture, so nothing above the bar moves (each style draws its own bar; Pixel-tech's is a teal pixel bar). With a picture, source, title, authors and tags run full width (tags on one line) and the picture sits beside the summary. Every style's abstract scrolls inside a fixed height. Focus reveals authors, tags and votes under the abstract.
- Byline (owner): authors and tags share one line in every style (a long author list ends in "…"; tags are never cut). Tags show short labels ("Readout, control & packaging" → "Readout"; "Error correction" → "QEC"), "Other" is dropped, and an item shows at most ~24 characters of tags (`filters.shorttags`). The arXiv category moved next to the PDF / arXiv links. The Abstract bar is half as tall (18 px) with a finger-sized tap area.
- The Abstract trigger is a plain "Abstract ▸" text label (no bar, border or background) in the same face and size as the summary beside it, coloured like a link; it keeps a finger-sized tap area. The abstract box it opens is unchanged.
- The "Abstract ▸" label now sits inside the summary column, at its foot, level with the bottom of the picture (no line of its own). The abstract is a separate full-width row opened by a visually hidden checkbox the label controls, so it works without any script (the public site too) and opening moves nothing above it; keyboard focus shows on the label.

### markets: moving-average charts
- Each watchlist card gets an SVG chart of the close history with 20/50/200-day simple moving averages (200d appears once history allows), a touch/hover readout of the values on any day, and a one-line reading: price vs. the averages and the latest 20/50 cross with its date. Styles and script are page-local (no shell changes); colours validated for colour-blind separation in light and dark.

### markets: full price history, once per symbol
- New provider Twelve Data (free Basic plan) for a one-time full daily history pull per symbol (`history_provider` in config/markets.yaml, `TWELVEDATA_API_KEY`); remembered in `source_state` as `backfill:SYMBOL` so each symbol is pulled once, including when added from the tab. Prices are never deleted, so removed symbols keep their archive. `--backfill` forces a redo. Alpha Vantage keeps the daily top-up.
- Charts show the last year; the 20/50/200-day averages are computed on the full history, so all three curves are complete from day one once the backfill has run.
- Fix: Alpha Vantage daily-cap message that also mentions premium plans is now recognised as rate limiting (stops after the first symbol instead of trying all).

### markets: one panel, range selector
- The Markets tab shows one detail panel instead of a card per stock; tapping a row in the table switches the panel (deep-linkable as #SYMBOL). Range buttons 1M / 3M / 6M (default, remembered) / 1Y / 2Y / 5Y; ranges longer than the stored history are dimmed but still show what exists. The chart is drawn by the page from embedded closes, so switching is instant and needs no rebuild.

## 2026-11-10 — Home scene: Gallery wall (Pixel-tech)
- Pixel-tech's Home opens with **Gallery wall** (`core/web/shell/scenes/gallery-v1/`): a pixel room drawn by `make_room.py` (stdlib; 120×140, 671 bytes) with a picture rail, wainscot, ledge and dawn light with drifting dust. The six tab logos hang from the rail on gold wires, swaying and catching a glint; tapping one zooms it toward you and opens its tab (Home scrolls to Today's top; plain navigation under reduced motion). On the ledge: the owl shows today's top pick in a speech bubble, the quantum lab frosts over ("Mixing chamber: 9 mK"), the crest spins. With the scene on, Home's heading logo and the Rooms section give way to it. Public site: Research, News and Home frames only.
- Built to be retired later: one self-contained versioned folder, Settings → **Home scene** (Gallery wall | Off; `data-scene`), and `scenes/README.md` lists how to archive it without further work.

## 2026-11-10 — Minesweeper defaults and mine types
- Classic style is first and default; 10 cells across by default (stored older choices reset once via a settings version). New **Mine** setting: Classic (drawn Windows mine, default), Bomb, Star, Skull, Atom.

### mailbox: fourth furniture (apps/mailbox)
- Gmail over IMAP with the app password from .env, read-only (BODY.PEEK, readonly select), every 30 min (`ops/systemd/mailbox.timer`, enabled by `make install-units`). Cold start: last 3 days. Messages become `items` (app=mailbox, searchable) plus a `mail` row with body and triage; private only, never built into the public site.
- Reader triage (Haiku, forced tool, pydantic-validated): priority 0-10, kind, one-line summary, needs_reply; prompt `apps/mailbox/prompts/triage.v1.md` with profile.md as context. Also written to `scores` for history.
- Mailbox tab: Priority (>= 7), Inbox, Completed (collapsed); Done/Reopen per message (`POST /api/mail/{id}/done`, `GET /api/mail/state`), newest first, expandable message text, Useful / Not useful + note reusing the shared feedback widget (feedback rows stay tied to app=mailbox items, so they can tune mail triage later).
- Alerts: one plain email per run listing newly triaged messages with priority >= 8 (`core.notify.email.send_alert`).
- Newsletters → News: article links from newsletter mail (headline-like anchors only; social/unsubscribe/tracking noise dropped, redirectors resolved) become digest items (source `newsletter`, extra.feed = list name); the digest scores them at 06:01 and shows them on News.
- Shell: Mailbox tab link in base.html (one line).
- First real run failed at login: the stored GMAIL_APP_PASSWORD is not accepted by Google ("Application-specific password required"); a fresh app password is needed.
- Tab row retuned for seven tabs (Mailbox added by the back-end session): tab text 13 px, tighter padding and gaps, and in the pill styles (Triage, Classic, Pixel-tech) the row runs to the screen edges. All seven tabs fit one row on a 440 pt iPhone in every style; narrower phones scroll with the edge fade.

### mailbox: push notifications instead of alert email; markets: Twelve Data everywhere
- Owner: no alert emails. Key messages (priority >= 8) now go as Web Push to the installed app: `core/notify/push.py` (VAPID key generated once into .env, pywebpush), `push_subscriptions` table, routes `/api/push/{key,subscribe,devices,test}`, push/notificationclick handlers appended to sw.js, "Turn on notifications" button in the Mailbox Priority band (iOS: Home Screen app only).
- First real mailbox run: 69 messages, triaged for $0.01, 34 newsletter links queued for News.
- Markets: Twelve Data is now the daily provider too (8 credits/min pacing; Alpha Vantage kept as an option). Full history pulled: 20 years for SPY/QQQ/NVDA/GOOGL/IBM, since listing for IONQ/CEG/SPCX.
- Band headers that hold a control and a hint (Mailbox's "Turn on notifications"): the control stays on one line and the hint wraps below it (Pixel-tech squeezed both onto two lines), and small text in a band keeps a regular weight (Swiss's heavy, tight heading weight made "Only high-priority mail" run together).

### briefing: fifth furniture (apps/briefing)
- Every morning (06:20 PT, `briefing.timer`) Sonnet 5.5 writes a headline and one paragraph from everything the house knows: today's scored items with reasons, triaged mail, the watchlist with moving-average reads, the week's votes and notes, profile.md and yesterday's briefing (continuity). Structured output validated with pydantic; stored in `briefings`; published as private `briefing.json` + `briefing.js` by the site build (FURNITURE_BUILDERS).
- Home shows the card at the top (private only). "Listen" reads it with the phone's speech synthesis; on Home, tapping the agent's name shows and reads it (elsewhere the tap still refreshes).
- First briefing: 147 words, $0.012.
- Morning briefing card (apps/briefing, back-end session) styled per look: a pixel panel in Pixel-tech (day and headline in pixel type with the headers, text in the reading face, a raised Listen button), a ruled block in Swiss and Contents, an accent-edged panel in Instrument, a soft card in Focus; Triage and Classic keep the rounded card. Rules use `section.brief` so they outrank the card's own inline defaults; ids and behaviour untouched.

### briefing: opinions, not lists (prompt v2)
- Prompt v2: pick one to three consequential or surprising things, say why they matter for the owner's work, make opinions visible, skip the rest; mail only when it needs them; markets only on big or relevant moves. Context now includes abstract excerpts for the top 15 scored items so the writer can judge, not just relay.
- The agent figure in the Home scene ([data-k=agent]) also speaks the briefing; `window.paBriefing` exposes it for the scene bubble.

### construction: the feedback inbox and build rounds (core/construction.py)
- The briefing chat is now a door. When the owner asks for something to be built or changed, the model calls `file_build_request` (strict tool, `tool_choice` auto) and the request lands in `inbox` with context: the day, the headline, the agent's summary and the thread so far. The owner's own words are what is stored. Clearing the thread does not lose a filed request. Prompt `chat.v2.md`.
- Feedback tab, "Construction" section: everything waiting (requests from any door, votes-with-notes and dropped notes since the last round), a field to file a request directly, Dismiss per request, the brief the agent will get, and **Queue a build**: one `repo-change` job (app `construction`) with `data/jobs/<id>/brief.md`; requests are marked handled with the job id. `/api/construction`, `/request`, `/build`.
- Reminder: `construction:` in settings.yaml (off | daily | weekly, day, time, min_pending), editable on the Settings tab for every device (`PUT /api/construction/reminder` rewrites only that block). `construction.timer` runs hourly; `python -m core.construction remind` pushes once per configured day when enough is waiting (same Web Push subscription as Mailbox; tap opens Feedback). "Send a test push" on Settings. `kv` table holds the last-reminder day.
- Not yet: the worker that runs a queued round (`core/jobs/worker.py`, ask-first). Until then the resident runs a round from its brief on request.

### construction: the worker, and Deploy / Discard / Undo in the app
- `core/jobs/worker.py` (`worker.service`, `make worker [ONCE=1]`): polls `jobs` every 15 s, runs one at a time, marks a job left `running` by a crash as failed (never re-run silently), re-executes itself when main moves. Kinds without a runner fail with a clear error.
- `core/jobs/kinds/repo_change`: a round builds on branch `build/<id>` in a worktree under `data/jobs/<id>/tree` with `claude -p` (login auth by default, so the pipeline's Console key stays out of it; `--max-budget-usd` from `construction.round_cap_usd`, permissions limited to edits plus make/git/uv commands, no session persistence). Then: the diff is checked against the off-limits paths (core/doors/, core/jobs/worker.py, ops/; a hit = failed, never deployable), `make test && make lint` run in the worktree (reusing the main .venv), `diff.patch` + `summary.md` saved, status `awaiting_approval`, push "Build #N ready to review". Builder failures and failed tests push too.
- Owner actions from the Feedback tab (Rounds list under Construction): **Deploy** fast-forwards main in the live tree (rebases the round first if main moved; refuses if the live tree has uncommitted edits to the same files), rebuilds the site, and restarts the API when its code changed (the API exits non-zero; systemd `Restart=on-failure` brings it back). **Discard** deletes the branch (diff stays on disk). **Undo** reverts a deployed round's commits on main. Full diff on demand. Routes: `GET /api/construction` (`rounds`), `GET …/rounds/{id}/diff`, `POST …/rounds/{id}/{deploy|discard|undo}`.
- Settings: `construction.builder_auth | builder_model | builder_effort | round_cap_usd`. Measured: one headless turn in this repo reports ~$0.25, so a round cap of $3 would stop after a dozen turns; default is $10 (nominal under login auth).
- Minesweeper: defaults now live in `config/games.yaml` (level, style, mine, cells across) and reset device choices once when changed; fixed a blank board when a flag was placed and removed before the first tap (mines are now placed on the first reveal regardless); the three options sit on one line; tab swipes are ignored over the whole Minesweeper panel.

## 2026-11-11 — Construction round #1
- Mailbox: identical copies of one message (same sender, same subject ignoring Re:/Fwd:, sent within 48 h) fold into one card with a ×N badge; **Done** carries the copies along; the push alert goes out once per group. The briefing's email block counts copies once and says so. Prompted by Google's four identical "Security alert" mails.
- Not changed: the Shtetl-Optimized feed stays paused in `config/feeds.yaml` — scottaaronson.blog answered 403 to plain feed readers when last checked, and the round could not reach the network to re-test.

### construction: rounds read and write the team memory
- The round's prompt now opens with a memory pack from `agent/team/`: `shared/memory.md`, the README's handoff format, and for each role tagged on the batch (every role when none is tagged) its `charter.md`, `memory.md` and last three handoffs from `log.md`. Read at build time, not at queue time, so it is fresh.
- `agent/team/roles.yaml` maps path prefixes to roles (longest prefix wins) and lists exempt paths (team memory, changelog, Board, Ideas). A round that changed code without appending a `## ` handoff to each touched role's `log.md` fails and cannot be deployed; unclaimed paths fall to the tagged roles, or to any one role when nothing is tagged. A house without `roles.yaml` has no rule.
- Requests can be tagged at intake: `file_request(..., role="frontend")`, stored as `role` in the build_request attachment, shown in the brief, collected into `payload.batch.roles`.
