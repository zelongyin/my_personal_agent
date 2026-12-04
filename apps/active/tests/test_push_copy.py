"""Every push the house sends is copied into the owl's chat (request #35): the frame's push sender sends push.sent and
delivers it at once; the owl writes a line marked as a notification, mode on or off; a reminder's push is said once."""
from __future__ import annotations

import datetime as dt

import pytest

from apps.active import reminders, store
from apps.active import signals as act_signals
from core import db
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
    return c


def pushes(conn):
    return [m for m in store.thread(conn) if m["model"] == act_signals.PUSH]


def test_a_mail_push_shows_in_the_chat_marked_as_a_notification(conn):
    store.set_on(conn, False)
    assert not store.is_on(conn)  # mode off: the record is kept all the same
    push.send(conn, "⚡ Lab manager: fridge warm-up", "The BlueFors will warm up Friday", url="mailbox.html#m1", tag="mail-1",
              log=lambda *_: None)
    [m] = pushes(conn)
    assert m["role"] == "house" and m["text"] == "⚡ Lab manager: fridge warm-up: The BlueFors will warm up Friday" and m["created_at"]
    assert turns.is_house(m["role"], m["model"])  # its text (a mail subject) reaches a model only as data
    assert "push notification" in turns.data_turn(m["text"], m["model"])["content"]


def test_a_push_that_reached_no_phone_says_so_and_none_is_copied_twice(conn, monkeypatch):
    def gone(s, p):
        raise RuntimeError("offline")
    monkeypatch.setattr(push, "SENDER", gone)
    push.send(conn, "Thursday", "Group meeting at 10", tag="calendar-evening", log=lambda *_: None)
    from core import signals
    signals.deliver(conn, kinds=["push.sent"], log=lambda *_: None)  # the loop's later delivery finds nothing new
    [m] = pushes(conn)
    assert m["text"].endswith("(the push did not reach a phone)")


def test_a_reminder_is_one_notification_line(conn):
    now = store.utcnow()
    r = reminders.add(conn, (now + dt.timedelta(minutes=2)).astimezone(store.tz()).strftime("%Y-%m-%dT%H:%M"), "call the clinic")
    assert reminders.send_due(conn, now=now + dt.timedelta(minutes=3), log=lambda *_: None) == 1
    [m] = pushes(conn)
    assert "call the clinic" in m["text"] and m["text"].startswith("⏰") and r["id"]
