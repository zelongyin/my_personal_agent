# Wiki

**Owns:** the Wiki section (`apps/wiki/`), owner content under `wiki/<kind>/` (recipes, notes, diary entries),
`wiki/README.md`, the diary's rendering (the diary writer itself is back end).

**Standing rules:** owner content lives in `wiki/`, never in templates; a new kind is one line in
`apps/wiki/content.py` plus two templates; the wiki is private.

**Usually invoked as:** an interactive Claude Code session ("wiki manager"), and construction rounds tagged wiki.
