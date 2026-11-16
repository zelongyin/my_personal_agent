# Wiki memory

- Shipped 2026-11-10 (8eae4ac): bottom bar Agent · Wiki; kinds recipes / notes / diary; first page the ICP300 Ox-gen etch recipe. Detail in notes/pa-wiki-section.md (this folder, not wiki/notes/).
- Team tab 2026-11-11 (174e8fb): `wiki/team/` renders agent/team/ (shared memory, per-role charter / memory / folded notes / handoffs newest first) via `content.team_roles()`; appears when agent/team/ has a role folder. Tests pass a non-existent `team_dir` to keep it out of wiki-content tests.
- Diary entries are `wiki/diary/<day>.md`, newest first on the Diary tab; written nightly at 23:30 by `apps/diary` (back end owns the writer, wiki owns the rendering).
- Recipe YAML: `set` values are strings or label→value maps; anything missing is Unchanged; `extras` hold toolbox entries; Steps/Grid toggle remembered in `pa.wiki.recipe-view`. Format doc: `wiki/README.md`.
- `.rx-set .pv` must wrap: a nowrap value widened the page 4–6 px on 2026-11-11.
- Pixel-tech's pixel face draws C like 0 (Cl2 → 0l2), so recipe step headings use `--read` there; Wiki headings get `logos/pixel-tech/quantum-lab.webp`, Team gets `agent.webp`.
- Shell conventions relied on: `section` template var (agent|wiki), `wiki_tabs` global set in `core/web/build.env()`, pages under `wiki/<kind>/` use `root="../../"`, templates get `agent_name`.
- The Ox-gen etch was read from photos: the recipe name after "(from" and whether Pump-out is a step are unverified until the owner checks at the ICP300 (Board item recipe-check).
- 2026-11-11 the owner chose the original Remote Control sessions as the role owners; the tmux "wiki manager" copy of this transcript stood down. Before touching wiki files, still check ListAgents and `git status apps/wiki` for a second copy.
- Team tab (2026-11-11, a84614e): `wiki/team/index.html` directory + `wiki/team/<role>/{index,memory,handoffs}.html` and `notes/<slug>.html`; handoff anchors `h<n>` count from the file's first entry; a handoff's `**Label:**` lines render as separate paragraphs, so keep one label per line.
- Blog (2026-11-11, 8648c80): `wiki/blog/<date>-<slug>.md`, frontmatter title/date/author/summary, one H1 then `##` sections; the page shows a Contents list and links Notes whose title the text mentions, so name notes by their exact title in articles.
- History (2026-11-11): always a tab; `content.briefings(conn)` shows headline+text only; briefing pages `wiki/history/briefings/<day>.html` with Listen (voice list copied from apps/briefing/static/briefing.js, keep them in step). Never use `.hist` for wiki classes: it is the Home histogram.
- A kind's section is `SECTION` in apps/wiki/content.py; new knowledge kinds go to "wiki", house records to "dev". Templates and base.html get `wiki_tabs` and `dev_tabs`; the cryolab scene (front end) reads `wiki_tabs` too.
- Every subpage includes `_back.html` (href, label) above its h1; keep that when adding a kind. Pixel-tech logo selectors allow `.back+h1`.
- Dev's tab row is `content.dev_row(tabs)`: Feedback (apps/digest's feedback.html, the owner's choice 2026-11-12) first, then the Dev kinds; keep Feedback first when reordering. The Dev button defaults to feedback.html.
- Dev, Changes (2026-11-16): `content.CHANGES_TAB` in `dev_row` after Furniture; page from `core.history.changes()`, redrawn from /api/history. The wiki listens for `page.written` (`apps/wiki/signals.py`) instead of being called by the diary.
