# Games handoffs (newest last)

## 2026-11-11 · games (interactive session, catch-up handoff)
**Did:** Minesweeper furniture end to end: Games tab + Home room (`fe22a68`), styles and cells-across zoom with a scrolling board (same commit), Classic/10-cells defaults and Mine setting (`4ab4bfd`), `config/games.yaml` defaults, first-reveal placement fix, one-line options, no-swipe panel (`6f984fd`), bigger glyph mines (`d72f618`), title from `agent_name` (`2afdd5e`).
**Why:** owner asked for a Minesweeper game on Home, then styles and a zoom level, then Classic defaults and mine types, then reported the blank board after flag/unflag before the first tap.
**Open:** nothing pending. Possible later work: saving results through the API instead of `localStorage`, a second game on the Games tab.
**Owner said:** "default style to classic (put it first in the list), default to 10 cells", "mines except classic and bomb are too small, 2x as big", "swipe left or right should not work around the mine board area".
**Memory read:** `agent/team/README.md`, `shared/memory.md`, `games/charter.md`, `games/memory.md` (log was empty). Stale: `games/memory.md` said "pixel mine sprites"; the mines are an SVG data URI plus text glyphs. Rewritten. Charter is accurate (best times are read by the Cryo lab arcade).
