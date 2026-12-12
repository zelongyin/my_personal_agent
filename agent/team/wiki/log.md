# Wiki handoffs (newest last)

## 2026-11-11 · wiki (Remote Control session pa-c7, the one that built the section on 2026-11-10)
**Did:** Wiki section with bottom bar and the Ox-gen etch recipe (`8eae4ac`), sideways-scroll fix (`2574b26`), titles from `agent_name` (`d8bf85d`), Diary row in README and Pixel-tech logo on Diary pages (`44af0db`). Today: reviewed the Diary kind; started a Team tab, then found the "wiki manager" tmux session already building one in the same tree and my `cat >` had overwritten its two untracked templates; backed out my overlaps, rewrote `wiki_team.html` and `wiki_team_role.html` to its data shape (its test passes) and handed the Team tab to it, uncommitted.
**Why:** owner wanted recipes checkable at the tool from the phone and a wiki that can grow tabs; the owner answered Yes to the Team-tab idea.
**Memory check (asked by the owner):** read `agent/team/README.md`, `shared/memory.md`, `wiki/charter.md`, `wiki/memory.md`, `wiki/log.md` (was empty), plus the last entries of `backend/log.md`, `wiki/board.yaml`, `wiki/suggestions.yaml`. Stale or wrong: `wiki/memory.md` points to [[pa-wiki-section]] which lives in `agent/team/wiki/notes/`, not `wiki/notes/` as the back end's message said (`wiki/notes/` is empty, so no Notes tab shows); the memory listed kinds recipes / notes / diary while Team was being added. Nothing else contradicted the code.
**Open:** the Team tab (wiki manager session to finish and commit; its working-tree changes to `apps/wiki/*`, `app.css`, five `style-*.css` are not committed). Two wiki-role sessions in one tree is a collision risk; one of them should stop taking wiki tasks. The owner's Yes on `team-wiki-tab` filed no construction request (the inbox has none), so no duplicate from that side.
**Owner said:** the wiki is private, "mark private later on if go online"; the wiki is a section with a bottom bar, "then in the wiki section there can be any tab later on"; asked every session to show which memory files it read.

## 2026-11-11 · wiki (Remote Control session, resumed in tmux)
**Read at start:** agent/team/README.md, shared/memory.md, wiki/charter.md, wiki/memory.md, wiki/log.md (empty until this entry), wiki/suggestions.yaml, wiki/board.yaml.
**Did:** 2026-11-10 shipped the Wiki section (8eae4ac: bottom bar Agent · Wiki, kinds recipes/notes, first page the ICP300 Ox-gen etch recipe transcribed from four photos), fixed the recipe page's sideways scroll (2574b26), titles take `agent_name` (d8bf85d), README lists Diary and Pixel-tech logo on Diary (44af0db). 2026-11-11: Team tab, the owner's Yes on the Ideas card (174e8fb): `wiki/team/index.html` shows shared memory and a card per role; `wiki/team/<role>.html` shows charter, memory, folded notes, handoffs newest first; `content.team_roles/team_shared/handoffs`, tabs() appends Team when agent/team/ has a role folder; tests pass a non-existent team dir so wiki-content tests stay pure (one line changed in apps/diary/tests/test_diary.py). Pixel-tech: the agent logo beside Team headings, pixel `.tm-note` boxes (rode in on 1399f7c).
**Why:** the owner wants to check tool recipes from the phone; the wiki is a section because more tabs will come; the Team tab lets them read what agents remember without opening the repo.
**Open:** owner to confirm two recipe details at the ICP300 (full name after "(from", whether Pump-out is a step or a Toolbox entry); Diary could get a timeline look if asked; two copies of this session ran at once on 2026-11-11 14:16–14:30 (tmux resume + Remote Control bridge) and collided on the Team templates, owner to decide which copy stays; Team tab pages are a plain render, no search yet.
**Owner said:** "mark private later on if go online" (the wiki is private); the wiki "might be a big tab", so it is a section with a bottom bar; Yes to the Team tab on the Ideas card.

## 2026-11-11 · wiki (Remote Control session pa-c7, now the role's only session)
**Read at start:** agent/team/wiki/memory.md and the two handoffs above, shared/memory.md (from the morning's read).
**Did:** the Team tab became a directory (`a84614e`): the index shows a Shared card, a member card per role (tinted initial, Owns line, facts · handoffs · last date) and a Latest-handoffs feed across roles; each member has a folder `wiki/team/<role>/` with Overview (charter, latest handoff, notes list), `memory.html`, `handoffs.html` (newest first, anchors h1… in file order) and `notes/<slug>.html`. `content.team_roles` now adds owns/invoked/last_date/memory_lines/hue, `handoffs()` adds date/who/id/summary and splits **Did/Why/Open** lines into paragraphs, `team_feed()` merges roles' handoffs. Pixel-tech rules for the cards, avatars and sub-nav.
**Why:** the owner: "Teams page on wiki currently looks kinda sketchy… make it look more like a normal teams page… put content of each role/item in subpages."
**Open:** the old flat pages `wiki/team/<role>.html` are gone from the build; nothing else. Recipe check at the ICP300 still waits on the owner (Board).
**Owner said:** "use the original rc sessions" (this one keeps the wiki role; the tmux copies were exited).

## 2026-11-11 · wiki (Remote Control session pa-c7)
**Read at start:** agent/team/wiki/memory.md and the handoffs above; the back end's request message; wiki/blog/ and wiki/notes/architecture.md.
**Did:** Blog kind (`8648c80`): `wiki/blog/<YYYY-MM-DD>-<slug>.md` with YAML frontmatter (title, date, author, summary; date falls back to the file-name prefix), `content.article()`; `wiki/blog/index.html` newest first with date, author, summary and a reading time; the article page runs at a 34 rem measure in the style's reading face with a Contents list from the H2s (markdown `toc` extension, `md_toc()`), a "Mentioned" box linking any Notes page whose title appears in the text (the first article → How the house works), and older/newer links. Tab order is now Recipes · Blog · Notes · Diary · Team. Pixel-tech: owl logo on Blog, article headings in the reading face. README documents the kind.
**Why:** the owner asked (through the back end) for a Blog section; the first article is the back end's "A home, not a tool".
**Open:** nothing on the Blog. Recipe check at the ICP300 still waits on the owner (Board).
**Owner said:** (relayed) long-form typography matters on the phone; the wiki stays private.

## 2026-11-11 · wiki (Remote Control session pa-c7)
**Read at start:** agent/team/wiki/memory.md and the handoffs above; the front end's request; `briefings` schema; apps/briefing/static/briefing.js (pickVoice, speak/stop).
**Did:** History tab, the owner's request relayed by the front end: `content.briefings(conn)` reads day/headline/text/model only (never `data`/`context`); `wiki/history/index.html` is a selection list (Briefing log, more can join); `wiki/history/briefings/index.html` newest first; `wiki/history/briefings/<day>.html` is an article (`.art.brf`, text escaped and split into paragraphs) with a Listen button whose inline script copies pickVoice and the Listen/Stop behaviour, hidden when speechSynthesis is missing. History is always a tab (database-backed, no folder), before Team. Caught a class clash: `.hist` is the Home histogram, so the briefing article is `.brf`. One line in apps/diary/tests/test_diary.py now expects the History tab. README rows for History and Team.
**Why:** Home's Agent chat takes the day's briefing out after Clear/New (ea1d224); every briefing should stay readable, and mail is mentioned, so private pages.
**Open:** front end to link "Earlier briefings" from the Agent card to `wiki/history/briefings/index.html` and to polish per style; a second History selection (Agent conversations from `briefing_chat`, grouped by `chat.history()`) is ready to add if the owner asks. Recipe check at the ICP300 still waits on the owner.
**Owner said:** (relayed) History tab, private; briefings as articles with date, headline, text; "system sound support" = the phone's own voice.

## 2026-11-11 · wiki (Remote Control session pa-c7)
**Read at start:** agent/team/wiki/memory.md and the handoffs above; grep of every consumer of `wiki_tabs` (base.html, core/web/build.py, the cryolab scene, briefing.js).
**Did:** the bottom bar has three sections (`ec21a4e`): Agent · Dev · Wiki. Dev (code-brackets icon) holds the house's writing and records: Blog, Notes, Diary, History, Team; Wiki holds Recipes and is reserved for knowledge documents. `content.KINDS` gained a section field, `SECTION` maps every kind, `section_tabs()` filters; pages moved to `<section>/<kind>/` (dev/blog, dev/notes, dev/diary, dev/history, dev/team; wiki/recipes stays); `wiki/<kind>/index.html` and `wiki/history/briefings/index.html` are redirect stubs so the Agent card's Earlier-briefings link still works. Shell: base.html renders `wiki_tabs` or `dev_tabs` by section, both set in `core/web/build.env()`; three buttons fit 390 pt (gap 1.25rem, min-width 5.5rem). README has a section column; two diary-test paths updated. Old `data/site/private/wiki/{blog,notes,diary,history,team}` folders removed from the live tree.
**Why:** the owner: rename the Wiki button to Dev with a dev logo, move Recipes to a new Wiki button "reserved for knowledge based documents later on".
**Open:** front end: the cryolab scene's Wiki door reads `wiki_tabs` (now Recipes only); a Dev door could use `dev_tabs`; briefing.js may link `dev/history/briefings/index.html` directly. `tests/test_sessions_notify.py::test_notify_role_runs_the_live_command_when_set` fails on this host independent of the wiki (back end's). Recipe check at the ICP300 still waits on the owner.
**Owner said:** "the wiki tab can be renamed to dev in the bottom panel (and a dev logo). the recipe tab move to a new wiki tab in the bottom bar, which is reserved for knowledge based documents later on."

## 2026-11-11 · wiki (Remote Control session pa-c7)
**Did:** back links (`apps/wiki/pages/_back.html`, `.back` in app.css): every subpage in Dev and Wiki opens with a chevron to its parent (recipe → Recipes, note → Notes, diary entry → Diary, article → Blog, briefing log → History, briefing → Briefing log, team member → Team, member subpages and notes → the member). The subtitles lost their parent links. Pixel-tech's `main>h1:first-child` logo selectors became `main>:is(h1:first-child,.back+h1)` so the logo survives the link above the heading.
**Why:** the owner: "there's no back arrows (one layer up) for articles in the wiki/dev".
**Open:** nothing new. Recipe check at the ICP300 still waits on the owner.
**Owner said:** wants one-level-up navigation on article pages.

## 2026-11-11 · wiki (Remote Control session pa-c7)
**Did:** the owner's "the wiki page didn't open": the bottom bar's per-section memory (`pa.section.*`) had kept a page that moved to dev/, so the Wiki button opened a 404. Fix (`git log -1 -- core/web/shell/app.js`): new key `pa.sect.*`, a remembered page must sit in its section's folder (wiki/ or dev/; agent = elsewhere), old keys removed; and `apps/wiki/build.py` writes a redirect stub at `wiki/<rest>` for every page built under `dev/<rest>`, so every old address lands on the new one.
**Why:** moving kinds between sections must not strand bookmarks or a phone's remembered page.
**Open:** nothing new. Recipe check at the ICP300 waits on the owner. Note to self: `git commit -- <paths>`, never a bare `git commit` after `git add`, since the shared index may hold other sessions' staged files (345df88 swept in the front end's calendar rename).
**Owner said:** "The wiki page didn't open now."

## 2026-11-16 · wiki (construction round #5) — Dev, Changes; the wiki listens for page.written
**Read first:** wiki memory and handoffs (in the brief). Nothing stale.
**Did:** 7420eee: Dev gains a Changes tab (`content.CHANGES_TAB`, after Furniture; `apps/wiki/pages/wiki_changes.html`, built in `build.py` beside Furniture for the real house only) listing `core.history.changes()` by day, redrawn live from /api/history with an Undo button where it reverses cleanly. b54f54b: `apps/wiki/signals.py` handles `page.written` (rebuilds the wiki once per batch), so the diary no longer imports the wiki builder; module.md lists it under listens and trigger. The module standard's step 2 records the signals round.
**Why:** requests #17 (house-history) and #18 (signals-round).
**Open:** nothing.
**Owner said:** (approved ideas house-history and signals-round).

## 2026-11-16 · wiki (Remote Control session pa-c7)
**Read at start:** shared/memory.md, wiki/memory.md, the last three handoffs, wiki/inbox.md (five messages: two FYIs, two owner replies on recipe-check, the architect's module-file fields).
**Did:** new recipe `wiki/recipes/oxgen-chamber-clean.yaml` ("Ox-gen chamber clean": 20260205 Chamber clean Ar Cl2 O2, rev 4, author slab, ICP300 #1; five steps, from two photos taken 2026-11-16 14:06); the duration (42 min) is computed, not read. The Ox-gen etch took the owner's answers: name "… (from slab)", Pump out removed as the system default (`2b5d555`). Board item recipe-check closed (`dc7cdbe`, only the removal staged; the app's other replies stay uncommitted). Inbox cleared; memory folded (stale recipe-check line replaced, shell-conventions line updated to three sections).
**Why:** the owner: "Can you add these to the recipe as ox-gen chamber clean", and their replies on recipe-check.
**Open:** nothing. apps/wiki/module.md unchanged: adding recipes changes no piece behaviour.
**Owner said:** "it is (from slab) in the title. and you can leave the pump out part out - that's system default."; "Closing this".

## 2026-11-20 · wiki (Remote Control session pa-c7)
**Read at start:** wiki/memory.md, the last handoffs, wiki/inbox.md (empty), the notes build block and template.
**Did:** Wiki gains a Devices tab (`c1cef2e`): kind `devices` (section wiki, `wiki/devices/<slug>.md`, rendered like a note through `wiki_devices.html` / `wiki_device.html` with a back link); pictures beside a page (`FIGURES` in build.py: png, jpg, jpeg, webp, gif, svg) are copied next to the built pages for Devices, Notes and Blog. `.prose .fig` in app.css gives a figure a white backdrop and a tap-to-full-size link; Pixel-tech puts the entanglement logo on Devices. First page: ATS, with the owner's Fig. S4 flux map (`wiki/devices/ats-flux-map.png`), a two-line intro and a reading of the map. module.md shows and flow list Devices; README has the row.
**Why:** the owner: "add a new ATS page in wiki (call it a device tab maybe) and put this ATS figure in it."
**Open:** the paper behind Fig. S4 is not recorded; the page asks the owner to name it.
**Owner said:** call it a device tab.

## 2026-11-22 · wiki (construction round #7)
**Did:** `98e1692` each recipe page ends with "Edit and versions": the file in a box, Save (checked, written, committed alone in git), and the file's versions with Bring back (a new commit with the old text). `apps/wiki/edit.py`, three routes in apps/wiki/routes.py, module.md routes and flow. New note `wiki/notes/slack.md` for request #31.
**Why:** requests #33 ("Give me a way to edit recipes in wiki. Use version control so I can roll back.") and #31.
**Open:** a save commits to main from pa-api, like Dev, Changes' Undo; it shows in Changes with Undo too. Memory read: wiki memory (brief); nothing stale.
**Owner said:** as quoted above.

## 2026-11-24 · wiki (Remote Control session pa-c7)
**Read at start:** wiki/memory.md, the last handoffs, wiki/inbox.md (the architect: my staged template deletion rode in 4a249ab; the furniture check flagged the diary's clock).
**Did:** four owner asks in `d20aaa4` and a fix pass. (1) Diary weekly: `cadence: weekly` in apps/diary/app.yaml, non-Sunday runs stop early (timer and ops/ untouched), module.md purpose/flow updated with the clock kept exact for the furniture check; the Diary tab groups by week. (2) History merges Changes: sub tabs Changes · Briefings, a 14-day chart by role, role filters, bookkeeping hidden by default, folded day cards with 4 per role and Undo; dev/changes redirects; `wiki_changes.html` removed. (3) Notes pin is a square button inside each card's lower-right. (4) Notes group sub tabs from `wiki/notes/groups.yaml` (House 3, Owl 5, Reports 2, Prompts 0) or `group:` frontmatter, Copy buttons on code blocks for prompt templates. Fix pass: Changes sub tab missing on its own page, colliding chart labels, centred day header.
**Why:** the owner: diary "too much content and users won't read"; merge history and changes and visualize/compress; pin inside the bubble as a concrete square button; groups of sub tabs in Notes, "I'm trying to add prompt template notes".
**Open:** no prompt notes exist yet; the Prompts group says how to add one. Diary writer is the back end's; told them.
**Owner said:** the four asks above.

## 2026-11-25 · wiki (Remote Control session pa-c7)
**Did:** History day cards overflowed on iPhone (owner screenshot): Safari sized the summary grid track to the nowrap preview lines. Fix in `wiki_history.html` (`f7262da`): `grid-template-columns:minmax(0,1fr)`, `min-width:0` on summary children, `overflow:hidden` on the card, header at full width. Checked at 390 px in Chromium, which never showed the bug.
**Why:** the owner: "Display error on mobile".
**Open:** confirm on the phone; Chromium cannot reproduce the Safari sizing.
**Owner said:** "Display error on mobile".

## 2026-12-06 · wiki (construction round #12, restart of #11)
**Read first:** shared and wiki memory, last handoffs (from the brief). Nothing stale.
**Did:** `ca28bbe` Dev, Furniture gains "Trials and workhorses" above The pieces: every piece with its phase chip, page opens, taps and runs of the last 14 days, and the owner's buttons (Make it a workhorse, Revoke, Bring back, Back to trial; each asks once). `apps/wiki/furniture.view` fills `h.phases` from `core/phases.listing`; styles `.fu-ph` in _furniture_style.html; design note `wiki/notes/piece-phases.md` (group House), linked from the wiki's module file.
**Why:** request #44.
**Open:** the list is built into the page and refreshed from GET /api/pieces on open; not checked at 390 px in the seven styles in this round.
**Owner said:** as quoted in the request.

## 2026-12-08 · wiki (Remote Control session pa-c7), working in the back end's apps/active at the owner's ask
**Read at start:** wiki/memory.md, the last handoffs, wiki/inbox.md (resource's SOP tab and `sop:` key; front end's Lab Overview hooks and Dev's Board tab removal; an unclaimed sites change in apps/wiki).
**Did:** `0568741`: with the Home feed on, the briefing and push notifications go to the feed instead of the chat. `store.notice()` files each push under one post per kind per local day (tag → mail / construction / reminder …), each push a house comment; the post's headline counts them, its text lists the latest five, it rises with its newest push (`_posts` sorts notices by `active_at`) and turns unseen again (`last_id`, feed.js `newest()`); Done starts a fresh one. The briefing posts every day, mode on or off. `store.FEED_ONLY` keeps both out of `thread()`. Reminders file the same way. `core/llm/turns.py` labels `notice` as house words; `pieces_since` leaves notices out. Round updates stay in the chat. Tests: apps/active/tests/test_notices.py. pa-api restarted, site rebuilt.
**Why:** the owner: "let the owl stop sending daily briefs and notifications to my chat and send instead to the tweet/post section… similar notifications should be aggregated together where the post just shows a summary and details shown as follow ups."
**Open:** uncommitted "sites" tabs work in apps/wiki (app.yaml, build.py, content.py, module.md, tests, wiki_site.html, tests/conftest.py) belongs to no session that has claimed it; it breaks three tests (diary tab list, two wiki tab assertions). Verified on a clean worktree that main plus 0568741 passes. Old push lines already in the chat stay until the owner refreshes it.
**Owner said:** the request above.

## 2026-12-12 · wiki (Remote Control session pa-c7), in the resource role's apps/gdocs at the owner's ask
**Read at start:** wiki/memory.md, the last handoffs, wiki/inbox.md (back end 12-08 on test_notices, now committed and passing; resource 12-11 on the run sheet's Recipes group and the cdb "+" on Lab Overview).
**Did:** `33c8b80`: the Circuit Fab Process run sheet (`kind: runsheet` in config/gdocs.yaml) now renders like a tool recipe. `apps/gdocs/runsheet.py` parses the copied doc's tables into stages, numbered steps (settings from `label = value` / `label: value`, multi-setting tab lines split, ratios like 45:15 left alone, colon lines as sub-headings, the rest as lists), notes with authors, between-table dividers and a trailing card; `link_recipes()` hangs recipes whose `sop:` key starts a step's title (Ox-gen → both Ox-gen recipes). `pages/runsheet.html` reuses the `.rx-*` recipe classes, Steps/Outline toggle (`pa.runsheet.view`), Refresh via sop.js, back link to Recipes, tab Recipes highlighted. Old step subpages still built. Module file, wiki/notes/sop-pages.md and tests/test_runsheet.py updated.
**Why:** the owner: "Can you display this run sheet like the Oxford recipe one?"
**Open:** alternative tools inside one step ("Optical Write on Heidelberg (ZY calibrated …)") read as a list line, not a sub-heading; the owner can end such a line with a colon in the doc to make it one.
**Owner said:** the request above.
