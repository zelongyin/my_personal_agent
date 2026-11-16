"""Events announced in mail → the calendar, as the signal event.found (module standard, Signals; core/signals.py).

The triage (Reader, no tools) may attach one dated event to a message (triage.MailEvent). This module, plain code,
sends each such event once as `event.found`, origin outside, keyed by the message id, and the frame delivers it to the
calendar at once. The calendar decides with its own rules (past dates and events already on a calendar are skipped,
the rest go into its contained From the agent calendar, ledgered in event_writes and ranked) and writes the outcome on
the signal; this module copies that outcome into `mail_events`, the mailbox's record of what became of each message's
event. When the calendar cannot act now (the calendar does not exist yet) the signal waits and so does the message.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from core import signals

DEFAULT_CALENDAR = "From the agent"


def pending(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT m.item_id, m.event, m.from_addr, m.from_name, i.title AS subject, i.url FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.event IS NOT NULL AND m.item_id NOT IN (SELECT item_id FROM mail_events) ORDER BY m.item_id").fetchall()


def _record(conn: sqlite3.Connection, item_id: int, calendar: str, ev: dict, google_id: str = "", note: str | None = None) -> None:
    conn.execute("INSERT OR REPLACE INTO mail_events(item_id, calendar, google_id, event, note) VALUES (?,?,?,?,?)",
                 (item_id, calendar, google_id, json.dumps(ev, ensure_ascii=False), note))
    conn.commit()


def payload(r: sqlite3.Row, ev: dict, calendar: str) -> dict:
    who = r["from_name"] or r["from_addr"] or ""
    return {"title": str(ev.get("title") or "")[:200], "date": ev.get("date", ""), "start": ev.get("start", "") or "",
            "end": ev.get("end", "") or "", "location": str(ev.get("location") or "")[:300], "calendar": calendar,
            "description": f"From mail: {r['subject']}\n{who}"[:1000]}


def to_calendar(conn: sqlite3.Connection, cfg: dict, dry: bool, site_root: Path | None = None, log=print) -> tuple[int, list[str]]:
    """Send every pending mail event to the calendar and record what it did. Returns (events written, errors)."""
    if not cfg.get("events_from_mail", True):
        return 0, []
    calendar = str(cfg.get("events_calendar") or DEFAULT_CALENDAR)
    sent: list[tuple[sqlite3.Row, dict]] = []
    for r in pending(conn):
        try:
            ev = payload(r, json.loads(r["event"]), calendar)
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
