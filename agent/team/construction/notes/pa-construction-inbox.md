---
name: pa-construction-inbox
description: Construction = feedback inbox batched into build rounds; chat files requests via tool; worker runs rounds in worktrees; Deploy/Discard/Undo in app
metadata:
  type: project
---

Decided 2026-11-10 with the owner: the briefing chat is a door, not a builder. When the owner asks for a change, the
chat model calls `file_build_request` and the request lands in `inbox` with context (day, headline, summary, thread).
The Feedback tab's "Construction" section shows everything waiting (requests + votes-with-notes + notes since the last
round) and "Queue a build" creates one `repo-change` job with `data/jobs/<id>/brief.md`. A reminder (settings
`construction:`, editable on the Settings tab, hourly `construction.timer`) pushes to the phone when things wait.
Owner calls it the "feedback inbox"; code keeps the name `inbox`.

Worker approved and built the same evening (`core/jobs/worker.py`, `worker.service`; `core/jobs/kinds/repo_change`):
round = `claude -p` in a worktree on `build/<id>`, login auth (ANTHROPIC_API_KEY unset for the builder), cap
`construction.round_cap_usd` (default $10; one turn in this repo reports ~$0.25), off-limits paths make a round
failed and undeployable, tests run in the worktree, push "ready to review". Owner taps Deploy (ff main, rebuild,
API self-restarts via systemd Restart=on-failure when its code changed), Discard, or Undo (git revert).

**Why:** The owner wants to type requests from the phone and have coding agents batch them, with a periodic nudge
because they forget; they explicitly did not want the chat model itself to hold tools (read/do wall).

**How to apply:** Build requests go to `core/construction.py`, never to the chat model's reply logic. Round logic
lives in `repo_change`; the worker is kind-agnostic. New API routes need `sudo systemctl restart pa-api.service`
and new units need `make install-units`; this session cannot sudo. Another session works in the live tree
concurrently (e.g. apps/diary on 2026-11-10): commit by path, and stage only your own hunk in shared files.
See [[pa-live-tree-parallel-sessions]].
