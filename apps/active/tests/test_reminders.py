"""Reminders booked through the owl (reminders.py): checks on booking, sent once at their time with a push and a chat
line, mode on or off, and the routes."""
from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import loop, reminders, store
from core import db
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "r.sqlite")
    db.init(c)
    return c


def local(t: dt.datetime) -> str:
    return t.astimezone(store.tz()).strftime("%Y-%m-%dT%H:%M")


def test_booking_checks_what_it_saves(conn):
    now = store.utcnow()
    r = reminders.add(conn, local(now + dt.timedelta(hours=2)), "  check   the EBPG ", "owl")
    assert r["text"] == "check the EBPG" and r["status"] == "booked" and r["source"] == "owl" and r["at"] == local(now + dt.timedelta(hours=2))
    for at, text, why in ((local(now - dt.timedelta(minutes=5)), "x", "passed"), (local(now + dt.timedelta(days=400)), "x", "a year"),
                          ("Friday", "x", "YYYY-MM-DD"), (local(now + dt.timedelta(hours=1)), "   ", "what to remind")):
        with pytest.raises(reminders.ReminderError, match=why):
            reminders.add(conn, at, text)
    assert [x["id"] for x in reminders.upcoming(conn)] == [r["id"]]
    assert reminders.remove(conn, r["id"]) and not reminders.remove(conn, r["id"]) and reminders.upcoming(conn) == []


def test_a_reminder_goes_once_at_its_time(conn):
    now = store.utcnow()
    soon = reminders.add(conn, local(now + dt.timedelta(minutes=2)), "call the clinic")
    later = reminders.add(conn, local(now + dt.timedelta(hours=3)), "leave for the seminar")
    sent = []

    def push(c, title, body, url="", tag="", log=print):
        sent.append((title, body, tag))
        return 1, 0

    assert reminders.send_due(conn, now, push_send=push) == 0  # not yet
    assert reminders.send_due(conn, now + dt.timedelta(minutes=3), push_send=push) == 1
    assert sent == [("⏰ Reminder", "call the clinic", f"reminder-{soon['id']}")]
    assert reminders.send_due(conn, now + dt.timedelta(minutes=4), push_send=push) == 0  # once
    line = [m["text"] for m in store.thread(conn) if m["role"] == "house"][-1]
    assert line.startswith("⏰ Reminder you booked for ") and line.endswith("call the clinic")
    assert [x["id"] for x in reminders.upcoming(conn)] == [later["id"]] and reminders.recent(conn)[0]["delivered"] == 1
    # the house was down at its time: sent late, saying when it was due; a failed push still leaves the line
    assert reminders.send_due(conn, now + dt.timedelta(hours=4), push_send=lambda *a, **k: (_ for _ in ()).throw(OSError("no network"))) == 1
    assert [m["text"] for m in store.thread(conn) if m["role"] == "house"][-1].endswith("(the push did not reach a phone)")


def test_the_loop_sends_them_with_the_mode_off(conn, monkeypatch, tmp_path):
    """Every wake of the owl's loop sends what is due, before it even looks whether the mode is on."""
    from core import db as core_db

    store.set_on(conn, False)
    assert not store.is_on(conn)
    calls = []
    monkeypatch.setattr(reminders, "send_due", lambda c, now=None, log=print, push_send=None: calls.append(1) or 0)
    monkeypatch.setattr(loop.time, "sleep", lambda s: (_ for _ in ()).throw(SystemExit))  # stop after one wake
    monkeypatch.setattr(core_db, "connect", lambda p=None: conn)
    monkeypatch.setattr(loop, "LOCK", tmp_path / "active.lock")
    with pytest.raises(SystemExit):
        loop._main(log=lambda *_: None)
    assert calls == [1]


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    return TestClient(api.app)


def test_routes(client):
    at = local(store.utcnow() + dt.timedelta(hours=5))
    assert client.post("/api/active/reminders", json={"at": at, "text": "x"}).status_code == 403
    r = client.post("/api/active/reminders", json={"at": at, "text": "Check the EBPG", "source": "owl"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "booked" and r.json()["at"] == at
    bad = client.post("/api/active/reminders", json={"at": "2020-01-01T09:00", "text": "too late"}, headers=OWNER)
    assert bad.status_code == 422 and "passed" in bad.json()["detail"]
    j = client.get("/api/active/reminders", headers=OWNER).json()
    assert [x["text"] for x in j["reminders"]] == ["Check the EBPG"] and j["recent"] == []
    rid = r.json()["id"]
    assert client.delete(f"/api/active/reminders/{rid}", headers=OWNER).json() == {"ok": True}
    assert client.delete(f"/api/active/reminders/{rid}", headers=OWNER).status_code == 404
    c = db.connect()
    lines = [m["text"] for m in store.thread(c) if m["role"] == "house"]
    assert lines[0].startswith("Booked a reminder for ") and lines[-1].startswith("Took off the reminder for ")


def test_the_owl_is_told_the_date_even_with_no_briefing(conn):
    """Owner, 2027-01-01: "reminder Jan 3" was drafted for 2026, because no briefing meant no date in the prompt."""
    from apps.active import reply
    from apps.briefing import chat
    now = dt.datetime(2027, 1, 2, 5, 55, tzinfo=dt.UTC)
    assert reply.now_line(now).startswith("<now>Friday 1 January 2027, 21:55 (")
    system, messages = reply.context_for(conn, "reminder Jan 3 all day buy gift", store.cfg())
    last = messages[-1]["content"]
    assert [b["text"] for b in last][-1] == "reminder Jan 3 all day buy gift" and last[-2]["text"].startswith("<now>")
    assert not any("<now>" in b["text"] for b in system)  # the cached blocks stay the same from one question to the next
    here = now.astimezone(store.tz())
    add = {"action": "add", "in_minutes": 0, "text": "buy gift"}
    assert chat.reminder_draft({**add, "at": "2027-01-03 09:00"}, None, here)["when"] == "Sun Jan 3, 09:00"
    assert chat.reminder_draft({**add, "at": "2026-01-03 09:00"}, None, here)["error"] == "Sat Jan 3 2026, 09:00 has already passed"
