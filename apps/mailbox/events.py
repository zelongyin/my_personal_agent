"""Events announced in mail → the calendar, as the signal event.found (module standard, Signals; core/signals.py).

The triage (Reader, no tools) may attach one dated event to a message (triage.MailEvent). This module, plain code,
sends each such event once as `event.found`, origin outside, keyed by the message id, and the frame delivers it to the
calendar at once. The calendar decides with its own rules (past dates and events already on a calendar are skipped,
the rest go into its contained From the agent calendar, ledgered in event_writes and ranked) and writes the outcome on
the signal; this module copies that outcome into `mail_events`, the mailbox's record of what became of each message's
event. When the calendar cannot act now (the calendar does not exist yet) the signal waits and so does the message.
A time the mail gives in another zone (triage's `tz`) is turned into the owner's own before it is sent (`localize`).
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core import signals
from core.config import settings

DEFAULT_CALENDAR = "From the agent"


def pending(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT m.item_id, m.event, m.from_addr, m.from_name, i.title AS subject, i.url FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.event IS NOT NULL AND m.item_id NOT IN (SELECT item_id FROM mail_events) ORDER BY m.item_id").fetchall()


def _record(conn: sqlite3.Connection, item_id: int, calendar: str, ev: dict, google_id: str = "", note: str | None = None) -> None:
    conn.execute("INSERT OR REPLACE INTO mail_events(item_id, calendar, google_id, event, note) VALUES (?,?,?,?,?)",
                 (item_id, calendar, google_id, json.dumps(ev, ensure_ascii=False), note))
    conn.commit()


def localize(ev: dict, tz: ZoneInfo) -> dict:
    """An event the mail timed in another zone, in the owner's own: a flight out of JFK at 21:35 New York time is 18:35
    in California, so the calendar finds the owner's own copy at that time instead of adding one at 21:35 (DL1732,
    2026-11-28). The times as written stay in the event's note. Without a zone, or in the owner's, it is unchanged."""
    z = str(ev.get("tz") or "")
    if not z or not ev.get("start") or z == getattr(tz, "key", ""):
        return ev
    try:
        src = ZoneInfo(z)
        start = dt.datetime.fromisoformat(f"{ev['date']}T{ev['start']}").replace(tzinfo=src)
    except (ValueError, KeyError):
        return ev
    here = start.astimezone(tz)
    out = {**ev, "date": here.date().isoformat(), "start": here.strftime("%H:%M"), "end": "",
           "given": f"{ev['start']}" + (f"–{ev['end']}" if ev.get("end") else "") + f" {z.split('/')[-1].replace('_', ' ')} time"}
    if ev.get("end"):
        try:
            end = dt.datetime.fromisoformat(f"{ev['date']}T{ev['end']}").replace(tzinfo=src)
        except ValueError:
            return out
        if end <= start:  # past midnight where it was given
            end += dt.timedelta(days=1)
        e = end.astimezone(tz)
        out["end"] = e.strftime("%H:%M") if e.date() == here.date() else "23:59"
    return out


def payload(r: sqlite3.Row, ev: dict, calendar: str) -> dict:
    who = r["from_name"] or r["from_addr"] or ""
    given = f"\nTime as written: {ev['given']}" if ev.get("given") else ""
    return {"title": str(ev.get("title") or "")[:200], "date": ev.get("date", ""), "start": ev.get("start", "") or "",
            "end": ev.get("end", "") or "", "location": str(ev.get("location") or "")[:300], "calendar": calendar,
            "description": f"From mail: {r['subject']}\n{who}{given}"[:1000]}


def to_calendar(conn: sqlite3.Connection, cfg: dict, dry: bool, site_root: Path | None = None, log=print) -> tuple[int, list[str]]:
    """Send every pending mail event to the calendar and record what it did. Returns (events written, errors)."""
    if not cfg.get("events_from_mail", True):
        return 0, []
    calendar = str(cfg.get("events_calendar") or DEFAULT_CALENDAR)
    sent: list[tuple[sqlite3.Row, dict]] = []
    tz = ZoneInfo(settings().tz)
    for r in pending(conn):
        try:
            ev = payload(r, localize(json.loads(r["event"]), tz), calendar)
            signals.KINDS["event.found"].model_validate(ev)
        except (TypeError, ValueError):
            _record(conn, r["item_id"], calendar, {}, note="unreadable")
            continue
        if dry:  # a dry run never sends: the calendar would act
            _record(conn, r["item_id"], calendar, ev, note="dry run")
            continue
        signals.send(conn, "event.found", ev, sender="mailbox", origin="outside", record=f"mail:{r['item_id']}",
                     key=str(r["item_id"]))
        sent.append((r, ev))
    if not sent:
        return (0, [])
    done = signals.deliver(conn, kinds=["event.found"], log=log)
    written, errors = 0, [f"events: {w}" for w in done.waiting]
    for r, ev in sent:
        outs = signals.outcome(conn, "event.found", "mailbox", str(r["item_id"]))
        if not outs:
            continue  # still waiting (no calendar yet, or the arrow is off): the message stays pending
        o = outs[0]
        data = json.loads(o["data"]) if o["data"] else {}
        if o["status"] == "acted":
            written += 1
        elif o["status"] in ("refused", "invalid"):
            errors.append(f"events: {o['note']}")
        _record(conn, r["item_id"], data.get("calendar", calendar), ev, google_id=data.get("google_id", ""),
                note=o["note"] or None)
    return written, errors
