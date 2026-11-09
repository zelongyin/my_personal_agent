# skills-lock.md

Installed skills: **3**, project-scoped under `.claude/skills/` (owner's decision 2026-11-09: start design work now instead of waiting for Phase 3).
Each was read in full (SKILL.md and every script) before installing. Never auto-upgrade: `make update-check` points here; compare the pinned commit with upstream by hand.

| skill | source | commit (date) | license | purpose | local changes |
|---|---|---|---|---|---|
| frontend-design | anthropics/skills `skills/frontend-design` | `2c5958ecac7cee2b583967a2c4981d0f4a75c579` (2026-11-06) | Apache-2.0 | visual direction, type, color, layout, copy for the PWA; explain-html later | none |
| webapp-testing | anthropics/skills `skills/webapp-testing` | `2c5958ecac7cee2b583967a2c4981d0f4a75c579` (2026-11-06) | Apache-2.0 | Playwright screenshots and checks of the PWA (later in `make test`) | none |
| web-design-guidelines | vercel-labs/agent-skills `skills/web-design-guidelines` | `1a2c79d4e6c4a2283dc2c614b6538cbe1ed5ca62` (2026-10-27) | MIT | accessibility / interface audit, report-only | rules vendored, see below |

**web-design-guidelines, local changes.** Upstream SKILL.md fetches `command.md` from GitHub on every run. That breaks pinning and the Phase 3 egress allowlist, so:
- `guidelines.md` = `command.md` from vercel-labs/web-interface-guidelines at `434b7f91364665f2f733b310ec54809bf8f37937` (2026-10-05), MIT (`LICENSE` copied alongside).
- `SKILL.md` reads `guidelines.md` instead of fetching, and adds a short "This project" section (plain HTML, no CDN, sentence case).

**webapp-testing runtime.** Not a project dependency. Python Playwright runs ad hoc with `uv run --with playwright==1.64.1 python <script>`; the headless Chromium it drives lives in `~/.cache/ms-playwright` (installed 2026-11-09, about 280 MB).

Candidates, not installed:

| skill | source | purpose |
|---|---|---|
| manim (Manim Community) | adithya-s-k/manim_skill (fallback: Yusuke710/manim-skill) | explain-video (Phase 3) |
