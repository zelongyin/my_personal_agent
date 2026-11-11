# Wiki memory

- Shipped 2026-11-10: bottom bar Agent · Wiki, kinds recipes / notes / diary (Team in progress 2026-11-11), first page the ICP300 Ox-gen etch recipe. Detail in notes/pa-wiki-section.md (this folder, not wiki/notes/).
- Diary entries are `wiki/diary/<day>.md`, newest first on the Diary tab; written nightly at 23:30 by `apps/diary`.
- Recipe YAML: `set` values are strings or label→value maps; anything missing is Unchanged; `extras` hold toolbox entries. Format doc: `wiki/README.md`.
- Pixel-tech's pixel face draws C like 0, so recipe step headings use `--read` there; `.rx-set .pv` must wrap or a long value widens the page (2026-11-11 bug).
- The Ox-gen etch was read from photos: the recipe name after "(from" and whether Pump-out is a step are unverified until the owner checks at the ICP300.
- Two wiki-role sessions ran in the same tree on 2026-11-11 (this Remote Control session and the "wiki manager" tmux window); check ListAgents and `git status apps/wiki` before touching wiki files.
- Team tab (2026-11-11, 174e8fb): `wiki/team/` renders agent/team/ (shared memory, per-role charter/memory/notes/handoffs newest first) from `content.team_roles()`; appears when agent/team/ has a role folder. Tests pass a non-existent `team_dir` to keep the Team tab out.
- Recipe YAML: `set` values are strings or label→value maps; `.rx-set .pv` wraps (a nowrap value once widened the page 4–6 px); Steps/Grid toggle remembered in `pa.wiki.recipe-view`. Format doc: `wiki/README.md`.
- Pixel-tech draws C like 0 (Cl2 → 0l2), so recipe step headings use `--read`; Wiki headings get `quantum-lab.webp`, Team gets `agent.webp`.
- Shell conventions I rely on: `section` template var (agent|wiki), `wiki_tabs` global set in `core/web/build.env()`, pages under `wiki/<kind>/` use `root="../../"`; templates get `agent_name`.
- Owner wants recipe details verified at the tool: the S088 name is cut after "(from", Pump-out may be a Toolbox entry rather than a step.
- 2026-11-11: two copies of the wiki session ran at once (tmux resume + RC bridge) and overwrote each other's untracked templates; check `git status` and ListAgents for a twin before writing files.

