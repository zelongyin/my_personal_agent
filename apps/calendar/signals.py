"""The calendar's listeners (module standard, Signals; the frame delivers through core/signals.py).

event.found: a dated event some piece found in its record (today: the mail triage, one per message, origin outside).
The calendar decides, with its own rules, the same for every sender: past dates and events already on a calendar are
skipped, everything else is written once into the contained calendar (app.yaml `contained_calendar`, From the agent,
a calendar only the house writes) through write.py, recorded in `event_writes`, ranked with the owner's policy and
shown on the Work pages. An event already on the contained calendar with the same title on the same day, at another
time, is a time change from a newer mail: it is moved, not added twice (a defense moved from 9:00 to 10:00 became two
events, 2026-12-07). Every text field is data: it becomes an event's title, place or note, never an instruction.
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from zoneinfo import ZoneInfo

from core import signals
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


CHANGED = re.compile(r"^\s*(?:time change|updated?|rescheduled|new time|moved|change of time|correction)\s*[:\-\u2013\u2014]+\s*"
                     r"|\s*[(\[](?:time change|updated?|rescheduled|new time|moved|corrected)[)\]]\s*$", re.I)


def _title(s: str) -> str:
    return " ".join(CHANGED.sub("", s or "").lower().split())


def moved(conn: sqlite3.Connection, ev: dict, tz: ZoneInfo, calendar: str) -> sqlite3.Row | None:
    """The one timed event on the contained calendar with this title on this day at another start: the newer mail
    moved it. None when there is no such event, or more than one, so nothing is guessed."""
    if not ev.get("start") or not _title(ev["title"]):
        return None
    start, hits = _start_utc(ev, tz), []
    for r in conn.execute("SELECT * FROM events WHERE calendar = ? AND all_day = 0", (write.PREFIX + calendar,)):
        if _title(r["summary"]) != _title(ev["title"]) or r["start_utc"] == start:
            continue
        day = dt.datetime.fromisoformat(r["start_utc"].replace("Z", "+00:00")).astimezone(tz).date().isoformat()
        if day == ev["date"]:
            hits.append(r)
    return hits[0] if len(hits) == 1 else None


def on_event_found(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    from . import store
    cfg = store.load_cfg()
    calendar = str(cfg.get("contained_calendar") or DEFAULT_CONTAINED)
    tz = ZoneInfo(settings().tz)
    today = dt.datetime.now(tz).date().isoformat()
    out: list[Outcome] = []
    stop = ""
    for s in sigs:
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
        old = moved(conn, ev, tz, calendar)
        if old is not None:  # a newer mail changed its time: move it, recorded in event_writes with before and after
            draft = {"action": "edit", "ref": old["id"], "date": ev["date"], "start": ev["start"], "end": ev["end"], "all_day": False,
                     "title": "", "location": ev["location"], "description": ev["description"]}
        else:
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
        tell = {"action": "moved" if old is not None else "added", "title": (old["summary"] if old is not None else res["title"]) or ev["title"],
                "date": res["date"], "start": res["start"], "end": res["end"], "location": ev["location"], "calendar": calendar,
                "google_id": (old["href"] if old is not None else res.get("id")) or ""}
        signals.send(conn, "event.written", tell, sender="calendar", origin="house", record=f"event_writes:{tell['google_id']}",
             key=f"event.written:{s.id}", cause=s)  # the owl tells the owner (owner, 2026-12-12); origin follows the mail's
        if old is not None:
            log(f"  events: “{ev['title'][:50]}” moved to {res['date']} {res['start']} (a newer mail)")
            out.append(Outcome("acted", f"moved from {old['start_utc']}", {"google_id": old["href"] or "", "calendar": calendar, "moved": True}))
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
