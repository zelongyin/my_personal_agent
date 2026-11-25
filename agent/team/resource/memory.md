# Resource memory

- The role was called `games` until 2026-11-25; the owner widened it to sources, outside data, games and
  later plugins. Everything below the Minesweeper lines is source and data work done under the old name.

- Minesweeper lives in `apps/games/`: `static/minesweeper.js` holds a pure `Board` model (also loaded by Node in `apps/games/tests`) and a DOM view; `pages/games.html` extends `base.html`; `build.py` is called from `core/web/build.py:FURNITURE_BUILDERS` on every site build.
- Defaults (level, style, mine, cells_across) come from `config/games.yaml` via `data-defaults` on the section; the page stores choices in localStorage under `pa.minesweeper.*` and resets them once when the default set changes (`6f984fd`).
- Owner's choices: Classic style first and default, 10 cells across, classic mine (CSS data-URI SVG) first and default; star/skull/atom glyphs drawn at ~0.95 of the cell (`d72f618`).
- Rules the owner relies on: first tap safe, mines placed on the first reveal regardless of earlier flags, hold or right-click flags, flag-mode toggle, chord on numbers, best time per level on the device.
- Minesweeper CSS sits at the end of `core/web/shell/app.css` (`.ms*` rules, themes under `.ms[data-theme=…]`, mine under `.ms[data-mine=…]`); tell the front-end role after touching it. The whole `.ms` section carries `data-noswipe`.
- Verification without Playwright on the node: drive `~/.cache/ms-playwright/chromium_headless_shell-*/…/chrome-headless-shell` over its debugging port with Node's built-in WebSocket; the host has no emoji font, so flags/bombs render as boxes in screenshots only.
