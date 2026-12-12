// Bottle sort: pour the colours until each bottle holds one colour and nothing else.
// The model is also loadable from Node (module.exports) so apps/games/tests can exercise it.
//
// A bottle is an array of colour names, bottom first, at most `depth` long. Pouring moves the whole run of
// one colour from the top of one bottle onto an empty bottle or onto the same colour, as far as it fits.
// Every deal is solvable, because it is made by filling the bottles from a solved state and then pouring
// backwards: a shuffle of the colours would often not be.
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
    var solved = [];
    for (var i = 0; i < this.colours; i++) {
      var one = [];
      for (var j = 0; j < this.depth; j++) one.push(COLOURS[i]);
      solved.push(one);
    }
    for (var s = 0; s < this.spare; s++) solved.push([]);
    this.bottles = solved;
    this.scramble();
    this.moves = [];
    this.past = [];
    return this;
  };

  /* Pour at random from the solved state. Every position reached this way can be poured back, so the deal
     always has a way out; dealing random colours does not. */
  Game.prototype.scramble = function () {
    var tries = this.colours * this.depth * 12;
    for (var n = 0; n < tries; n++) {
      var from = Math.floor(this.rand() * this.bottles.length);
      var to = Math.floor(this.rand() * this.bottles.length);
      if (from === to) continue;
      if (!this.bottles[from].length || this.bottles[to].length >= this.depth) continue;
      this.bottles[to].push(this.bottles[from].pop());    // one unit at a time: it mixes far better
    }
    if (this.won()) this.scramble();                      // a scramble that undid itself is no puzzle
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
