"""With the Home feed on, the briefing and the house's push notifications go to the feed, not the chat (owner, 2026-12-07):
a day's pushes of one kind gather under one post whose headline and text summarise them, each push a comment in its
thread; the morning briefing is a post every day, mode on or off. With the feed off, nothing changes."""
from __future__ import annotations

import pytest

from apps.active import reminders, store
from core import db
from core.db import kv_set
from core.llm import turns
from core.notify import push

SUB = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "BPk", "auth": "a1"}}


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(push, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(push, "secret", lambda k, required=False: "")
    monkeypatch.setattr(push, "SENDER", lambda s, p: None)
    c = db.connect(tmp_path / "p.sqlite")
    db.init(c)
    push.subscribe(c, SUB, "phone")
    kv_set(c, store.FEED_KEY, "1")
    return c


def send(conn, title, body, tag):
    push.send(conn, title, body, url="mailbox.html", tag=tag, log=lambda *_: None)


def test_pushes_of_one_kind_gather_under_one_post_with_a_summary(conn):
    send(conn, "⚡ stanleyl: [NEMO] EBPG 2 UP", "EBPG 2 is back up", "mail-1")
    [p] = store.feed(conn)
    assert p["notice"] and p["notice_label"] == "Priority mail" and p["headline"] == "[NEMO] EBPG 2 UP" and p["text"] == "stanleyl: EBPG 2 is back up"
    assert p["pushed"] and p["comments"] == 1
    send(conn, "⚡ ihe1: [NEMO] EBPG1 Free till 6", "EBPG1 is free until 6", "mail-2")
    send(conn, "🔧 Build #12 ready to review", "47 files changed", "construction")
    posts = store.feed(conn)
    assert [q["notice_label"] for q in posts] == ["Construction", "Priority mail"]  # one post per kind, newest activity first
    mail = next(q for q in posts if q["notice_label"] == "Priority mail")
    assert mail["headline"] == "[NEMO] EBPG1 Free till 6, and 1 more" and mail["text"] == "• [NEMO] EBPG1 Free till 6\n• [NEMO] EBPG 2 UP" and mail["comments"] == 2
    thread = store.post(conn, mail["id"])["thread"]
    assert [m["text"] for m in thread] == ["⚡ stanleyl: [NEMO] EBPG 2 UP: EBPG 2 is back up", "⚡ ihe1: [NEMO] EBPG1 Free till 6: EBPG1 is free until 6"]
    assert all(m["role"] == "house" and turns.is_house(m["role"], m["model"]) for m in thread)  # the details reach a model only as data
    assert mail["last_id"] == thread[-1]["id"]  # the feed marks the post unseen again when a push joins it
    assert store.thread(conn) == []  # nothing in the chat
    assert store.pieces_since(conn, store.utcnow().replace(hour=0)) == 0  # gathered notices do not use up the owl's own posts


def test_a_kind_marked_done_starts_a_new_post(conn):
    send(conn, "⚡ a: one", "x", "mail-1")
    [p] = store.feed(conn)
    store.set_done(conn, p["id"])
    send(conn, "⚡ b: two", "y", "mail-2")
    [q] = store.feed(conn)
    assert q["id"] != p["id"] and q["headline"] == "two"


def test_a_fired_reminder_joins_todays_reminders_post(conn):
    import datetime as dt
    now = store.utcnow()
    conn.execute("INSERT INTO active_reminders(at, text) VALUES (?, ?)", ((now - dt.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), "Call Stanley"))
    conn.commit()
    assert reminders.send_due(conn, now=now, log=lambda *_: None, push_send=lambda *a, **k: (1, 0)) == 1
    [p] = store.feed(conn)
    assert p["notice_label"] == "Reminders" and p["headline"] == "Call Stanley" and p["text"].startswith("Reminder you booked")
    assert store.thread(conn) == []


def test_the_briefing_is_a_feed_post_mode_on_or_off_and_not_in_the_chat(conn):
    from apps.briefing import run as brun
    from core import signals
    day = store.utcnow().astimezone(store.tz()).date().isoformat()
    store.set_on(conn, False)
    brun.announce(conn, day, "Transmon day", "1. Read the reset paper.", log=lambda *_: None)
    signals.deliver(conn, to="active", log=lambda *_: None)
    [p] = store.feed(conn)
    assert p["pinned"] and p["model"] == "briefing" and p["headline"] == "Today's briefing: Transmon day"
    assert store.thread(conn) == []


def test_with_the_feed_off_pushes_stay_chat_lines(conn):
    kv_set(conn, store.FEED_KEY, "0")
    send(conn, "⚡ a: one", "x", "mail-1")
    assert [m["model"] for m in store.thread(conn)] == ["push"] and store.feed(conn) == []


def test_kinds_come_from_tags():
    assert [store.notice_kind(t) for t in ("mail-11602", "construction", "reminder-7", "", "round_3")] == ["mail", "construction", "reminder", "house", "round"]


def test_an_event_the_calendar_added_is_pushed_and_filed_on_the_feed(conn):
    from apps.active import signals as asig
    from core import signals
    p = {"action": "added", "title": "Cleanroom winter closure", "date": "2026-12-18", "start": "18:00", "end": "19:00",
         "location": "Spilker", "calendar": "From the agent", "google_id": "g1"}
    signals.send(conn, "event.written", p, sender="calendar", origin="outside", key="k1")
    signals.deliver(conn, handlers={("active", "event.written"): asig.event_written}, log=lambda *_: None)
    signals.deliver(conn, handlers={("active", "push.sent"): asig.push_sent}, log=lambda *_: None)
    assert conn.execute("SELECT title, body, tag FROM push_log").fetchone()[:2] == (
        "📅 Cleanroom winter closure", "Added to From the agent · Fri Dec 18, 18:00–19:00 · Spilker")
    [post] = store.feed(conn)
    assert post["notice_label"] == "Calendar" and post["headline"] == "Cleanroom winter closure"
    assert post["text"] == "Added to From the agent · Fri Dec 18, 18:00–19:00 · Spilker" and post["pushed"]
