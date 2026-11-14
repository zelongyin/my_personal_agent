# Back end memory

## State of the house (2026-11-11)
- Furniture live: digest (06:00), briefing (06:20, Sonnet, follow-up chat under the card capped $0.30/day, ~$0.01 a turn after the first), mailbox (every 30 min, Gmail IMAP read-only, Haiku triage, push for priority ≥ 8), markets (14:30, Twelve Data primary; Alpha Vantage is rate-limited and only a fallback), diary (23:30, Sonnet, ~$0.015 an entry, writes `wiki/diary/<day>.md`), board (static, from `wiki/board.yaml`). See [[pa-phase1-status-2026-11-09]].
- All nine systemd units are enabled; the sudoers whitelist `ops/deploy/sudoers-pa` was installed 2026-11-11, so `make install-units`, service restarts and `journalctl -u` run without a password.
- Phase 1 acceptance passed: 2026-11-11 to 11-13 ran unattended (11-12's digest partial: arXiv listed nothing on Veterans Day); Board item removed 2026-11-14.
- SSH to pa-node-1 accepts the `zelong-home` key and the owner's MacBook key (added 2026-11-11); password auth and Tailscale SSH are off.
- Stanford mail: Office 365 tenant blocks IMAP and app registrations; the owner has not decided on forwarding. Gmail is read over IMAP with an app password.
- A claude.ai subscription cannot power the app (no API); the pipeline uses the Console key, the construction builder uses the Claude Code login.

## How things are done here
- The team's sessions run through the Remote Control bridge in tmux `pa`, window `rc`, on pa-node-1 (`agent/team/sessions.sh` restarts it). Resuming transcripts by hand while the bridge runs makes duplicate sessions (2026-11-11 lesson); a brand-new session (`claude` in a tmux window + `/remote-control` + `/rename`) is fine, that is how the architect session was started.
- Owner-facing channels from Home: Board (`wiki/board.yaml`, needs action) and Ideas (`wiki/suggestions.yaml`, yes/no/feedback written back by the API). The diary reads the day's handoffs from `agent/team/*/log.md`.
- Feeds behind a browser check: use the hosting platform's official API, never spoof. `RssFetcher` accepts a WordPress.com `/sites/<site>/posts/` URL and maps the JSON to items (guid = RSS guid, dedup holds). Shtetl-Optimized is on this way since 2026-11-11.
- Schema changes go in `MIGRATIONS` in `core/db/__init__.py`; per-app tables are fine (`briefing_chat`).
- Provider errors can echo API keys: pass anything stored, shown or sent to a model through `core.config.scrub`.
- Construction reminder is daily at 18:00 since 2026-11-11 (was weekly); the owner queues the round from the Feedback tab.
- A Yes on an Ideas item files a request in the construction inbox; the next queued round builds it. Nothing runs immediately.
- Model prices come from `settings.llm.prices_usd_per_mtok`; every call records cost.
- Template track: owner config in `settings.yaml owner:`, Jinja globals `agent_name`/`owner_name`, `make doctor`, `/setup` skill. Not publishing yet; fresh git history at publication. See [[pa-template-direction]].
- Systemd unit templating (`ops/systemd/*.in`) is designed but waits for the owner's go-ahead.
- Calendar: apps/calendar reads iCloud over CalDAV (APPLE_ID + app password in .env); server expands recurrences; cache table events is replaced per calendar each sync; Work tab is private only. Owner's iCloud calendars are nearly empty (nothing after 2024-09). Writes need the owner's explicit yes.
- Calendar policy: config/calendar-policy.md is the owner's; policy.py ranks each event once (event_scores), low_threshold in app.yaml folds <5. Google Calendar reads via the house OAuth client (scopes gmail.send + calendar); iCloud is nearly empty; Exchange waits for a published link.
- Owner said yes to a longer Sunday diary (week in review); built in round 2 (diary prompt v2). Idea removed from the card.
- Stanford feed times are right (owner confirmed); Outlook on the web displayed them in Hawaii time. calendar.timer enabled by the owner 2026-11-11 23:30.
- Since round #2 (2026-11-11): the briefing is a numbered list (brief.v3, `write.numbered_lines` keeps lines); the digest reader runs score.v2 with the owner's last 30 votes as `<votes>` examples and mail triage runs triage.v2 with the last 30 Done marks and mail votes as `<examples>`; the diary writes a week-in-review on Sundays (diary.v2, `collect.week`, `weekly_max_words`, `--weekly`/`--daily`).
- To-do: `apps/todo`, one owner file `data/todo.md` (gitignored, 600; bootstrapped 2026-11-12 from the owner's note + Reminders screenshots), line-by-line edits over `/api/todo` (tokens: @date[Ttime], @yearly/@every N, !, (added …)); `tests/conftest.py` only guards tests under `tests/`, so app tests patch `todo.FILE` themselves.
- iCloud Reminders/Notes: no API (CloudKit only); CalDAV shows just Apple's stub list; shared icloud.com links need sign-in. Don't retry.
- Digest retry: `--retry` + digest-retry.timer (hourly 07:15–13:15); arXiv "listed nothing" = holiday/index lag, not a block (check arxiv.org/list/<cat>/new's date); the email is held for arXiv until 13:00. Pages are built before finish_run, so run errors are written to the row first.
- Calendar: never let an account error escape `sync()` (httpx errors ≠ CalDAVError); `store.replace` keeps priorities by uid so a failed run can't unrank events.
- Mail events: triage.v3 `event` → `apps/mailbox/events.py` → Google calendar "From mail" (owner-created; our token has calendar.events only, no calendar creation) → `mail_events` table; dedupe title+start.
- Calendar pushes live in `apps/calendar/notify.py`, gated by `calendar_notices` (day, kind); evening_push 21:00 in app.yaml.
- Board items: owner commands go in `commands:` [{run, why, optional}], never in prose; never add a key a second time to an item (PyYAML keeps the last; `make site` now warns).
- Schedules: `core/schedules.py` REGISTRY is the one list of timers; a new piece of furniture adds a row there and calls `schedules.enabled(id)` first thing in its run. Costs: `core/costs.py` (`/api/costs`), Agent chat and build rounds included.
- Active agent (beta, 2026-11-14, `apps/active`, see its ACTIVE.md and Dev note `wiki/notes/active-agent.md`): kv `active.enabled` (off by default, Settings → Agent); a loop thread inside pa-api (`core/web/serve.py`) looks when a run finishes or every 5 min, steps batches of new items (own tables `active_*`, never briefing_chat), prompt `think.v1`, Opus 5.5 low effort with server-side fallbacks, ~1–2.6¢ a step, caps 5/batch, 30/day, $0.30/day think + $0.30 answers. Follow-ups reuse `apps/briefing/chat.py` unmodified. Model choice is the owner's: a trial (`apps/active/compare.py`, app.yaml `compare:`) until 2026-11-17 06:30 local; Opus 5.5 is the `speaker` (owner's choice), Sonnet 5.5 answers every look (`shadow`) and every follow-up (`reply_shadow`) aside, both kept with `pair_id`; budget $3 (push + chat line at $2.40), one push + chat line when it ends; the owner then prompts the review (no auto report). Opus speaks alone after (`after`).
- roles.yaml `sessions:` lists are tried in written order (first live name wins); keep the current session first. Home screenshots: `uv run --no-project --with playwright` with `executable_path` ~/.cache/ms-playwright/chromium_headless_shell-1248 (no emoji font there).
- Web Push: no device subscribed as of 2026-11-14 (push_subscriptions empty), so `push.send` reaches no one; the switch is Work → Mail → Turn on notifications (Board `push-off`).
