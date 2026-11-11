# Games memory

- Minesweeper lives in `apps/games/` (page `pages/games.html`, script `static/minesweeper.js`, builder registered in `core/web/build.py:FURNITURE_BUILDERS`). The board model (`Board`) is pure and separate from the DOM view; `apps/games/tests` run it under Node when present.
- Defaults (level, style, mine, cells across) come from `config/games.yaml` via `data-defaults` on the section; when the default set changes, every device's stored choices reset once (`localStorage` key `pa.minesweeper.*`).
- Three styles (Classic default, Plain, Blue) and five mine types (Classic default, Bomb, Star, Skull, Atom). The classic mine is an SVG data URI in `app.css`, not a sprite; the other mines are text glyphs, star/skull/atom drawn near full cell size (`d72f618`).
- Mines are placed on the first reveal, never on first flag (`6f984fd`); flagging before the first tap used to leave a blank board.
- The whole `.ms` section carries `data-noswipe` so tab swipes are ignored over the panel; the board scrolls inside `.ms-wrap` when larger than the screen.
- Best times per level are stored in `localStorage` and read by the Home room script in `app.js` and the Cryo lab arcade scene (`core/web/shell/scenes/cryolab-v1/scene.js`). Keep those key names stable.
- Owner preferences: Classic first and default, 10 cells across, bigger glyph mines; options on one line; no tab swipes over the board.
- Shared files this role touches: the Minesweeper rule block at the end of `core/web/shell/app.css` and the games guard in `tests/conftest.py`; tell the front-end role after editing `app.css`.
