---
name: pa-live-tree-parallel-sessions
description: Owner wants work done directly on main (no branches); main is the live site and another Claude session may be committing in it
metadata:
  type: project
---

The working tree at /home/zelong/pa on `main` is what production runs: pa-static and pa-api serve from it, and digest.timer rebuilds the site from its templates at 06:00 America/Los_Angeles. On 2026-11-09 a second interactive Claude session (terminal pts/1) was committing to main in the same folder while a Remote Control session worked; files changed mid-read.

**Why:** editing templates or CSS on main ships them at the next 06:00 build, and edits can collide with the other session's commits.

On 2026-11-09 the owner said to work on main directly ("there no branches going on").

**How to apply:** work on main, but check `git status`/`git log` first, commit promptly with explicit paths (never `git add -A`, so another session's work isn't swept in), and preview risky page changes in the scratchpad from a read-only DB snapshot via `core.web.build.build_all(conn, site_root=...)` before rebuilding live (`make site`; Markets page: `apps.markets.run.build(conn)`). After changing Python the API imports, restart it (`sudo -n /usr/bin/systemctl restart pa-api.service` is allowed). The repo has no git remote. See [[design-styles-settings]].
