"""Taste proposals with receipts (apps/taste): split, check, assemble, replay, and the owner's tap."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from apps.taste import distill
from core import db, profile

TODAY = dt.date(2026, 11, 16)


@pytest.fixture()
def conn(tmp_path):
    c = db.connect(tmp_path / "t.sqlite")
    db.init(c)
    for i in range(1, 21):
        c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (?, 'digest', 'arxiv', ?, 'u', ?, ?)",
                  (i, f"x{i}", f"Paper {i} on {'qubits' if i % 2 else 'crypto'}", f"h{i}"))
        c.execute("INSERT INTO feedback(id, item_id, verdict, created_at) VALUES (?, ?, ?, ?)",
                  (i, i, 1 if i % 2 else -1, f"2026-11-{i:02d}T10:00:00Z"))
    c.commit()
    return c


def answer(lines, for_now=()):
    return lambda system, user: distill.Call(text=json.dumps({"lines": lines, "for_now": list(for_now), "summary": "s"}), model="m")


def scorer(system, inputs):  # the new file says qubits: odd papers rise
    new = "qubits matter" in system
    return {i.id: (8 if new and "qubits" in i.title else 5) for i in inputs}, 0.001, 10, 5


def test_receipts_held_out_votes_and_replay(conn):
    old = "# Taste\n\nSuperconducting hardware.\n"
    res = distill.run(conn, {"held_out_every": 5, "min_votes": 4},
                      answer([{"text": "qubits matter", "votes": [1, 3]}, {"text": "cites a held-out vote", "votes": [5]}],
                             [{"text": "busy week, fewer items", "until": "2027-01-01", "votes": [7]}]),
                      scorer, old, today=TODAY, log=lambda *_: None)
    assert res.held == [20, 15, 10, 5] and 5 not in res.shown
    assert res.dropped == ["cites a held-out vote"]
    assert "- qubits matter <!-- votes: 1, 3 -->" in res.content and res.content.startswith(old.rstrip())
    assert "(until 2026-12-07) busy week" in res.content  # clamped to 21 days
    r = res.replay
    assert r["n"] == 4 and r["lost"] == [] and r["let_through"] == [] and r["good_kept_new"] == 2 and r["good_kept_old"] == 0


def test_readers_skip_receipts_and_expired_lines():
    text = "Taste\n- likes qubits <!-- votes: 1, 3 -->\n- (until 2026-11-10) busy week\n- (until 2026-11-30) at APS\n"
    out = profile.readable(text, today=TODAY)
    assert "votes" not in out and "busy week" not in out and "at APS" in out and "likes qubits" in out


def test_nothing_changes_until_the_owner_taps(conn, tmp_path):
    f = tmp_path / "profile.md"
    f.write_text("old\n")
    vid = profile.propose(conn, "new\n", "{}")
    assert f.read_text() == "old\n"
    profile.decide(conn, vid, True, file=f)
    assert f.read_text() == "new\n"
    assert conn.execute("SELECT content FROM profile_versions WHERE approved = -2").fetchone()[0] == "old\n"
    with pytest.raises(ValueError):
        profile.decide(conn, vid, False, file=f)  # decided once


def test_too_few_votes_proposes_nothing(conn):
    res = distill.run(conn, {"min_votes": 100}, answer([]), scorer, "x", today=TODAY, log=lambda *_: None)
    assert res.error.startswith("only") and not res.content
