# Wiki memory

- Shipped 2026-11-10: bottom bar Agent · Wiki, kinds recipes / notes / diary (Team in progress 2026-11-11), first page the ICP300 Ox-gen etch recipe. Detail in notes/pa-wiki-section.md (this folder, not wiki/notes/).
- Diary entries are `wiki/diary/<day>.md`, newest first on the Diary tab; written nightly at 23:30 by `apps/diary`.
- Recipe YAML: `set` values are strings or label→value maps; anything missing is Unchanged; `extras` hold toolbox entries. Format doc: `wiki/README.md`.
- Pixel-tech's pixel face draws C like 0, so recipe step headings use `--read` there; `.rx-set .pv` must wrap or a long value widens the page (2026-11-11 bug).
- The Ox-gen etch was read from photos: the recipe name after "(from" and whether Pump-out is a step are unverified until the owner checks at the ICP300.
- Two wiki-role sessions ran in the same tree on 2026-11-11 (this Remote Control session and the "wiki manager" tmux window); check ListAgents and `git status apps/wiki` before touching wiki files.
