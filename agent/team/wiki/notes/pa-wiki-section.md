---
name: pa-wiki-section
description: "Wiki section shipped 2026-11-10 - bottom bar (Agent · Wiki), owner pages in wiki/<kind>/, first page is the ICP300 Ox-gen etch recipe"
metadata:
  type: project
---

Shipped on main 2026-11-10 (commit "feat(wiki)"). The private shell has two sections switched by a fixed bottom bar in base.html (`nav.sections`, private only): Agent (the existing tab row) and Wiki. `section` is a template variable (default `agent`); the Wiki section's header tabs come from `e.globals["wiki_tabs"]` (set in `core/web/build.env()` from `apps.wiki.content.tabs()`). Each bar button remembers the page last open in its section (`localStorage pa.section.<name>`, app.js).

Owner content lives in `wiki/<kind>/` at the repo root, versioned: `recipes/*.yaml` (process recipes: parameters with alarm levels, steps with `time` or `stabilise {min,max}` and `set` values as strings or label→value maps) and `notes/*.md`. A folder with a file becomes a tab; adding a kind = one line in `apps/wiki/content.py` KINDS plus two templates. `apps/wiki/build.py` renders on every `make site` (in FURNITURE_BUILDERS); pages are at `wiki/recipes/<slug>.html` with `root="../../"`. The recipe page has a Steps/Grid toggle (remembered in `pa.wiki.recipe-view`). Format doc: `wiki/README.md`. `markdown` was added to pyproject for notes.

First page: `wiki/recipes/oxgen-etch.yaml`, the owner's "Ox-gen etch" = ICP300 #1 recipe "S088 Etch w descum O2 Ar Cl2" rev 7 (author Linqs, Stanford), transcribed from four photos of the Oxford recipe editor taken 2026-11-09 23:00. Owner said the wiki is private for now and may be marked private if the site ever goes online.

**Why:** the owner wants to check recipes at the tool from the phone; the wiki will grow more tabs, so it is a section, not a tab.
**How to apply:** new wiki pages go in `wiki/`, not in templates; to add a recipe, write the YAML and run `make site`. Pixel-tech's pixel face draws C like 0, so recipe step headings use `--read` there. See [[design-styles-settings]] and [[pa-live-tree-parallel-sessions]].
