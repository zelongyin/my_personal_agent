# Wiki memory

- Shipped 2026-11-10 (8eae4ac): bottom bar Agent · Wiki; kinds recipes / notes / diary; first page the ICP300 Ox-gen etch recipe. Detail in notes/pa-wiki-section.md (this folder, not wiki/notes/).
- Team tab 2026-11-11 (174e8fb): `wiki/team/` renders agent/team/ (shared memory, per-role charter / memory / folded notes / handoffs newest first) via `content.team_roles()`; appears when agent/team/ has a role folder. Tests pass a non-existent `team_dir` to keep it out of wiki-content tests.
- Diary entries are `wiki/diary/<day>.md`, newest first on the Diary tab; written nightly at 23:30 by `apps/diary` (back end owns the writer, wiki owns the rendering).
- Recipe YAML: `set` values are strings or label→value maps; anything missing is Unchanged; `extras` hold toolbox entries; Steps/Grid toggle remembered in `pa.wiki.recipe-view`. Format doc: `wiki/README.md`.
- `.rx-set .pv` must wrap: a nowrap value widened the page 4–6 px on 2026-11-11.
- Pixel-tech's pixel face draws C like 0 (Cl2 → 0l2), so recipe step headings use `--read` there; Wiki headings get `logos/pixel-tech/quantum-lab.webp`, Team gets `agent.webp`.
- Shell conventions relied on: `section` template var (agent|wiki), `wiki_tabs` global set in `core/web/build.env()`, pages under `wiki/<kind>/` use `root="../../"`, templates get `agent_name`.
- The Ox-gen etch was read from photos: the recipe name after "(from" and whether Pump-out is a step are unverified until the owner checks at the ICP300 (Board item recipe-check).
- Two wiki-role sessions ran in the same tree on 2026-11-11 (a tmux resume and a Remote Control bridge copy of the same transcript) and overwrote each other's untracked templates; check ListAgents and `git status apps/wiki` before writing wiki files.
