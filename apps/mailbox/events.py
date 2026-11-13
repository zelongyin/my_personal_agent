"""Events announced in mail → the owner's "From the agent" Google calendar (apps/mailbox/app.yaml: events_calendar).

The triage (Reader, no tools) may attach one dated event to a message (triage.MailEvent). This module, plain code, writes
each such event once through apps/calendar/write.py (the same path the owl's confirmed drafts take, recorded in
event_writes with by_login "mailbox"), then ranks it with the calendar policy and rebuilds the Work pages, so a seminar
mail at 10:00 is on the calendar by the half-hour run. Past dates and events already on any calendar (same title, same
start) are skipped. The calendar itself is the owner's to create, once, in Google Calendar: with only the events scope
the house may write into a calendar but not make one.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from apps.calendar import write
from core.config import settings

DEFAULT_CALENDAR = "From the agent"


def pending(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT m.item_id, m.event, m.from_addr, m.from_name, i.title AS subject, i.url FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.event IS NOT NULL AND m.item_id NOT IN (SELECT item_id FROM mail_events) ORDER BY m.item_id").fetchall()


def _start_utc(ev: dict, tz: ZoneInfo) -> str:
    if not ev.get("start"):
        return ev["date"]
    return dt.datetime.fromisoformat(f"{ev['date']}T{ev['start']}:00").replace(tzinfo=tz).astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z\u4e00-\u9fff]+", (s or "").lower()) if len(w) > 2}


def already_there(conn: sqlite3.Connection, ev: dict, tz: ZoneInfo) -> bool:
    """Already on a calendar: the same title at the same start (a reminder of an announced seminar), or a timed event
    at the same start whose title shares a word ("Group Meeting" on the LINQS calendar vs "LINQS group meeting: project
    overviews" from its mail). Two unrelated events at one time with no word in common are both kept."""
    start = _start_utc(ev, tz)
    rows = conn.execute("SELECT summary FROM events WHERE start_utc = ?", (start,)).fetchall()
    mine = _words(ev["title"])
    for r in rows:
        if (r["summary"] or "").strip().lower() == ev["title"].strip().lower():
            return True
        if ev.get("start") and mine & _words(r["summary"]):
            return True
    return False


def _record(conn: sqlite3.Connection, item_id: int, calendar: str, ev: dict, google_id: str = "", note: str | None = None) -> None:
    conn.execute("INSERT OR REPLACE INTO mail_events(item_id, calendar, google_id, event, note) VALUES (?,?,?,?,?)",
                 (item_id, calendar, google_id, json.dumps(ev, ensure_ascii=False), note))
    conn.commit()


def to_calendar(conn: sqlite3.Connection, cfg: dict, dry: bool, site_root: Path | None = None, log=print) -> tuple[int, list[str]]:
    """Write every pending mail event to the configured calendar. Returns (events written, errors)."""
    if not cfg.get("events_from_mail", True):
        return 0, []
    calendar = str(cfg.get("events_calendar") or DEFAULT_CALENDAR)
    tz = ZoneInfo(settings().tz)
    today = dt.datetime.now(tz).date()
    written, errors = 0, []
    for r in pending(conn):
        try:
            ev = json.loads(r["event"])
        except (TypeError, json.JSONDecodeError):
            _record(conn, r["item_id"], calendar, {}, note="unreadable")
            continue
        if ev.get("date", "") < today.isoformat():
            _record(conn, r["item_id"], calendar, ev, note="past")
            continue
        if already_there(conn, ev, tz):
            _record(conn, r["item_id"], calendar, ev, note="already on a calendar")
            log(f"  events: “{ev['title'][:50]}” on {ev['date']} is already on a calendar")
            continue
        who = r["from_name"] or r["from_addr"] or ""
        draft = {"action": "add", "calendar": calendar, "title": ev["title"], "date": ev["date"], "start": ev.get("start", ""),
                 "end": ev.get("end", ""), "all_day": not ev.get("start"), "location": ev.get("location", ""),
                 "description": f"From mail: {r['subject']}\n{who}"}
        if dry:
            _record(conn, r["item_id"], calendar, draft, note="dry run")
            written += 1
            continue
        try:
            out = write.apply(conn, draft, login="mailbox")
        except write.WriteError as e:
            msg = str(e)
            if "not one of your writable calendars" in msg:
                errors.append(f"events: no calendar named “{calendar}” in your Google account; create it once in Google Calendar (Other calendars → + → Create new calendar)")
                log(f"  events: {errors[-1]}")
                break  # nothing can be written this run; the events stay pending
            _record(conn, r["item_id"], calendar, draft, note=f"refused: {msg}"[:300])
            errors.append(f"events: {msg}")
            log(f"  events: “{ev['title'][:50]}” not written: {msg}")
            continue
        _record(conn, r["item_id"], calendar, draft, google_id=out.get("id", ""))
        written += 1
        log(f"  events: “{out['title'][:50]}” → {calendar}, {out['date']} {out['start'] or 'all day'}")
    if written and not dry:  # rank the new rows with the owner's calendar policy and refresh the Work pages now
        from apps.calendar import build as cbuild
        from apps.calendar import policy, store
        try:
            pol = policy.rank_new(conn, False, tz, float((store.load_cfg().get("budgets") or {}).get("run_cost_cap_usd", 0.05)), log=log)
            errors += [f"events: {e}" for e in pol.errors]
            cbuild.build(conn, site_root=site_root, log=log)
        except Exception as e:  # noqa: BLE001  (the event is on Google and in the table; the next calendar run ranks and shows it)
            errors.append(f"events: ranking/pages: {type(e).__name__}: {e}")
    return written, errors
