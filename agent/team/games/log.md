# Games handoffs (newest last)

## 2026-11-11 · games (interactive session, catch-up handoff)
**Did:** Minesweeper furniture end to end: Games tab + Home room (`fe22a68`), styles and cells-across zoom with a scrolling board (same commit), Classic/10-cells defaults and Mine setting (`4ab4bfd`), `config/games.yaml` defaults, first-reveal placement fix, one-line options, no-swipe panel (`6f984fd`), bigger glyph mines (`d72f618`), title from `agent_name` (`2afdd5e`).
**Why:** owner asked for a Minesweeper game on Home, then styles and a zoom level, then Classic defaults and mine types, then reported the blank board after flag/unflag before the first tap.
**Open:** nothing pending. Possible later work: saving results through the API instead of `localStorage`, a second game on the Games tab.
**Owner said:** "default style to classic (put it first in the list), default to 10 cells", "mines except classic and bomb are too small, 2x as big", "swipe left or right should not work around the mine board area".
**Memory read:** `agent/team/README.md`, `shared/memory.md`, `games/charter.md`, `games/memory.md` (log was empty). Stale: `games/memory.md` said "pixel mine sprites"; the mines are an SVG data URI plus text glyphs. Rewritten. Charter is accurate (best times are read by the Cryo lab arcade).

## 2026-11-11 · games (Remote Control session, resumed in tmux)
**Read at start:** `agent/team/README.md`, `agent/team/shared/memory.md`, `agent/team/games/charter.md`, `agent/team/games/memory.md`, `agent/team/games/log.md` (empty before this entry); `wiki/board.yaml` and `wiki/suggestions.yaml` had no games items.
**Did:** Minesweeper furniture `apps/games/` (fe22a68): Games tab, Home room, Board model separate from the view, Node-run tests. Styles Plain/Classic/Blue and cells-across zoom with a scrolling board area (fe22a68); Classic style, 10 cells and a Mine setting with a CSS-drawn classic mine by default (4ab4bfd); defaults moved to `config/games.yaml` with a one-time reset when they change, mines placed on first reveal even after flagging, options on one line, no tab swipes over the panel (6f984fd); star/skull/atom glyphs near full cell size (d72f618); title from `agent_name` (2afdd5e).
**Why:** owner asked for a game on Home, then a classic look, bigger boards on the phone, and reported the blank-board bug (flag then unflag before the first tap skipped mine placement).
**Open:** nothing pending. The dead `#ms-home-best` block in `core/web/shell/app.js` (Home room no longer shows a best time) can go whenever the front-end role next edits that file.
**Owner said:** "I may want to add some functionalities later on" (keep model and view separate); Classic first in lists and default; 10 cells across; mine glyphs other than classic and bomb "2x as big".
