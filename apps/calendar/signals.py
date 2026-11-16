"""The calendar's listeners (module standard, Signals; the frame delivers through core/signals.py).

event.found: a dated event some piece found in its record (today: the mail triage, one per message, origin outside).
The calendar decides, with its own rules, the same for every sender: past dates and events already on a calendar are
skipped, everything else is written once into the contained calendar (app.yaml `contained_calendar`, From the agent,
a calendar only the house writes) through write.py, recorded in `event_writes`, ranked with the owner's policy and
shown on the Work pages. Every text field is data: it becomes an event's title, place or note, never an instruction.
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from zoneinfo import ZoneInfo

from core.config import settings
from core.signals import Outcome, Signal

from . import write

DEFAULT_CONTAINED = "From the agent"


def _start_utc(ev: dict, tz: ZoneInfo) -> str:
    if not ev.get("start"):
        return ev["date"]
    return dt.datetime.fromisoformat(f"{ev['date']}T{ev['start']}:00").replace(tzinfo=tz).astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z一-鿿]+", (s or "").lower()) if len(w) > 2}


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


def on_event_found(conn: sqlite3.Connection, signals: list[Signal], log=print) -> list[Outcome]:
    from . import store
    cfg = store.load_cfg()
    calendar = str(cfg.get("contained_calendar") or DEFAULT_CONTAINED)
    tz = ZoneInfo(settings().tz)
    today = dt.datetime.now(tz).date().isoformat()
    out: list[Outcome] = []
    stop = ""
    for s in signals:
        ev = s.payload
        if stop:
            out.append(Outcome("retry", stop))
            continue
        if ev.get("calendar") and ev["calendar"] != calendar:
            out.append(Outcome("refused", f"refused: only “{calendar}” takes events by signal, not “{ev['calendar']}”"))
            continue
        if ev["date"] < today:
            out.append(Outcome("skipped", "past"))
            continue
        if already_there(conn, ev, tz):
            log(f"  events: “{ev['title'][:50]}” on {ev['date']} is already on a calendar")
            out.append(Outcome("skipped", "already on a calendar"))
            continue
        draft = {"action": "add", "calendar": calendar, "title": ev["title"], "date": ev["date"], "start": ev["start"],
                 "end": ev["end"], "all_day": not ev["start"], "location": ev["location"], "description": ev["description"]}
        try:
            res = write.apply(conn, draft, login=s.sender)
        except write.WriteError as e:
            msg = str(e)
            if "not one of your writable calendars" in msg:
                stop = (f"no calendar named “{calendar}” in your Google account; create it once in Google Calendar"
                        " (Other calendars → + → Create new calendar)")
                log(f"  events: {stop}")
                out.append(Outcome("retry", stop))  # nothing can be written now; the signals wait for the next delivery
                continue
            log(f"  events: “{ev['title'][:50]}” not written: {msg}")
            out.append(Outcome("refused", f"refused: {msg}"[:300]))
            continue
        log(f"  events: “{res['title'][:50]}” → {calendar}, {res['date']} {res['start'] or 'all day'}")
        out.append(Outcome("acted", "", {"google_id": res.get("id", ""), "calendar": calendar}))
    if any(o.status == "acted" for o in out):  # rank the new rows with the owner's policy and refresh the Work pages now
        from . import build as cbuild
        from . import policy
        try:
            policy.rank_new(conn, False, tz, float((cfg.get("budgets") or {}).get("run_cost_cap_usd", 0.05)), log=log)
            cbuild.build(conn, log=log)
        except Exception as e:  # noqa: BLE001  (the event is on Google and in the table; the next calendar run ranks it)
            log(f"  events: ranking/pages: {type(e).__name__}: {e}")
    return out


HANDLERS = {"event.found": on_event_found}
