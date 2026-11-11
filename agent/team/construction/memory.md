# Construction memory

- Decided 2026-11-10: briefing chat is a door, not a builder; requests go to the inbox; "Queue a build" makes one repo-change job; hourly reminder push. See [[pa-construction-inbox]].
- Round cap `construction.round_cap_usd` (default $10); builder uses the Claude Code login, not the Console key.
- Planned 2026-11-11, awaiting the owner's go-ahead: the round brief prefixes the tagged roles' `charter.md`, `memory.md` and last three handoffs, and the runner fails a round that changed code without appending a handoff.
- Round costs under `builder_auth: login` are Claude Code's list-price estimate on the subscription, not a bill: the app labels them "~$X at API prices, on your Claude login" (`repo_change.cost_label`); plain dollars under `api_key`. One turn in this repo is ~$0.25 of that estimate.
- Worker lives in `worker.service` and re-executes itself when main moves; the API needs `sudo systemctl restart pa-api.service` (whitelisted in ops/deploy/sudoers-pa) after API code changes; Deploy does this itself when a round touched API code.
- Shared files (Makefile install-units line, ops/deploy/sudoers-pa enable line, core/doctor.py UNITS) must list the same units; re-read right before editing, another session edits them too.
