# Back end handoffs (newest last)

## 2026-11-11 · back end (Remote Control session, continued from 2026-11-09)
**Did:** briefing follow-up chat (`ae57bad`, `ccac523`); owner/agent name config and `make doctor` (`3422f76`, `f660a99`); diary (`c69e9ff`); bulletin board (`0448bd7`, `d26d1b2`); sudoers whitelist and Makefile in sync (`20bb49c`); Shtetl-Optimized through the WordPress.com API (`0238b81`); this team memory.
**Why:** the owner wanted to talk back to the briefing, a readable daily diary, a board of open items kept by agents, a forkable template, and the Aaronson blog without spoofing.
**Open:** systemd unit templating (ask-first); tier-0 clean-clone test; `settings.example.yaml`; worker brief loading role memory (touches `core/jobs/`, ask-first); MacBook SSH key, Google alerts Done, Stanford forwarding all wait on the owner.
**Owner said:** push 06:00 LA; no alert emails, push only for high priority; Haiku for reading, no embeddings; "don't write too much" for the diary; the Board is for agents to write and the owner to read; memory should live in the house and survive deleting a Claude session.

## 2026-11-11 · back end (same session, afternoon)
**Did:** the diary's material now includes the day's team handoffs (`apps/diary/collect.py handoffs`); an Ideas card on Home beside the Board (`wiki/suggestions.yaml`, `apps/board/suggestions.py`, `GET/POST /api/suggestions`), the owner's yes/no/feedback written back to the YAML; two first ideas posted (Team tab on the Wiki, weekly diary entry).
**Why:** the owner wants agents' suggestions gathered in one readable place, separate from the Board's needs-action items, and the diary to know what the agents reported.
**Did, later:** MacBook key authorized; first two diary entries rewritten at 260 words (`--max-words`, Entry cap lifted to 400); a Yes on an idea files a construction request; `core.config.scrub` keeps echoed API keys out of `runs.error` and the Markets page (one Alpha Vantage echo found and cleaned).
**Did, evening:** the four peer sessions had died with the owner's SSH terminal; resumed each in tmux on the node with Remote Control on, `agent/team/sessions.sh` repeats that after a reboot.
**Did, late:** the owner chose the bridge copies; the four tmux-resumed duplicates were exited and `sessions.sh` now only restarts the bridge; relayed the go on memory-in-rounds to construction.
**Open:** front end to style the Ideas card per look (reuses `section.board`); peers to adopt the handoff rule; worker memory integration awaits the owner's go.
**Owner said:** Board for immediate things, Ideas for suggestions with more freedom; agents keep their own memory as before.

## 2026-11-11 · back end (evening)
**Did:** architecture note `wiki/notes/architecture.md` (phone-width SVG + reading guide, `7135de6`); blog article `wiki/blog/2026-11-11-a-home-not-a-tool.md` summarising the week's high-level discussion (frameworks vs the house, utilities vs home, should agents be built this way); handed the Blog kind's layout to the wiki role.
**Why:** the owner asked for one picture of the whole system and for the discussion to be kept as a readable article in the Wiki.
**Open:** wiki role adds the `blog` kind (frontmatter title/date/author/summary, newest first) and renders it; the Board and Ideas carry nothing new from this.
**Owner said:** frameworks like Hermes are utilities, the house is the home; integrate them as doors later, never move the record out; this week is about extending what the house can do.

## 2026-11-11 evening — reminder status, chat review
- Did: explained that the 18:00 push is the daily construction reminder, not a round (no round runs until the owner taps Queue a build). Reviewed the front end's Agent chat (679556f): approved; tightened save_note to the owner's own words and tagged chat notes door=chat (cfea601).
- Why: the owner looked for a round status that did not exist; save_note is a new tool reachable from a chat that sees fetched content.
- Open: round 2 (inbox #1, #2, #4, #5, #6) waits for the owner to queue it. #5 will move the chat prompt to v4 (confirm before filing).
- Owner said: "I see the notification but didn't see where's the status."

## 2026-11-11 night — mailbox shows priority only
- Did: Mailbox page opens on the Priority section alone; mail below the threshold (7) is folded into a collapsed "Other mail (N)" like Completed. Done/Reopen still moves cards between sections and updates the counts.
- Why: owner asked "make mailbox only show high priority emails"; folding keeps the rest one tap away rather than hiding triaged mail.
- Open: nothing. The threshold lives in apps/mailbox/app.yaml priority_threshold.
- Owner said: "Can you make mailbox only show high priority emails?"

## 2026-11-11 night — mail opens in a box
- Did: tapping a mail subject opens a <dialog> with sender, time and the message text rendered lightly (paragraphs, quotes, bare links clickable); X, tapping outside or Esc closes it. The Gmail link and the inline "Message" toggle are gone; body cap raised to 20000 chars. Verified in headless Chromium (open, X, outside tap; no JS errors).
- Why: owner: the Gmail link did not redirect properly; wants the body in a pop-out, not a link. Plain text only, never the HTML (remote images, tracking pixels).
- Open: nothing.
- Owner said: "pop out as a box that renders the markdown ... closed if you tap X or outside ... Remove the link."

## 2026-11-11 night — New folds the briefing
- Did: in the Agent chat, New now also folds the morning briefing to a one-line "Morning briefing · Show" stub (localStorage brief-folded = day, per device), so the chat starts empty; Show unfolds. Clear (hide and show Board) unchanged. Checked in headless Chromium.
- Why: owner: "The new button in the home agent chat doesn't clear the briefing." The front end's New (adb606c) only archived turns.
- Open: nothing.

## 2026-11-11 night — Board star points at something
- Did: Board and Ideas items that are new or changed since this device last had the card open now carry an accent dot (board.js compares the stored pa.seen.* signature with each item's id:title:replies). The star on the pill was already correct; the board file changed 13 times today, so stars were real.
- Why: owner: the Board pill "often got a new star (no new content refreshed)"; nothing showed which item changed.
- Open: nothing. First visit on a device shows no dots.

## 2026-11-11 night — Ideas look like Board items
- Did: ideas gain an optional `title` (derived from the text when absent, like the Board); the Ideas card shows each idea as a collapsible title with the full text and note inside, while the Yes/No buttons or the verdict and Reopen stay visible outside the fold. CLAUDE.md and the yaml header mention the title. pa-api restarted.
- Why: owner: "change idea section items similar to the board items? Don't fold the status of each item".
- Open: nothing.
- Follow-up (owner): on the Ideas card, Yes/No (or the verdict) sit at the right of the title line; the feedback box, the reply and Reopen are inside the fold. A tap on Yes/No does not toggle the fold.

## 2026-11-11 night — calendar furniture, Work tab
- Did: apps/calendar (CalDAV client for iCloud, iCalendar reader, events cache, 15-minute sync, Work page) and the Work tab second after Home, private only. Today's and tomorrow's events feed the briefing context ("## Calendar"). Unit pair in ops/systemd, Makefile and sudoers lists updated; Board item asks the owner to reinstall sudoers and run make install-units. APPLE_ID / APPLE_APP_PASSWORD in .env (owner gave them in chat) and .env.example.
- Why: owner wants a Work tab (calendar now; reminders, to-dos later). iCloud checked live: six event calendars, all writable, but no events after 2024-09, so the page is empty until the owner adds events or we write some.
- Open: the timer is not enabled until the owner runs the two commands. Write access (create/change events from the chat with confirmation) is the next step and needs the owner's explicit yes (first outward action). Recurrences are expanded by the server (c:expand), verified on iCloud.
- Owner said: "make sure it stays in my Claude and on the server only and never get pushed to GitHub"; "Yes, the calendar feature is desired. Try your best."
- Follow-up: calendar accounts. apps/calendar now reads three kinds (app.yaml accounts): icloud (CalDAV), google (Calendar API via the house's Google OAuth client; needs a consent with calendar scope, apps/calendar/google_oauth.py url|finish), feed (a published .ics link such as Outlook's publish link or Google's secret address, STANFORD_ICS_URL; recurrences expanded by rrule.py). Owner says the real calendars are Exchange (Stanford) and Gmail. The Google consent URL was given to the owner; Exchange waits for a published link.
- Follow-up: Google Calendar live (consent + API enabled by the owner): 20 events from Gmail, Plassys, LINQS, holidays. Primary calendar is named "Gmail"; stale calendar rows are dropped after a clean run. Exchange: the mobile Outlook web has no Publish; owner to try the desktop layout or share the calendar to the Gmail address.

## 2026-11-11 late — calendar policy
- Did: config/calendar-policy.md (owner's ranking rules, seeded from their four points) applied by the Reader (Haiku, policy.v1 prompt, data wall, forced tool, pydantic) once per (calendar, uid, wording) and per policy version; verdicts in event_scores, copied onto events.priority/reason. Work page: Today highlighted at the top, events below low_threshold (5) folded at the bottom with their reason, and left out of the briefing. Cost recorded on the calendar run (first live pass: 15 events, $0.0004).
- Why: owner: other people's Plassys runs and nameless "xx nm" are low; Gmail Wednesday meetings low; a policy file an LLM applies on import; today's tasks at the very top.
- Open: owner may edit the policy file any time (next sync re-ranks everything). Exchange feed still waits for a link. Note: apps/briefing/chat.py has uncommitted edits from another session (drafted build requests); not mine, left alone.
- Owner said: "I'm thinking about a policy file which an LLM applies when new calendar are imported."
- Follow-up: Exchange connected. The owner published three Stanford calendars from Outlook (Work, Daily, Fab) as .ics links, stored as STANFORD_ICS_URL, _2, _3 in .env. Feeds name themselves from X-WR-CALNAME; Windows time-zone names and Outlook's "Customized Time Zone" (via its VTIMEZONE standard offset) map to IANA zones. First sync: 13 Stanford events in the window, all ranked mine (7) by rule 5; 33 events total from 6 calendars.
- Follow-up: Board replies now reach the role. Items carry `role:`; POST /api/board/{id} appends the reply to agent/team/<role>/inbox.md and posts it live to that role's session inbox socket (core/notify/sessions.py; session found by name via `claude agents --json` and roles.yaml `sessions:`; wire format from Claude Code's own help: an auth line then {"type":"user","message":{"role":"user","content":...}}). Verified by posting to this session. The owner's view: replies can be resolved quickly.
## 2026-11-11 · back end (construction round #2, built by claude -p in a worktree)
**Read first:** agent/team/README.md, roles.yaml, shared/memory.md, backend/charter.md, backend/memory.md and the last three backend handoffs (through the round's memory pack), plus construction's. Stale: the pack's "Handoff format" fence arrived empty (the runner cut it at the example's own `## ` line; fixed in core/jobs this round); backend memory still described the briefing as one paragraph and did not say which prompt versions the readers run.
**Did:** briefing is a numbered list, one item per line, prompt brief.v3 (`994fc59`); the digest reader sees the owner's last thirty votes with notes (score.v2) and mail triage the last thirty Done marks and mail votes (triage.v2), titles and senders fenced as data (`b45c9e6`); on Sundays the diary writes a week-in-review with a week section in the material, weekly_max_words 260, `--weekly` / `--daily` to force (`79f0c59`); `POST /api/brief/chat/file` and `/dismiss` plus the `briefing_chat.proposal` migration (`7509d39`, construction's change, API side here).
**Why:** requests #1, #4 and #6 of the round (the owner's chat request and two approved ideas); the round's two vote notes (outlook over past quarter, merge duplicate news) went into brief.v3 and score.v2 as standing guidance.
**Open:** look at the first live numbered briefing on the card and read aloud; the first Sunday entry is 2026-11-16; check the digest run's cost after score.v2 (the votes block is cached with the system prompt).
**Owner said:** "Can you make future briefing listed in numbered list"; yes to diary-weekly and votes-teach-reader.
- Follow-up: the owl writes calendar events (front end, 3d9a942: draft → owner taps Add/Save → POST /api/calendar/event → Google, writable calendars only, no delete). Reviewed; added event_writes (before/after JSON, login) so every outward action is on record. Round 2 deployed by the owner 23:45; calendar.timer live.

## 2026-11-12 · To-do page in the Work tab (`938cd8b`)
**Did:** `apps/todo`: the owner's list is one markdown file, `data/todo.md` (gitignored), parsed leniently (headings = lists; `- [ ]`/`- [x]`, plain lines, indents; `@date`/`@fri`/`@11/15` due, `!` flag) and edited only on the touched line (toggle/add/edit/remove; a changed line is a 409 carrying the current list). `GET/POST /api/todo`; `work-todo.html` (sub `todo` in `_worknav.html`) renders from the API with the built copy inline, "Up now" (due today, overdue, flagged) on top; the Work overview's Checklists placeholder is now the To-do card. pa-api restarted.
**Why:** the owner wants a to-do panel in the Work tab fed by a single text file they drop in once ("I don't have any data in Google tasks"). iCloud Reminders and Notes have no API: the CalDAV account shows only Apple's "Reminders ⚠️" stub list (3 placeholder items), and a shared icloud.com/reminders link returns the sign-in shell (list name "Daily", no items).
**Open:** the owner's actual file is still to be dropped at `data/todo.md` (format may need parser tweaks once seen); an owl tool to add a task from the chat (front end); due-today tasks into the briefing context; reminders later only via an iOS Shortcut posting to the API.
**Owner said:** "just trying to add a to do panel. I can drop the text file here, it's just one file for my todo list"; "see if you can retrieve the reminder link".

## 2026-11-12 · To-do: dates with times, repeats, created stamps, edit sheet; the owner's list bootstrapped
**Did:** tokens `@YYYY-MM-DDTHH:MM`, `@M/D/YY`, `@yearly`/`@every N weeks`, `(added …)` (stamped to the hour on every add); ticking a repeating dated task moves its date on; `edit()` takes structured fields and moves items between lists; the page has a tap-to-edit `<dialog>` (text, date, time, repeat, flag, list, Remove) and a "This week" strip. Wrote `data/todo.md` (mode 600) from the owner's "oak creek 备忘" note plus seven screenshots of the iCloud "Daily" list: 9 lists of my own choosing, 19 open, 118 done kept as history, dates carried over; duplicates merged (Apple arrangement ×2, the two Chase hotel credits → one open yearly).
**Why:** the owner asked for a bootstrapped list, recurring items, creation time on new items, and tap-to-edit.
**Open:** a to-do block in the briefing context (due today / overdue) beside the calendar block; an owl tool to add a task from the chat (front end); the imported done items have no dates unless the screenshot showed one.
**Owner said:** "classify them into your best decisions"; "For new items, attach the datetime (hours level fine) when created automatically"; "Make it easy for me to add/delete, mark items as complete, or edit the properties (by tapping on items)".

## 2026-11-12 · Five to-do lists; idea feedback without a verdict is kept
**Did:** regrouped `data/todo.md` in place into Research & lab, Paperwork & money, Health & home, Errands & shopping, Travel (every line kept; a copy of the nine-list version sits in the session scratchpad only). Ideas: `POST /api/suggestions/{id}` with `status: open` and a reply now notifies the posting role (`core/notify/sessions`), and board.js has a Send button / Enter on the feedback box that saves the note while the idea stays open (`43a47e4`'s sheet fix and the + add line came just before).
**Why:** owner: "make it less categories (like 4-5)"; "when you just type a comment without checking yes or no the result is not logged and will be lost".
**Open:** nothing new.
**Owner said:** as above.

## 2026-11-12 · Digest: arXiv empty on 2026-11-11, email held + hourly retry, status on the Research tab
**Did:** diagnosed the empty Research tab: arXiv's API returned 0 papers for the 11-10 19:00 → 11-11 19:00 UTC window (Veterans Day: arxiv.org/list/quant-ph/new still showed Wednesday's listing at 18:45 UTC Thursday; the 11-09 → 11-10 window had 85), the run went partial and emailed an RSS-only digest. Built `--retry` (failed sources only, 10-min arXiv wait), the held email (retry.hold_email_for, retry.until 13:00), run errors recorded before the build, `source_failures` / `fallback_picks` in core/web/build.py, the notice + "Meanwhile, yesterday's picks" band in list.html, units digest-retry.{service,timer}, Makefile and sudoers lists, Board item digest-retry-units (owner installs). Reworded runs 127/158's error to "listed nothing" so today's page reads right.
**Why:** owner: the old arxiv-digest retried and waited to send; the Research tab should show status and the old items.
**Open:** the owner must run `make install-units` + reinstall sudoers for the timer to exist; tomorrow's 06:00 run fetches both days (watermark still 11-10 19:00); the Markets remark ("also showing the news, supposed to be some today") is unclear, asked.
**Owner said:** "The research tab is not refreshing properly, the email is all rss. Probably arxiv got blocked"; "The script in arxiv-digest (old GitHub repo) have all the retry feature and it worked in the past".

## 2026-11-12 · Calendar: Plassys runs showed unfiltered
**Did:** the Stanford published-ICS endpoint started timing out / resetting at 17:35 UTC; httpx errors are not CalDAVError, so they escaped `sync()` after the Google calendars had been replaced (priority NULL) and before `apply_scores`, leaving every Google event unranked. `sync()` now records any exception per account; `store.replace()` carries priority/reason over by uid. Live run 163: 16 events, 9 set aside again (`ed3aa85`).
**Why:** owner feedback "the calendar today is not properly filtered (plassys rule)".
**Open:** the Stanford feed server is still unreachable from here (cached Stanford events stay until it answers); watch whether it recovers on its own.
**Owner said:** as above.

## 2026-11-12 · Inbox: Stanford mail forwarding confirmed; taste-distill queued for a round
**Did:** Gmail now receives Stanford mail (lists.stanford.edu, incident-services, NEMO tool notices since ~09:00 PT), so the Board item stanford-mail is removed; taste-distill carries the owner's "Adding to the build list" note. Reviewed the game manager's 2b58cde (market news on the Markets tab, a third feed kind): the Research status/fallback fields survived its context() rewrite, suite green. Committed the owner's watchlist edits from the app (config/markets.yaml).
**Why:** inbox replies from the owner.
**Open:** build taste-distill in the next round.
**Owner said:** "The Stanford email is forwarded, check"; "Adding to the build list".

## 2026-11-12 · Mail events → a "From mail" Google calendar (`e80ba39`)
**Did:** triage.v3 adds an optional `event` (MailEvent, pydantic; malformed → None, triage kept); `apps/mailbox/events.py` writes each pending event once via `apps/calendar/write.py` (by_login "mailbox", description "From mail: <subject>"), skips past dates and same-title-same-start duplicates, records all in `mail_events`, ranks with the calendar policy (rule 6 added) and rebuilds the Work pages. `write.check` accepts an optional description (only when given, so the owl's drafts are unchanged). Re-triaged today's AMO seminar mail: the Reader produced a clean event (13:00–14:00, Varian #355). Board item from-mail-calendar: the owner creates the calendar (events scope cannot).
**Why:** owner: seminar announcements in mail should land on the calendar at once, in a calendar other than the default.
**Open:** once the calendar exists the next half-hour run writes the waiting event; watch for duplicates between announcement and reminder mails (dedupe is title+start, so a reworded reminder could slip through); consider a push when a mail event lands.
**Owner said:** "when such events are in the mail box, add it to the calendar so that I'll see immediately. Consider a new calendar name in Google Calendar other than the default."

## 2026-11-12 · Mail: "Events in your mail" section; re-triage on the owner's feedback (`54e779c`)
**Did:** the Mail page lists messages with a found event and its state (waiting for the calendar / written / already there). At the owner's request re-triaged all 170 open messages with their five new votes as examples ($0.025): the voted senders rose (Entegris 5→7, AMO seminar 5→7, SystemX 4→6, LinkedIn reply 6→8, IT incident 6→8, linqsmail 6→7); qfarm stayed 6. Side effect: GuruFocus/moomoo market newsletters rose 1–2 → 5–6 because profile.md now carries the game manager's "Markets and the economy (4–7)" tier, which the mail triage also reads.
**Why:** owner: "bypass the build for this one and implement the updated filters and refresh to see if the feedback works".
**Open:** the owner cannot find "create calendar" in the Google Calendar phone app (web only); offered the direct link or an OAuth upgrade to the full calendar scope so the house creates it. Market newsletters at 5–6 in mail may want a line in profile.md or the triage prompt.
**Owner said:** "The calendar looks fine, there no any email on high priority, no amo seminar email, no option for me to add calendar".

## 2026-11-12 · Mail events live: calendar "From the agent"
**Did:** the owner created the Google calendar "From the agent" (not "From mail"); renamed in app.yaml, events.py, build.py (state text uses the configured name), policy rule 6, tests; Board item removed. First live pass wrote four events (AMO seminar, SystemX seminar, LINQS group meeting Fri 12:00, Q-FARM workshop Nov 19), ranked 6–7 by the policy, Work pages rebuilt.
**Why:** owner: "I created a new list called 'From the agent' can you pls check".
**Open:** the LINQS meeting from mail asks for a 3–5 min overview deck (the owner presents) but ranked 6; rule 4 says 9 when presenting; watch whether the Reader picks that up from the description.
**Owner said:** as above.

## 2026-11-12 · Evening push: tomorrow's earliest event
**Did:** `apps/calendar/notify.py` + `calendar_notices` table; the calendar run after `evening_push` (21:00) pushes "Tomorrow first: HH:MM title · place (calendar), then N more" (low events skipped; "nothing on your calendar" when empty), once a day. Tonight's first one goes at the 21:05 run.
**Why:** owner: "every end of the day push a notification about the earliest event the next day".
**Open:** the front end's write.apply now takes `end_date`; mail events could pass it for multi-day workshops (MailEvent has no end date yet).
**Owner said:** as above.

## 2026-11-13 · Settings: Spend and Schedules (`c451cd5`)
**Did:** `core/costs.py` (runs + briefing_chat + jobs by local day and furniture; `GET /api/costs`), `core/schedules.py` (REGISTRY of the ten schedules; pause list `config/schedules.yaml` checked at the top of every run; `set_schedule` rewrites app.yaml + the timer's OnCalendar, `pending()` compares ops/systemd with /etc/systemd/system; `GET/POST /api/schedules`), two Settings panels (table of 14 days × furniture; switches + time inputs), built in and refreshed live. Spend so far: build rounds $12.70 (2 rounds), chat $0.59, everything else cents.
**Why:** owner: a current API cost estimate per day on what; the list of recurring schedules to check, turn on/off or reconfigure (owl too → the API is there; the front end can add a chat tool).
**Open:** a time change needs `make install-units` (owner); the owl has no schedule/cost tool yet (front end's area); markets-intraday and digest-retry still show "not installed"/"timer off" until the owner installs them.
**Owner said:** "current API cost estimate that shows up in settings"; "list of recurring schedules in settings that I (and the agent owl) can check and selectively turn on or off or reconfigure".

## 2026-11-13 · back end (session pa-14): status, and Board replies reach the current session (`d41f899`)
**Did:** read the house and gave the owner the backend status. Found reply routing picked a role's session in `claude agents` order, not roles.yaml's, so replies went to the old idle backend session; `find_socket` now tries names in written order. Added pa-14 to backend and the live names of the front end ("261109 front end") and games ("261109 game and resource") sessions, whose replies reached no session at all.
**Why:** owner asked this session's name be added so Board replies reach it live.
**Open:** nothing.
**Owner said:** "keep messages short and lead with the result"; commit by path after make test && make lint; ask before ops/, .env, deletions, spend over $1.

## 2026-11-14 · back end (session pa-14): Active agent (beta) (`08430fb`)
**Did:** `apps/active`: the owl notices new or changed items (mail, events, starting soon, to-dos due, digest picks, big watchlist moves, the briefing; key + fingerprint each, `active_seen`), explores each batch in steps (prompt `think.v1`, Opus 5.5 low effort, JSON out + pydantic + guards: 35 words, no topic twice without `changed`, word overlap, refs on the page), at most 5 pieces per batch. Loop = a thread in pa-api, idle while kv `active.enabled` is off. Owner messages: an acknowledgement gets 👍 with no model call (unless the owl just offered more); others go to the Agent chat's engine with this chat as the conversation and the pieces' sources in `<pieces>`. Home: the card moves onto the lab as glass bubbles, Refresh archives; Settings → Agent (beta) switch + lab notebook; Spend counts it. Dev note with the owner's brief verbatim. Trial on a DB copy: 4 good pieces then done; ~2.6¢ first step, ~1¢ cached; reply 4.6¢; total trial spend $0.26.
**Why:** the owner's "Active agent mode" brief (wiki/notes/active-agent.md).
**Open:** owner switches it on and judges; model choice (Opus 5.5 vs Sonnet/Haiku) is theirs (Board `active-agent-try`); Idea `owl-reactions` (👍/👎 on pieces as feedback); mail-vs-"From the agent" calendar duplicates; the loop could move to its own unit later (ops/, owner's go). Build round #3 failed 2026-11-14 02:19 (nominal $10.13 under the login): construction's.
**Owner said:** "Make this mode possible to roll back without influencing the current states of the agent"; "capped at 5 pieces per update"; "Allow the agent to STOP RESPONDING on very brief no-follow up user messages"; "save it somewhere in the dev pages".

## 2026-11-14 · back end (session pa-14): Opus vs Sonnet trial for the active owl (`e196af5`)
**Did:** `apps/active/compare.py`: while `compare:` runs, each look goes to both models with the same prompt in parallel; one speaks (alternating by batch of news), the other's answer is judged by the same guards before the live piece is written, and kept as kind `shadow` with `pair_id`; the live row keeps the page (`prompt`). New columns via MIGRATIONS (`said`, `pair_id`, `prompt`). Trial budget $3 counts all active spend from the start, one push at 80% (kv `active.compare.warned`), stop at 100% for pieces and answers; daily thinking cap $1.00 during the trial. `GET /api/active/compare`; Settings → Agent "Opus vs Sonnet" side-by-side. The loop now builds one client per model and setting (an app.yaml change takes effect without a restart). Tests pin app.yaml without its dated trial. pa-api restarted; trial live, $0 spent.
**Why:** owner: "an opus + sonnet comparison makes sense, can use 3 days and see if that matters"; "let me know if total spends approach $3 and I'll add more".
**Open:** the day-1 check (Sat 19:00) and the write-up (Tue 08:30) are scheduled into this session. First pair on a copy: same piece from both (Opus 2.6¢, Sonnet 1.3¢), but Opus added "your calendar looks clear then", beyond its page; prompt kept fixed for the trial. Weekend data will be light.
**Owner said:** "Yes proceed"; Sonnet recommended by me, Haiku ruled out.


## 2026-11-14 · back end (session pa-14): preview of the test outputs in the live chat (`03a84dc`)
**Did:** posted the 08:10 trial's conversation (house label, 4 pieces, a 👍'd "ok sounds good", the solid-neon question and answer) into the live active chat as model `preview`; previews are shown but left out of the owl's thread context, near-duplicate check and piece count. pa-api restarted.
**Why:** owner: "put your last test outputs onto the app so I'll see how it looks".
**Open:** the owner clears it with Refresh; the trial is unaffected (spend $0, 0 pieces).
**Owner said:** as above.

## 2026-11-14 · back end (session pa-14): Opus shown by default, both histories kept, push at the trial's end (`e67f232`, `4347ccf`)
**Did:** `compare.speaker: claude-opus-5-5` (shown in the chat); Sonnet answers every look as `shadow` and every follow-up as `reply_shadow` (background thread, own DB connection, actions only noted), so both models' histories are complete in active_calls; follow-ups answered by Opus during and after the trial (`compare.reply_arms`; checked on a copy: 9¢ for the day's first question, within the chat's 1,200 tokens). Trial reply cap $0.60/day. `compare.ended()` pushes once when the period is over and posts a line in the Home chat; the $2.40 warning posts there too. Deleted my scheduled Tue 08:30 auto-review (the owner will prompt); the Sat 19:00 health check stays. Board: merged the two template items, added `push-off` (no device subscribed to Web Push).
**Why:** owner: "Keep both models' chat history in database. Send me a push when the two-model experiment period ends, so I can prompt you to review. For now display the opus result by default so I'll feel."
**Open:** owner turns notifications on (Work → Mail); the review when the owner asks after Tue 06:30.
**Owner said:** as above.


## 2026-11-14 · back end (session pa-14): the 04:01 AttributeError (`1926924`)
**Did:** diagnosed the owner's "the model could not be reached: AttributeError": the message hit the old pa-api process during my restart; it lazily imported the new reply.py against its old compare.py (no reply_arms). The owl's reply module now loads with the loop at start; non-API errors are worded as house errors and their traceback goes to the journal. Replayed the message on a copy: fine.
**Why:** owner asked what the error was.
**Open:** restarts can still drop a message sent in the second the API is down (the page keeps the text to resend).
**Owner said:** "What's this error".

## 2026-11-14 · back end (session pa-14): feelings, readable bubbles, show/hide (`661e9d8`)
**Did:** closing messages get a fitting emoji with no model call (`reply.feeling`); the model may prefix `[react: X]` from a wide palette and react and/or answer (`split_reaction`, malformed markers dropped). Active-mode bubbles and composer near-opaque (93–95%) and rounded in every style (`section.brief.act` outranks Pixel-tech's square rules). A top-right button on the lab hides/shows the chat (localStorage `pa.active.hidden`, applied before paint; a dot when a piece arrives while hidden). Live check: the owner's "Ok sounds interesting" → Opus 👍 (8.7¢, the day's first chat turn) and Sonnet's shadow 👍 kept.
**Why:** owner: more emotions to respond with; chat more opaque with rounded corners; a top-right icon to hide or show the chat.
**Open:** nothing new.
**Owner said:** as above.

## 2026-11-14 · back end (session pa-14): ratings, memory doc, 8 a day, past chats (`c5beda7`)
**Did:** tap an owl message → 👍/👎, comment, Share (`active_feedback`, `POST /api/active/feedback`); the latest 10 go into each look. The owl's memory doc (`active_memory`, Settings → Agent "The owl's memory", `GET/POST/DELETE /api/active/memory`), written from the chat by `[remember:]`/`[forget:]` markers in the answer (no extra call), each change posted as a house line. Prompt think.v2 (memory + ratings + "Today: N of at most 8") for both trial models. Limits 8/day, 3/batch, 45-min gap between spoken batches unless urgent (rank ≥80), closed batches mark all items seen (the morning's long-tail cascade of 7 batches came from leftovers being re-offered). History opens past chats in the chat view, read-only, with Share (share sheet or clipboard). Plan for compression (ratings → rules → skills, distilling step) written in the Dev note for discussion.
**Why:** owner's five-point message: feedback with comments, chat-editable preferences ("this should be a quick operation"), no repeated topics, "8 throughout the whole day", past conversations in the chat UI to share.
**Open:** the owner's answers on the distilling plan (trigger, approval, skill cut); morning data: 11 pieces from 15 looks ($0.50 with both models); two repeated the preview (invisible to the owl by design). API credit $2.32: owner to top up.
**Owner said:** "Something like 8 throughout the whole day might be fine. How much would that cost?"; "they should be extract as long term memories or skills eventually"; "This should be a quick operation so wouldn't cost much right?".

## 2026-11-14 · back end (session pa-14): automatic, versioned memory updates (`06ef1c5`)
**Did:** ratings moved to append-only `active_ratings` (nothing the owner gives is ever overwritten); `active_memory` became versioned (kind rule/skill/summary, run_id, retired_by; MIGRATIONS); `distill.py` + prompt distill.v1: at 15 waiting ratings one call (Opus 5.5, medium) proposes summary/rule/skill edits as JSON, checked and applied as new versions, inputs recorded in `active_distill_inputs`, a small system line posted; `undo` (newest first) restores the previous versions and returns its ratings to the pile; removed rules can be restored. Think prompt v3: summary + rules always, skills only for the kinds on the page. House messages render as `li.note`. Settings → Agent memory panel shows all of it with Restore/Undo. Real check on a DB copy: 11 rated messages → 3 rules, 4 skills, a summary, 3.6¢.
**Why:** owner: "Each time - the memory updates is supposed to be automatic"; "Take effects automatically … with system lines, no message bubbles, very small font"; "The only things that must not be overwritten is the feedback data itself"; skills per kind, "a short global memory for the agent".
**Open:** the first live update after 15 ratings; the DB has no off-droplet backup (Board backup-house); told the front end about `li.note`.
**Owner said:** as above, plus "Can you confirm if the memory files changes are recorded so that we can roll back?"

## 2026-11-14 · back end (session pa-14): trimmed context, traces, test calls (`85acc7c`, `cdac67f`)
**Did:** looks: covered topics by title only, thread 5 lines × 140 chars (one-item page 1,932 → 1,110 tokens). Questions: no day's material; today's briefing + compact taste file + memory + shorter `<pieces>` + 8 messages, cache mark at the end (8.4k tokens per call, from ~27k); same calendar question Opus 10¢ → 8.2¢ → 5.9¢, Sonnet ~5¢ → 2.9¢. Every call keeps `prompt`, `answer`, `thought` (MIGRATIONS); chat.py returns `Reply.thought` (told construction). Settings → Lab notebook opens any call's trace. `run.py --test-look` / `--test-ask`: real calls as kind `test`, nothing posted or counted. Ran three test calls (27¢ in all). Dev page with before/after.
**Why:** owner: "Why is the active agent costing much? … the full reasoning trace"; "Yes implement the changes … do a test message … a page logging this edit … before and after".
**Open:** my earlier estimate (25–30¢/day in the trial) was too low: measured basis gives ~55¢/day in the trial, ~37¢ Opus alone, ~18¢ Sonnet alone; further levers: Sonnet for questions, spacing quiet looks, shorter look instructions. The test look found Anthropic's auto-reload paused after a failed $12.92 payment (owner to fix). Urgent items are not raised once the day's 8 are used: ask the owner.
**Owner said:** "what is the effort level of the opus model used?" (looks low, questions medium, memory updates medium).

## 2026-11-14 · back end (session pa-14): newsletter links by sender (`c90f1f9`)
**Did:** `newsletter_kinds` (sender → news | markets | research | off) in apps/mailbox/app.yaml; export stamps the kind, `restamp` re-files earlier links each run, `off` exports nothing; `tab_of` now honours a newsletter item's kind (before, every newsletter link went to News regardless). GuruFocus and Moomoo → markets; 51 links re-filed; News now free of them. Told games and front end.
**Why:** the games session (after its News clean-up for the owner, f9f50b3): GuruFocus was still 7 items a day on News with no per-sender setting.
**Open:** CVS ExtraCare, AAA, IBM Talent Acquisition, DigitalOcean newsletters still export to News; the owner may set them off.
**Owner said:** (via the games session) a cleaner News tab.

## 2026-11-14 · back end (session pa-14): a helper so agents can install units, never as root (`00ec756`)
**Did:** `ops/deploy/pa-units` (Python, stdlib, root via sudo): reads ops/systemd cards with O_NOFOLLOW (owner-owned regular files), validates against an allowlist (User=zelong required; no +/! exec prefixes, no StandardOutput=file:, no Bind/Root/capabilities/groups, Wants only network targets or house units, WantedBy only timers/multi-user/default, names must not shadow non-house units; one refusal stops the run), writes atomically, daemon-reload, starts new timers / re-arms changed ones, keeps a root-owned manifest (/etc/pa-units.list) and log. `--init` (owner, once) approves current cards; `--check` dry-runs as zelong (verified: all current cards pass; init would add digest-retry and switch on both waiting timers). New `sudoers-pa` (visudo parsed OK): bare helper + restarts/runs/logs, the old cp/enable lines removed. `make install-units` calls it; Settings schedule changes apply at once via `schedules.apply_units`. 15 tests. Board: `units-helper` replaces `new-timers`.
**Why:** owner: "I got request to run this command on the ssh frequently. Should we make agents able to run these command?" → "Yes can you prepare the instructions". The old rule matched the exact enable line, which every new timer broke; and it let an agent cp any unit, root included.
**Open:** the owner runs the three commands; until then digest-retry and markets-intraday stay off.
**Owner said:** as above; understood the limit as "can't be run as root, so critical commands are disallowed without the user".

## 2026-11-14 19:00 · back end (session pa-14): trial day-1 health check
**Did:** checked `/api/active/compare` and active_calls: no errors, invalid answers or repeats; all shadows paired; same decision in 12 of 15 look pairs; $1.17 of $3 spent; nothing to fix. Logged in the Dev note.
**Why:** the check scheduled for the end of the trial's first day.
**Open:** a batch closed by the daily cap drops its items for good (the failed Anthropic payment mail was never raised): part of the owner's open question on urgent items and the cap.
**Owner said:** (nothing new)

## 2026-11-14 evening · back end ("261114 back end 2"): three Board replies, inbox
**Did:** Notifications switch moved from the Mail page to Settings → Notifications (on/off, a test, the device count); Board `push-off` and `units-helper` closed (helper verified: root-owned, rule allows only the bare command, both timers scheduled, the phone subscribed); `markets-taste` command now `nano profile.md` ($EDITOR unset). Inbox cleared but the architect's step-1 task; the owl-reactions idea now asks for 👎 reasons.
**Why:** the owner's Board replies, relayed by the front end after they had gone to the retired session.
**Open:** furniture plan step 1 (the architect's task, owner's go): asked the owner when to start.
**Owner said:** "Done and passed." "Done. Add turn on notification to settings, not mail."


## 2026-11-14 · back end (construction round #4, the restart of #3)
**Read first:** `shared/memory.md`, `backend/memory.md` and the last three handoffs; `agent/CONSTITUTION.md`; `apps/calendar/module.md`; the Board and the Ideas card. Nothing stale, except two things: the Ideas item `owl-reactions` was answered yes on 2026-11-14 and still sat on the card (taken off; the Yes had already filed it as its own request), and `push-off` on the Board still read as the owner's move after they replied "Done" (rewritten as front end's: move the switch to Settings).
**Did:** Request #13, the approved idea `calendar-standard-recurrence`: `apps/calendar/rrule.py` hands the rule itself to python-dateutil (`>=2.9,<3`, pinned on the 2.9 line) and keeps the house's reader, window, EXDATE and RECURRENCE-ID handling (`493ed29`). FREQ, INTERVAL, COUNT, UNTIL, WKST, BYDAY with ordinals, BYMONTH, BYMONTHDAY, BYYEARDAY, BYWEEKNO, BYHOUR/MINUTE/SECOND and BYSETPOS; an all-day series still runs on dates and a timed one on aware datetimes; an unreadable rule still falls back to the first occurrence instead of breaking the sync. Tests: the third Sunday of every month as Exchange writes it (BYDAY=SU;BYSETPOS=3) now lands on three Sundays, not thirteen; the last weekday of the month with COUNT; the fallback. Request #12's answer and the CHAT.md write-up (`baca4af`) — the chat.py half is in construction's log. `make test` failed on arrival for a reason that was not mine: the event box of `cd66154` joins `mail` and `items`, neither declared in `apps/calendar/module.md`, so the furniture check counted two new debts; declared both and said in the prose what they are for (`324ad64`). `test_live_board_file_parses` now also checks the Ideas file, repeated keys in both, and the under-ten rule.
**Why:** The round's two requests, plus a red `make test` on main that would have made any round undeployable.
**Open:** `make site` could not run here (it writes under `data/`, off limits in a worktree), so the Board and Ideas cards refresh when the round is deployed. The fourteen votes with notes in this round's brief are nine standing mail-priority rules (personal follow-ups ≥7, linqsmail and LINQS digests, Stanford IT incidents, seminars in related fields, QFarm events, famous speakers ≥8, Stanford souvenirs 7+, AP grad students); they reach triage today only through the rolling window of thirty, so they are exactly the material for `taste-distill` — I did not hand-edit `profile.md`, because a held-out replay before approval is the owner's own rule for that step.
**Owner said:** nothing new in this round beyond the two requests; the vote notes are quoted in the Open line above.

## 2026-11-14 night · back end ("261114 back end 2"): round #4's deploy conflict; furniture step 1 (`9f6069b`)
**Did:** Round #4's deploy (409) stopped on a rebase conflict in apps/board/tests/test_board.py (main had a new test at the file's end; the round only added a blank line). Replayed it on main in a scratch worktree, kept both sides, union-merged agent/team/backend/log.md and kept main's wiki/board.yaml (as the deploy's own resolver does), 265 tests green, moved build/4 onto the result and ran repo_change.deploy: done, API restarted, python-dateutil synced. Told construction that request #15 (owl-reactions) is already built. Then step 1: core/runs.py, core.items insert_item/set_extra/save_scores, core/llm/usage.py, core/profile.py; six pieces switched; 10 debt entries removed (39 → 29); 268 tests; calendar and mail ran live on it.
**Why:** owner: "There's a deploy problem with conflicts in git … Can you resolve it?"; "On the furniture - yes start now."
**Open:** the notes writes (chat, owl) and the owl's re-exports after the trial; build/3 and build/2-orig branches are left from earlier rounds (not removed).
**Owner said:** as above.


## 2026-11-16 00:30 · back end ("261114 back end 2"): the owner's mail rules
**Did:** Temporary mail rules, on the shape agreed with construction. `apps/mailbox/rules.py` and the table `mail_rules` (the mailbox owns it): words, a priority 0-10 (or high 8, normal 5, low 2), a last day (local, inclusive, a week when empty, a year at most), push, the owner's note, source app|owl, soft delete. triage.v4 reads the rules in force in `<rules>`, as the owner's words, outside `<data>`. After triage `rules.stamp` gives matched mail the rule's priority (the highest when several match) and marks `mail.rules`/`rule_push`; the alert pushes those once even below 8, and even when the Reader failed (that mail keeps no priority, so it is read again). Routes GET/POST/DELETE `/api/mail/rules` live in `apps/mailbox/routes.py`; `core/web/api.py` now mounts any piece's `routes.py` without naming it (step 5 begun), with `conn`/`owner_login` from `core/web/deps.py` and `tests/test_piece_routes.py` checking every piece route refuses anyone but the owner. The Mail page has "Your rules for now" (list, remove, add form), checked in a browser with a mocked API. Also fixed my owl test that failed from midnight to 9:30 (`store.finish` stamps the real clock). 280 tests, debt 29.
**Why:** the owner's request, relayed by the retired back-end session on 2026-11-15: rules the owl can set, with pushes. Construction built the chat side (6486bc2).
**Open:** the owl (apps/active/reply.py) gets the rule cards only with construction's one line, which waits on the owner (trial until Tue 06:30). The optional calendar effect is not built. Rules apply to mail that arrives while they are in force, not to mail already in.
**Owner said:** (relayed) temporary priority rules the owl can set, with push notifications.

## 2026-11-16 00:20 · back end ("261114 back end 2"): the architect's two route suggestions
**Did:** `core/web/api.py:include_piece` mounts each piece's router with `dependencies=[Depends(owner_login)]`, so a piece that forgets the check is still closed (tested with a forgetful router). `tests/test_piece_routes.py` now also walks `app.routes` in order through `route.matches` and fails when a frame route fully matches a piece path first (checked against a planted `GET /api/mail/{item_id}`). 283 tests, debt 29; pa-api restarted.
**Why:** the architect's answer on routes (e68715f, module files declare `routes:`) came with these two suggestions for step 5.
**Open:** (nothing new)
**Owner said:** (nothing new)

## 2026-11-16 00:30 · back end ("261114 back end 2"): mail rules in the owl, checked
**Did:** Read construction's f2b9773 (the owl's say, test_ask and the kept-aside reply get the mail-rule tools; the page already renders the card on both paths). One gap for the trial review: the kept-aside model's "would also have drafted" note left out mail rules; added, with a test. Logged the mid-trial change in the owl's Dev note (both arms, ~555 tokens more per question call). 285 tests; pa-api restarted.
**Why:** construction's notice; the owner said go now for mail rules in the owl, mid-trial ("Now - I need to test tmrw").
**Open:** the owner tests rules with the owl on Mon 11-16; the trial review on Tue should treat questions before and after 00:17 11-16 separately.
**Owner said:** (relayed) "Now - I need to test tmrw".

## 2026-11-16 00:40 · back end ("261114 back end 2"): construction's owl and mail changes, checked
**Did:** Read construction's 9385cf7 (owl drafts kept with the answer until tapped; POST /api/active/drafts/{id}/{kind} in apps/active/routes.py) and 7d9744c (mail every 5 minutes): both fine; 287 tests; the timer runs at :x0/:x5. Checked the Stanford claim: 44 messages to @stanford.edu since 11-12. Memory: Stanford forwarding works; the 5-minute mail check; answer a Board item's replies before removing it.
**Why:** construction's notice of the owner's requests of 11-16; a back-end session removed the stanford-mail item on 11-12 with the owner's reply unanswered.
**Open:** (nothing new)
**Owner said:** (relayed) "The Stanford email is forwarded, check".

## 2026-11-16 01:00 · back end ("261114 back end 2"): construction's feedback receipts and the time zone, read
**Did:** Read de2ef56 (tz auto through /etc/localtime, resolving to America/Los_Angeles here; local send times for the triage; prompt v5 keeps the owner's `<rules>` and adds `<event_examples>`) and 8ca74d1 (feedback receipts through `core.feedback_uses.used`). No change needed; 287+ tests green. Folded both into memory (and pruned the Phase 1 line).
**Why:** construction's notice: they now also keep the feedback piece and asked that the receipts stay when the readers change.
**Open:** the Ideas item feedback-closed-kept (keep closed Board items and their replies) is mine if the owner says yes.
**Owner said:** (nothing new)
## 2026-11-16 · back end (construction round #5) — signals, house history, taste with receipts
**Read first:** shared memory, backend/architect/construction/frontend/wiki memory and last handoffs (in the brief), `wiki/notes/module-standard.md` (Signals, the plan), `apps/debt.yaml`. Nothing stale for this work; the standard's "step 2 waits on the owner's yes" is now done.
**Did:** (1) b54f54b, request #18: `core/signals.py` (kinds event.found, links.found, page.written; send with key, origin, hop cap 3; deliver at once and at each receiver's run; per-arrow daily cap and off switch, kv `signals.off.<kind>.<piece>`), tables `signals` and `signal_outcomes`, Settings → Signals (GET /api/signals, POST /api/signals/arrow). The calendar decides on mail events (`apps/calendar/signals.py`, moved from `apps/mailbox/events.py`, which now sends and copies the outcome into `mail_events`); the digest files newsletter links (`apps/digest/signals.py`); the wiki rebuilds on the diary's `page.written`. Furniture check: sends and `HANDLERS` must match `emits`/`listens` and known kinds. Debt 29 → 27. (2) 7420eee, request #17: `core/history.py` + Dev, Changes (every commit on main in plain words with its role; Undo = a new reverse commit, offered only when `git merge-tree` says it is clean and no session holds the files; GET /api/history, POST /api/history/undo/{sha}). (3) e8d6fe6, request #16: `apps/taste` (new piece, beta, no clock): votes since the last approved file, every 5th held out; a tool-less Sonnet call proposes lines naming their votes and dated for-now lines; the held-out votes are scored under both files; Approve/Dismiss on Dev, Feedback, Taste; `core.profile.readable` hides receipts and expired lines from the digest and mail Readers. 310 tests.
**Why:** the owner's three approved Ideas: signals-round, house-history, distill-with-receipts.
**Open:** after deploy, restart pa-api (new routes). Watch the first mail event after deploy reach the calendar by signal (Settings → Signals shows the counts). The Undo on Dev, Changes acts on the live main: try it first on a harmless change. Taste: no compression yet and no run-cost cap enforcement beyond the small replay (replay_max 12); a clock needs the owner's go. The calendar still imports mailbox (step 3), and `core/web/api.py` imports `_rebuild`/`_restart_api` from repo_change for the history undo.
**Owner said:** (the three approved ideas, quoted in the round's brief).

## 2026-11-16 01:45 · back end ("261114 back end 2"): round #5's Deploy failed halfway; fixed and finished
**Did:** The owner's Deploy of round #5 (01:29, twice) fast-forwarded main, then died in `_sync` (`FileNotFoundError: 'uv'`: pa-api's PATH has no ~/.local/bin), so the round stayed "ready", the site and the API were not refreshed, and the page showed Safari's "The string did not match the expected pattern" for the plain-text 500. Finished it from a terminal (repo_change.deploy: done, deps synced, worktree and build/5 removed, site rebuilt), set the record's undo range to main before the merge (8cda7b6..740a5eb; it had read 740a5eb..740a5eb), restarted pa-api. Fix: `_sync` runs uv from $UV (set by `uv run`), the PATH or ~/.local/bin, and a uv that cannot run is a False, not a crash; the API answers any unexpected error in JSON with the reason. 313 tests.
**Why:** owner: "A deploy problem string did not match expected pattern".
**Open:** round #5 touched only pyproject's test paths, yet any pyproject change counts as a dependency change and syncs; harmless now.
**Owner said:** as above.

## 2026-11-16 02:00 · back end ("261114 back end 2"): construction's deploy-order fix, read
**Did:** Read b0d4587 (a round is recorded the moment main moves; sync, cleanup and rebuild report into `problems` instead of raising; a second tap is refused; undo ignores unrelated dirty files) and 5482a45 (taste distiller receipts). My uv_bin and the JSON error answer are kept; pa-api reloaded at 01:39; 316 tests, lint clean.
**Why:** construction's notice.
**Open:** (nothing new)
**Owner said:** (nothing new)

## 2026-11-16 02:10 · back end ("261114 back end 2"): the owl's briefing and No cap today, read; the architect's module fields
**Did:** Read construction's 73a6080 in my owl (briefing by signal as model `briefing`; No cap today lifts the dollar caps and the trial's $3 stop until midnight, the 8 pieces stay): fine, 320 tests. Logged it for the trial review in the owl's Dev note, with the spend ($2.26 of $3; $0.63 of it 11 overnight questions). Noted the architect's new module fields (`goal.does`, `flow:`) and the calendar's event-verdict debt for step 5.
**Why:** construction's and the architect's notices.
**Open:** the trial's $2.40 push is near; with No cap today the $3 stop does not hold today. The event-verdict route moves to apps/calendar/routes.py when step 5 reaches the calendar.
**Owner said:** (relayed) the briefing in the owl's chat; no cap today.

## 2026-11-17 · construction (build round #6), touching back-end paths
**Did:** calendar writes from the page and a 👎 that removes an agent event with Undo (`apps/calendar/routes.py`, `write.remove_contained/restore`, event_writes gets 'restore' rows); mailbox `rules.change` + `PUT /api/mail/rules/{id}`; triage event examples carry the event date; board `keep_closed` (`wiki/board-closed.yaml`, gitignored); `core/signals.py` kind `round.update` + `FRAME_SENDS`; `push_log` table (frame) written by `push.send`, `GET /api/push/log`.
**Why:** construction round #6, requests #19–#28.
**Open:** none for the back end; `push_log` starts empty at deploy. Memory read: shared only (the brief did not carry backend memory).
**Owner said:** see the construction log.

## 2026-11-17 16:40 · back end ("261114 back end 2"): round #6 reviewed; the architect's fence added to it before deploy
**Did:** Reviewed round #6 for my pieces (calendar writes and 👎 removal with Undo, rule edits, push log, closed Board items, the round.update sender): sound, 327 tests, no new debt, main unmoved. The architect found that a failed round's error text, which may quote the builder, went into both chats as the chat's own line. Fixed on build/6: `core.signals.round_said` is the one wording (a failure says only "failed; see Feedback, Construction"), and both chats hand house lines and the briefing to their model as data (`core/llm/turns.py`), with one regression test per chat (`only_as_data`, checked to fail without the fence). The stand-in chat reads the owner's words as the last text block. Also answered the owner's markets-taste reply (kept as drafted) and checked #27: the intraday timer ran 40 times today, all ok.
**Why:** owner: "Check new rounds of build"; the architect's review of round #6; construction asked me to finish it alone in the worktree.
**Open:** the owner deploys round #6; then close markets-taste into the closed list.
**Owner said:** "Check new rounds of build"; on markets-taste: "Let's just proceed with the agents recommendation - I'll vote afterwards".

## 2026-11-17 17:05 · back end ("261114 back end 2"): round #6 deployed; Board tidied
**Did:** The owner deployed round #6 at 16:55 (8d0fbc3..25603b4, API restarted, no problems recorded; 332 tests on main). Closed markets-taste: it is in wiki/board-closed.yaml with its three replies. Rewrote active-agent-try for the owner: the trial ended Tue 06:30 (the owl said so and pushed), $3.04 spent, a few cents past $3 since the stop is checked before each call; the review waits for the owner to ask.
**Why:** the round's deploy, and the open items from my round #6 review.
**Open:** the trial review, when the owner asks.
**Owner said:** (nothing new)

## 2026-11-17 17:15 · back end ("261114 back end 2"): the trial's numbers, for the owner
**Did:** Answered which model speaks (the owl: Opus alone since 06:30; the Agent chat under the briefing: Sonnet, its own setting) and summed up the trial from compare.summary and the pairs (logged in the owl's Dev note). No model calls.
**Why:** owner: "Is opus the only default chat model now? How's the comparison tell us so far?"
**Open:** the owner picks the owl's model; a near-term calendar item (a call an hour away) that Opus left unsaid could count as urgent.
**Owner said:** as above.

## 2026-11-17 18:00 · back end ("261114 back end 2"): the owl trial report
**Did:** Wrote "Owl trial report: Opus 5.5 against Sonnet 5.5" (wiki/notes/owl-trial-report.md, Dev → Notes): how the trial ran, who decided what and why (the owner's words quoted), side-by-side messages and answers with times and costs, the numbers, and the recommendation; private names left out. Corrected my earlier claim that Sonnet repeats itself: as the shadow it never saw its own messages, so IonQ was new to it each time; the report reads it as weighing, not repeating. The Board item points at the report.
**Why:** owner: "summarize this ... and put it up as a report ... so that we know how the decisions are made and why. Prioritize concrete examples/comparison".
**Open:** the owner picks the owl's model; the near-term-calendar-is-urgent rule waits for their yes.
**Owner said:** as above.

## 2026-11-18 14:50 · back end ("261114 back end 2"): Notes newest first with pins; the Ideas card follows the rounds
**Did:** Dev, Notes lists pinned notes first, then newest first by each note's first commit (uncommitted ones by file time), with "Written … · updated …" on each row and a pin button (POST /api/wiki/notes/{slug}/pin in apps/wiki/routes.py; pins in kv `wiki.pinned_notes`; the pages rebuild in the background). The Ideas card now says under each yes what became of it, from the inbox and the rounds (waiting, building, built and waiting for Deploy, deployed on …), and folds deployed, closed and declined ideas into Done; the Ideas routes moved from core/web/api.py into apps/board/routes.py (board count 6 → 4). Removed my answered owl-reactions idea. 340 tests; checked both pages on a phone-sized browser; pa-api restarted.
**Why:** owner: "Make the notes sorted in time order, new first (give a pinned option that appears first)"; "The board idea section is not properly updated after the build round."
**Open:** construction's three built ideas sit under Done; they may remove them from wiki/suggestions.yaml.
**Owner said:** as above.

## 2026-11-20 10:40 · back end ("261114 back end 2"): the owl now leaves a trace of what it did
**Did:** `apps/active/reply.done_lines`: after an answer, a house line for each thing it did at once (a note or picture saved, with its note number and words; a change of look; a new or default welcome line), like note_event for calendar writes, so the next answer sees it (as fenced data). Test: save, welcome and look leave lines, and the next question's context carries the note number inside <data>. 341 tests; pa-api restarted.
**Why:** the architect's report: on 11-20 at 10:04 the owl saved notes 3 and 4 and at 10:05 told the owner no save had gone through (active_calls 183).
**Open:** the Agent chat (apps/briefing/chat.ask, construction's) saves notes the same way without a line; told construction.
**Owner said:** (nothing new)

## 2026-11-22 · construction (build round #7), touching back-end paths
**Did:** `ccc32ec` Calendar page form gets Last day (end_date, filled on Edit from the event's last day); the owl may draft several events in one answer (draft kinds event_draft_2 … in apps/active/store.py; reply.py uses `bchat.event_drafts`); the write tests pin their day. `1b2cf9e` "this is cleared": table `active_cleared`, route POST /api/active/cleared, a Cleared button in the message's rating row, `[cleared:]`/`[uncleared:]` in the chat, a `cleared` outcome in think.judge, a <cleared> block in the look's data. `060e8bc` times and Today/Yesterday lines in both chats. Slack report in wiki/notes/slack.md; Board `slack-which-workspace`.
**Why:** requests #29, #30, #31, #34.
**Open:** after deploy, restart pa-api (new route, schema table). The owner's own check of #30 on the phone: tap an unprompted message → ✓ Cleared. Clearing matches by topic key or close words, so an alert worded differently under a new key may still be raised; the prompt asks the model to reuse the key. Memory read: shared + backend (brief); "After the trial" line was stale and is replaced.
**Owner said:** "Allow events start and end date at different dates. Allow the owl to do multiple steps (like create two calendar events)"; the cleared summary in request #30.

## 2026-11-23 00:20 · back end ("261114 back end 2"): reminders the owl can book
**Did:** `apps/active/reminders.py` and table `active_reminders` (the owl owns it): book (local time, future, within a year, text ≤ 200, at most 50 waiting), remove (kept on record), and `send_due`, called on every wake of the owl's loop (30 s), mode on or off, quiet hours included: claimed first so it goes once, then a push "⏰ Reminder" and a house line in the owl's chat (a late one says when it was due; a failed push still leaves the line). Routes GET/POST/DELETE /api/active/reminders (POST and DELETE leave a house line so the next answer knows). Settings, Notifications lists the ones waiting with Remove. 355 tests; pa-api restarted.
**Why:** owner: "Owl able to book a notification at certain time".
**Open:** the chat tool and card (set_reminder, list, remove) are construction's, in apps/briefing/chat.py and briefing.js; contract sent. No live push was sent to test it, to spare the owner's phone.
**Owner said:** as above.

## 2026-11-23 · back end ("261114 back end 2"): reminders complete end to end
**Did:** Checked construction's defbbe0 (set_reminder with a local time or in_minutes, list_reminders, remove_reminder in both chats; the card Saves to /api/active/reminders): 358 tests, no new debt, the new chat route is owner-only.
**Why:** the owner's ask of 11-23, now usable from either chat.
**Open:** the first real reminder is the live test of the push.
**Owner said:** (nothing new)

## 2026-11-24 · back end ("261114 back end 2"): five voices for the owl, picked in Settings
**Did:** Rewrote six real owl messages in four voices with Opus (two tries; the first came out too close to the voice as built), 11¢ recorded in active_calls as kind test; the side-by-side is the Dev note "The owl's voices". Made them live: app.yaml `voices` (plain, texting, assistant, wry, owl, each with a sample), the pick in kv `active.voice`, prompt think.v4 adds a voice rule, answers get the same line (`reply.voice_note`); GET /api/active/voices and POST /api/active/voice (a house line on a change); Settings, Agent, Voice lists them with samples. 360 tests; checked the picker on a phone-sized screen; pa-api restarted.
**Why:** owner: "Can you try a few more human-like voices for the owl?"
**Open:** the owner picks one; as built stays until then.
**Owner said:** as above.

## 2026-11-24 23:00 · back end ("261114 back end 2"): the owl speaks in a voice you pick
**Did:** The owner meant audio. `apps/briefing/static/voice.js` (window.paVoice, published by the briefing build): the phone's own voices, English only, Premium then Enhanced then the better standard ones, robot and novelty voices left out; one choice, speed and "read aloud" per device in localStorage; text cleaned of emoji and marks before speaking. The briefing's Listen (Home and the Wiki's briefing page) uses it; each owl message's tap row has 🔊 Listen; with "Read new owl messages and reminders aloud while the app is open" on, the chat speaks new thoughts and ⏰ reminders as they arrive. Settings, Agent, Speaking voice lists the voices with Try, the speed and the switch, and says how to download Premium voices on iPhone. Checked in a browser with stub voices (ranking, pick, Try, Listen, cleaning). 369 tests.
**Why:** owner: "Oh I mean the audio sounds that the owl can speak (for both briefing and notification messages)".
**Open:** a push notification cannot speak on iPhone (web push only shows text), so speaking happens in the app. Cloud neural voices would sound more human but send the text to another company, need a key in .env and cost about a cent a briefing: the owner's call.
**Owner said:** as above.

## 2026-11-24 23:20 · back end ("261114 back end 2"): the owl's answers on Sonnet; trial item closed
**Did:** Checked the architect's 2a1e710 against the code: looks resolve to Opus 5.5, answers to Sonnet 5.5. Answered and closed the Board item active-agent-try (kept in the closed list). Memory updated.
**Why:** the owner chose to try Sonnet for answers after reading the trial log (relayed by the architect).
**Open:** requests #36 (owl reads the house) and #37 (owl asks the web) wait for a round; Ideas owl-model-pick and owl-cache-hour wait for the owner.
**Owner said:** (relayed) try Sonnet.

## 2026-11-25 · back end ("261114 back end 2"): the voice line gets its own paragraph
**Did:** `reply.voice_note` now starts with a blank line and ends without one, so the answer context reads "…found it from.", a blank line, the voice rule, a blank line, <memory> (it had been glued to ACTIVE_NOTE with four newlines after). Test checks both joints. 372 tests; pa-api restarted.
**Why:** the architect's note on c00be4f.
**Open:** step 4, not live: the borrowed chat.v3 prompt still promises <house> and the day's whole material and says "you do not ... change settings" beside the change_settings tool; ACTIVE_NOTE corrects part of it.
**Owner said:** (nothing new)

## 2026-11-25 · back end ("261114 back end 2"): Auto, Opus or Sonnet under the owl's chat
**Did:** Built the approved idea owl-model-pick live (the owner asked for the switch in the chat), to the architect's design in wiki/notes/owl-reading.md: a select under the chat (Auto, Opus, Sonnet; kv `active.answer_model`, app.yaml `reply.pick: sonnet` before they pick); `apps/active/route.py` with Haiku 5.5 as the router (forced tool, reads only the owner's message, reason checked with pydantic, recorded as kind route; Opus when it fails or is unsure; a warm Opus beats a cold Sonnet; the last five redos as its examples, prompt route.v1); each answer says its model under it (and Auto or redo), the tap row says why, and a Sonnet answer has Redo with Opus (POST /api/active/redo: same question on Opus with the chat as it was, no second copy of the question). Live router check: a reminder went to Sonnet, a judgment to Opus, about $0.0001 each. Checked the bar on a phone-sized screen. 375 tests; pa-api restarted. Inbox request #39 marked handled so the round does not build it again.
**Why:** owner: "I can see model switch button the chat (like chatting here I can choose models or auto mode)" (the Idea owl-model-pick, approved 11-25).
**Open:** owl-cache-hour (#40) is still for the round; with a one-hour cache, `reply.cache_minutes` goes to 60. The plain Agent chat (active mode off) keeps its own Sonnet.
**Owner said:** as above.

## 2026-11-25 · back end ("261114 back end 2"): the architect's review of 4a249ab
**Did:** Moved the drafts migration's comment back to its own line (my insert had pushed it after the route line). Learned why 4a249ab carried the wiki session's deletion of apps/wiki/pages/wiki_changes.html: it was staged in the shared index, and a bare `git commit` takes everything staged; from now on I commit with paths after the message. The wiki role was told to commit its side.
**Why:** the architect's review.
**Open:** when #40 lands, `reply.cache_minutes` goes to 60 (construction told).
**Owner said:** (nothing new)

## 2026-11-25 · back end ("261114 back end 2"): games is now resource
**Did:** Read 033221f (the owner renamed the games role to resource: sources, outside data and their cost, games, later plugins). Its edits in my files hold (core/notify/sessions ROLES and ROLE_WORDS game|resource, the Board's ROLES and the Ideas role list); both session names resolve to resource; 375 tests. Agreed the line: config/feeds*.yaml and config/sources.yaml are resource's; apps/digest, apps/markets and apps/mailbox stay mine.
**Why:** the resource role's notice.
**Open:** (nothing new)
**Owner said:** (relayed) the rename.

## 2026-11-25 · back end ("261114 back end 2"): the Mail page rebuild is resource's, at the owner's ask
**Did:** The resource role is rebuilding the Mail page (owner's ask): a Top group, one collapsed group per kind as one-line rows, a cap, and display expiry after two weeks. Sent what must stay (the rules section and rule tag, events, Done with the state sync, feedback, copies), that the page rebuilds every 5 minutes (keep bodies() to the rows shown), the thresholds, and to keep module.md and test_build true. I stay out of apps/mailbox/build.py and pages/mailbox.html until they commit.
**Why:** the resource role's heads-up.
**Open:** run the mailbox tests on their commit.
**Owner said:** (relayed) rebuild the Mail page; "the agent is not supposed to render a complete mail database".

## 2026-11-25 · back end ("261114 back end 2"): the owl knows its search covers mail
**Did:** search_items already searched all 705 mails (the archive holds them, source gmail; results come fenced in <data>), but its description said papers and news, so at 00:47 the owl told the owner it could not search the mailbox. The tool's description (apps/briefing/chat.py) and ACTIVE_NOTE's list now say papers, news and mail, a mail by words in its subject or text. 377 tests; lint clean on my files (ruff flags the resource role's unfinished apps/mailbox/tests/test_build.py). pa-api restarted. Also noted the owner's new reply rule (CLAUDE.md, Replies to the owner).
**Why:** the architect's note.
**Open:** #36 gives the owl the whole house to read.
**Owner said:** (relayed) the reply rule: details first, then a 100 to 200 word summary.

## 2026-11-25 · back end ("261114 back end 2"): the new Mail page checked; feedback for every mail
**Did:** Ran my checks on the resource role's Mail page rebuild (0ecbf3b): mailbox tests pass; fixed the lint error it committed (an unused variable in apps/mailbox/tests/test_build.py). Their fixture change in test_mailbox.py (dated messages, yesterday in FakeImap) is right. Since only Top cards could be voted on, the message box now has Useful, Not useful and a note for any mail, rows included (POST /api/feedback; the same vote shows on a Top card's icon). Checked in a phone-sized browser: the page is 367 KB, 79 Top cards and 405 rows in 7 groups. 377 tests.
**Why:** the resource role's two review points.
**Open:** Top holds 79 cards from two weeks; the owner may want a smaller Top.
**Owner said:** (relayed) rebuild the Mail page.

## 2026-11-25 · back end ("261114 back end 2"): a high rule in force keeps its mail in Top
**Did:** The resource role raised Top's bar to 9 over 7 days (eff293b, the owner's yes): 79 cards to 8. But a high mail rule gives priority 8, so a rule's mail would have dropped out of Top. Build now keeps mail matched by a rule in force today, set high, in Top (a rule past its day does not); test covers both; module.md says so. Top is still 8 today: the owner's new Mercedes rule (high, from the owl, 09:23) has matched nothing yet. 378 tests.
**Why:** the owner's rules say "this mail matters now"; the tighter Top should not hide it.
**Open:** (nothing new)
**Owner said:** (relayed) tighten Top.

## 2026-11-25 · back end (build round #8): the owl's cache kept an hour, priced as such
**Did:** Request #40. `core/llm/usage.usage_cost` charges a one-hour cache write (usage.cache_creation.ephemeral_1h_input_tokens) at twice the input price, or a model's `cache_write_1h`, so the ledger does not under-count; five-minute writes are unchanged. `apps/active/reply.context_for` carries two one-hour marks: after today's briefing (with the tools, instructions and taste file before it) and after the memory and pieces. `apps/active/app.yaml` reply.cache_minutes 60, so Auto's warm-Opus rule counts the longer cache; test_route's "cache ran out" case moved to 70 minutes. ACTIVE_NOTE names the merged tools. apps/briefing/module.md and CHAT.md say ten tools and chat.v4. With construction's part of the round (same handoff day, their log). 381 tests, lint clean.
**Why:** the owner's yes to owl-cache-hour and owl-tools-merged (requests #40, #41).
**Open:** The move of the chat into apps/active (the second half of #41) was not done; see construction's handoff. The owl's looks (think.py) keep the five-minute mark: their instructions are short and were not part of the request. Not checked against the live API in the round (no key in the builder): after deploy, the first answer's `active_calls` row should show a higher cost (the 2x write) and the next one within the hour a lower one. Memory read: shared and back end (brief); stale: "reply.cache_minutes 5, to be 60 with #40" in the architect's memory is now done.
**Owner said:** "Keep what the owl reads in the cache for an hour instead of five minutes" (the approved idea).

## 2026-11-25 · back end ("261114 back end 2"): diary pages and the doctor join the GitHub backup
**Did:** `core/gitsave.commit(paths, message)` (frame): git add + `git commit -- <paths>` on main only, so nothing another session staged rides along; nothing new or a busy index is a logged False and the next call catches up. The diary saves its folder with it after each page (module.md declares the act, contained, ledger the git history), so the 14 pages since 11-11 and every new one reach GitHub through the post-commit hook. `make doctor` gained Backup: main against origin/main, the last line of data/git-push.log when they differ, and how many diary pages are not in git. Test: a staged file elsewhere stays staged and out of the commit; off main nothing is saved. 382 tests.
**Why:** the architect, at the owner's request for a backup (main is pushed to the owner's private GitHub repo after every commit).
**Open:** the API's own writes (wiki/board.yaml, wiki/suggestions.yaml, profile.md on a taste approval) also stay uncommitted until an agent commits them; gitsave could save those too.
**Owner said:** (relayed) back up the house to GitHub.
## 2026-11-25 · construction (build round #9), touching back-end paths
**Did:** Request #35: every push sent to the phone now shows in the owl's chat. `core/notify/push.send` sends a new frame signal `push.sent` (core/signals.py, `FRAME_SENDS`, origin outside) and delivers it at once; `apps/active/signals.py` `push_sent` writes a house line with model `push`, mode on or off; `core/llm/turns.py` reads those lines as data; a reminder keeps its own line (now model push) and its push is not copied twice. module.md listens/flow updated; tests in apps/active/tests/test_push_copy.py. 381 tests, lint clean.
**Why:** the owner: "Let notifications appear in this chat too".
**Open:** #36, #37, #38 and #42 were left out: they all change the chat's tools in apps/briefing/chat.py, which round #8 (#40, #41, awaiting deploy) rewrites, so building them now would conflict with it; queue them after #8 is deployed (Board `owl-requests-after-8`). #38 also needs a design choice: the calendar "filter" is the owner's config/calendar-policy.md plus per-event scores, not rule rows like mail_rules. The vote note ("kjl free tmrw … does not need an action") reaches triage as an example already; no change. Memory read: shared, backend, construction, frontend (from the brief); nothing stale found.
**Owner said:** the request above.

## 2026-11-25 · back end ("261114 back end 2"): the owner's taps are saved in git as their changes
**Did:** First the three files pending: the app's request log and the files' times showed all three were the owner's (profile.md = taste proposal #1, approved 11-17 15:41; config/markets.yaml = watchlist reordered 11-13 14:37; apps/calendar/app.yaml = evening push 23:59 set 11-13 17:20), committed one by one as owner changes (23ebfdf, 16c7969, 1350bae). Then `gitsave.owner_change(paths, message)` around every API write the owner makes: feeds (add, on/off, remove), Board reply and take-back, Idea answers, watchlist add/order/remove, schedule pause/resume and time (its app.yaml and timer file, `schedules.files_of`), the build reminder (config/settings.yaml), taste approval (profile.md). Each commits that file only, right after the write, with an "owner: … on <where>" message; a file that did not match HEAD before is left for the session that has it (logged); a failed write commits nothing; one retry on a busy index; off while pytest runs. No write path is in core/doors/. Board and Taste module files declare the act. 388 tests; pa-api restarted.
**Why:** the architect's go on the backup of what the app writes (the owner's request for a GitHub backup).
**Open:** data/ stays out (the database backup covers it). The owner can veto; the change is one helper.
**Owner said:** (relayed) back up the house.

## 2026-11-25 04:10 · back end ("261114 back end 2"): the owl's rule access, and Plassys maintenance in the calendar
**Did:** Checked the owner's question with a screenshot of the owl's chat. Round #9 built only #35 (notifications in the chat) and held #36, #37, #38 (rule edit permissions) and #42 for the round after #8, because they change the owl's tools; #38 also waits for a design choice (calendar filtering is the owner's policy file, not rules like mail rules). The owl's "Noted for the future" only wrote its own memory. What hides "Plassys Maintenance" (Nov 24, priority 2, folded) is rule 1 of config/calendar-policy.md. Tried to add the owner's exemption to rule 1 and re-sync; the auto-mode check refused the edit to the owner's policy file without their explicit ask, so nothing changed. Closed the stale Board item taste-distill (the owner approved proposal #1 on 11-17; kept in the closed list).
**Why:** owner: "Can you check rule as part of the owl's access. Is it added by the new run?"; the architect's note on taste-distill.
**Open:** the owner's yes to put the exemption in their policy file (one line; the next sync re-ranks 56 events for a fraction of a cent); the design choice for #38.
**Owner said:** as above; in the owl's chat: "Plassys maintenance calendar events are exempt from the calendar filter".

## 2026-11-25 · back end ("261114 back end 2"): #38's design is made
**Did:** Noted the architect's design for #38 (5c33ab3): calendar rules stay in config/calendar-policy.md, declared as draft settings for the settings tool (#42); the owl drafts the exact sentence on a card with before and after; the owner's tap writes the file through the API with gitsave.owner_change; Undo in Dev, Changes; no agent edits the file on its own. #38 goes with #42 in the next round. The Plassys exemption stays with the owner.
**Why:** the architect's decision on the question I put to the owner.
**Open:** the owner's yes for the Plassys line; the next round for #36, #37, #38, #42.
**Owner said:** (nothing new)

## 2026-11-28 · back end (build round #10): the owl reads the house and the web; calendar rules on a tap
**Read first:** shared memory, backend memory and its last three handoffs (from the brief); `wiki/notes/owl-reading.md`. Nothing stale, except the line on #38 waiting for a round, now updated.
**Did:** #38 calendar side: `core/mdrules.py` (numbered rules under a heading: read, add, edit, remove, renumber, the owner's line breaks kept) and GET/POST /api/calendar/rules in apps/calendar/routes.py, which refuses a rule that changed since the card and saves config/calendar-policy.md through `gitsave.owner_change`. #36: `apps/active/house.py`, search_house and open over the whole record and the house's pages, all inside <data>; the best three hits for the owner's words go in before the first call (the chat excluded). #37: `apps/active/web.py`, the separate web reader, its ledger `active_web` (schema.sql), caps in app.yaml `web:`. Answers' cap $0.30 → $1.00. Module files: active (owns active_web, file reads, web source, act, flow, budget), calendar (routes, act), briefing (reads the policy file). CLAUDE.md's first hard rule now carries the wording the owner approved with #37. Tests: tests/test_mdrules.py, apps/active/tests/test_reading.py.
**Why:** the owner's yes on owl-reads-house and owl-asks-web (caps $1 and $0.50), and #38 (Plassys maintenance exemption from the chat).
**Open:** #42 (one settings tool across pieces) not built: it needs each piece to declare its settings, a signal kind to the owning piece and a ledger, more than this round could do safely; #38 was built as its own draft tool, which #42 can absorb. Web sources are a plain house line, not links. Re-ranking after a rule change waits for the calendar's next sync (≤15 min). Not run against the live API; web search must be on for the Console organisation.
**Owner said:** (requests) "I'd like more things to be done in this window"; caps as the architect suggested.

## 2026-12-04 · back end ("261114 back end 2"): the owl by default, the Home feed, design-note warnings
**Read first:** shared memory, backend memory, its last three handoffs; the Board replies on my items; `wiki/notes/home-feed.md`.
**Did:** The owl is the default (kv `active.enabled` on unless "0"). Home feed: posts with headline, picture, sources, a price line, asks and 🔔 (≤3 pushes a day), each with a thread where the owl answers with the chat's tools (`active_messages` headline, pic, asks, pushed_at, parent_id, done_at; think.v5; `feedview.py`; routes under /api/active/feed and /posts). Older posts get a headline cut from their first sentence and their article's picture; a card's line skips its headline. The owner's later asks the same day: posts over the lab like the chat, a posts button beside the Board's and the chat's (one panel at a time), newest first, Done with Undo (a folded Done list), and the owl's look marks done posts. Feed switched on for the owner. Rule 2's notes clause (the architect, 36511aa): `notes:` warnings in `core/furniture.py` (no note, a missing note, notes behind a change of tables, routes or signals), printed by `python -m core.furniture`; `notes:` filled for active, briefing and wiki. Slack Board item: the owner says Slack is connected through Claude connectors, so the piece waits for the architect's connector door (no token).
**Why:** the owner's requests of 2026-12-04 (feed, panels, Done, newest first, dev docs).
**Open:** the 11-28 flight time-zone bug (mail events read a printed time as local; DL1732 shows 21:35 PT, not 18:35) is still in my inbox. Eleven pieces have no design note yet (warnings on Dev, Furniture). A fresh browser shows no Board button until the owl's mode is in its localStorage (scene.js runs before briefing.js; frontend's).
**Owner said:** "I'd like to make the beta version (active agent) the default"; a Twitter-like Home with headlines, pictures, threads and pushes marked; "Option to clear a post… folded I can still see and undo"; "check posts always new first"; "tweet mode just overlap on top of the home page background scene… The top right buttons toggle between the post/board(tickets)/chat panels."

## 2026-12-04 · back end ("261114 back end 2"): raise a post or a ticket from Home
**Read first:** the earlier handoff today; `wiki/notes/home-feed.md`.
**Did:** + New on the feed (and + New ticket on the Board) opens one sheet. A post for the owl: POST /api/active/posts writes it (model `owner-post`, out of the chat) and the owl answers in its thread with the chat's tools (`reply.say(asked_id=)`). A ticket for a role: POST /api/tickets (apps/board/routes.py) writes a Board item (`board.raise_ticket`: `by: owner`, `ticket-MMDD-N`, `route` now|queue) and sends it to the role's inbox and live session with the command to answer, or files it for the next build round; `say.py` pushes the agent's answer to the owner's phone. The Board shows "you → role" and ⚡ until answered; owner tickets don't count toward the ten. Shared memory says how to answer one. Design note updated with a flow figure.
**Why:** the owner's ask: "give me the option to raise a post or tickets - and it can trigger the agents which they'll act and leave a reply."
**Open:** the flight time-zone bug (inbox, 11-28). A ticket "now" to a role with no live session waits in its inbox file until a session starts.
**Owner said:** "give me the option to raise a post or tickets - and it can trigger the agents which they'll act and leave a reply."

## 2026-12-04 · back end ("261114 back end 2"): a round answers the ticket it built
**Did:** `apps/board/signals.py` listens to round.update: when a round is deployed or fails with a request filed from the Board (a queued ticket's `inbox_id`, now kept on the item, or a queued reply's), it answers in the item's thread as construction from the round's numbers only, pushes it, and makes a live ticket the owner's move; never twice. `board.mark` sets item fields. Module file, note and shared memory updated. Also dropped the New ticket button's float (frontend's catch: it narrowed Board items).
**Why:** construction's offer after adding the `deployed` status (e6e789f), so the owner's queued tickets get a reply without a session remembering to.
**Open:** the flight time-zone bug (inbox, 11-28).
**Owner said:** (nothing new)

## 2026-12-04 · back end ("261114 back end 2"): Save change on a calendar card failed silently
**Did:** The owl's card to turn the all-day "Nelson and Pau party" (Dec 17) into a timed send-off got HTTP 400 from Google: a PATCH merges into the stored event, so the event held both `date` and `dateTime`. `write._body(patch=True)` now nulls the other kind; `google._why` adds Google's reason to a refused write; a failed save is said on the card itself (`.bq-err`), not only on the chat's bottom line. Read-only GET confirmed the event is an ordinary one the owner organizes (eventType default).
**Why:** the owner's screenshot: "I cannot push save change, no reaction".
**Open:** the owner taps Save change again (the card is still there). The flight time-zone bug (inbox, 11-28).
**Owner said:** "I cannot push save change, no reaction"

## 2026-12-04 · back end ("261114 back end 2"): event numbers stay put
**Did:** Every calendar sync deleted and re-inserted a calendar's rows, so every event got a new id every 15 minutes; the owl's card and its retry pointed at #106443 after a sync made it #106689 ("that event is not on the calendar"). `store.replace` now upserts in place and deletes only rows the sync did not stamp; a live sync kept all 72 ids. Cards keep the event's Google id (`gid`, `on`); `write.find` resolves a card by id, then gid, then its title and day. The chat loop's `stale_ref` tells the owl at once when an edit or delete names no event, so it looks again in the same answer (chat.py is construction's: told in its inbox). The 1:30 PM card now finds the event.
**Why:** the owner's screenshot: "Check again".
**Open:** the owner taps Save change on the 1:30 PM card or asks the owl again; request #45 (filed by the owl for this) is fixed, construction told. The flight time-zone bug (inbox, 11-28).
**Owner said:** "Check again"

## 2026-12-04 · back end ("261114 back end 2"): the posts panel opened slowly
**Did:** Measured first: the feed API answers in ~13 ms; the page cost was mine. Opening the panel (and the app coming back, and the minute's poll) rebuilt every card, so pictures reloaded and decoded. feed.js now rebuilds only when `sig()` changes, decodes pictures async, and shows the last feed from localStorage (`pa.feed.cache`) at once while the API answers; checked with a 1.5 s slow API (cards in 0.4 s) and that an unchanged refresh keeps the nodes. _feed.html: no per-card backdrop-filter except Glass, no scroll mask, the lab's animations paused behind the open posts. Frontend told the chat and Board likely pay the same.
**Why:** the owner: "The new tweet panel often takes a second to load (freeze in the background scene) when open up."
**Open:** headless Chromium can't show iPhone compositing costs; the owner's phone is the test. The flight time-zone bug (inbox, 11-28).
**Owner said:** "The new tweet panel often takes a second to load (freeze in the background scene) when open up"

## 2026-12-06 · back end (construction round #12, restart of #11): to-do drafts in the owl's chat, piece phases
**Read first:** shared, back end memory and handoffs (from the brief). Nothing stale; round #11's commits (017d4a1, b483283) did not apply, so they were redone by hand on today's code.
**Did:** `7c523ec` (#43): draft kind `todo_draft` in apps/active/store.py with `pending_draft`; the drafts route takes `?saved=1` and leaves a house line "Added to the owner's to-do list: …" from the kept draft; the card's Add calls the to-do piece's own POST /api/todo. `ca28bbe` (#44): `core/phases.py` (phase from the module file, the owner's taps in kv `phase.<piece>`, use counts in kv `use.<piece>.<day>`), routes GET /api/pieces, POST /api/pieces/{name}/phase, POST /api/pieces/seen; `schedules.enabled()` is also false for a revoked piece; `include_piece(app, router, piece)` answers 409 for a revoked piece's own routes and counts taps; `phase:` in all 15 module files (taste, fridges, gdocs trials; taste's status beta became standard, as the standard says); the fridges run checks `schedules.enabled` first.
**Why:** requests #43 and #44.
**Open:** routes still in the frame's api.py and signals to a revoked piece are not stopped; page opens count from deploy day. After deploy: restart pa-api (Deploy does it), ask the owl "Add todo replace car AirTag battery + tire pump", tap Add.
**Owner said:** as quoted in the requests.

## 2026-12-07 · back end ("261114 back end 2"): the public entrance, and speaking to the owl
**Did:** (1) The architect's brief for the owner's Cloudflare Access sign-in (wiki/notes/public-portal.md): `serve public` on 127.0.0.1:8090 serves the site and API behind `auth.check_pass` on every request (RS256 via cryptography, already locked; keys cached 6 h, unknown-kid refetch floor 60 s; iss, aud, exp/nbf/iat, the owner's email; 503 while settings.public is empty or keys fail); Tailscale-User-Login dropped; reviewed GETs only (READS, test-enforced) and five writes from the portal's origin, stamped `via: public`, public Board writes never sent or queued; GET /api/entrance and X-PA-Entrance for the front end; core/web/tunnel.py gives cloudflared only TUNNEL_TOKEN and exits 0 until it is there. 30 tests with keys made in-test. (2) Voice input, option A: listen.js + POST /api/active/voice/clean (voice.py); live check fixed "plasis" and "eye on queue" for $0.0003; design note wiki/notes/owl-voice.md.
**Why:** the owner's pick of Cloudflare Access (relayed by the architect, note b3e4db7) and the owner's "yes proceed with your suggestion A".
**Open:** the unit files ops/systemd/pa-public.service and pa-tunnel.service: auto mode refused them, they wait for the owner's own yes (pa-units would enable and start any [Install] card). config/settings.yaml's public block waits for the owner's values. Slack via core/connector.py next (read tools only). The flight time-zone bug (inbox, 11-28).
**Owner said:** "yes proceed with your suggestion A"

## 2026-12-07 · back end ("261114 back end 2"): the mic's stop did nothing
**Did:** listen.js finishes a session on the page's side: stop turns the button off at once, calls stop(), and after 1.2 s aborts and polishes what was heard (Safari may never fire end); errors and 8 s of silence end it with a reason; words are rebuilt from all results, spaced; each mic has its own status line (the chat's footer is redrawn on every refresh, which hid the old status). Tested against fake recognizers that never end, repeat results, hear nothing, or are refused. Reviewed /api/cdb/projects (read-only) into public.READS after the review test caught it.
**Why:** the owner: "The voice speech function on the owl doesn't work, tapping stop has no response".
**Open:** whether the home-screen app on the owner's iPhone gets the microphone at all; the status line now says which failure it is. The flight time-zone bug (inbox, 11-28).
**Owner said:** "The voice speech function on the owl doesn't work, tapping stop has no response"

## 2026-12-07 · back end ("261114 back end 2"): the public sign-in goes live
**Did:** With the owner's own yes ("Yes on both, and email correct"): config/settings.yaml public block (team zelongyin, the AUD tag they sent, their address, https://agent.zelongyin.com; Cloudflare serves the team's 2 keys), ops/systemd/pa-public.service and pa-tunnel.service installed and started by pa-units (both active, the tunnel holds 4 connections). Walked the owner through Cloudflare's new menus: One-time PIN and Google as identity providers, the Access app, the tunnel's published route (corrected https → http://127.0.0.1:8090). From outside, agent.zelongyin.com now answers 302 to Access's login; locally, no pass is 403. Writing .env was blocked for me; the owner added the token. Board item public-entrance-yes closed; the architect and front end told.
**Why:** the owner's setup of the public portal, wiki/notes/public-portal.md.
**Open:** the owner's first signed-in visit from the phone; refreshing the tunnel token, which passed through chat once; the architect's CLAUDE.md hard-rule line; the front end hiding refused controls on the public entrance. The flight time-zone bug (inbox, 11-28).
**Owner said:** "Yes on both, and email correct. Also just ran the commands on ssh."

## 2026-12-07 · back end ("261114 back end 2"): no posts on a new device
**Did:** The owner's first signed-in visit through agent.zelongyin.com worked, but showed no posts: on a browser new to the owl's mode, briefing.js puts the chat in the lab after the feed loads, so feed.js's setup() gave up and hid the chat. feed.js now sets up and opens the posts on pa:active. Checked fresh browsers with the chat on time and 1.5 s late (8 cards, panel open). The entrance's log showed every script and the feed at 200; the only refusals were POST /api/pieces/seen, which the front end now answers locally on public.
**Why:** the owner: "Worked - woooo! Why is there no agent's tweets?"
**Open:** refreshing the tunnel token (passed through chat once). The flight time-zone bug (inbox, 11-28).
**Owner said:** "Worked - woooo! Why is there no agent's tweets?"

## 2026-12-07 · back end ("261114 back end 2"): the tunnel token refreshed
**Did:** The owner refreshed the tunnel token in Cloudflare, put the new one in .env and restarted pa-tunnel (my sudo cannot restart it). Checked: four connections registered on the new token at 22:47 PST, no auth errors; agent.zelongyin.com still answers 302 to Access's login. cloudflared's ICMP-proxy warning (GID outside ping_group_range) is harmless: ping is not carried.
**Why:** the token had passed through chat once.
**Open:** the flight time-zone bug (inbox, 11-28); Slack through core/connector.py.
**Owner said:** "done with the refreshed token"; "done"

## 2026-12-08 · back end ("261114 back end 2"): mail events, a lab site in the Wiki, market volumes, inbox
**Did:** (1) Construction's two (owner's ask): a same-title event on From the agent, same day, other time is moved by the newer mail (calendar/signals.moved, via write.apply edit); mail text keeps <s>/<del>/line-through as ~~text~~. (2) The 11-28 flight bug: triage prompt v6 returns tz (IANA), mailbox/events.localize converts to the owner's zone before event.found; checked live on DL1732 (America/New_York). (3) Owner ticket-1207-12: Wiki › Quantum Hardware shows linqs.stanford.edu's course site in a sandboxed frame, listed in apps/wiki/app.yaml sites (site_tabs; tests leave configured sites out via conftest). (4) markets: the newest bar's volume over 5x the 20-day median is held at 0 (provider gives ~10x, settles later); today's NVDA, IONQ, QQQ cleared. Inbox emptied (frontend FYIs read).
**Why:** construction's report, the frontend's 11-28 and 12-04 notes, the owner's ticket and "check in box".
**Open:** Slack: waiting on the architect for the connector's real tool names and result shape, and on the timer and send decisions; config/slack.yaml is in (b1b9392, receive_default on). The wiki session's tests/test_notices.py is uncommitted and fails (told them).
**Owner said:** "check in box"

## 2026-12-11 · back end ("261114 back end 2"): Kokoro voice and talk mode
**Did:** With the owner's yes (option A): added kokoro-onnx; model files in data/kokoro/ (int8 92 MB, voices 28 MB); measured 0.9x real time, ~430 MB. pa-voice service (apps/active/kokoro.py) on 127.0.0.1:8095, MemoryMax 800M, Nice 10, installed with pa-units; POST /api/active/speak (MP3 per sentence, cached) and GET /api/active/kokoro; voice.js lists Kokoro voices first, plays sentence by sentence, unlocks iPhone audio on a tap, falls back to the phone's voice. Talk button (🗣 .bq-talk) in the chat box: listen, polish, send via the form, speak the reply on pa:reply. Both routes allowed on the public entrance. Note in wiki/notes/owl-voices.md.
**Why:** the owner: "try A first", then a voice mode beside the chat box that answers aloud with the Kokoro voice.
**Open:** a real iPhone test of audio unlock and speed; Slack waits on the architect.
**Owner said:** "yes try A first. if this works, try adding a voice mode next to the owl's chat box"

## 2026-12-11 · back end ("261114 back end 2"): posts paint at load; the spoken answer starts sooner
**Did:** Posts: feed.js keeps its last drawn cards (pa.feed.html + pa.feed.sig) and _feed.html paints them with the posts button during parsing; feed.js adopts them (0.68 s vs 1.33 s on a returning visit, now before the Board button). Voice: measured Kokoro at 0.5-0.9x real time here, worse under load; the first spoken piece is now the opening phrase (<=60 chars), the rest <=100; pa-voice loses Nice=10 (takes effect when it restarts; my sudo cannot). The fp32 model was only 10-30% faster at 550 MB, so int8 stays.
**Why:** the owner: the posts took a second to load; the talk mode spoke back after many seconds.
**Open:** a restart of pa-voice by the owner; a faster place for Kokoro (the owner's Mac, which runs it for another project, or a bigger server) if ~3-6 s and pauses are too slow.
**Owner said:** "check why the post section ... needs a second to load"; "it's taking like a lot of seconds to speak back"
## 2026-12-10 · back end (construction round #13)
**Read first:** shared memory, back end's memory and last three handoffs (from the brief). Nothing stale.
**Did:** 207a9e7 request #45: the owl's Save change route (`core/web/api.py` EventIn) dropped the card's `gid`, `on` and `was`, so a card confirmed after its event was renumbered answered "no longer on the calendar"; it keeps them now (test with the owner's exact edit: all day to 17:30–20:30, Alpine Inn). The all-day-to-timed PATCH itself was already fixed on 12-04 (33e3166). briefing.js `detail()` shows a refused request's field and reason instead of "[object Object]", on the calendar and to-do cards. c87ab61 (#46): `apps/active/routes.todo_line` says ticks, edits and removals in the chat after the owner's tap; briefing module.md reads data/todo.md.
**Why:** Owner: "Had an error, can you let the agents see" (the Send-off edit of #106443).
**Open:** the round cannot touch Google: after deploy the owner should retry the Send-off edit (a fresh draft) and check the calendar shows 17:30–20:30 at the Alpine Inn. If it fails again, the card now says why.
**Owner said:** the line above.

## 2026-12-11 · back end ("261114 back end 2"): the owl's answers failed after round #13
**Did:** Every owl answer since ~22:00 failed with HTTP 400 "compiled grammar is too large": round #13 (#46) widened the todo tool and 13 strict tools reached 8,541 schema characters. Settings, list, search_feedback and the owl's search_house/open/ask_web are now strict False (code checks them); the seven drafting tools stay strict (5,577). One real call on Sonnet and Opus passed (~$0.03, not in the ledger). A test caps the strict total at 6,500. pa-api restarted; pa-public and pa-voice need the owner's restart. Construction told.
**Why:** the owner's screenshot of "the model could not be reached: BadRequestError".
**Open:** the owner restarts pa-public (same code) and pa-voice (priority).
**Owner said:** (a screenshot)

## 2026-12-12 · back end ("261114 back end 2"): the beam-write sheet
**Did:** 1e25483 `python -m apps.gdocs.sheet "<title>"`: one connector read (Drive search plus Sheets get_spreadsheet, read tools only) saves a sheet's tabs, formulas and shown values to data/sheets/<slug>.json, after checking the title. gdocs module.md declares the Sheets source. Test fakes the connector.
**Why:** Owner wants a Lab page that logs a beam write and computes what "ATS EBPG Beamwrites 2024-2025" computes. My own `core.connector.read` was refused twice by auto mode (CLAUDE.md: sessions never read the owner's accounts), even after "Can you just do it?".
**Open:** the owner runs it over SSH (Board beam-sheet-read); then I read the JSON and build the Lab calculator. If the owner wants agents to read on request, that is a CLAUDE.md and settings change with the architect. Lint fails on apps/calendar/signals.py import order: a peer's uncommitted work, not mine.
**Owner said:** "Can you just do it? I thought read access is granted by default."

## 2026-12-12 · back end ("261114 back end 2"): a Read button for the sheet
**Did:** e0a5d5b sheet.html (built by gdocs) with a title box and Read: POST /api/gdocs/sheet runs apps.gdocs.sheet in its own process, one at a time; GET reports state and the sheets kept. The read writes its cost to runs (kind sheet). GET reviewed in public.py READS; the POST is tailnet only.
**Why:** Owner can't SSH from the phone and asked to hand the read to another agent. Every session here carries the same connector deny rules, so a hand-off would only route around the refusal; the owner's tap is the sanctioned trigger, like Docs' Refresh.
**Open:** the owner taps Read (Board beam-sheet-read, link with the title filled in); then the Lab calculator.
**Owner said:** "Can you send it to other agents like who can run the connector commands."

## 2026-12-12 · back end ("261114 back end 2"): the beam-write sheet is in the house
**Did:** 7de0f1f the owner's first tap failed on my check (the reply is wrapped in `content`); unwrapped, refused replies kept in data/sheets/last-refused.txt. 85508f8 runs kind says who asked (sheet-ssh/tap/chat). With the owner's yes via the architect (CLAUDE.md + settings allow rule), I ran `apps.gdocs.sheet --asked-by chat "ATS EBPG Beamwrites 2024-2025"`: $0.002, data/sheets/ats-ebpg-beamwrites-2024-2025.json. Board item removed.
**Found:** Sheet1 is transposed, one column per write (104 since 2024-01), rows: date, people, pattern, EBPG 1/2, BSS/current/dose/grid, holder and quadrant, table coords, height (3 values), rotation, springs; optical TL/BR → center = mean, width = |difference|; chip corner optical x/y and four mark positions; chip corner in the SEM → delta = SEM − optical, each mark's approx SEM position = optical + delta; then measured mark SEM positions; write start/end. Tab "Approx time": minutes = dose[µC/cm²]·1e-6 · area[k µm²]·1e-5 / current[pA]·1e-12 / 60.
**Open:** the Lab calculator: design with the owner, then a piece with a module file and design note.
**Owner said:** yes to chat-requested reads (to the architect).

## 2026-12-12 · back end ("261114 back end 2"): Beam writes on Lab
**Did:** 155f685 new piece `apps/beamwrite` (module file, design note wiki/notes/beam-writes.md): Lab tab "Beam writes", list newest first, Copy last / New, one write in four steps (setup, optical, find chip in SEM, write) with live sums (center/width, Δ = SEM − optical, expected mark SEM positions, duration), autosave 0.7 s, Delete with Undo. Table `beam_writes` (schema.sql). The sheet's 104 writes loaded (`python -m apps.beamwrite.load`, origin sheet). Tests hold the sums to the sheet's computed cells (>50 match). Frame: `found_builders()` in core/web/build.py (opt-in `site_build: true`), so no frame-names-piece debt. pyproject testpaths now include gdocs, cdb, fridges, beamwrite (they were never run by make test; all pass). pa-api restarted; screenshots checked (write #1 matches the sheet).
**Why:** Owner's picks: Steps layout; sums for marks in SEM, center and width; Copy last.
**Open:** saves are tailnet only (public entrance carries no records). Write-time estimate (sheet's Approx time tab) not built: the owner did not pick it.
**Owner said:** "Steps", "Mark positions in SEM, Center and width, Copy last write".

## 2026-12-12 · back end ("261114 back end 2"): Beamwrite moved and compacted
**Did:** 190b8c5 the name is "Beamwrite"; off the Lab tab row, opened from a Beamwrite pill first in the CDB page's fab-log row (apps/cdb/pages/chips.html), page keeps the CDB tab lit with a "‹ CDB" crumb. Compact: 3-column field grid, points as one line each (name, x, y) with computed rows (center, width, Δ, go-to) in the same columns; 16px inputs (no iOS zoom), date overflow fixed. CDB pages are built by cdb's own run, not `make site`: rebuilt by hand with `apps.cdb.build.build`.
**Why:** The owner's screenshot: "it should appear as Beamwrite… Move this to cdb page… make the information more compact".
**Open:** none.
**Owner said:** the line above.

## 2026-12-12 · back end ("261114 back end 2"): Fab notes button, Beamwrite open and two columns
**Did:** 564f238 the CDB page's separate fab-log pills became one "Fab notes" button (a <details> menu listing config `logs`) beside Beamwrite; Beamwrite opens all steps and lays fields two to a row. Screenshots taken from a /tmp copy of the site (the owner stopped a check that put a test page in the live site folder: don't).
**Owner said:** "replace the two fab notes KATS01-02 which is not combined", "default to everything expanded", "two columns".

## 2026-12-12 · back end ("261114 back end 2"): Beamwrite rounds; the app's battery drain
**Did:** Beamwrite, many owner-directed rounds (7699a5b…2f8cf46): unaligned/aligned parts, boxless fields, grey derived values, xxx.xxx positions, Recalibrate (default on, labelled), per-write Copy (all fields, today's date), Beam (nA), DAC freq, Advanced fold (tilt, grids, fill), a Pattern config step 3 from the owner's notes (marks "x,y" numbered, beam settings moved from Setup, Mark type → Global marker; write 112's old cview keys joined). 2a5e80e power: html.pa-still pauses the Cyber panel's and Home scene's endless animations 8 s after a page opens; Cyber clock to minutes while still; front end told.
**Why:** The owner's screenshots; their battery page showed the web app at ~49% of the day's battery in 3h35m on screen.
**Open:** whether the drain falls; next suspect is the fixed bottom bar's backdrop blur while scrolling (app.css:259), and the 20 s/40 s polls.
**Owner said:** "web app starting to cost a lot of power on mobile devices, screen on".

## 2026-12-30 · back end ("261114 back end 2"): the API account is out of credit
**Did:** Diagnosed the failing digest: HTTP 400 "credit balance is too low" on every API-key call since 2026-12-29 15:20 UTC (digest 11 runs, mailbox 335, briefing 1, owl thinking 96). No code fault. Board item api-credit.
**Why:** Owner: "the digest run keeps failing".
**Open:** the owner tops up; then `sudo systemctl start digest.service` (allowed) and check mail's 34 unrated and the digest's ~480 unscored items clear, plus today's briefing. No low-credit push exists: offered. Also nature.com feeds answer 503 and CNBC 403 (partial runs before the outage).
**Owner said:** the line above.

## 2026-12-30 · back end ("261114 back end 2"): one failure email per cause
**Did:** `core/notify/email.send_failure` emails a digest failure once per cause (kv `digest.failure_told`; request ids and numbers ignored) and stays quiet until a run works (`failure_over`); a different cause still emails. The credit failure was marked as told; a real retry (run 24149) logged "skipped". Also a to-do test that had 2026 written in.
**Why:** the empty API account emailed the owner on every hourly retry.
**Open:** the top-up (Board api-credit).
**Owner said:** "Can you stop repeating email alerts in this case?"

## 2027-01-01 · back end ("261114 back end 2"): the owl had no date; the API credit is back
**Did:** 3dce9b9 the owl's prompt carried no date except the briefing's; with no briefing since 12-29 it drafted "Jan 3" for 2026 and the check said "already passed". `reply.now_line` puts `<now>` beside every question (after the cached blocks), and `_local_when` shows the year when it is not this one. Checked with a real Sonnet call (Sun Jan 3 2027, $0.046, kind test). Three to-do tests had 2026 written in. Credit came back ~21:55: mail caught up by itself, digest rerun by hand (run 25646, 1,352 scored, $0.087, emailed). Board api-credit removed.
**Why:** the owner's screenshot of "Couldn't draft that reminder: Sat Jan 3, 09:00 has already passed".
**Open:** no all-day reminders (a time is required; 09:00 picked): offered. A failed draft still follows a reply that says "drafted". CNBC feeds answer 403.
**Owner said:** "Why do I have this error? How to fix this?"
