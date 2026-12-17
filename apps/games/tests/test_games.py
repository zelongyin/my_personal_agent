"""Games furniture: the page builds, and the Minesweeper board model behaves (run in Node when present)."""
import shutil
import subprocess
from pathlib import Path

import pytest

from apps.games import build as gbuild

JS = Path(gbuild.STATIC_DIR) / "minesweeper.js"

NODE_CHECKS = r"""
const assert = require("assert");
const { Board, PRESETS } = require(process.argv[1]);
let seed = 7; const rng = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };

// first click is safe and its neighbours too; mine count exact; numbers consistent
let b = new Board(9, 9, 10, rng); const first = b.idx(4, 4);
const opened = b.reveal(first);
assert.ok(opened.includes(first) && b.state !== "lost");
for (const nb of [first, ...b.neighbors(first)]) assert.equal(b.mine[nb], 0);
assert.equal(Array.from(b.mine).reduce((a, x) => a + x, 0), 10);
for (let i = 0; i < 81; i++) if (!b.mine[i]) assert.equal(b.adj[i], b.neighbors(i).filter((j) => b.mine[j]).length);
// a zero cell flood-fills: everything opened has adj 0 or touches an opened zero
assert.ok(opened.length >= 9);

// flags: cannot flag an open cell; counter moves; flagged cells don't open
assert.equal(b.toggleFlag(first), false);
const closed = Array.from(b.open).findIndex((o) => !o);
assert.ok(b.toggleFlag(closed) && b.flagsLeft === 9);
assert.deepEqual(b.reveal(closed), []);
b.toggleFlag(closed);

// stepping on a mine loses
const mineIdx = Array.from(b.mine).findIndex((m) => m);
b.reveal(mineIdx); assert.equal(b.state, "lost"); assert.equal(b.boom, mineIdx);
assert.deepEqual(b.reveal(0), []);

// winning: open every safe cell on a tiny board; remaining mines get flagged automatically
b = new Board(4, 4, 2, rng); b.reveal(0);
for (let i = 0; i < 16; i++) if (!b.mine[i]) b.reveal(i);
assert.equal(b.state, "won"); assert.equal(b.flagsLeft, 0);

// chord: on a 3x3 with one mine in the corner, flag it, chord the centre -> every other cell opens
b = new Board(3, 3, 1, () => 0.999); b.reveal(4);          // rng ~1 picks the last pool entry: corner (8)
assert.equal(b.mine[8], 1); assert.equal(b.adj[4], 1);
assert.deepEqual(b.chord(4), []);                           // no flag yet -> nothing
b.toggleFlag(8); b.chord(4);
assert.equal(b.state, "won");
// a wrong flag + chord loses
b = new Board(3, 3, 1, () => 0.999); b.reveal(4); b.toggleFlag(0); b.chord(4);
assert.equal(b.state, "lost");

// flagging (and unflagging) before the first reveal must not skip mine placement
b = new Board(9, 9, 10, rng); b.toggleFlag(3); b.toggleFlag(3); b.reveal(40);
assert.equal(Array.from(b.mine).reduce((a, x) => a + x, 0), 10); assert.ok(b.opened < 81 && b.state === "playing");

for (const p of Object.values(PRESETS)) new Board(p.w, p.h, p.mines, rng).reveal(0);
console.log("ok");
"""


def test_build_writes_page_and_script(tmp_path):
    out = gbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    names = {p.name for p in out}
    assert names == {"games.html", "minesweeper.js", "bottles.js", "gamepick.js", "games.css"}
    page = (tmp_path / "private" / "games.html").read_text()
    assert 'id="ms-grid"' in page and "minesweeper.js" in page and 'class="on">Games' in page
    assert 'href="games.css"' in page                                # linked, so it loads after the style sheet
    assert ".ms-cell" in (tmp_path / "private" / "games.css").read_text()
    assert 'id="ms-theme"' in page and 'id="ms-zoom"' in page and 'id="ms-mine"' in page  # style, zoom, mine controls
    assert page.index('value="classic">Classic') < page.index('value="plain">Plain')  # classic listed first
    assert (tmp_path / "private" / "minesweeper.js").read_text() == JS.read_text()
    assert not (tmp_path / "public").exists()  # private only


def test_defaults_come_from_config(tmp_path, monkeypatch):
    assert gbuild.minesweeper_defaults({}) == gbuild.MINESWEEPER_DEFAULTS
    d = gbuild.minesweeper_defaults({"minesweeper": {"style": "blue", "cells_across": 8}})
    assert d["style"] == "blue" and d["cells_across"] == "8" and d["mine"] == "classic"
    monkeypatch.setattr(gbuild, "CFG", tmp_path / "games.yaml")
    (tmp_path / "games.yaml").write_text("minesweeper:\n  mine: skull\n")
    gbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    page = (tmp_path / "private" / "games.html").read_text()
    assert "data-defaults=" in page and "&#34;mine&#34;: &#34;skull&#34;" in page or '"mine": "skull"' in page


def test_site_build_includes_games():
    from core.web import build as web_build

    assert "apps.games.build" in web_build.FURNITURE_BUILDERS


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_board_model_in_node():
    r = subprocess.run(["node", "-e", NODE_CHECKS, str(JS)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


BOTTLES_JS = Path(gbuild.STATIC_DIR) / "bottles.js"

BOTTLE_CHECKS = r"""
const { Game } = require(process.argv[1]);
const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) { throw new Error(what + ": " + JSON.stringify(a) + " != " + JSON.stringify(b)); } };
const ok = (c, what) => { if (!c) throw new Error(what); };

// a seeded deal, so a failure can be reproduced
let seed = 7;
const rand = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);

const g = new Game({ colours: 4, spare: 2, rand });
eq(g.bottles.length, 6, "four colours and two spares make six bottles");
const counts = {};
g.bottles.flat().forEach(c => counts[c] = (counts[c] || 0) + 1);
eq(Object.keys(counts).length, 4, "four colours present");
Object.values(counts).forEach(n => eq(n, 4, "each colour appears depth times"));
ok(!g.won(), "a fresh deal is not already sorted");

// pouring: only onto the same colour or into an empty bottle, and never a whole bottle into an empty one
const t = new Game({ colours: 2, spare: 1, rand });
t.bottles = [["a", "a", "b"], ["b", "b"], []];
t.depth = 4;
ok(t.canPour(0, 1), "b onto b is allowed");
eq(t.pour(0, 1), 1, "one unit of b moves");
eq(t.bottles[0], ["a", "a"], "the source loses it");
eq(t.bottles[1], ["b", "b", "b"], "the target gains it");
ok(!t.canPour(0, 1), "a onto b is refused");
const mixed = new Game({ colours: 2, spare: 1, rand });
mixed.depth = 4;
mixed.bottles = [["a", "a", "b"], [], []];
ok(mixed.canPour(0, 1), "a mixed bottle may pour into an empty one");
eq(mixed.pour(0, 1), 1, "only the top run goes");

const whole = new Game({ colours: 2, spare: 1, rand });
whole.bottles = [["a", "a"], [], ["b"]];
ok(!whole.canPour(0, 1), "moving a whole single-colour bottle into an empty one is pointless and refused");

// the run moves together, as far as it fits
const many = new Game({ colours: 2, spare: 1, rand });
many.depth = 4;
many.bottles = [["b", "a", "a", "a"], ["a"], []];
eq(many.pour(0, 1), 3, "all three of the run move");
eq(many.bottles[1], ["a", "a", "a", "a"], "the target fills");
eq(many.pour(0, 1), 0, "a full bottle takes no more");

const part = new Game({ colours: 2, spare: 1, rand });
part.depth = 4;
part.bottles = [["a", "a", "a"], ["b", "b", "a"], []];
eq(part.pour(0, 1), 1, "only what fits moves");
eq(part.bottles[0], ["a", "a"], "the rest stays");

// undo puts everything back, including after an added bottle
const u = new Game({ colours: 3, spare: 2, rand });
const before = JSON.stringify(u.bottles);
let moved = false;
for (let a = 0; a < u.bottles.length && !moved; a++)
  for (let b = 0; b < u.bottles.length && !moved; b++) if (u.pour(a, b)) moved = true;
ok(moved, "some pour was legal on a fresh deal");
ok(u.undo(), "undo works");
eq(JSON.stringify(u.bottles), before, "undo restores the bottles exactly");
eq(u.moves.length, 0, "and forgets the move");
ok(!u.undo(), "undo at the start does nothing");

const extra = new Game({ colours: 3, spare: 1, rand });
const n = extra.bottles.length;
extra.addBottle();
eq(extra.bottles.length, n + 1, "an extra bottle appears");
extra.undo();
eq(extra.bottles.length, n, "and undo takes it away again");

// won, and done per bottle
const w = new Game({ colours: 2, spare: 1, rand });
w.depth = 2;
w.bottles = [["a", "a"], ["b", "b"], []];
ok(w.won(), "every bottle one colour and full, or empty");
ok(w.done(0) && !w.done(2), "a full single-colour bottle is done, an empty one is not");
w.bottles = [["a", "a"], ["b"], ["b"]];
ok(!w.won(), "a colour split across bottles is not won");

// the room is dealt out as well as the colour, so a board does not always open the same way
const shapes = new Set();
for (let i = 0; i < 60; i++) {
  const g = new Game({ colours: 5, spare: 2, rand });
  eq(g.bottles.length, 7, "the bottle count does not change with the shape");
  const counts = {};
  g.bottles.flat().forEach(c => counts[c] = (counts[c] || 0) + 1);
  eq(Object.keys(counts).length, 5, "every colour is still dealt");
  Object.values(counts).forEach(n => eq(n, 4, "and still four of each, whatever the shape"));
  const empty = g.bottles.filter(b => !b.length).length;
  ok(empty >= 1 && empty <= 2, "between one and `spare` bottles start empty, not always two");
  shapes.add(empty + "/" + g.bottles.filter(b => b.length && b.length < 4).length);
}
ok(shapes.size > 1, "sixty deals do not all have the same shape");

// the four levels really do get harder, and none of them is the three-colour one the owner outgrew
const { LEVELS } = require(process.argv[1]);
const ladder = ["easy", "normal", "hard", "fiendish"].map(n => LEVELS[n]);
eq(ladder[0].colours, 5, "easy starts at five colours");
let effort = 0;
ladder.forEach((lv, i) => {
  const work = lv.colours * (lv.depth || 4);
  ok(work > effort, "level " + i + " is more work than the one before it");
  effort = work;
});

// every deal can be solved, and the dealer knows the way: it keeps the pours it found
ladder.forEach(lv => {
  for (let i = 0; i < 6; i++) {
    const d = new Game({ colours: lv.colours, spare: lv.spare, depth: lv.depth, rand });
    ok(!d.won(), lv.colours + " colours, deal " + i + ": not already solved");
    ok(!d.stuck(), lv.colours + " colours, deal " + i + ": has a legal pour to start from");
    const plan = d.solution();
    ok(plan.length > 0, lv.colours + " colours, deal " + i + ": came with the pours that solve it");
    plan.forEach((m, k) => ok(d.pour(m.from, m.to) > 0, "pour " + k + " of the solution is legal"));
    ok(d.won(), lv.colours + " colours, deal " + i + ": the solution sorts it");
  }
});

// the search is what makes that true: a jumble with no way out is reported rather than dealt
const dead = new Game({ colours: 2, spare: 1, rand });
dead.depth = 2;
dead.bottles = [["a", "b"], ["b", "a"]];
eq(dead.search(5000), null, "a board with no way out comes back empty-handed");
const alive = new Game({ colours: 2, spare: 1, rand });
alive.depth = 2;
alive.bottles = [["a", "b"], ["b", "a"], []];
const way = alive.search(5000);
ok(way && way.length, "the same board with a spare bottle comes back with the pours");
way.forEach(m => ok(alive.pour(m.from, m.to) > 0, "and each of them is legal"));
ok(alive.won(), "and they sort it");
console.log("ok");
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_bottle_model_in_node():
    r = subprocess.run(["node", "-e", BOTTLE_CHECKS, str(BOTTLES_JS)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


def test_the_page_offers_both_games_and_remembers_which(tmp_path):
    gbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    page = (tmp_path / "private" / "games.html").read_text()
    assert 'data-game="minesweeper"' in page and 'data-game="bottles"' in page
    assert 'id="bottles"' in page and "bottles.js" in page and "gamepick.js" in page
    for name in ("bottles.js", "gamepick.js"):
        assert (tmp_path / "private" / name).is_file()
