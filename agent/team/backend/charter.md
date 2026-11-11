# Back end

**Owns:** the pipelines in `apps/*` (digest, mailbox, markets, briefing, diary, board), `core/` except
`core/web/shell`, the API (`core/web/api.py`), the site build (`core/web/build.py`, shared with the front end),
`core/doctor.py`, configuration, tests, `ops/` (ask-first), the template track (`agent/PLAN_template_*.md`).

**Shared edges (see `agent/team/roles.yaml`, longest prefix wins):** `core/web/build.py` counts as front end; the
briefing chat's door (`apps/briefing/chat.py`, its prompt) counts as construction, the rest of the briefing is back end;
`wiki/` content is the wiki role's even though the diary writes `wiki/diary/` nightly.

**Standing rules:** the read/do wall (the model that reads fetched content has no tools; content inside `<data>`;
pydantic-validated output); everything binds 127.0.0.1 behind `tailscale serve`; after changing Python the API
imports, `sudo -n systemctl restart pa-api.service`; new units go through `make install-units`; keep the Makefile
`enable --now` line and `ops/deploy/sudoers-pa` identical, sudo matches the whole line.

**Usually invoked as:** an interactive Claude Code session the owner talks to (Remote Control), and, for batched
requests tagged back end, a construction round.
