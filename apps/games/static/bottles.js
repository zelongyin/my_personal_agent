// Bottle sort: pour the colours until each bottle holds one colour and nothing else.
// The model is also loadable from Node (module.exports) so apps/games/tests can exercise it.
//
// A bottle is an array of colour names, bottom first, at most `depth` long. Pouring moves the whole run of
// one colour from the top of one bottle onto an empty bottle or onto the same colour, as far as it fits.
// Every deal is solvable, and known to be: the bottles are filled at random and then a search finds a way
// through before the deal is handed over. A deal it cannot solve is thrown away and dealt again.
(function (global) {
  "use strict";

  var COLOURS = ["amber", "rose", "teal", "violet", "lime", "sky", "coral", "plum", "moss", "slate"];

  function Game(opts) {
    opts = opts || {};
    this.depth = opts.depth || 4;             // units a bottle holds
    this.colours = Math.max(2, Math.min(opts.colours || 4, COLOURS.length));
    this.spare = opts.spare == null ? 2 : opts.spare;   // empty bottles to pour into
    this.rand = opts.rand || Math.random;
    this.deal();
  }

  Game.prototype.deal = function () {
    this.plan = null;
    for (var attempt = 0; attempt < 40 && !this.plan; attempt++) {
      this.bottles = this.shuffled();
      this.plan = this.search(40000);
    }
    this.moves = [];
    this.past = [];
    return this;
  };

  /* The shape every bottle-sort deal has: each colour's bottle filled to the brim, the colours jumbled
     between them, and the spares left empty. */
  Game.prototype.shuffled = function () {
    var pool = [], out = [], i, j, swap;
    for (i = 0; i < this.colours; i++) for (j = 0; j < this.depth; j++) pool.push(COLOURS[i]);
    for (i = pool.length - 1; i > 0; i--) {
      j = Math.floor(this.rand() * (i + 1));
      swap = pool[i]; pool[i] = pool[j]; pool[j] = swap;
    }
    for (i = 0; i < this.colours; i++) out.push(pool.slice(i * this.depth, (i + 1) * this.depth));
    for (i = 0; i < this.spare; i++) out.push([]);
    return out;
  };

  /* Find a way through, or say there is none to be found.

     A jumble of colours is not always solvable — a few deals in every hundred are dead on arrival, which is
     why the deal is checked rather than trusted. This walks the pours depth first, remembering every
     position it has already stood in (bottles sorted, so two boards that differ only in which bottle is
     which count as one), and runs from a stack of its own rather than by recursion, because a path can run
     hundreds of pours deep. It gives up after `cap` positions and the dealer deals again: a puzzle whose
     way out nobody has seen is not handed over.

     Returns the pours that solve `this.bottles`, in order, or null. */
  Game.prototype.search = function (cap) {
    var depth = this.depth, seen = Object.create(null), nodes = 0, i;

    function key(bs) {
      var k = [];
      for (var a = 0; a < bs.length; a++) k.push(bs[a].join(","));
      k.sort();
      return k.join("|");
    }
    function won(bs) {
      for (var a = 0; a < bs.length; a++) {
        var b = bs[a];
        if (!b.length) continue;
        if (b.length !== depth) return false;
        for (var c = 1; c < b.length; c++) if (b[c] !== b[0]) return false;
      }
      return true;
    }
    /* the same rules as canPour, on a plain board */
    function legal(bs) {
      var out = [];
      for (var a = 0; a < bs.length; a++) {
        var one = bs[a];
        if (!one.length) continue;
        var colour = one[one.length - 1], run = 0;
        for (var r = one.length - 1; r >= 0 && one[r] === colour; r--) run++;
        for (var b = 0; b < bs.length; b++) {
          if (b === a || bs[b].length >= depth) continue;
          if (bs[b].length ? bs[b][bs[b].length - 1] !== colour : run === one.length) continue;
          out.push([a, b]);
        }
      }
      return out;
    }
    function after(bs, mv) {
      var next = [], a;
      for (a = 0; a < bs.length; a++) next.push(bs[a].slice());
      var from = next[mv[0]], to = next[mv[1]], colour = from[from.length - 1];
      while (from.length && from[from.length - 1] === colour && to.length < depth) { from.pop(); to.push(colour); }
      return next;
    }

    var first = [];
    for (i = 0; i < this.bottles.length; i++) first.push(this.bottles[i].slice());
    var stack = [{ bs: first, mv: null, list: legal(first), at: 0 }];
    seen[key(first)] = 1;
    while (stack.length) {
      var head = stack[stack.length - 1];
      if (won(head.bs)) {
        var path = [];
        for (i = 1; i < stack.length; i++) path.push({ from: stack[i].mv[0], to: stack[i].mv[1] });
        return path;
      }
      if (head.at >= head.list.length) { stack.pop(); continue; }
      var step = head.list[head.at++];
      var board = after(head.bs, step), mark = key(board);
      if (seen[mark]) continue;
      if (++nodes > cap) return null;
      seen[mark] = 1;
      stack.push({ bs: board, mv: step, list: legal(board), at: 0 });
    }
    return null;
  };

  /* The pours that solve the deal as it was dealt, in order. The game does not use it; the tests do. */
  Game.prototype.solution = function () {
    return (this.plan || []).map(function (m) { return { from: m.from, to: m.to }; });
  };

  Game.prototype.top = function (i) {
    var b = this.bottles[i];
    return b.length ? b[b.length - 1] : null;
  };

  /* How many units of the top colour sit together at the top. */
  Game.prototype.run = function (i) {
    var b = this.bottles[i], n = 0;
    for (var k = b.length - 1; k >= 0 && b[k] === b[b.length - 1]; k--) n++;
    return n;
  };

  Game.prototype.room = function (i) {
    return this.depth - this.bottles[i].length;
  };

  Game.prototype.canPour = function (from, to) {
    if (from === to || from == null || to == null) return false;
    if (!this.bottles[from] || !this.bottles[to]) return false;
    if (!this.bottles[from].length || this.room(to) === 0) return false;
    if (this.bottles[from].length === this.run(from) && !this.bottles[to].length) return false;  // no gain
    var onto = this.top(to);
    return onto === null || onto === this.top(from);
  };

  Game.prototype.pour = function (from, to) {
    if (!this.canPour(from, to)) return 0;
    this.past.push(this.bottles.map(function (b) { return b.slice(); }));
    var n = Math.min(this.run(from), this.room(to)), colour = this.top(from);
    for (var k = 0; k < n; k++) {
      this.bottles[from].pop();
      this.bottles[to].push(colour);
    }
    this.moves.push({ from: from, to: to, n: n, colour: colour });
    return n;
  };

  Game.prototype.undo = function () {
    if (!this.past.length) return false;
    this.bottles = this.past.pop();
    this.moves.pop();
    return true;
  };

  /* An extra empty bottle, when nothing else will go. */
  Game.prototype.addBottle = function () {
    this.past.push(this.bottles.map(function (b) { return b.slice(); }));
    this.bottles.push([]);
    return this.bottles.length;
  };

  Game.prototype.done = function (i) {
    var b = this.bottles[i];
    return b.length === this.depth && this.run(i) === this.depth;
  };

  Game.prototype.won = function () {
    for (var i = 0; i < this.bottles.length; i++) {
      var b = this.bottles[i];
      if (b.length && !(b.length === this.depth && this.run(i) === b.length)) return false;
    }
    return true;
  };

  /* Nothing left to do: no pour is legal and no bottle is empty to pour into. */
  Game.prototype.stuck = function () {
    if (this.won()) return false;
    for (var a = 0; a < this.bottles.length; a++) {
      for (var b = 0; b < this.bottles.length; b++) if (this.canPour(a, b)) return false;
    }
    return true;
  };

  var api = { Game: Game, COLOURS: COLOURS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  // ---- the board on the page ------------------------------------------------------------------------------
  function mount(el) {
    var defaults = {};
    try { defaults = JSON.parse(el.dataset.defaults || "{}"); } catch (e) { defaults = {}; }
    var KEY = "pa.bottles.";
    function pick(name, fallback) {
      try {
        var v = localStorage.getItem(KEY + name);
        if (v != null) return v;
      } catch (e) { /* a blocked store costs the page nothing */ }
      return defaults[name] != null ? String(defaults[name]) : fallback;
    }
    function keep(name, v) { try { localStorage.setItem(KEY + name, v); } catch (e) { /* ignore */ } }

    var board = el.querySelector(".bo-board"), say = el.querySelector(".bo-say");
    var level = el.querySelector("#bo-level"), undoB = el.querySelector("#bo-undo");
    var addB = el.querySelector("#bo-add"), againB = el.querySelector("#bo-again");
    var movesN = el.querySelector("#bo-moves");
    var game = null, held = null, added = 0;

    var LEVELS = { easy: { colours: 3, spare: 2 }, normal: { colours: 5, spare: 2 },
                   hard: { colours: 8, spare: 2 }, fiendish: { colours: 10, spare: 2 } };

    function start() {
      var l = LEVELS[level.value] || LEVELS.normal;
      game = new Game({ colours: l.colours, spare: l.spare });
      held = null;
      added = 0;
      draw();
    }

    function tell(t) { say.textContent = t || ""; }

    /* How the board is laid out: an easy level is one row, and the harder ones stack up to three, which is
       what the owner asked for (2026-12-12). The rows are chosen by how many bottles there are, not by how
       much room is left, so a wide screen gets the same shape as a phone instead of one long line. If the
       bottles would come out too thin to tap at that shape, another row is taken, three at most. */
    function fit(n) {
      var wide = board.clientWidth || 340;
      var want = n <= 6 ? 1 : n <= 10 ? 2 : 3;
      for (var rows = want; rows <= 3; rows++) {
        var per = Math.ceil(n / rows);
        var gap = rows === 1 ? 8.8 : 7.2;                 // px between bottles, tighter once it wraps
        var w = (wide - (per - 1) * gap) / per;
        if (w >= 24 || rows === 3) {
          w = Math.max(18, Math.min(46, Math.floor(w)));
          board.style.setProperty("--bo-w", w + "px");
          board.style.setProperty("--bo-gap", gap + "px");
          board.style.setProperty("--bo-h", (rows === 1 ? 128 : rows === 2 ? 112 : 96) + "px");
          // the board is held to one row's width, so the bottles wrap where they are meant to and every
          // row, the short last one included, stays centred
          board.style.setProperty("--bo-max", Math.ceil(per * w + (per - 1) * gap + 8) + "px");
          return;
        }
      }
    }

    function draw() {
      fit(game.bottles.length);
      board.textContent = "";
      el.classList.toggle("bo-won", game.won());
      game.bottles.forEach(function (b, i) {
        var slot = document.createElement("button");
        slot.type = "button";
        slot.className = "bo-bottle" + (held === i ? " held" : "") + (game.done(i) ? " done" : "");
        slot.setAttribute("aria-label", describe(b, i));
        var glass = document.createElement("span");
        glass.className = "bo-glass";
        b.forEach(function (c, k) {
          var unit = document.createElement("span");
          // the topmost slice gets the curved surface, the bottom one the rounded base
          unit.className = "bo-unit c-" + c + (k === b.length - 1 ? " top" : "") + (k === 0 ? " foot" : "");
          unit.style.height = (100 / game.depth) + "%";
          unit.style.bottom = (k * 100 / game.depth) + "%";
          glass.appendChild(unit);
        });
        slot.appendChild(glass);
        slot.addEventListener("click", function () { tap(i); });
        board.appendChild(slot);
      });
      movesN.textContent = game.moves.length;
      undoB.disabled = !game.past.length;
      addB.disabled = game.won() || added >= 2;
      if (game.won()) tell("Sorted, in " + game.moves.length + " pours.");
      else if (game.stuck()) tell("Nothing will pour. Undo, or take another bottle.");
    }

    function describe(b, i) {
      if (!b.length) return "Bottle " + (i + 1) + ", empty";
      return "Bottle " + (i + 1) + ", " + b.length + " of " + game.depth + ", top " + b[b.length - 1]
        + (game.done(i) ? ", done" : "");
    }

    function tap(i) {
      if (game.won()) return;
      if (held === null) {
        if (!game.bottles[i].length) { tell("That one is empty."); return; }
        held = i;
        tell("");
        draw();
        return;
      }
      if (held === i) { held = null; draw(); return; }
      if (game.pour(held, i)) {
        held = null;
        tell("");
        draw();
      } else {
        tell("That will not pour: it needs the same colour on top, or an empty bottle.");
        held = i;
        draw();
      }
    }

    window.addEventListener("resize", function () { if (game) draw(); });
    level.value = pick("level", "normal");
    level.addEventListener("change", function () { keep("level", level.value); start(); });
    undoB.addEventListener("click", function () { if (game.undo()) { held = null; tell(""); draw(); } });
    addB.addEventListener("click", function () { added++; game.addBottle(); held = null; draw(); });
    againB.addEventListener("click", start);
    start();
  }

  if (typeof document !== "undefined") {
    global.Bottles = api;
    var el = document.getElementById("bottles");
    if (el) mount(el);
  }
})(typeof window !== "undefined" ? window : globalThis);
