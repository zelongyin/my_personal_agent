// Minesweeper: a pure board model (Board) and a small DOM view. No dependencies.
// The model is also loadable from Node (module.exports) so apps/games/tests can exercise it.
(function (global) {
  "use strict";

  const THEMES = ["plain", "classic", "blue"];
  const MINES = { classic: "", bomb: "💣", star: "✸", skull: "☠", atom: "⚛" };  // classic is drawn by CSS
  const BUILTIN = { level: "beginner", theme: "classic", zoom: "10", mine: "classic" };
  const PRESETS = {
    beginner: { w: 9, h: 9, mines: 10 },
    intermediate: { w: 16, h: 16, mines: 40 },
    expert: { w: 30, h: 16, mines: 99 },
  };

  // ---- model -------------------------------------------------------------------------------
  class Board {
    constructor(w, h, mines, rng) {
      if (w < 2 || h < 2 || mines < 1 || mines >= w * h) throw new Error("bad board");
      this.w = w; this.h = h; this.mines = mines; this.rng = rng || Math.random;
      const n = w * h;
      this.mine = new Uint8Array(n);  // 1 = mine
      this.open = new Uint8Array(n);  // 1 = revealed
      this.flag = new Uint8Array(n);  // 1 = flagged
      this.adj = new Uint8Array(n);   // mines around
      this.state = "ready";           // ready | playing | won | lost
      this.placed = false;            // mines go down on the first reveal, even if flags came first
      this.opened = 0; this.flags = 0; this.boom = -1;
    }
    idx(x, y) { return y * this.w + x; }
    neighbors(i) {
      const x = i % this.w, y = (i - x) / this.w, out = [];
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < this.w && ny >= 0 && ny < this.h) out.push(ny * this.w + nx);
      }
      return out;
    }
    get flagsLeft() { return this.mines - this.flags; }
    get done() { return this.state === "won" || this.state === "lost"; }

    // Mines are placed on the first open so that cell and (space permitting) its neighbours are safe.
    place(safe) {
      const n = this.w * this.h;
      let avoid = new Set([safe, ...this.neighbors(safe)]);
      if (n - avoid.size < this.mines) avoid = new Set([safe]);
      const pool = [];
      for (let i = 0; i < n; i++) if (!avoid.has(i)) pool.push(i);
      for (let k = 0; k < this.mines; k++) {              // partial Fisher–Yates
        const j = k + Math.floor(this.rng() * (pool.length - k));
        [pool[k], pool[j]] = [pool[j], pool[k]];
        this.mine[pool[k]] = 1;
      }
      for (let i = 0; i < n; i++) if (!this.mine[i]) this.adj[i] = this.neighbors(i).reduce((a, j) => a + this.mine[j], 0);
      this.placed = true; this.state = "playing";
    }

    // Reveal a cell (flood-fills zeros). Returns the indices that became open.
    reveal(i) {
      if (this.done || this.open[i] || this.flag[i]) return [];
      if (!this.placed) this.place(i);
      if (this.mine[i]) { this.state = "lost"; this.boom = i; this.open[i] = 1; return [i]; }
      const out = [], stack = [i];
      while (stack.length) {
        const c = stack.pop();
        if (this.open[c] || this.flag[c]) continue;
        this.open[c] = 1; this.opened++; out.push(c);
        if (this.adj[c] === 0) for (const nb of this.neighbors(c)) if (!this.open[nb]) stack.push(nb);
      }
      if (this.opened === this.w * this.h - this.mines) this.win();
      return out;
    }
    toggleFlag(i) {
      if (this.done || this.open[i]) return false;
      this.flag[i] ^= 1; this.flags += this.flag[i] ? 1 : -1;
      if (this.state === "ready") this.state = "playing";
      return true;
    }
    // Open every unflagged neighbour of an open number whose flag count matches it.
    chord(i) {
      if (this.done || !this.open[i] || !this.adj[i]) return [];
      const nbs = this.neighbors(i);
      if (nbs.reduce((a, j) => a + this.flag[j], 0) !== this.adj[i]) return [];
      let out = [];
      for (const j of nbs) { if (!this.open[j] && !this.flag[j]) { out = out.concat(this.reveal(j)); if (this.done) break; } }
      return out;
    }
    win() {
      this.state = "won";
      for (let i = 0; i < this.mine.length; i++) if (this.mine[i] && !this.flag[i]) { this.flag[i] = 1; this.flags++; }
    }
  }

  // ---- view --------------------------------------------------------------------------------
  function mount(rootEl) {
    const $ = (id) => rootEl.querySelector("#" + id);
    const grid = $("ms-grid"), wrap = $("ms-wrap"), level = $("ms-level"), flagBtn = $("ms-flagmode"), minesEl = $("ms-mines"),
      timeEl = $("ms-time"), msg = $("ms-msg"), newBtn = $("ms-new"), face = newBtn.querySelector(".face"),
      themeSel = $("ms-theme"), zoomSel = $("ms-zoom"), mineSel = $("ms-mine");
    const store = {
      get: (k, d) => { try { const v = localStorage.getItem("pa.minesweeper." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
      set: (k, v) => { try { localStorage.setItem("pa.minesweeper." + k, JSON.stringify(v)); } catch (e) {} },
    };
    let board, cells = [], flagMode = !!store.get("flagmode", false), timer = null, t0 = 0, seconds = 0;
    // Defaults come from config/games.yaml via data-defaults; when they change, stored choices reset once.
    let cfg = {}; try { cfg = JSON.parse(rootEl.dataset.defaults || "{}"); } catch (e) {}
    const DEFAULTS = { ...BUILTIN, level: cfg.level || BUILTIN.level, theme: cfg.style || BUILTIN.theme,
      zoom: cfg.cells_across || BUILTIN.zoom, mine: cfg.mine || BUILTIN.mine };
    const SETTINGS_V = JSON.stringify(DEFAULTS);

    function best(name) { return store.get("best." + name, null); }
    function fmt(s) { return s >= 60 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}` : String(s); }
    // Classic and Blue have three-digit LED counters; Plain shows plain numbers.
    const led = () => rootEl.dataset.theme !== "plain";
    const showMines = () => { const n = board.flagsLeft; minesEl.textContent = led() ? (n < 0 ? "-" + String(-n).padStart(2, "0") : String(n).padStart(3, "0")) : String(n); };
    const showTime = (s) => { timeEl.textContent = led() ? String(Math.min(999, s)).padStart(3, "0") : fmt(s); };
    const showFace = () => { face.textContent = board.state === "won" ? "😎" : board.state === "lost" ? "😵" : "🙂"; };

    function applyMine() {
      const m = mineSel.value in MINES ? mineSel.value : DEFAULTS.mine;
      rootEl.dataset.mine = m; store.set("mine", m);
      if (board) paint();
    }
    const mineGlyph = () => MINES[rootEl.dataset.mine] ?? "";
    function applyTheme() {
      const t = THEMES.includes(themeSel.value) ? themeSel.value : DEFAULTS.theme;
      rootEl.dataset.theme = t; store.set("theme", t);
      if (board) { showMines(); showTime(seconds); }
    }
    // Cell size from the "cells across" choice. "fit" means the whole board, however wide: the cell is the
    // smaller of what the width and the height allow, so an expert board shows all thirty columns instead
    // of a tenth of them with the rest off the side (owner, 2026-12-12). Pick a number instead to zoom in,
    // and the board scrolls inside its own area.
    function layout(trim, pass) {
      if (!board) return;
      trim = typeof trim === "number" ? trim : 0;      // it is also the resize and change handler
      pass = pass || 0;
      const gap = rootEl.dataset.theme === "plain" ? 2 : 0;
      const wide = wrap.clientWidth || 360;
      const top = Math.max(0, wrap.getBoundingClientRect().top);
      const high = Math.max(140, (window.innerHeight || 700) - top - 28 - trim);
      const z = zoomSel.value; store.set("zoom", z);
      let cell;
      if (z === "fit") {
        cell = Math.min(Math.floor((wide - (board.w - 1) * gap) / board.w),
                        Math.floor((high - (board.h - 1) * gap) / board.h));
        cell = Math.max(10, Math.min(56, cell));          // as big as the room allows, not a timid 38
      } else {
        const n = Number(z);
        cell = Math.max(14, Math.min(64, Math.floor((wide - (n - 1) * gap) / n)));
      }
      grid.style.setProperty("--w", board.w); grid.style.setProperty("--cell", cell + "px");
      wrap.style.maxHeight = high + "px";
      // nothing to pan once the whole board is on screen, so the cells stop taking drags (see games.css)
      const across = board.w * cell + (board.w - 1) * gap, down = board.h * cell + (board.h - 1) * gap;
      grid.classList.toggle("fits", across <= wide + 1 && down <= high + 1);
      // If the game as a whole is still taller than the box it sits in, take that overflow off the board
      // and lay out once more. Nothing in the game then needs scrolling to reach, which is what lets the
      // box lock itself still (owner, 2026-12-12: "it should not allow any sliding").
      if (pass < 3) {
        const pane = rootEl.closest(".g-in");
        const over = pane ? pane.scrollHeight - pane.clientHeight : 0;
        if (over > 2) layout(trim + over, pass + 1);
      }
    }

    function stopTimer() { if (timer) { clearInterval(timer); timer = null; } }
    function startTimer(from) {
      stopTimer(); seconds = from || 0; t0 = Date.now() - seconds * 1000; showTime(seconds);
      timer = setInterval(() => { seconds = Math.floor((Date.now() - t0) / 1000); showTime(seconds); }, 250);
    }

    function newGame() {
      const name = level.value, p = PRESETS[name];
      board = new Board(p.w, p.h, p.mines);
      stopTimer(); seconds = 0; showTime(0);
      store.set("level", name);
      layout();
      grid.innerHTML = "";
      cells = [];
      for (let i = 0; i < p.w * p.h; i++) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "ms-cell"; b.dataset.i = i; b.setAttribute("aria-label", "cell");
        grid.appendChild(b); cells.push(b);
      }
      const bt = best(name);
      msg.textContent = `${p.w}×${p.h} · ${p.mines} mines` + (bt !== null ? ` · best ${fmt(bt)}` : "");
      paint();
    }

    function paint(changed) {
      showMines(); showFace();
      const idxs = changed || cells.map((_, i) => i);
      for (const i of idxs) {
        const b = cells[i], lost = board.state === "lost";
        let cls = "ms-cell", text = "";
        if (board.open[i]) {
          cls += " open";
          if (board.mine[i]) { cls += i === board.boom ? " mine boom" : " mine"; text = mineGlyph(); }
          else if (board.adj[i]) { cls += " n" + board.adj[i]; text = String(board.adj[i]); }
        } else if (board.flag[i]) {
          text = "🚩"; if (lost && !board.mine[i]) cls += " wrong";
        } else if (lost && board.mine[i]) { cls += " open mine"; text = mineGlyph(); }
        b.className = cls; b.textContent = text;
      }
      if (board.done) grid.classList.add("done"); else grid.classList.remove("done");
    }

    function finish() {
      stopTimer();
      const name = level.value;
      if (board.state === "won") {
        const t = Math.max(1, Math.round((Date.now() - t0) / 1000)); seconds = t; showTime(t);
        const bt = best(name);
        if (bt === null || t < bt) { store.set("best." + name, t); msg.textContent = `Cleared in ${fmt(t)} — new best!`; }
        else msg.textContent = `Cleared in ${fmt(t)}. Best ${fmt(bt)}.`;
      } else {
        msg.textContent = "Boom. Tap New (or any cell) to try again.";
      }
      if (navigator.vibrate) navigator.vibrate(board.state === "won" ? [30, 50, 30] : 80);
    }

    function act(i, kind) {              // kind: open | flag | chord
      if (board.done) return;
      const wasReady = board.state === "ready";
      let changed = [];
      if (kind === "flag") { if (board.toggleFlag(i)) changed = [i]; }
      else if (board.open[i]) changed = board.chord(i);
      else changed = board.reveal(i);
      if (wasReady && board.state !== "ready") startTimer();
      paint(board.done ? null : changed);
      if (board.done) finish();
    }

    // Pointer handling: tap = open (or flag in flag mode); hold ≥ 320 ms or right-click = flag.
    let press = null;
    grid.addEventListener("pointerdown", (e) => {
      const b = e.target.closest(".ms-cell"); if (!b || e.button !== 0) return;
      press = { i: Number(b.dataset.i), long: false, x: e.clientX, y: e.clientY };
      press.timer = setTimeout(() => {
        if (!press) return;
        press.long = true; act(press.i, board.open[press.i] ? "chord" : "flag");
        if (navigator.vibrate) navigator.vibrate(15);
      }, 320);
    });
    const cancel = () => { if (press && press.timer) clearTimeout(press.timer); };
    grid.addEventListener("pointermove", (e) => { if (press && Math.hypot(e.clientX - press.x, e.clientY - press.y) > 10) cancel(); });
    grid.addEventListener("pointerup", cancel);
    grid.addEventListener("pointercancel", () => { cancel(); press = null; });
    grid.addEventListener("click", (e) => {
      const b = e.target.closest(".ms-cell"); if (!b) return;
      const i = Number(b.dataset.i);
      const long = press && press.i === i && press.long; press = null;
      if (long) return;                                  // already handled by the hold
      if (board.done) { newGame(); return; }
      act(i, flagMode && !board.open[i] ? "flag" : "open");
    });
    grid.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      const b = e.target.closest(".ms-cell"); if (!b) return;
      if (press && press.long) return;                   // Android fires contextmenu after our hold
      act(Number(b.dataset.i), "flag");
    });

    flagBtn.addEventListener("click", () => { flagMode = !flagMode; flagBtn.classList.toggle("on", flagMode); flagBtn.setAttribute("aria-pressed", String(flagMode)); store.set("flagmode", flagMode); });
    flagBtn.classList.toggle("on", flagMode); flagBtn.setAttribute("aria-pressed", String(flagMode));
    level.value = store.get("level", DEFAULTS.level); if (!PRESETS[level.value]) level.value = "beginner";
    level.addEventListener("change", newGame);
    newBtn.addEventListener("click", newGame);
    if (store.get("v", null) !== SETTINGS_V) { for (const k in DEFAULTS) store.set(k, DEFAULTS[k]); store.set("v", SETTINGS_V); }
    themeSel.value = store.get("theme", DEFAULTS.theme); applyTheme();
    themeSel.addEventListener("change", () => { applyTheme(); layout(); });
    mineSel.value = store.get("mine", DEFAULTS.mine); applyMine();
    mineSel.addEventListener("change", applyMine);
    zoomSel.value = String(store.get("zoom", DEFAULTS.zoom)); if (!zoomSel.value) zoomSel.value = DEFAULTS.zoom;
    zoomSel.addEventListener("change", layout);
    window.addEventListener("resize", layout);
    document.addEventListener("visibilitychange", () => { if (document.hidden) stopTimer(); else if (board && board.state === "playing") startTimer(seconds); });
    newGame();
    return { get board() { return board; }, newGame };
  }

  const api = { Board, PRESETS, THEMES, MINES, mount };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else {
    global.Minesweeper = api;
    const el = document.getElementById("minesweeper");
    if (el) mount(el);
  }
})(typeof window !== "undefined" ? window : globalThis);
