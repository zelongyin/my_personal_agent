"""Speaking to the owl (wiki/notes/owl-voice.md): the phone hears the words, and one pass by Haiku with the house's own
words fixes what it misheard. It must give back the same message; when it drifts or fails, the heard words stay."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import voice
from core import db

OWNER = {"Tailscale-User-Login": "owner@example.com"}
METER = {"model": "claude-haiku-5-5", "tokens_in": 900, "tokens_out": 20, "cost_usd": 0.0001}


@pytest.fixture
def conn(tmp_path, monkeypatch):
    c = db.connect(tmp_path / "v.sqlite")
    db.init(c)
    c.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
              " ('Google · Plassys', 'p1', 'Plassys maintenance', 0, date('now', '+1 day') || 'T17:00:00Z', date('now', '+1 day') || 'T18:00:00Z', 'h')")
    c.commit()
    import core.profile
    monkeypatch.setattr(core.profile, "profile_text", lambda: "Superconducting qubits: transmon, fluxonium, TWPA.")
    return c


def test_the_pass_fixes_a_misheard_name_and_keeps_the_message(conn, monkeypatch):
    seen = {}

    def fake(system, user):
        seen["system"], seen["user"] = system, user
        return "Is the Plassys free tomorrow at nine?", METER
    monkeypatch.setattr(voice, "CLIENT", fake)
    out = voice.clean(conn, "is the plasis free tomorrow at nine")
    assert out["text"] == "Is the Plassys free tomorrow at nine?" and out["raw"] == "is the plasis free tomorrow at nine" and out["changed"]
    assert out["cost_usd"] == 0.0001
    head, data = seen["system"].split("<data>", 1)
    assert "Plassys" in data and "fluxonium" in head  # outside words as data; the owner's own taste file beside them
    assert "plasis" in seen["user"]


def test_a_pass_that_drifts_or_fails_keeps_the_heard_words(conn, monkeypatch):
    heard = "is the plasis free tomorrow at nine"
    monkeypatch.setattr(voice, "CLIENT", lambda s, u: ("Yes! The Plassys is free from 9 to 11 tomorrow, so I booked it for you and set a"
                                                       " reminder at 8 so you have time to get your samples ready first.", METER))
    out = voice.clean(conn, heard)
    assert out["text"] == heard and not out["changed"]
    def down(s, u):
        raise RuntimeError("no network")
    monkeypatch.setattr(voice, "CLIENT", down)
    assert voice.clean(conn, heard)["text"] == heard
    assert voice.clean(conn, "hello")["text"] == "hello"  # one word: no pass at all
    rows = [r[0] for r in conn.execute("SELECT outcome FROM active_calls WHERE kind = 'voice' ORDER BY id")]
    assert rows == ["kept", "error"]


def test_the_route_answers_the_owner_only(tmp_path, monkeypatch, conn):
    from types import SimpleNamespace

    from core.web import api

    path = conn.execute("PRAGMA database_list").fetchone()["file"]
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    monkeypatch.setattr(voice, "CLIENT", lambda s, u: ("What's on my calendar tomorrow?", METER))
    cl = TestClient(api.app)
    assert cl.post("/api/active/voice/clean", json={"text": "whats on my calendar tomorrow"}).status_code == 403
    j = cl.post("/api/active/voice/clean", json={"text": "whats on my calendar tomorrow"}, headers=OWNER).json()
    assert j["text"] == "What's on my calendar tomorrow?" and j["changed"]
