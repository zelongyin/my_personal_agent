# Construction handoffs (newest last)

## 2026-11-11 · construction (Remote Control session, "feedback review manager")
**Read first:** `agent/team/README.md`, `shared/memory.md`, `construction/charter.md`, `construction/memory.md` (log.md had no entries yet); Ideas card had no items for this role. Nothing stale, except memory.md did not yet record that round #1 ran or that the reminder is now daily; both folded in.
**Did:** Built the feedback inbox and build rounds over 2026-11-10/11: the briefing chat files build requests with a strict tool (`3d5773a`); the Feedback tab's Construction section, reminder settings and `construction.timer` (same commit); the worker and `repo_change` round runner with Deploy / Discard / Undo (`adc8ba7`, `a139158`). Verified headless `claude -p` under the login (~$0.17–0.25 per turn here). Round #1 ran and was deployed by the owner: mailbox dedupe of identical emails, 8 files, ~$3.11 nominal. Round costs are labelled by auth: under `builder_auth: login` the app and the push say "~$3.11 at API prices, on your Claude login", plain dollars under `api_key` (`c1ab611`, `8fd46d2`); source labels "chat" (owner-chat) and "ideas" in the Construction list.
**Why:** The owner wants to ask for changes from the phone, have them batched and built by a coding agent on a reminder cadence, and approve each build in the app. The owner saw round #1's $3.11 and looked for it on the API Console; it is Claude Code's list-price estimate on the subscription, not a charge.
**Open:** Two requests wait for round #2 (#1 numbered briefing list, from briefing-chat; #2 the owner's memory check, from owner-chat). Memory-in-rounds and handoff enforcement: owner said go on 2026-11-11 (relayed by the back end), being built in this session, next entry. The chat prompt is v2 (`chat.v2.md`). Lesson: my Makefile edit of 2026-11-10 dropped `diary.timer` because the line had changed under me (restored in `20bb49c`); `git diff` a shared file right before editing it. Note: `agent/team/sessions.sh` plus the bridge briefly ran two copies of this session; both implemented the cost label; the duplicates were exited by the back end and this entry merges the two handoffs.
**Owner said:** "I think the feature is good" (go for the worker, 2026-11-10 evening). Wants a regular push that summarises what is waiting and a place in the app to confirm; wants the round's cost labelled as an estimate when it runs on the login. Reminder set to daily 18:00 because many requests are coming in.

## 2026-11-11 · construction (Remote Control session, "feedback review manager") — memory-in-rounds
**Read first:** `shared/memory.md`, `construction/charter.md`, `construction/memory.md`, this log (one entry, merged from the two copies' handoffs). Nothing stale.
**Did:** Rounds now read and write the team memory: the prompt opens with a memory pack (shared memory, handoff format, each tagged role's charter + memory + last three handoffs; every role when untagged), read at build time. New `agent/team/roles.yaml` (path prefixes → role, longest wins; exempt paths). A round that changed code without appending a `## ` handoff to each touched role's `log.md` fails and is not deployable; a house without roles.yaml has no rule. Requests can be tagged at intake (`file_request(..., role=)`), the brief shows the tag, `payload.batch.roles` carries it. Tests: `tests/test_rounds_memory.py`, an end-to-end round in `tests/test_worker.py`. README and CHANGELOG updated; Board item team-memory-worker removed.
**Why:** Owner's go on 2026-11-11 (relayed by the back end): sessions are disposable, the folder is what the house remembers, and rounds built by `claude -p` must take part.
**Open:** Inbox request #2 (memory check) is the first round under the rule: check its handoff names the memory files it read. If the back end tags requests at intake, the shape is `role` inside the build_request attachment, one of backend | frontend | wiki | construction | games. The chat door does not tag yet; it could ask the model for a role in `file_build_request` later.
**Owner said:** go on memory-in-rounds; the bridge copies of the sessions stay, the tmux duplicates were exited; inbox #2 stays as the first test.

## 2026-11-11 · construction (Remote Control session) — two panels
**Read first:** `construction/memory.md` and the two entries above; nothing stale.
**Did:** The Construction section of the Feedback tab is two foldable panels, Queued (request field, waiting items, Queue a build, the brief) and Rounds (status chip, summary, diff, Deploy / Discard / Undo), both open by default, the fold kept per device in localStorage `pa.construction.panels`; each header carries a one-line subtitle (`638aea8`). Verified with `node --check`, a tag-balance check of the built page and the suite; no browser automation on the node.
**Why:** Owner request relayed by the back end: separate what is queued from what was built.
**Open:** A look on the phone in each style is the real check (Pixel-tech especially: the `▸` marker and the summary row). Round #2 (inbox #1 numbered-list briefing, #2 memory check) is still waiting to be queued; it will be the first round under the handoff rule.
**Owner said:** (via the back end) two panels, foldable, both expanded by default, fold remembered per device.

## 2026-11-12 · construction (Remote Control session) — duplicate idea requests
**Read first:** `construction/memory.md`, the entries above; nothing stale.
**Did:** `file_request` keeps one waiting row per thing asked: a Yes tapped again on the same idea (or Board item) updates the waiting row's text instead of adding another; the same words filed twice through the same door are one row; a request already in a round is handled, so asking again is new. Dismissed the four duplicate "diary-weekly" rows (8–11), kept #7. Test added.
**Why:** The owner tested reopen-and-confirm on an Ideas item and saw it five times in the Construction section.
**Open:** The Ideas route (back end's `api.py`) still calls `file_request` on every Yes; that is fine now, dedupe lives in construction. Round #2 still waiting to be queued (numbered-list briefing, memory check, diary-weekly idea).
**Owner said:** "The idea seem to appear 5 times in the feedback section."
## 2026-11-11 · construction (round #2, built by claude -p in a worktree)
**Read first:** agent/team/README.md, roles.yaml, shared/memory.md, construction/charter.md, construction/memory.md and the three handoffs above, through the round's memory pack. Stale: the pack's "Handoff format" block was empty because memory_pack split the README at the example's own `## ` heading (fixed); the charter's "the chat model never holds tools" is loose, it holds one filing tool, now one that only proposes; the memory line about inbox #2 being the first round under the rule was this round (removed).
**Did:** the chat door proposes instead of filing: the summary is stored on the agent turn (`briefing_chat.proposal`), shown under the bubble with File it / Not now, and `chat.confirm()` files the owner's edited or confirmed text with the owner's own question as the request; the brief quotes only owner-typed or confirmed text and fences headlines, fetched titles, unconfirmed summaries and the agent's thread lines in ```data blocks; `builder_env()` strips every name in .env.example and .env from the builder's environment (ANTHROPIC_API_KEY only under api_key auth); chat prompt v3 (`7509d39`). Tests: apps/briefing/tests/test_chat.py, tests/test_construction.py, tests/test_api.py, tests/test_builder_env.py.
**Why:** request #5, the architect's idea brief-owner-words, approved by the owner 2026-11-11; request #2's memory check is answered in the round summary.
**Open:** requests filed before this round keep the old shape (summary unconfirmed, shown fenced); the Construction list could show "confirmed" beside chat requests; `_verify` still runs the worktree's tests with the worker's environment.
**Owner said:** yes to brief-owner-words; asked for the memory check in this round.

## 2026-11-14 · construction (Remote Control session) — Restart, two boxes, picked rounds, Board replies
**Read first:** `agent/CONSTITUTION.md`, `shared/memory.md`, `construction/memory.md`, the last three handoffs, `construction/inbox.md` (five notes: architect on round #3's salvage, the manifest hold, one request per round; back end on chat.py thinking). Stale: none in memory; the inbox notes are handled and cleared.
**Did:** (1) Board replies (`8e8250c`): Enter keeps new lines in the Board reply and Ideas boxes, Ctrl/⌘+Enter sends (`data-enter="newline"` in the shell's rule); each reply has Delete (`board.unreply`, `DELETE /api/board/{id}/replies/{n}`), and a deleted work reply is withdrawn from the inbox unless a round took it (`construction.withdraw`); Board work replies on one item are separate requests now (the idea dedupe had folded them). (2) Feedback (`cde47a3`): Construction and Rounds are two boxes; each round is its own fold, closed by default; ticks pick what Queue a build takes (votes not taken stay waiting: the watermark is now the last round that took feedback); failed rounds get Restart (`construction.restart`): new round with the ticked requests, the rest handed back to the queue, optionally its votes and notes, its finished commits cherry-picked onto main (`repo_change._seed`, with a runner's note in the prompt either way); a cap stop reads "stopped at the round's cap ($10.00) after N turns" instead of "builder failed". (3) `57ce0de`: `_verify` reused the live .venv and let `uv run` sync it to the round's lock file; now read-only (`UV_NO_SYNC`) or a separate env when deps changed; deploy and undo run `uv sync --frozen` and restart the API when deps changed. (4) Restarted round #3 as #4 with #12 (chat history) and #13 (dateutil), #14 handed back; both old commits conflict with today's main (briefing.js, pyproject.toml), so #4 redoes them from `git show`.
**Why:** The owner asked for two boxes with each build folded, and to restart build #3 ("I still have opus usage left"); it had stopped at our own $10 cap, not the account's quota. The owner also reported the Board reply box could not take a new line and a sent reply could not be undone.
**Open:** Round #4 is building (started 19:00 PT); it was loaded before `57ce0de`, so its tests will install python-dateutil into the live .venv (additive, owner-approved package). #14 (manifest) is back in the queue and superseded by the module standard: the owner may dismiss it. #15-#17 wait, one per round, owner picks the order. The builder cannot `uv add` (not in ALLOWED_TOOLS); widening it is the owner's call. Calendar tests and `test_furniture` fail on another session's uncommitted calendar work, not on this change.
**Owner said:** "separate construction/queued and Rounds (previous) as two separate boxes … each build separately foldable, and folded by default"; "you have my permission to restart this round. Can also add a restart button there in this case."; on the Board box: "this doesn't let me switch lines and the reply is send, and i cannot undo that."

## 2026-11-14 · construction (Remote Control session) — review fixes
**Read first:** `construction/inbox.md` (the front end's review of the Feedback page; the architect's note on the Board item).
**Did:** A failed round whose stored summary is a fragment of Claude Code's JSON log (round #3) now shows "The builder stopped before it wrote a summary." with the raw log folded (`repo_change._summary_fields`, `log` in `rounds()`); waiting requests clamp to three lines, a tap shows all; times are 24-hour. Inbox cleared.
**Why:** The front end reviewed cde47a3 in Pixel-tech at 390 px and asked for these three.
**Open:** The architect quoted my Board item's values: an unquoted YAML value ends at " #", so `Request #14 …` showed as "Request". Quote any Board text that contains " #". Round #4 still building; #14 waits for the owner to dismiss.
**Owner said:** nothing new this time.

## 2026-11-14 · construction (Remote Control session) — round #4 made deployable
**Did:** #14 confirmed dismissed by the architect (owner's go on the furniture plan). Round #4 (restart of #3) finished, ~$6.22 nominal, 85 turns; its rebase onto main conflicted in `wiki/suggestions.yaml` and append-only team logs, so Deploy would have refused. Rebased it in its worktree: Ideas file kept as main's (owl-reactions stays on the card, answered), team logs and memory merged as a union, no duplicates; `make test` 261 passed, lint ok; job payload base/head/files/diff updated.
**Open:** Deploy is the owner's tap. If the owner replies on the Board before deploying, the API's uncommitted write to `wiki/board.yaml` clashes with the round (it edits that file) and Deploy refuses; a round should not edit board.yaml or suggestions.yaml, or the API should commit its writes. Worth a rule in the round prompt.
**Owner said:** (via the architect) go with the new furniture plan; #14 dismissed.
## 2026-11-14 · construction (round #4, the restart of #3)
**Read first:** `shared/memory.md`, `construction/charter.md`, `construction/memory.md` and the three handoffs above; nothing stale. Round #3's two finished commits were read with `git show` as the runner's note said (f3206cc, 251b20d); neither was on this branch, so both were redone against today's code.
**Did:** Request #12, "is this dialogue saved afterwards?" — the answer is yes, and it always was: every turn is a row in `briefing_chat` with its model, tokens and dollars, nothing prunes the table, and only the Clear button (that day only) or deleting the database removes a turn. What made it look otherwise was `chat.history()`: it listed only threads the owner had put away with New, so a day's conversation vanished from the card when the next morning's briefing arrived and could not be reopened. `history()` now returns every thread except the one open under today's briefing, keyed by (day, archived_at), newest first and dated by its last turn; the empty-history line under the card says what is kept; `apps/briefing/CHAT.md` has the plain answer under "Is the conversation saved?" (`baca4af`).
**Why:** The owner asked in the chat and the door filed it (#12, briefing-chat, 2026-11-12).
**Open:** `history()` reads the whole table and groups in Python. That is right while the table is a few hundred turns; if it ever grows, group in SQL or bound it to the last N days. The Active owl's own history (`active/history`) is a separate path and untouched.
**Owner said:** "Is this dialogue saved afterwards?" and "Can you file a request checking about this feature?"

## 2026-11-15 · construction (Remote Control session) — mail rules in the chat
**Read first:** `construction/inbox.md` (architect on #14; back end on #15 and the owl hold), `construction/memory.md`, `apps/briefing/module.md`, the back end's answer on the route shape. Nothing stale.
**Did:** `6486bc2`: the chat gets set_mail_rule (draft; a week when no end is given, 90 days at most, push only when asked), remove_mail_rule (draft) and list_mail_rules (reads the mailbox's `mail_rules` by SQL, declared under the briefing's reads); a card in the calendar's style (Save / Not now, Remove / Keep it) calls the mailbox's POST or DELETE /api/mail/rules only on the owner's tap. The tools are offered only while the table exists and only to callers that pass `mail_rules=True`: `ask()` (the old Agent chat) does, the owl's `reply.py` does not. Withdrew #15 (built outside a round by the back end).
**Why:** Owner request relayed by the back end: "treat AMO seminar emails as high priority this week", with pushes, and "what rules are on?" / "stop that".
**Open:** The owl needs two lines in `apps/active/reply.py` (frozen for the trial until Tue 2026-11-17 06:30): `mail_rules=bchat.mail_rules_ready(conn)` on its reply call, `"mail_rule_draft": bchat.mail_rule_draft(r.mail_rule, conn)` in `say()`'s return; the card already renders on the owl's path. Asked the owner. My API restart loaded the back end's uncommitted mail-rules routes and table (owner-only, checked); their WIP still fails three tests.
**Owner said:** (relayed) wants the owl to change mail preferences for a while, with push notifications.

## 2026-11-15 · construction (Remote Control session) — mail rules in the owl
**Did:** On the owner's go during the trial, the owl got the mail-rule tools (`f2b9773`): its answer, the kept-aside trial model and the test question all pass `mail_rules=bchat.mail_rules_ready(...)`, so both arms see the same tools; `say()` returns `mail_rule_draft`; a draft counts as an answer. Card wording (`1f97877`): a rule covers mail that arrives from now on; a malformed request's first error shows. Back end told.
**Why:** Owner: "Now - I need to test tmrw".
**Open:** The owner tests tomorrow; watch the owl's first real rule (does it set `until` for "this week" to Sunday, push only when asked). The trial now runs with three more tools for both models from 2026-11-15 evening; worth a line in the trial review.
**Owner said:** "1. Now - I need to test tmrw".

## 2026-11-16 · construction (Remote Control session) — kept drafts, Stanford mail, 5-minute mail
**Read first:** `construction/inbox.md` (back end: mail rules committed 7b4d09b, shadow drafts 130771f), `construction/memory.md`.
**Did:** (1) `9385cf7`: a draft card in the owl's chat lived only on the open page; now drafts are kept with the answer (`active_messages.drafts`), redrawn after their message, cleared by any tap (`POST /api/active/drafts/{id}/{kind}`, in the new `apps/active/routes.py`). (2) The owner's Board reply on Stanford mail was received on 11-12; the back end confirmed forwarding and removed the item with its replies, which is why it no longer shows. Forwarding works (44 messages since). My earlier "Stanford mail not connected" came from a stale note. (3) `7d9744c`: mail checked every 5 minutes (owner's go); measured: empty checks cost nothing, the owl only steps on new items.
**Why:** Owner: "I cannot see the calendar confirmation after a while", "check if and why the feedback are not correctly rendered", "You can adjust mail to every 5 min".
**Open:** The EBPG1 draft from before this fix was never stored; the owner asks again. The old (non-active) Agent chat still drops drafts on redraw. A closed Board item takes its replies out of sight; house-history (#17) would show them.
**Owner said:** the three lines above.

## 2026-11-16 · construction (Remote Control session) — time zone and the feedback module
**Read first:** `construction/memory.md`, `construction/inbox.md`, `agent/CONSTITUTION.md`, `wiki/notes/module-standard.md` (pages, routes, frame lines), `core/furniture.py` (what counts as debt).
**Did:** `de2ef56`: `tz: auto` (core/config.system_tz from /etc/localtime; /etc/timezone was stale UTC); mail triage gets local send times with weekday and offset, which fixes the NEMO Sunday→Monday event; triage prompt v5 reads the owner's event verdicts and notes (`event_feedback`), so a "Not for me" teaches the next check. `8ca74d1`, `94a289f`: the feedback module. A piece `apps/feedback` that owns nothing and reads every kind of feedback (votes, notes, Done marks, event verdicts, owl ratings, Board replies, Idea answers, build requests, mail rules) into one page, by day, with tags from records: a frame ledger `feedback_uses` written only through `core/feedback_uses.used` (receipts from the paper scorer, mail triage, event finder, morning briefing, build rounds; backfilled for rounds 1-4), the owl's distill inputs, the inbox's request→round link. Old timeline removed from app.js. Checked at 390 px in Pixel-tech. `f68f02e`: three Ideas (unlike removes a wrong event, closed Board items kept, search feedback).
**Why:** Owner: "make time zone a setting … calibrated from the system"; "keep track of how the feedback flows … little tags … each day foldable … You'll be in charge of the whole feedback module".
**Open:** Most entries read "Not read yet" until each reader's next run (triage on new mail, scorer 06:00, briefing 06:20). Nothing folds feedback into profile.md: that is #16, in round #5 now; its proposals should cite `feedback_uses`. Closed Board items lose their replies (idea feedback-closed-kept, back end's piece). The owl's mail rule for "EBPG, EBL" matches only "EBPG". Round #5: if it stops at the cap, offer Restart with #18 alone (architect's advice).
**Owner said:** the lines above; "the module should meet the architectural constraints from our released constitutions and architectural notes".

## 2026-11-16 · construction (Remote Control session) — feedback Trends
**Did:** `e003766`: a Trends fold on the Feedback box: totals, share used or acted on, 👍:👎, a bar per day (from the first day with feedback), a weekly table (also the chart's numbers), outcomes by each entry's most active tag (`feed.stats`, `feed.outcome`). Answered: tags are made by code, zero tokens; feedback costs tokens only where readers put ~30 lines into their own prompts.
**Open:** The owner said yes to the three feedback Ideas (requests now waiting: unlike removes a wrong event, closed Board items kept, search feedback). Emoji render on the phone, not in the server's headless browser.
**Owner said:** "Are the feedback tags created by programs or LLMs? … would be helpful to have some statistics".

## 2026-11-16 · construction (Remote Control session) — deploy order, undo, profile tags
**Did:** `b0d4587`: deploy and undo save the record as soon as main moves; sync, cleanup and rebuild run through `_after` and write failures into `problems` (round #5's Deploy had left main moved and the round "ready"; the back end finished it and fixed uv's path in `025bec0`). Undo refuses only on edits to files it reverts, and on an empty range. `_dirty()` replaces `_git(status)` in both clash checks: `_git`'s strip() ate the first path's first letter. `5482a45`: the taste distiller (round #5's #16, apps/taste) leaves receipts; a vote cited in an approved profile.md line (`<!-- votes: … -->`) is tagged "In profile.md".
**Why:** Back end's report of round #5's deploy; the owner's ask to see which profile a vote went into.
**Open:** None of the new taste proposals is approved yet, so no vote shows "In profile.md" until the owner approves one (Dev, Feedback, Taste).
**Owner said:** (via the back end) asked for round #5's deploy to be finished.

## 2026-11-16 · construction (Remote Control session) — briefing in the owl, no cap today
**Did:** `73a6080`: the briefing sends `briefing.written` (new kind in core/signals.py) and the owl says it in its chat (apps/active/signals.py; model "briefing"; waits while the mode is off; heard at each look before quiet hours). "No cap today" under the chat and on Settings, Agent lifts the owl's dollar caps until local midnight (kv `active.uncapped_day`; count cap stays). Staged the two module files and settings.html as HEAD plus my lines, since another session (architect: flow sections; someone: settings.html) had uncommitted edits there.
**Why:** Owner: "Give the owl an option to ignore spending cap today"; "the briefing is not displayed today … merge them … let the owl say that".
**Open:** The first briefing in the owl's chat is this morning's (06:20); yesterday's is skipped by design. Owl changes made during the trial at the owner's word; the trial review should note the briefing messages.
**Owner said:** the two lines above.

## 2026-11-17 · construction (build round #6)
**Did:** `bcaa8a4` a 👎 on a From the agent event deletes it at Google at once, with Undo (`calendar.write.remove_contained/restore`, routes in new `apps/calendar/routes.py`); Calendar page gets + Add event and Edit/Delete in the event box (own Google calendars only). `b98f2fb` event verdicts reach the mail reader with the event's date and the mail's send day. `435fcb6` Board keeps closed items with replies (`wiki/board-closed.yaml`, gitignored, written by `board.keep_closed` at every write and `make site`); Feedback shows those replies tagged "Item closed". `f53439b` Build now on the chat's request card: files and queues a one-request round; the runner sends `round.update` (frame kind, `FRAME_SENDS`) at start and end, and the Agent chat and the owl say it with the cost; owl tool `edit_mail_rule` + mailbox `PUT /api/mail/rules/{id}` (`rules.change`, old rule kept off on record). `6ed236c` feedback search (page box + owl `search_feedback`). `21fd4a0` `push_log` + Past notifications on Settings.
**Why:** requests #19–#28.
**Open:** #25 (slow open on the phone) not changed: sw.js waits up to 2.5 s for the network before the cached page, per file; worth measuring on the phone before touching. #27: the intraday timer is in ops/ (every 10 min 06:30–13:00 weekdays) and the run rebuilds the Markets page only while the market is open; I could not read the live runs table from the round. Architect should review `FRAME_SENDS` in core/signals.py (the frame now sends one kind). Memory read: shared + construction (brief); none stale except "owl off-limits until trial ends" (ended 11-17 06:30).
**Owner said:** "Yes I'd like a new tool so that you can send direct message too that the constructions build immediately."

## 2026-11-17 · construction (Remote Control session) — round #6 review
**Did:** Reviewed the back end's fence (fa11c2a): both regression tests pass and fail with the fence off. Added one guard: a fenced line's own <data> or </data> tags are defused (`core/llm/turns._defused`), so a line cannot close the fence early; test in tests/test_signals.py. 331 tests, lint clean, debt 29 with 0 new.
**Why:** The architect's review of round #6: house lines and the briefing must reach a tool-holding model only as data.
**Open:** Owner deploys from Feedback, Rounds.
**Owner said:** nothing new.

## 2026-11-20 · construction (Remote Control session) — the Agent chat remembers its own saves
**Did:** `869eb2e`: `apps/briefing/chat.done_lines` (the owl's words, apps/active/reply.done_lines, f90ce94) writes a model='house' row after each note saved, welcome set or look change in `ask()`; the next answer reads it as fenced data. briefing.js draws model='house' rows as small notes, not owl bubbles (round #6's round lines too). Test added.
**Why:** The architect found the owl denying a save it had just made; the back end fixed the owl and flagged the same gap here.
**Open:** None.
**Owner said:** nothing new.

## 2026-11-22 · construction (build round #7)
**Did:** `ccc32ec` apps/briefing/chat.py: the tool loop keeps action calls from every round and answers propose_event with its place in line, so one answer drafts up to five events, a card each (`event_drafts`); EVENT_TOOL says to call it once per event and that a multi-day event is one call with end_date. Also `1b2cf9e` (cleared topics, back end's paths), `060e8bc` (chat times), `98e1692` (recipe editing, wiki), the Slack note.
**Why:** requests #29, #30, #31, #33, #34.
**Open:** each extra event draft costs one more model call (~4¢ Opus). Votes 1–2 (WeGreened immigration mail scored 9) were marked useful, so no change. Memory read: shared + construction (brief); nothing stale.
**Owner said:** "Allow the owl to do multiple steps (like create two calendar events)".

## 2026-11-23 · construction (Remote Control session) — reminders in both chats
**Read first:** `construction/inbox.md` (back end's reminders note, a7e86a8; older notes handled), `construction/memory.md`.
**Did:** apps/briefing/chat.py: set_reminder (draft: `at` local or `in_minutes`, text), list_reminders (read, with "Now:" in local time), remove_reminder (draft), offered while `active_reminders` exists and the caller passes `reminders=True` (the Agent chat and all three owl calls do); `reminder_draft` checks the time (future, at most a year) and text; card in briefing.js (Remind you <when>: <text>, Save / Not now; Remove / Keep it) books through POST /api/active/reminders with source owl or chat; in the Agent chat the tap also calls the new `apps/briefing/routes.py` POST /api/brief/chat/reminder-noted, which writes a house line from the table. Owl keeps reminder drafts like the others; trial review counts them. Module file: reads active_reminders, the new route, a true tool count. Tests in both pieces.
**Why:** Owner (11-23), via the back end: "Owl able to book a notification at certain time".
**Open:** `in_minutes` exists because the Agent chat's "Today is" line is the briefing's 06:20 time, so a relative time is computed by the house, not the model.
**Owner said:** the line above.

## 2026-11-25 · construction (build round #8): seventeen tools into ten, and the hour-long cache
**Did:** Request #41, the merge. apps/briefing/chat.py: ten tools by kind. Drafts: `calendar` (was propose_event), `mail_rule` (set, edit, remove as `action`), `reminder` (set, remove), `build_request`. At once: `save_note`, `settings` (change_settings and set_welcome; the look fields are enums, the values left the prose). Lookups: `list` (`what`: events, builds, mail_rules, reminders; replaces four tools), `search_items`, `search_feedback`, `read_memory`. `tools_for()` builds the set; the parser fills the same Reply fields, so every card, route and the page script are untouched and no ability was added. New prompt `prompts/chat.v4.md`, written for the owl in both modes: it promises only the blocks it is given, names each tool as it is, and no longer says it cannot change settings. Request #40 in the engine: the Agent chat's material is cached for an hour (`CACHE_HOUR`), and later calls of a multi-step answer mark the newest tool result (`tail_cached`). Tests: every old action through the new tools, the ten names, the tool text (under 10,950 characters, from 14,600), the 1h price.
**Why:** the owner's yes to owl-tools-merged and owl-cache-hour.
**Open:** Not done: moving the chat engine, its routes and its table into apps/active with the owl's import of the briefing gone (the plan's "How", step 4). In a round the builder may only Edit and Write files (python, cp and sed -i are refused), and the move is a rename of a 1,100-line file plus eight routes out of core/web/api.py, two module files and the debt list; done by hand-retyping it would have spent the round's cap without a safe result. It wants a live session or a round whose builder may `git mv`. After deploy the owner should ask each chat for an event, a mail rule, a reminder and a new look. Not run against the live API here. Memory read: shared, construction (brief); the #40 line was a to-do and is now a record.
**Owner said:** "Yes should we start a tool merge?"

## 2026-11-25 · construction (Remote Control session) — round #8 review, requeue
**Did:** Reviewed round #8 after its deploy (missed before): 1h cache writes at 2x in usage_cost, reply.cache_minutes 60, CACHE_HOUR marks, fence tests and the full suite pass, no new debt. `fed742d`: Back to the queue on each request of a finished round; requeued #36, #37, #38, #42 (round #9 left them for after round #8). Board item owl-requests-after-8 now asks the owner to queue them (`a742126`).
**Why:** Back end: round #8 deployed, the four requests need queuing again, and the app had no way to reopen them.
**Open:** #38 waits on the owner's answer to the back end (the owl drafts a calendar-policy line as a card the owner saves).
**Owner said:** (via the back end) asked whether the owl can change calendar rules.

## 2026-11-28 · construction (build round #10): a reader the caller hands over, and the calendar_rule draft
**Read first:** shared, construction memory and handoffs (from the brief). Nothing stale.
**Did:** apps/briefing/chat.py: `tools_for(..., reader=)` and `ClaudeChat.reply(..., reader=)`: a caller's lookups replace the tools named in `reader.replaces` (the owl: search_items, read_memory → search_house, open, ask_web) and are answered by `reader.run`; with a reader an answer may take six model calls (READER_ROUNDS). New draft tool `calendar_rule` (add/edit/remove a numbered rule of config/calendar-policy.md), `list` what `calendar_rules`, `calendar_rule_draft()` (before/after, checked against the file, writes nothing), `Reply.calendar_rule`, the card in briefing.js, draft kind in the owl's store. Mock: `calrule:` and `look:`. Prompt chat.v4.md names the new tools (edited in place). Tool text 11,0xx characters, test bound raised by 800 for the new tool.
**Why:** requests #36, #37, #38.
**Open:** #42 not built (see the back end's handoff). After deploy, ask the owl "exempt Plassys maintenance from the calendar filter", tap Save, then "list the calendar rules".
**Owner said:** as quoted in the requests.

## 2026-12-04 · construction (Remote Control session) — tickets, deployed signal, connectors, feedback note
**Did:** `e6e789f`: round.update has status `deployed`, sent by Deploy; round_said gives it a line; both chat listeners skip a status with no words instead of writing an empty line; tests. Proposed to the back end a Board listener that answers and closes owner tickets on `deployed`. Ran the connector check at the owner's ask (six work, Docs and Sheets untested, Slack, Zoom and research connectors need sign-in; answered on Board connectors-signin); my first run's `timeout` left child runs eating memory until the architect killed them (lesson in memory, 93cc660). `05aa8a5`: the feedback piece's design note, wiki/notes/feedback.md, linked from its module file.
**Why:** Back end's note on owner Board tickets; the owner's "check if the claude connector works"; the furniture check's note that the feedback piece had no design note (constitution rule 2).
**Open:** The Board listener for tickets waits on the back end. Slack, Zoom and the research connectors wait on the owner's sign-in.
**Owner said:** "check if the claude connector works."

## 2026-12-06 · construction (build round #12, restart of #11): the todo draft tool
**Read first:** shared, construction memory and handoffs (from the brief). Nothing stale. Round #11 failed only because no handoff went into the resource log (it touched apps/games/module.md); its commits no longer applied and were redone by hand.
**Did:** `7c523ec` apps/briefing/chat.py: twelfth tool `todo` (draft: text, due), `Reply.todo`, `todo_draft()` (cleaned, 300 characters, a readable day or an error, writes nothing), mock `todo:`; chat.v4.md names it and says it only adds; the card `todoCard` in briefing.js (also drawn in post threads through paCards), a failed Add is said on the card. Tool-text bound raised by 700. `ca28bbe` only adds `phase: workhorse` to apps/feedback/module.md.
**Why:** request #43.
**Open:** none. The builder here cannot run `git cherry-pick`, `git apply`, `git checkout <id> -- path` or `sed -i`; `git show <id>:path > path` works for new files.
**Owner said:** "Yes file the request"; summary and check as quoted in the brief.

## 2026-12-07 · construction (Remote Control session) — mail bundles, the double defense event
**Did:** `c7c66a0`: Mail page bundles similar mail: what one of the owner's rules matched (2+, keyed on the rule's words) or one list's mail (3+); a card with the highest priority, "N emails, <dates>" and the newest subjects without tags (code, no model); Top and each kind group; Mark all done; links open their bundle. Top went from 23 cards to 11. The Yawen Xiao defense: the TIME CHANGE mail added a second event at 10:00 instead of moving the 9:00 one; 👎 with a note and removal of the stale 9:00 event the page's way (write #82 restores it). Sent the back end two fixes (calendar update-not-add on a same-title same-day newer mail; keep struck-through text in mail body_text).
**Why:** Owner: "similar mails should be grouped together with a brief summary, and I can expand to view the specific ones"; "why is there two events created by the agent? … check and add feedback".
**Open:** The two fixes wait on the back end. The bundle's score isn't in Pixel-tech's box style.
**Owner said:** the two lines above.

## 2026-12-07 · construction (Remote Control session) — the week view zooms
**Did:** Calendar's Week view is a screen-tall box with both scrollbars: the whole day (0–24) fits at first; the wheel (PC) or a pinch (phone) zooms the hours around the pointer, up to 10×; − / Whole day / + buttons; Shift or sideways scroll pans the days; one finger pans inside the box and never switches tabs (`data-noswipe`). Day headers stick at the top, hours at the left; event title lines recount at each zoom. `timegrid` now always spans 0–24.
**Why:** Owner: "by default i can look at the whole day's event (24 hrs range) and if i zoom it in i can start to see the event blocks expanded … always show 3 days at once … only swiping outside the calendar area switches pages."
**Open:** not tried on a real iPhone yet; zoom is not remembered between visits.
**Owner said:** the line above.

## 2026-12-07 · construction (Remote Control session) — event notes editable; only all-day events at the top
**Did:** The Calendar's Add and Edit form has a Notes box. A changed note is written to Google as plain text, and an emptied one clears it. An edit from the page writes Place exactly as given, so an empty box clears it too (`notes`, `exact` in routes.py and write.check). The owl's drafts keep their shape. Week view: timed events of any length now sit on the hour grid, cut to each day; the top strip holds only all-day events (LONG_MIN removed).
**Why:** Owner: "there's no way i can edit the content of calendar events"; "events like ZY-JJ is still showing at the top … only whole day events get showed there."
**Open:** an edited note loses Google's HTML formatting (links stay as URLs). apps/diary's tab test fails because of the wiki role's uncommitted content.py work.
**Owner said:** the two lines above.

## 2026-12-07 · construction (Remote Control session) — long events are a band behind
**Did:** Week view: a timed event of 4 hours or more (`BAND_MIN`) is drawn as a faded, striped band behind the column. Shorter events are laid out among themselves at full width on top, set in .55rem where a band covers them (`on_band`). The class is `long`, because Pixel-tech already styles `.band`. Offered the owner a narrow side rail as the other option.
**Why:** Owner: "let long events like ZY-JJ not squeezing other events to the sides".
**Open:** the owner picks band or rail.
**Owner said:** the line above.

## 2026-12-09 · construction (Remote Control session) — notice posts say what they are about
**Did:** `store.notice` keeps each push's head in the comment's `headline` (`_gist`). For mail the head is the subject and the detail is "sender: summary"; for a reminder the head is its words; anything else keeps its title. `summarize_notice`: one push gives its head over its detail; several give "newest head, and N more" over a list. The "Priority mail:" prefix is dropped because the card's label already names the kind. Open notice posts were backfilled from `push_log`.
**Why:** Owner, with a screenshot of "Priority mail: noreply · noreply": "This post title should reflect the content."
**Open:** none.
**Owner said:** the line above.

## 2026-12-11 · construction (Remote Control session) — the public note only answers a tap
**Did:** `core/web/shell/app.js`: on the public entrance, a refused write still gets a quiet 403, but the "Not from the public entrance" note shows only when the request follows a tap (`navigator.userActivation.isActive`; without that API, it shows unless the request is keepalive). Every page's use-count POST (`api/pieces/seen`) had been popping it up.
**Why:** Owner: "this bar is always popping out when i visit from the public entrance".
**Open:** none.
## 2026-12-10 · construction (round #13)
**Read first:** shared memory, construction's and back end's memory and last three handoffs (from the brief). Nothing stale for this work.
**Did:** c87ab61 request #46: the chat's `todo` tool drafts ticking, unticking, changing (words, due day, or clearing it) and removing an item, not only adding; `list` gains `todo`; an item that fits several lines (or none) is answered at once with the candidates and no card, so the owl asks which one; chat.v4.md's todo line rewritten. The card (briefing.js todoCard) sends the line as read to POST /api/todo, so a list changed since gets 409 and nothing is written. Tool text budget in the test raised by 600 characters.
**Why:** Owner: "to-do items. you should have the access to edit stuff … i think the agent chat should be able to do many things in general."
**Open:** the owner also asked where else the chat should have access; not answered in code. Candidates for an Ideas card: editing the owner's notes, Board replies, feed sources (pause/unpause). Matching is plain substring on the item's words.
**Owner said:** the line above.

## 2026-12-12 · construction (Remote Control session) — the owl tells the owner what the calendar added
**Did:** New signal `event.written` (core/signals.py), sent by the calendar's event.found handler for each event it adds to From the agent or moves. Key is the cause, so the origin stays the mail's (outside), hop 1. The owl's listener files it under the day's **Calendar** notice post (`store.notice(..., pushed=False)`: no push, not counted in pushes_today), headline the event name, line "Added to From the agent · Fri Dec 18, 18:00–19:00 · place"; with the feed off it is a chat line. Both module files declare it; design note in wiki/notes/home-feed.md. The handler's parameter was renamed to `sigs` so `signals.send` matches the furniture check.
**Why:** Owner: "let the owl send an automatic message when it created an event, like an event in the From the agent calendar".
**Open:** no phone push, by design; add one if the owner asks.
**Owner said:** the line above.

## 2026-12-12 · construction (Remote Control session) — added events are pushed too
**Did:** The owl's `event_written` now pushes each added or moved event ("📅 <event>", "Added to From the agent · <day, time> · place", tag `calendar-<signal id>`, opens Work, Calendar). `push.sent` files it under the day's Calendar post, like every push. Removed the short-lived `pushed=False` option from `store.notice`.
**Why:** Owner: "Yes, phone push too."
**Open:** none.
**Owner said:** the line above.

## 2026-12-12 · construction (Remote Control session) — tests blanked the live Calendar page
**Did:** Cause of the owner's empty Calendar page (02:42 and 03:18): my `test_an_event_heard_from_mail_tells_the_owl_it_was_added` ran `on_event_found`, which ranks and runs `cbuild.build(conn)` into the live site from the test's database. Every `make test` replaced work-calendar.html with "0 events, 1 set aside". The test now stubs build and rank_new. `tests/conftest.py` points `settings().paths.site_private/site_public` at tmp in every test, so no test can write the live site again. The list's time column is wider (5.9rem, gap .85rem) so mono times don't touch titles. The week box's ResizeObserver runs fit once a frame.
**Why:** Owner: "The calendar page stopped showing anything" (twice); "a little more space" between time and title.
**Open:** none. Lesson: a handler that builds pages must be stubbed in tests; the conftest guard now catches it.
**Owner said:** the lines above.
