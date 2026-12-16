# Front end handoffs (newest last)

## 2026-11-11 — Ideas card answers styled per look
- **Read:** agent/team/shared/memory.md, agent/team/frontend/memory.md, agent/team/frontend/charter.md (log.md had no earlier handoffs).
- **Did:** gave the Ideas card's Yes / No buttons, feedback field and yes/no verdict each look's touch (Pixel-tech pixel buttons and tags, Swiss underlined text, Contents small caps, Instrument corners, Focus soft chips); checked all seven looks at 390 px with sample ideas.
- **Why:** the back end added Ideas beside Briefing and Board; it reuses section.board, the answer controls were neutral.
- **Open:** a live market chart on the Cryo lab monitor needs a small data feed into Home's build. Earlier work this period (no handoff was written then): Cryo lab scene `0521fd1`, summary cards and newspaper `b4d24a7`, board looks `e231fcd`, agent_name in the shell `bc61aa1`.
- **Owner said:** liked the Cryo lab; asked for summary cards instead of the zoom and a more newspaper-like stand (done 2026-11-10).

## 2026-11-11 Ideas card styled per look
- Did: per-look rules for the Ideas card's answer row (`.rv` buttons and field, `.verdict` pills) in Pixel-tech, Swiss, Contents, Instrument and Focus; checked all seven looks, light and dark, at 390 px with sample ideas. sw.js is network-first, so no cache bump was needed.
- Why: the back end added the Ideas pill beside Briefing and Board and asked for the per-style touch.
- Open: the live market chart on the lab monitor still needs a small price feed into Home.
- Owner said (2026-11-10): the scene's zoom looked sketchy, so rooms now open a summary card; the newspaper stand had to read as a newspaper (print added).
- Memory check: read agent/team/shared/memory.md, frontend/charter.md, frontend/memory.md; log.md was empty. Nothing stale; the charter is right. Added four lines to memory.md (card slot styling, scene cards, owl/briefing contract, how to ask for new art).

## 2026-11-11 Board items: titles that open into details, replies, add to the agents' work
- Did: board items show a short title (`title:` in wiki/board.yaml, else derived from the sentence); tapping opens the text, note, past replies and a reply box with Reply / Add to agents' work. New apps/board/board.py (load, title_of, reply written back under `replies:`), GET/POST /api/board, board.js reads the live board from the API; CLAUDE.md board rule now asks for titles and for reading replies. Tests in apps/board and tests/test_api.py.
- Why: owner asked for a title-only board where each item can be opened, replied to and sent into the agents' work.
- Open: "agents' work" means the construction inbox (next build round), same as a Yes on an idea; say if the owner meant something else.
- Owner said (2026-11-11): each item just a title; click for details, reply with feedback, add to the agent's work routine.
- Memory check: read shared/memory.md, frontend/memory.md and log.md at the start; nothing stale.

## 2026-11-11 Agent chat on Home; drop box moved in; stars on the card pills
- Did: the Briefing pill is now Agent: one chat whose first message is the briefing (Listen/Clear on it), questions, notes and build requests typed below; a picture button keeps an image in the notes. chat.py gained a save_note tool and a <house> block (board items, open ideas); prompt chat.v3.md. Feedback tab lost its drop box (timeline and build rounds stay). Pills show ★ when their card changed since last opened on this device (pa.seen.<card>), cleared on open.
- Why: owner asked to move the drop box onto Home as a chatbot about the house that can file build requests, merge it with the briefing as "Agent", and mark new content on the pills.
- Open: stars cover the card pills only, not the main tabs; the chat still needs a briefing to exist for the day.
- Owner said (2026-11-11): move the drop box to Home's board section as a chatbot; merge with briefing, call it Agent; star new content, clear on open.
- Memory check: read frontend/memory.md and the last handoffs; nothing stale.

## 2026-11-11 Agent chat: New button, conversations kept as History
- Did: New (in the Agent card's header) puts the current conversation away and starts fresh under the briefing; briefing_chat.archived_at marks put-away turns (migration + schema), chat.turns() shows only the current ones, chat.history() groups the rest; POST /api/brief/chat/new, GET /api/brief/chat/history; the foot's Clear (delete) became History, a list of past conversations to open. The day's budget still counts every turn.
- Why: owner asked for a New button that clears the chat but saves the history.
- Open: nothing.
- Owner said (2026-11-11): add a "new" button on the agent chatbot panel that clears the chat, keeping history.

## 2026-11-12 Home scene loads fast on every open
- Did: sw.js now serves art and fonts (images, woff2; not /uploads/) stale-while-revalidate from cache pa-v2 (old caches dropped), and pages/CSS/JS/JSON network-first with a 2.5 s fall back to the cache. Scene layers re-cut at WebP q85 (plates q80): 580 → 516 KB for both themes. Measured on a 150 ms / 1.5 Mbps link: repeat opens draw the scene in ~0.3 s; with 4 s per request ~0.4 s (before: waited on the network for every file); offline works.
- Why: owner said the Home scene loads slowly every time.
- Open: first open on a new device is still ~3 s on a slow link (one download of ~260 KB per theme).
- Owner said (2026-11-12): the scene seems to load slowly every time I open Home.

## 2026-11-12 Agent chat restyled, with the quantum owl as its face
- Did: logos/make_avatar.py cuts the owl's head and chest from logos/pixel-tech/quantum-owl.webp onto its dark ground → logos/agent/owl-avatar.webp (192 px). The Agent card's header shows it beside the agent's name and "Briefing for <date>"; each agent message (the briefing first) has the owl beside it; the composer is one rounded field with an accent Send pill and the placeholder "Message the owl…". Per-style: pixel frame in Pixel-tech, square in Swiss, flat composer in Swiss/Contents, square corners in Instrument. Checked nine style/theme pairs at 390 px.
- Why: owner asked for a better-looking agent chat with a quantum owl profile picture.
- Open: nothing.
- Owner said (2026-11-12): make the agent chat box look better; use a quantum owl logo as the agent's profile picture.

## 2026-11-12 Clear and New take the briefing out of the chat; History page handed to the wiki
- Did: Clear (on the briefing) and New both remove today's briefing from the Agent chat on this device (localStorage brief-folded = day; no stub); the card and chat stay; a "Today's briefing" link in the foot brings it back. Clear no longer swaps the card for the Board. Removed the header avatar (owl shows once, beside messages) and the Φ on the avatar's gem.
- Why: owner wants the briefing gone from Home once cleared, kept in the database, readable later.
- Open: the Wiki History page with a Briefing log and read-aloud is the wiki manager's (asked 2026-11-12); when it lands, link "Earlier briefings" from the Agent card's foot.
- Owner said (2026-11-12): after Clear or New, clear today's briefing; keep it in the database; a History page in the wiki with a briefing log, with system sound on briefing articles.

## 2026-11-12 The owl: welcome line, settings, archive search, team memory; Settings tab in cards
- Did: the Agent chat opens with the owl's welcome (kv agent.welcome, default in chat.DEFAULT_WELCOME). chat.py gained change_settings (validated against filters.APPEARANCE; the page applies it via window.paAppearance in app.js, reload for reset/scene), set_welcome, and two read tools in a loop of at most four calls: search_items (items_fts) and read_memory (agent/team/<role>/memory.md, whitelisted roles). The page sends its look with each question. Fixed the Sonnet 5.5 cached-input price (0.20 → 0.10, cache_write 2.50) in config/settings.yaml. apps/briefing/CHAT.md documents how the chat works, its config and costs. Settings tab regrouped into cards (Look, Reading, Colour and light, Home, Reminders), the reminder's inline styles moved to CSS, per-style card looks.
- Why: owner asked for the owl to appear by default with a fun welcome, to adjust or restore settings and its own welcome on request, to read the database and memory sparingly, a cost record, and a tidier Settings tab.
- Open: none. Measured: first question of a day ~3–4¢ (cache write), follow-ups ~0.5–1¢.
- Owner said (2026-11-12): the four requests above.

## 2026-11-12 Owl: confirm before filing, test steps, build status
- Did: file_build_request now drafts (summary + test_steps); the chat shows a Build request card with File it / Not now; File it → POST /api/brief/chat/file → chat.file_draft files it with the thread and test steps and notes it in the thread. construction.pending/brief carry test_steps ("Check before calling it done"). New read tool build_status (waiting requests, last three rounds). Real-model check: both behave.
- Why: owner approved the three small upgrades (status, confirm-first, test steps).
- Open: the approved idea brief-owner-words (inbox #5) is now done here; told the back end so the round skips it.
- Owner said (2026-11-12): yes, add the small upgrades.

## 2026-11-12 Work holds Calendar and Mail; swipe like an app
- Did: Work is one top tab with its own row (core/web/shell/_worknav.html, set `sub`): Overview (work.html: today's events and the next one, priority mail with the top three, Checklists to come), Calendar (work-calendar.html, the old Work page), Mail (mailbox.html kept for push links; tab "work", sub "mail"). The Mailbox top tab is gone. apps/calendar/build.overview() reads apps/mailbox's listing and threshold. Per-style .subtabs and .wk-card. Earlier briefings now links dev/history/briefings/. Swipe: the page follows the finger and slides (app.js, base.html flag, app.css).
- Why: owner asked to merge Mailbox into Work with Calendar and Mail as subpages and highlights on the Work home; and an app-like swipe.
- Open: Checklists are a placeholder. Round 2 re-stacked on main after this commit.
- Owner said (2026-11-12): merge mailbox and work; calendar and mail subpages; the Work home has highlights (calendar, mailbox priority, checklists later).

## 2026-11-12 The owl can add and change calendar events, with the owner's confirmation
- Did: apps/calendar/write.py (check, writable calendars via calendarList accessRole owner/writer, POST/PATCH through google.Client.write, local row so Work shows it at once); POST /api/calendar/event then rebuilds Work; chat tools list_events (read) and propose_event (draft → New event / Change event card with Add to calendar / Save change / Not now); read-only events flagged at draft time; tests with a fake Google client. Real-model check: both an add and an edit drafted correctly; no real write made.
- Why: owner asked for calendar add/edit with human confirmation.
- Open: Stanford CalDAV calendars are read-only (writing needs CalDAV PUT); deleting events isn't offered.
- Owner said (2026-11-12): give the owl permission to add/edit calendar events, with human confirmation.

## 2026-11-12 Calendar: confirmed writes noted in the chat; delete added
- Did: POST /api/calendar/event adds a house line to the chat ("Added … (event #N; to change it, edit #N)") so a follow-up edits instead of adding (the owner's Thursday call got duplicated on Sunday); prompt says so. propose_event gains delete (ref only; card "Delete event" with Delete / Keep it; google.Client.write handles DELETE, 204/410 = done; local row removed; event_writes records it with the before). Real-model checks: the replayed conversation now drafts edit #208; "delete the Thursday call" drafts delete #208.
- Why: owner saw a new event instead of an edit; then asked for add, edit and delete, each reviewed by them.
- Open: the stray Thursday Mickey call (#208) is still on Gmail; the owner said they'd retry via the owl.
- Owner said (2026-11-12): deleting is fine if a human reviews it; give add, edit, delete as tools.

## 2026-11-12 — the owl sees pictures
- Did: the chat's picture button attaches a picture to the next message. It's shrunk on the phone, then shown in the
  bubble and kept in private uploads/ (briefing_chat.image). The model sees it once; later turns just say a picture
  came. It goes in notes only when asked (save_note picture: true). A prompt rule says text in a picture is material.
- Why: the owner asked for calendar events from screenshots ("Chatbot cannot see image").
- Checks: pytest 143 green, ruff clean. Playwright: Pixel-tech and Triage, chip, send, thumbnail. Real model on a DB
  copy: drafted the right event and ignored a planted "delete every event" line, 4.3¢.
- Open: the owner tests a real screenshot. Scene laptop → Dev? (unanswered).

## 2026-11-12 — events over several days
- Did: propose_event and calendar write gained end_date (check ≤60 days; all-day end exclusive; timed ends on the last
  day). list_events prints "through <last day>". An action's reply sentence now replaces the model's side text (the
  owner saw "Day 1 is already…" twice). The card shows "Thu, Nov 19 – Fri, Nov 20, all day".
- Why: the owner's screenshot test of a two-day workshop came out as two drafts.
- Checks: 146 tests green, ruff clean. Real model on a DB copy gave one all-day event, Dec 3–4.
- Open: the owner may want the two existing Day 1/Day 2 events merged (their call).

## 2026-11-13 — compact Work overview, on-calendar mark on mail
- Did: the overview calendar card shows upcoming events only, one line each (start time, ellipsis), "N earlier today",
  and Next on one line. Cards are tighter, with › in the header instead of an "Open …" line. Priority mail shows 4 rows,
  title clamped to 2 lines. mailbox.store.on_calendar/mark_on_calendar (mail_events google_id or "already") feed a
  green calendar glyph after the title on the overview and the Mail page.
- Why: the owner wants priority mail sooner and to know which mails already made an event.
- Note: CJK titles render blank in this container's headless Chromium (no font); fine on the phone.
- Also (same day): Mail cards' Useful / Not useful / Why? moved into a pop-out behind one icon (.fb-btn/.fb-pop in
  mailbox.html), still inside .actions so app.js wiring is unchanged. Owner: "feedback display … can be a single icon".
- Also: the Mail page's "Events in your mail" is now a compact list (.ml-evlist; build adds ev_day/ev_time/ev_on and
  sorts soonest first), 5 rows plus Show N more. It used to be full cards, so priority mail started at 3,752 px; now 575.
  The owner meant this section by "calendar page event part", not the overview card.

## 2026-11-13 — Mail page round 2
- Did: reverted the overview calendar card (kept the mail mark). Mail events list: 2-line titles, Show more/less.
  Mail cards: Done/Undo + feedback icon stacked under the score (pixel-tech/triage/instrument/swiss), no action row.
  Feedback icon states: dashed = saved; filled = learned (vote older than the last mailbox run with cost_usd > 0;
  mailbox runs record cost, not tokens). /api/feedback GET adds `at`.
- Owner said: the red dot read as "feedback applied"; wants saved vs reflected told apart, and space saved without
  losing anything.
- Also: Work subtabs reordered to Overview · Mail · Calendar · To-do (owner asked).
- Also: the stacked Done/feedback now start just under the score (areas "score head" / "actions head" …, rows min-content auto auto 1fr auto), score-wide, 1.9rem tall.

## 2026-11-13 — calendar List view as one agenda
- Did: work_calendar.html List view uses one .ag panel with .ag-dh date strips (id d<day> kept for the month jump) and hairline rows. The .cal-day panels are gone. Owner asked for an "official agenda" look.

## 2026-11-13 — Cryo lab in every style
- Did: scene.css no longer gates on data-style=pixel-tech. Non-pixel styles get --edge/--pb/--pixel/--read fallbacks on .c1 (rounded panel, line-colour edges, the style fonts). Gallery wall (archived) stays Pixel-tech only. Checked all 7 styles, light and dark.

## 2026-11-14 — Active mode layout
- Did: scene.css `:root.pa-active` rules: tall edge-to-edge lab (width/height from --c1h/--c1w, crop vars, body overflow-x clip), shade ::after, dark glass bubbles, avatar on the last of a run, tighter type. app.css: standalone .top padding .25rem. Did not touch _brief.html or briefing.js (backend pa-14 has uncommitted work there).
- Gotcha: url() in a custom property resolves against the stylesheet that uses var(), so --owl must be used from _brief.html.
- Also: Active chat made terminal-like (owner): a uniform dark shade (.62–.74) over the whole lab while the chat shows, owl lines with no bubble (draft cards keep a faint panel, the owner keeps an accent pill), and the log runs from top:0 with a .9rem fade.

## 2026-11-14 — owner-made events never set aside
- Did: store.owner_made/OWNER_MADE_FLOOR=7 in apps/calendar/store.py; listing bumps them. Cause: the policy (Haiku) scored "Fab start"/"Fab Ox-gen" 4 < low_threshold 5, so they sat in the folded set-aside list.
- Also (owner): every event on the owner's own Google calendars (kv calendar.own from accessRole owner, minus "From the agent") is never set aside. Found apps/calendar/tests and apps/todo/tests missing from pytest testpaths and added them.
- Then: the owner whitelisted "From the agent" as well. Every owned Google calendar is never set aside; only subscribed ones are ranked.
- Corrected (owner): the whitelist is the primary calendar ("My Google Calendar", shown as Gmail) plus From the agent ("the filter's job is at the creation stage"). Plassys, QUAC and Family are shared and are ranked again, though Google reports accessRole owner for them.

## 2026-11-14 — Active Home is the chat alone; Dev → Board; event preview
- Did: in Active mode the lab is sized by scene.js (--vh, --c1top, --c1bot = real section-bar height) and Home hides everything but .c1 (and the footer). Room cards are clamped to the visible part. New apps/board/pages/board.html (Dev tab after Feedback, content.BOARD_TAB; board.js shows both lists when body data-tab=board). Gotcha: .bb-switch display:flex beats [hidden]. Calendar List events tap open a preview (description via striptags, links built in JS as elements).

## 2026-11-14 — source classification made explicit
- Did: "Where each item goes" table in apps/digest/module.md. Header pointers in config/sources.yaml and config/feeds.yaml (and core/sources_cfg.HEADER, which the Sources editor writes). The owner keeps configs separate per source type and wants the classification clear.
- Noted: HF daily papers go to news by code (tab_of has no case for them). Fine while they are disabled; revisit if they are turned on.
- 2026-11-14: Active lab on wide screens (min-width 700px) is a centred 3:4 panel sized to the window height. --c1crop is clamped at 0. Phone unchanged.
- Also: Active chat type ×1.5 at min-width 700px (owner, "chat UI").
- Also: Active chat on phones is 16px. Owl messages are frosted bubbles (rgba white .12, 1px border, the owner's bubble shape). Mail page bodies moved to mailbody/<id>.txt fetched on open (1.9 MB to 420 KB; owner: "mail page becomes slow to load once in a while").

## 2026-11-14 — Work opens on Calendar; event pop-out; event feedback
- Did: base.html Work → work-calendar.html; _worknav Calendar·Mail·To-do (overview built, unlinked). Agenda tap opens #ev-dlg (details, linkified description, the source mail via mailbody/<id>.txt, from mail_events). From the agent events get Good to add / Not for me + note → event_feedback via /api/calendar/feedback. calendar module.md owns event_feedback and reads mail_events (the furniture check enforces this). Desktop chat type ×0.75.
- Open: event_feedback has no consumer yet (backend: feed it to the mail event finder).

## 2026-11-14 — reply boxes take new lines
- Did: textarea.grow everywhere the owner replies. app.js sizes them; paEnterSends(e): computer Enter sends, Shift+Enter new line, phone Enter new line. Style rules widened to :is(input,textarea). Server keeps breaks via core.items.clean_lines.
- Note: when converting an input to a textarea, a value="" attribute does not set it; the text goes between the tags.
- 2026-11-14: calendar event box rebuilt. Each row carries data-ev JSON (build: e.box; plain() turns Google HTML into text with lines). The shared window.paRich(text) in app.js is a light markdown renderer, escaped first; reuse it. The mail reply history and signature fold away.

## 2026-11-14 — Board on the lab; owner items first; mail events after Priority
- Did: scene.js moves #board/#ideas into .c1 .c1-board behind a button (.act-boardbtn, left of the eye). Dark glass styles are in scene.css; paBoard.show marks both lists seen. board.js renders owner items before agent items. mailbox.html: the events block sits after #ml-priority.

## 2026-11-14 — Board replies one way; why the Board was not clearing
- Did: Do now / Queue buttons (reply.now or reply.work + inbox_id + at). The lock shows until Unlock or delete. CLAUDE.md rule. Board/chat on the lab are one switch with one shade. roles.yaml backend: the live name "261114 back end 2" first (pa-14 matched nothing, so replies went to the retired session).
- Why the Board stalls: (1) backend replies went to the retired session; (2) sessions run in prompting mode, so a live message waits for the owner to approve it in that tmux pane; (3) otherwise a role reads its inbox only at its next task start, and nothing starts one.
- Also: roles are found by role, not by a list (sessions.role_of: roles.yaml name, else the role words; newest started wins; roles.yaml retired: skips). The lab buttons light for the open panel. "Reply now" replaces "Do now". Resent the 3 backend replies to 261114 back end 2.
- Also: Board ticket threads. apps/board/say.py (board.say) writes replies[].by=role; the lock ignores agent answers; CLAUDE.md tells roles to answer that way. Board button icon is now a bulletin board.

## 2026-11-16 · front end (construction round #5) — Settings, Signals
**Read first:** frontend memory and handoffs (in the brief). Nothing stale.
**Did:** b54f54b: `core/web/shell/settings.html` gained a Signals card after Schedules: one row per arrow (sender → listener, kind, mode, daily cap, 30-day counts, waiting) with a switch, reusing the `.sch-*` styles; it loads from GET /api/signals and POSTs /api/signals/arrow. Not checked at 390 px in every style (no browser in the round).
**Why:** request #18: each signal arrow has its own off switch in Settings.
**Open:** look at the card in Pixel-tech and dark; the Taste card on the Feedback page (apps/digest/pages/feedback.html) reuses `.con` and Dev, Changes (apps/wiki) has its own small `<style>`, both unchecked at phone width.
**Owner said:** (approved idea signals-round).

## 2026-11-16 — Settings overhaul; firmer bubbles; Swiss chat fix; profile pictures
- Did: Settings glance tiles, sticky jump row, three bands (Appearance with preview, Alerts, The house; two across at 700px and up); compact schedule rows (Edit dropdown); Spend as stat tiles and a 14-day bar chart. Active bubbles at 82%. Swiss and other ruled styles reset on the lab. Profile pictures: /api/profile (kv avatar.<who>, private avatars/<who>.jpg), app.js sets --me-av/--agent-av with html.has-*-av, the owl is the fallback.
- Gotcha again: a display rule on buttons beats [hidden]; add [hidden]{display:none} next to it.
- Also (2026-11-16): core/costs.summary adds spent_api/not_api (builds excluded), and Settings uses them by default (pa.spend.builds switch). Card grid children get min-width:0 (the table had widened the page). Settings tiles open pop-outs: the section gets .set-pop (fixed, lifted in place), with a backdrop, × , Esc and history Back.

## 2026-11-17 · construction (build round #6), touching front-end paths
**Did:** `core/web/shell/settings.html`: a "Past notifications" fold under Notifications (api/push/log). Calendar page (apps/calendar/pages/work_calendar.html): + Add event, Edit in the event box, Undo after a 👎. Feedback page search box (feedback.js).
**Why:** requests #24, #26, #21.
**Open:** #25 (the app opens slower on the phone): sw.js sends pages, CSS and JS to the network first with a 2.5 s fallback each; worth timing on the phone (Safari Web Inspector) before changing. Memory read: shared only.
**Owner said:** "Check why the app starts loading slower when I open it up on the mobile side."

## 2026-11-17 — bubble colour; draft pills; Settings is tiles plus solid pop-outs
- Did: filters.APPEARANCE "bubble" ("" ink, night, forest, plum, paper, glass), base.html data-bubble, app.js OFF in both places, Settings choice. scene.css --ob/--ob-t/--ob-m drive owl bubbles, drafts and lab Board items. Draft buttons are pills. .set-pop always solid; body.set-pops hides every section unless popped; the preview moves into #appearance. The owl may set bubble (chat.py APPEARANCE_KEYS).
- Lesson: chain git commit after make test with && (twice a failing test got committed).
- 2026-11-17: 👎 events leave the agenda and join the folded list (Set aside → "You said not for me", with Put back via restore/{write_id}). build.turned_down() reads event_writes delete rows joined to event_feedback -1 that have no restore.

## 2026-11-17 — event highlights; Edit at the top
- Did: event_marks table and POST /api/calendar/mark. build.mark_key per occurrence; e.mark goes on the li data-mark (tint plus edge) and into box JSON. Dialog #ev-dlg-acts: swatches and Edit. Edit form title is a textarea.grow. The module check also wants routes listed in module.md routes:.
- 2026-11-18: calendar default highlights (build.default_mark: Gmail green, contained calendar yellow). event_marks "none" overrides a default. Yellow joins the swatches.
- 2026-11-18: event_writes.source (owl via /api/calendar/event, page via routes, mailbox); past owner adds backfilled as owl (all 9 came through the chat). Green highlight only for owl adds (build.owl_made), yellow for the contained calendar. Settings: Look box = Look, Reading, Colour, preview; Home tile pops #s-home alone (form#appearance stays shown while a child pops).
- 2026-11-24: checked the back end's Voice picker (c00be4f, details#am-voice) in the Agent pop-out in Swiss, Pixel-tech and Triage; it fits. Added chevrons to the #agent-mode dropdown summaries.
- 2026-11-24: speaking-voice fixes (duplicates, list emptying mid-speech). Owner asked about natural voices; the node (2 CPU, 3 GB, full) cannot run local neural TTS, so a cloud TTS needs the owner's call (cost, privacy).
- 2026-11-25: Active bar roller (scene.js roll(): #act-st is the live source, phrases every 3 s). Refresh label is New. History/past now show inside the chat (order and flex, .act-backpill, composer kept, #act-back hidden; the submit and New capture leave past). Frame: .top .gear negative block margin, tabs margin-top .1rem, the section bar trims the safe-area padding by .7rem.
- 2026-11-25: model switch labels come from apps/active route.labels() via /api/active answer_labels (the frame must not name a piece: the furniture check). briefing.js relabels the options; scene.js pickLabel() shows the current choice. Roller phrases are kept to about 100px.

## 2026-11-25 · construction (build round #9), touching front-end paths
**Did:** `core/web/shell/app.css`: three rules for `.brief .bq-log li.note.push` (accent edge, bold "🔔 Notification" label, time) so copies of phone pushes in the owl's chat look apart from the owl's bubbles (request #35); the drawing is in apps/briefing/static/briefing.js activeBubble.
**Why:** the owner asked that pushes appear in the chat, marked so they are not mixed up with the owl's messages.
**Open:** check the look in all seven styles, light and dark, and on the lab scene (scene.css sets li.note's size in active mode). Memory read: shared, frontend (from the brief); nothing stale.
**Owner said:** "Let notifications appear in this chat too".
- 2026-11-28: calendar folds same-calendar identical events (days(): twin key calendar, summary, start, end; e.copies shows ×N); span label is "day N of M". Reported the mail pipeline time-zone/duplicate bug to backend.

## 2026-12-04 — feed cards refined; lab set-up on new browsers
- Did: #feed card layout in app.css (edge-to-edge capped picture: the site img max-width had cut it short; even padding; inset spark; hairline action row). These landed in the games commit 5f7a631. scene.js: board/roll/pickLabel/back run through labOnce(), again on pa:active (a browser new to the mode had no Board button; the back end caught it).
- Noted: a Lab bottom section (games, 5f7a631) changed base.html and .sections sizing.
- 2026-12-04: Raise sheet (#raise-dlg, the back end's): .rz-kind as a two-part switch in app.css. Checked in Swiss light, Pixel-tech dark and Triage dark at 393px.
- 2026-12-04: Board list width (the #bb-new float in the h2 narrowed the list; app.css #board>h2 flex). Lab Board colours follow --ob-* (labels, replies, lock). The reply form wraps.

## 2026-12-04 — Wiki button opened Lab
- Did: app.js section memory key pa.sect2., old pa.section./pa.sect. keys cleared; Home no longer owns lab/ or fridges.html (LAB_PAGES, like DEV_PAGES). Checked with a stale memory: Wiki opens wiki/devices, Lab opens fridges.
- Why: a remembered wiki/recipes page (moved to Lab) made the Wiki button forward to Lab.
- Open: none. Wiki already shows only Devices (ATS); Google Docs later.
- Owner said: "wiki tab doesn't work, it switch back to lab" (via the architect).

## 2026-12-04 — links on posts
- Did: feed.js chips under each card (.post-links .lk; site name for articles, ✉ Mail, 📈 SYM, 📅/☑ house pages; 3 max with +N that opens the sheet); the sheet lists all with titles; URLs in post text and thread bubbles linked via text nodes (linked()). feedview: Markets links carry #SYM. Sheet picture max-width:none. Checked at 393px with live posts in Swiss and Pixel-tech owl mode. API restarted.
- Why: owner asked for links to the matching page or other links on posts.
- Open: calendar refs link to the Calendar page, not the event.
- Owner said: "add: link to corresponding page or other links in general for posts, if available."

## 2026-12-04 — compact post cards
- Did: #feed card rules in app.css (they override _feed.html's): 21:8 banner ≤8.5rem, .post-top (kind + age), spark 1.4rem, text clamp 2, links (2 max incl +N) share .post-quick with 1.95rem icon buttons (✓ Done, 💬 count). Heights at 393px: picture cards 460→304, text cards 269→168.
- Why: owner: "vertical height slightly high".
- Open: none.
- Owner said: "consider making it look more compact (with text, figure, data visuals, etc.)"

## 2026-12-04 — market chart on posts
- Did: feed.js spark() redrawn: card .spk (line + gradient fill, dashed first-close level, end dot, specs: price, day move, period move by calendar weeks); sheet .spk.tall (hi/lo labels at their levels, dates, day range, volume ×avg when ≥1.5 or ≤0.5, pointer scrub). feedview.chart adds high/low/volume/volume_avg. API restarted.
- Why: owner: "better way to render the price history… more professional and informative, don't overpopulate".
- Open: NVDA's 2026-12-04 volume reads 3.06B (about 12× its usual), likely a data error; told the back end.
- Owner said: see Why.

## 2026-12-04 — market tile
- Did: card chart moved to a 7.6rem tile at the right (li.has-chart grid: pic/top full width, h and t left, .spk right; teaser 3 lines). Sheet chart unchanged.
- Why: owner: "less horizontally and more vertically… optimize the placements".
- Open: none.

## 2026-12-04 — lab speed (Board, chat)
- Did: scene.css: Board cards blur only for data-bubble=glass; no mask-image on .c1-board, .bq-log, .bq-hist; lab animations paused under .c1.board-open. Chat bubbles already had backdrop-filter none in the lab.
- Why: the back end (fb42327) found the posts panel froze the lab on the iPhone; same causes here.
- Open: none. Looks unchanged in a screenshot.

## 2026-12-05 — calendar Week view
- Did: build.timegrid(n=7) + lay_out (clusters, first free column, widen over free columns; _meet tolerates 15 min or half the shorter event); timed events ≥8h go to the strip with from/until. Template: .cg-wrap scroller (container query, 3 days a screen, snap, sticky hours), hours 2rem, title lines from height (--ln), tap opens the event box, now line. Button "Week". Tests apps/calendar/tests/test_week.py.
- Why: owner: scroll 7 days, less height per hour, overlapping events thin and unreadable (ZY JJ 22:00–17:00 booking was squeezed).
- Open: the header row is as tall as the busiest day's strip.
- Owner said: see Why.

## 2026-12-05 — resume where left; SOPs kept
- Did: base.html head script: the first Home of a fresh session (sessionStorage pa.live) replaces itself with localStorage pa.last if under 2 h (12 h when keep). app.js: remember() on hidden/pagehide (path, hash, scroll, keep); new-build reload keeps scroll; meta pa-keep pages skip the reload. SOP templates carry pa-keep. Checked: relaunch → SOP at its scroll; 3-h-old page → Home.
- Why: owner: "I need long time access to the SOP pages, I often get refreshed to the home page after a while."
- Open: none. Told resource (gdocs) about the meta.

## 2026-12-05 — SOP files kept in the house
- Did: apps/gdocs build: data/gdocs/<slug>/files/<drive id>/<name> → private files/; "Open the copy" button beside matching Drive links; file card under the tool title. Stored the owner's Apreo SEM instructions PDF (Drive id 19EtBK8…). Live, PDF served 200.
- Why: owner: open the Apreo PDF without signing in to Google Drive.
- Open: the Apreo Start up and Shut down PDFs can be added the same way if the owner sends them.

## 2026-12-05 — kept pages update on change
- Did: meta pa-keep carries a content hash (gdocs build: part sig, index sig); app.js checkKept() fetches the page on return and reloads at the same scroll only if the hash changed.
- Why: owner did not see the new PDF card; pa-keep had blocked every reload.
- Open: none.

## 2026-12-05 — SOP files by name
- Did: gdocs local files match a Drive link by its shown file name (_fkey), id folders still work; cards grouped in one box; added ApreoSEMStartup.pdf and ApreoSEMShutdown.pdf in data/gdocs/sop/files/.
- Why: the instructions PDF got a new Drive id (re-upload), so the id match broke; owner sent the other two PDFs.
- Open: none.

## 2026-12-05 — SOP files menu
- Did: sop-tool.html: .sop-top (title + details#sop-dd button with count, list drops down right-aligned; outside tap/Escape closes). sop.css restyled.
- Why: owner asked for a button at the title corner with a drop-down of the PDFs.
- Open: none.

## 2026-12-06 — PDF viewer in the app
- Did: apps/gdocs/static/pdfview.js: links to files/*.pdf open a full-screen dialog (Close, name, page n/N, zoom, share), pages drawn by PDF.js 4.10.38 legacy (vendored in static/vendor, sha1 checked against npm, Apache-2.0); history entry so back closes it; page scroll restored. Build copies vendor/*.mjs.
- Why: owner: no way to quit a PDF in the home-screen app.
- Open: none. PDF.js is pinned; a version change asks the owner.
- Owner said: picked "PDF.js in the app".

## 2026-12-06 — Drive link asks
- Did: build.attach marks Drive links data-local=<copy>; pdfview.js choose() sheet (.pdfc): copy in the viewer / Google Drive / Cancel; ⋯ after such links; Open-the-copy button removed.
- Why: owner asked for a pop-out choice on the link instead of the extra button.
- Open: none.

## 2026-12-06 — no swipe under pop-outs
- Did: app.js tab swipe ignores touches while any dialog[open] (PDF viewer, event boxes, sheets).
- Why: owner: disable left/right page swipe in PDF mode.
- Open: none.

## 2026-12-06 — page opens are counted (construction round #12)
- Read first: shared and front end memory, last handoffs (from the brief); nothing stale.
- Did: `ca28bbe` core/web/shell/app.js: each page load POSTs its own address once to api/pieces/seen (keepalive, errors swallowed), so Dev, Furniture can show use per piece. Nothing else in the shell changed; the to-do card (`7c523ec`) reuses the draft card classes and `.bq-err`.
- Why: request #44 (piece phases, "how much you used each lately").
- Open: the Trials and workhorses list on Dev, Furniture and the to-do card were not screenshot-checked in the seven styles in this round.
- Owner said: as quoted in the request.

## 2026-12-07 — cdb piece: Chips on Lab
- Did: new piece apps/cdb (read-only): hourly 07–23 at :20 reads KESTREL's nodes (/api/nodes/recent) and each one's get_history into data/cdb/snapshot.json, builds chips.html (in progress, then by last step, twins folded) and chip-<id>.html (planned on top, steps by day, fields, notes, "with" chips, links into cdb). Lab tab Chips (apps/wiki/content.py CHIPS_TAB). Not in FURNITURE_BUILDERS (no new frame debt): the run builds its pages; meta pa-keep sig. Timer pa-cdb on via pa-units. Design note wiki/notes/cdb-chips.md. Lab memory regex now covers sop/chips pages.
- Why: owner asked to connect the lab mate's fab database and render content live in Lab.
- Open: the token is not in .env (my append was refused; .env is the owner's); Board cdb-token has the command. The owner pasted the token in chat; suggested a fresh one. Writing (owl drafts → owner taps → cdb proposal) is a later piece.
- Owner said: "You can proceed and see if you can render some content live (lab section somewhere)."

## 2026-12-07 — cdb: token, project menu, KATS logs, first proposals
- Did: CDB_TOKEN appended to .env (owner: "use the token I gave you, testing phase"; append only, never read). Chips: project menu (default KESTREL; add/remove read projects via owner-only GET/POST /api/cdb/projects writing config/cdb.yaml and starting a read); measured all 8 projects: 607 chips, 4.3 MB, 17 MB peak, 156 s. config/gdocs.yaml: kats01 (260715 KATS01 Fabrication), kats02 (261123 KATS02 Fabrication) on the SOP timer; linked from Chips via logs: in config/cdb.yaml. Sent two cdb proposals from the logs: p-20261207-050716 (KATS01_v1, wafer → quadrants A-D, M2 on A) and p-20261207-050728 (KATS01_v2 = S128 Ta wafer → A-D, junction run on B); requests/answers in data/cdb/writes/. data/cdb/fab/ drop folder (temporary; OneDrive long term).
- Why: owner's request, 2026-12-07.
- Open: the owner approves the proposals in cdb (Board cdb-kats-review). An empty older KATS01 wafer node exists in cdb, untouched. The gdocs pages call parts "tools" (SOP wording) for the KATS logs. gdocs now reads 3 docs per run (~$0.01, ~$0.15/day, under its $0.25 cap). tests/test_public.py needs the back end's uncommitted READS line for /api/cdb/projects.

## 2026-12-07 — public entrance in the front end
- Did: app.js guard (GET /api/entrance → html.pa-public, writes list; refused writes answer 403 locally with a note), base.html early class from sessionStorage, app.css hide list for refused controls; Board reply button reads "Post on the Board". Checked with a stubbed public answer.
- Why: the back end opened agent.zelongyin.com (public entrance) and asked for the refused controls to be hidden.
- Open: new write controls should join the app.css hide list (the guard still stops them).

## 2026-12-07 — KATS approved; Chips renamed CDB
- Did: owner approved both KATS proposals (closed in cdb); KATS01_v1/_A-D and KATS01_v2/_A-D read in (KESTREL 36 nodes). Lab tab Chips → CDB (label, heading, titles, back link; addresses unchanged). Board item cdb-kats-review closed.
- Open: owner to decide whether Dev › Board (same Board and Ideas as the lab Board button) stays.

## 2026-12-07 — Lab Overview; Dev Board tab removed
- Did: lab/index.html is Lab › Overview (first tab): neon HUD, Cryo fleet tiles with traces, CDB in progress and last steps, SOP changes (sections until change dates exist), fab logs and recipes, all read client-side from the Lab pages. Dev › Board removed; board.html forwards to Home; DEV_PAGES no longer holds it.
- Why: owner asked for both.
- Open: the overview parses other pages' markup (hooks listed in the wiki inbox note).

## 2026-12-07 — Lab Overview art
- Did: inline animated SVG on lab_overview.html: hex transmon emblem, scrolling decorative Rabi trace (labelled not a measurement), dilution-fridge chandelier column in Cryo, spinning wafer + e-beam (Fab), circuit pulse (SOP); prefers-reduced-motion stops all. Cryo shows 6 tiles (alarms, cold, rest) in half a column.
- Why: owner asked for style experiments with drawn, animated lab art.
- Open: none.

## 2026-12-07 — Home pictures and width
- Did: feed card picture is span.post-pic (--pic blurred ::before) + img; .fit (contain) when the natural ratio is under 0.85× or over 1.5× the frame; sheet picture contain. scene.css ≥700px: .c1 clip-path inset(0 c1crop) to min(--measure, 100vw-2rem), c1crop from the column; thin scrollbars.
- Why: owner: post image render problems; Home wider than other pages.
- Open: none.

## 2026-12-08 — ticket answers as a conversation
- Did: feed.js ticket(): a notice post whose house lines say "<Role> answered: <title>" is matched to board.json items; the sheet shows the ticket text and replies as chat bubbles (by role, Dec 7 22:41), composer replies via POST board/{id} route now; .pd-ticket hides other actions.
- Why: owner: make the ticket interaction look like a real conversation.
- Open: closed tickets (gone from board.json) fall back to the old note line.

## 2026-12-08 — posts as conversations
- Did: feed.js moves pd-pic/pd-h/pd-text/pd-chart/pd-src into .pd-post (the owl's first bubble, #pd-by "owl · ago"); owner bubbles get "You · ago"; remind/less are icon buttons; _feed.html styles.
- Why: owner: "same for the posts" after the ticket chat view.
- Open: none.

## 2026-12-11 — Cyber style; style preview in Settings
- Did: style-cyber.css (Triage layout + cyber layer, always dark), listed in filters.APPEARANCE, base.html regex/theme colour, app.js OWN, settings radio + tile; Settings Look: #sty-sel menu + #sty-page + iframe preview (base.html honours ?pa-look=<style> only inside a frame, never saved; app.js remember() skips frames) + Use this style. Lab overview: lx-on only when data-style=cyber; neon colours tokenised (--lx-*), glows off outside Cyber.
- Why: owner asked for the overview look as a style, an easier style picker with previews, and the overview neon only in Cyber.
- Open: none.

## 2026-12-11 — Cyber page furniture
- Did: cyber.js (base.html loads it only for style cyber; in ASSETS): HUD panel around main h1 + p.sub (emblem, clock, scan line), decorative scope trace; style-cyber.css: .cy-* rules, sections rotate --pc cyan/magenta/yellow/green, lit edges, coloured headings; card titles stay sans.
- Why: owner asked whether the overview look can apply to all pages.
- Open: pages opened while switching to Cyber get the furniture on the next load.

## 2026-12-11 — Cyber scores and emblems
- Did: style-cyber.css scores as outlined boxes by tier (magenta 8+, cyan 6-7, dim 4-5); cyber.js picks an emblem by body data-tab (radar, atom, candles, mail, calendar, gear, wafer, fridge, circuit, terminal, book, pad, transmon).
- Why: owner: scores not displaying; vary the logos per page.
- Open: none.

## 2026-12-11 — Cyber strips and colour variety
- Did: cyber.js strip(tab): bars / hours / stream / wave / none per page (STRIP map); style-cyber.css .cy-strip kinds; cards, rows, tiles rotate --pc by nth-of-type with edge + tint.
- Why: owner: no signal panel on every page; too many blue panels.
- Open: calendar rows follow their highlight colours more than the rotation.

## 2026-12-11 — Cyber colour by meaning
- Did: removed per-item --pc rotation; lists/sections rotate (.ch-list, .band-items, .ml-grp, .wk-list, ol.rows by nth-of-type); CDB .ch-row data-type colours (wafer magenta, piece yellow, chip cyan, flip/packaged green).
- Why: owner: avoid alternating colours one by one.
- Open: none.

## 2026-12-11 — Cyber integrated strip; motion switch
- Did: strip appended inside .cy-hud; research strip = id ticker; .card calmer (padding, quiet edge, muted outlet); agenda --pc cyan; html.motion-on (localStorage pa.motion, Settings Look checkbox) overrides reduced-motion rules in style-cyber.css and lab_overview.
- Why: owner: scores touching the bar, too much pink, integrate strip with title, animations not playing on their computer (likely reduced motion).
- Open: owner to confirm the switch fixes the computer.
- 2026-12-11: lab posts (.c1 .post) exempt from Cyber card background (Paper bubbles were dark text on dark).
- 2026-12-11: standalone .top padding-top .25rem → 1rem (title was inside iOS top-edge blur).

## 2026-12-12 — owl chat from any page; CDB step symbols
- Did: header .chat-top (base.html, all pages but Home) opens .pa-chat sheet (app.js): last 30 messages from GET api/active, sends via POST api/active/say, polls every 20 s while open, drafts point to Home. CDB step drawings (apps/cdb/pages/_steps.html, step_icon macro by type, families litho/dep/etch/cut/meas coloured) landed in resource commit 1671c8e.
- Why: owner asked for both.
- Open: draft cards are not drawn in the sheet; confirm them on Home.
- 2026-12-12: gdocs back: {label, href} per doc; KATS logs show ‹ CDB.

## 2026-12-12 — header chat step 2: voice, photo, drafts
- Did: tag pre-chat-sheet-2026-12-12 (rollback). Sheet: mic via listen.js (paListen.attach), photo (shrink 1568 px JPEG, sent as image), draft cards via new core/web/shell/cards.js (copy of briefing.js cards with active=true, cnote shim), errors-only drafts from the answer. In ASSETS.
- Why: owner wants the header chat to become the main way in; Home chat to be deprecated once it works.
- Open: step 3 (model switch, New, History in the sheet; one shared chat; remove the cards copy from briefing.js); keep cards.js in step with briefing.js until then.
- Owner said: keep a backup to roll back; keep the current header-button look; deprecate Home chat if this works.
- 2026-12-12: chat sheet: photos in bubbles (sent and history uploads/), mic listening style global in app.css; listen.js keeps getUserMedia open per session (second-tap fix).

## 2026-12-12 — header chat = Home chat (borrowed)
- Did: app.js borrow(): fetch index.html, adopt section#brief + its <style>s into the sheet (.pc-full), set html.pa-active + .act, load voice.js, briefing.js, listen.js (scan). All features (reactions, model pick, New, History, talk, pictures, mic, drafts, cost) verified present. Fallback: the simple sheet (cards.js). Sheet bubble CSS in app.css.
- Why: owner: reactions missing; "check all the functions chat used to have"; "couldn't we just use the code we have".
- Open: Home chat deprecation is the next step (owner's call); cards.js only serves the fallback now.
- 2026-12-12: rateRow icons + .fb-dlg pop-outs for comment and model note (Home and header chat).
- 2026-12-12: sheet owl avatar (absolute --owl, ::before on last of run); voice.js prefetch 2 ahead.
- 2026-12-12: week box screen-tall; all-day one line.
- 2026-12-12: sheet labLook() retargets scene.css .c1>section.brief.act rules (+ owl-mode .c1 vars) at .pa-chat .pc-full; roll() and pickLabel() copied from scene.js; dark shade; 92dvh.
- 2026-12-12: chat-top on Home too: moves the page's own #brief into the sheet while open, restores on close.

## 2026-12-12 — old chat retired on Home
- Did: scene.css hides .act-eye and section#brief.act on the lab (selector chosen so labLook skips it) and drops the chat shade; sheet backdrop rgba .58/.7 + blur 8px.
- Why: owner: header chat looks good; hide the old chat button; more transparent.
- Open: briefing.js still holds Home-only chat code (eye, placement); can be pruned later. cards.js serves only the fallback.
- 2026-12-12: Beamwrite sections rotate --accent under Cyber (#bw-steps>.bw-step); cyber.js skips the HUD when h1 is hidden or empty.

## 2026-12-12 — Beamwrite Cyber title and block colours
- Did: cyber.js watches h1; when a page hides it (Beamwrite write view) the panel shows the visible h2 and the page copy hides. Beamwrite's inner blocks (Aligned write etc.) take the section neon; the second block a lighter shade.
- Why: owner saw an empty title panel and grey Aligned-write edges.
- Open: owner to check on the phone.
- Owner said: "figure out a better way to render the colors".

## 2026-12-16 — Beamwrite holder pick, Now buttons, CDB tiles
- Did: fields.HOLDERS from the owner's photo of the EBPG holder list; one select sets Holder+Quadrant (kept as before, e.g. "182"+"TR"). Now button beside each time. CDB's Beamwrite/Fab notes are 5.2rem square tiles.
- Why: owner asked for easier taps and fewer entries.
- Open: CDB pages rebuild on pa-cdb's timer (or `python -m apps.cdb.run --dry`), not `make site`.

## 2026-12-16 — Mic everywhere; Beamwrite notes/holder
- Did: core/web/shell/mic.js: round mic at lower right of every private page (above CDB's + via :has(.ch-add), above the keyboard via visualViewport, hidden on Games). Dictates into the focused box at the caret with input events, so pages save as typed. No polish pass (the frame must not call a piece's route). Beamwrite notes are an auto-growing textarea; holder half row.
- Why: owner wants one voice entrance for every text box.
- Open: owner to try on iPhone; standalone app may refuse speech recognition (then Safari or keyboard mic).
