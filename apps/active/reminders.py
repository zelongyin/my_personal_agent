"""Reminders the owner books through the owl: "remind me at 3 pm to check the EBPG". The owl only drafts one; it is
booked when the owner taps Save on the card (or adds it in the app). At its time the owl's loop, which wakes every 30
seconds inside pa-api, sends a push to the owner's devices and says it in the chat, once, whether or not the active mode
is on and even in quiet hours, since the owner chose the time."""
from __future__ import annotations

import datetime as dt
import sqlite3

from core.items import clean

from . import store

MAX_AHEAD_DAYS = 366
MAX_BOOKED = 50
MAX_TEXT = 200
SOURCES = ("owl", "chat", "app")
LATE = dt.timedelta(minutes=10)  # sent later than this (the house was down at the time): the line says when it was due


class ReminderError(ValueError):
    """Something the owner should read: why a reminder cannot be booked."""


def _utc(t: dt.datetime) -> str:
    return t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local(ts: str) -> dt.datetime:
    return dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC).astimezone(store.tz())


def when_words(ts: str) -> str:
    """'Mon Nov 23, 15:00' in the owner's time."""
    return _local(ts).strftime("%a %b %-d, %H:%M")


def _row(r: sqlite3.Row) -> dict:
    status = "removed" if r["removed_at"] else "sent" if r["sent_at"] else "booked"
    return {"id": r["id"], "at": _local(r["at"]).strftime("%Y-%m-%dT%H:%M"), "at_utc": r["at"], "when": when_words(r["at"]),
            "text": r["text"], "source": r["source"], "status": status, "sent_at": r["sent_at"], "delivered": r["delivered"]}


def parse_at(at: str, now: dt.datetime | None = None) -> dt.datetime:
    """A local date and time ('2026-11-23T15:00', or with a space) as an aware time in the owner's zone."""
    try:
        t = dt.datetime.fromisoformat(str(at or "").strip().replace(" ", "T"))
    except ValueError:
        raise ReminderError("give the time as YYYY-MM-DD HH:MM, in your local time") from None
    return t.replace(tzinfo=store.tz()) if t.tzinfo is None else t.astimezone(store.tz())


def add(conn: sqlite3.Connection, at: str, text: str, source: str = "owl", now: dt.datetime | None = None) -> dict:
    """Book one reminder; returns it. `at` is local time. Refuses a time past or over a year away, an empty text, and
    more than MAX_BOOKED waiting at once."""
    now = now or store.utcnow()
    when = parse_at(at)
    words = " ".join(clean(text or "").split())[:MAX_TEXT]
    if not words:
        raise ReminderError("say what to remind you of")
    if when <= now:
        raise ReminderError("that time has already passed")
    if when - now > dt.timedelta(days=MAX_AHEAD_DAYS):
        raise ReminderError("a reminder can be at most a year ahead")
    if conn.execute("SELECT COUNT(*) FROM active_reminders WHERE sent_at IS NULL AND removed_at IS NULL").fetchone()[0] >= MAX_BOOKED:
        raise ReminderError(f"{MAX_BOOKED} reminders are already waiting; take one off first")
    rid = conn.execute("INSERT INTO active_reminders(at, text, source) VALUES (?, ?, ?)",
                       (_utc(when), words, source if source in SOURCES else "app")).lastrowid
    conn.commit()
    return _row(conn.execute("SELECT * FROM active_reminders WHERE id = ?", (rid,)).fetchone())


def remove(conn: sqlite3.Connection, rid: int) -> bool:
    """Take a waiting reminder off (it stays on record). False when there is no such waiting reminder."""
    n = conn.execute("UPDATE active_reminders SET removed_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')"
                     " WHERE id = ? AND sent_at IS NULL AND removed_at IS NULL", (int(rid),)).rowcount
    conn.commit()
    return bool(n)


def upcoming(conn: sqlite3.Connection) -> list[dict]:
    return [_row(r) for r in conn.execute("SELECT * FROM active_reminders WHERE sent_at IS NULL AND removed_at IS NULL ORDER BY at, id")]


def recent(conn: sqlite3.Connection, days: int = 7) -> list[dict]:
    since = _utc(store.utcnow() - dt.timedelta(days=days))
    return [_row(r) for r in conn.execute("SELECT * FROM active_reminders WHERE sent_at IS NOT NULL AND sent_at >= ? ORDER BY sent_at DESC", (since,))]


def send_due(conn: sqlite3.Connection, now: dt.datetime | None = None, log=print, push_send=None) -> int:
    """Send every reminder whose time has come: claimed first (so it goes once even if the push fails), then a push to
    every device and a line in the owl's chat. Returns how many were sent."""
    now = now or store.utcnow()
    try:
        due = conn.execute("SELECT * FROM active_reminders WHERE sent_at IS NULL AND removed_at IS NULL AND at <= ? ORDER BY at, id",
                           (_utc(now),)).fetchall()
    except sqlite3.OperationalError:  # a database from before reminders
        return 0
    if not due:
        return 0
    if push_send is None:
        from core.notify import push
        push_send = push.send
    sent = 0
    for r in due:
        claimed = conn.execute("UPDATE active_reminders SET sent_at = ? WHERE id = ? AND sent_at IS NULL", (_utc(now), r["id"])).rowcount
        conn.commit()
        if not claimed:
            continue
        late = now - dt.datetime.strptime(r["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC) > LATE
        try:
            ok, failed = push_send(conn, "⏰ Reminder", r["text"] + (f" (due {when_words(r['at'])})" if late else ""),
                                   url="index.html", tag=f"reminder-{r['id']}", log=log)
        except Exception as e:  # noqa: BLE001  (the line in the chat still goes; the record says it did not reach a phone)
            log(f"active: reminder {r['id']} push failed: {type(e).__name__}: {e}")
            ok, failed = 0, 1
        if store.feed_on(conn):  # with the Home feed on, a fired reminder joins today's Reminders post (owner, 2026-12-07)
            _, mid = store.notice(conn, f"reminder-{r['id']}", f"⏰ Reminder you booked for {when_words(r['at'])}", r["text"], bool(ok))
        else:
            mid = store.add_message(conn, "house", f"⏰ Reminder you booked for {when_words(r['at'])}: {r['text']}"
                                    + ("" if ok else " (the push did not reach a phone)"), model="push")  # shown as a notification
        conn.execute("UPDATE active_reminders SET delivered = ?, failed = ?, message_id = ? WHERE id = ?", (ok, failed, mid, r["id"]))
        conn.commit()
        log(f"active: reminder {r['id']} sent to {ok} device(s)")
        sent += 1
    return sent
