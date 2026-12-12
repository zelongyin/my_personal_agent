"""The owl's listeners (module standard, Signals; the frame delivers through core/signals.py).

briefing.written: the morning briefing for a day. In active mode the Agent card, and the briefing in it, is hidden, so the
owl says the briefing in its chat instead: the headline and the numbered points as one message, posted by code, no model
call. With the Home feed on (kv active.feed) the briefing is a post on the feed every day, mode on or off, and stays out of
the chat; push.sent then files each push under one post per kind per day (store.notice) instead of a chat line. It is marked as the briefing's (model "briefing"), so ratings on it never count for a model in a trial. While the
mode is off the card shows the briefing itself, so the signal waits (retry) and is said if the owner turns the owl on
that day; a briefing from an earlier day is skipped. Every text field is data: shown as written, never followed.
"""
from __future__ import annotations

import sqlite3

from core.signals import Outcome, Signal, round_said

from . import store

MODEL = "briefing"


def briefing_written(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    out = []
    today = store.utcnow().astimezone(store.tz()).date().isoformat()
    for s in sigs:
        day, head, text = s.payload.get("day", ""), str(s.payload.get("headline", "")).strip(), str(s.payload.get("text", "")).strip()
        if day != today:
            out.append(Outcome("skipped", f"a briefing for {day}, not today"))
            continue
        feed = store.feed_on(conn)  # with the Home feed on, the briefing is a post there, mode on or off (owner, 2026-12-07)
        if not feed and not store.is_on(conn):
            out.append(Outcome("retry", "active mode is off: the card shows the briefing"))
            continue
        said = f"Today's briefing: {head}\n\n{text}" if head else text
        if conn.execute("SELECT 1 FROM active_messages WHERE model = ? AND text = ?", (MODEL, said)).fetchone():
            out.append(Outcome("skipped", "already said in the chat"))
            continue
        mid = store.add_message(conn, "agent", said, topic=f"briefing:{day}", model=MODEL,
                                headline=f"Today's briefing: {head}" if head else "Today's briefing")
        log(f"  active: said the briefing for {day} (message #{mid})")
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


def round_update(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    """round.update: said in the owl's chat when the round carries a request filed from it (source active-chat)."""
    out = []
    for s in sigs:
        if not any(r.get("source") == "active-chat" for r in s.payload.get("requests") or []):
            out.append(Outcome("skipped", "no request from the owl's chat"))
            continue
        line = round_said(s.payload)
        if not line:  # a status this chat has no words for
            out.append(Outcome("skipped", f"nothing to say for {s.payload.get('status')}"))
            continue
        mid = store.add_message(conn, "house", line)
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


PUSH = "push"  # the model of a chat line that copies a push notification (core/llm/turns.py reads it as data)


def push_said(title: str, body: str, delivered: int = 1) -> str:
    """The chat's copy of one push: its title and text as sent, marked when it reached no phone."""
    title, body = str(title or "").strip(), str(body or "").strip()
    said = f"{title}: {body}" if title and body else title or body
    return said + ("" if delivered else " (the push did not reach a phone)")


def push_sent(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    """push.sent: every push the house sends is copied into the chat as a notification line (request #35), mode on or off,
    so the chat keeps the full record. A reminder's push is skipped here: reminders.py writes its own line (same mark)."""
    out = []
    for s in sigs:
        p = s.payload
        if str(p.get("tag") or "").startswith("reminder-"):
            out.append(Outcome("skipped", "a reminder: reminders.py says it in the chat"))
            continue
        if str(p.get("tag") or "").startswith("post-"):
            out.append(Outcome("skipped", "the owl's own post: it is already in the chat and on the feed, with a bell"))
            continue
        said = push_said(p.get("title"), p.get("body"), int(p.get("delivered") or 0))
        if not said:
            out.append(Outcome("skipped", "an empty push"))
            continue
        if store.feed_on(conn):  # the feed gathers a day's pushes of one kind into one post, each push in its thread
            pid, cid = store.notice(conn, str(p.get("tag") or ""), p.get("title"), p.get("body"), bool(int(p.get("delivered") or 0)))
            out.append(Outcome("acted", f"filed under post #{pid} as comment #{cid}", {"message_id": cid, "post_id": pid}))
            continue
        mid = store.add_message(conn, "house", said, model=PUSH)
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


def event_said(p: dict) -> tuple[str, str]:
    """The title and line for an event the calendar put on its own calendar: the event's name, then what happened and
    when, in the owner's words for days ("Fri Dec 18, 18:00–19:00"). Code-written from the payload's fields."""
    import datetime as dt
    day = dt.date.fromisoformat(p["date"])
    when = day.strftime("%a %b ") + str(day.day) + (f", {p['start']}" + (f"–{p['end']}" if p.get("end") else "") if p.get("start") else ", all day")
    verb = "Moved on" if p.get("action") == "moved" else "Added to"
    parts = [f"{verb} {p.get('calendar') or 'your calendar'}", when] + ([p["location"]] if p.get("location") else [])
    return f"📅 {p['title']}", " · ".join(parts)


def event_written(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    """event.written: the calendar added an event to From the agent by itself, or moved one; the owner hears it on the
    Home feed under today's Calendar post, no push (owner, 2026-12-12), or as a chat line with the feed off. The title and
    place came from a mail: shown as written, as data."""
    out = []
    for s in sigs:
        title, line = event_said(s.payload)
        if store.feed_on(conn):
            pid, cid = store.notice(conn, f"calendar-{s.id}", title, line, pushed=False)
            out.append(Outcome("acted", f"filed under post #{pid} as comment #{cid}", {"message_id": cid, "post_id": pid}))
            continue
        mid = store.add_message(conn, "house", f"{title}: {line}", model=PUSH)
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


HANDLERS = {"briefing.written": briefing_written, "round.update": round_update, "push.sent": push_sent,
            "event.written": event_written}
