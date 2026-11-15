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
    assert names == {"games.html", "minesweeper.js", "games.css"}   # the piece brings its own script and styles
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
