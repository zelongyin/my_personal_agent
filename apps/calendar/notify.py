"""The calendar's pushes to the owner's phone. For now one: every evening, tomorrow's earliest event.

The calendar runs every 15 minutes; the first run at or after app.yaml `evening_push` (local, "21:00") sends the notice and
records it in calendar_notices, so it goes once a day. Events the policy set aside (below low_threshold) do not count.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from zoneinfo import ZoneInfo

from core import schedules

from . import store


def tomorrow_first(conn: sqlite3.Connection, tz: ZoneInfo, day: dt.date, low_threshold: int) -> tuple[dict | None, int]:
    """(the earliest timed event of `day`, how many events `day` holds), skipping the policy's low ones."""
    rows = [r for r in store.listing(conn, day, day, tz) if r.get("priority") is None or r["priority"] >= low_threshold]
    timed = sorted((r for r in rows if not r["all_day"]), key=lambda r: r["start"])
    first = timed[0] if timed else (rows[0] if rows else None)
    return first, len(rows)


def evening_text(first: dict | None, n: int, day: dt.date) -> str:
    label = "Tomorrow"
    if first is None:
        return f"{label}: nothing on your calendar."
    when = "all day" if first["all_day"] else first["start"].strftime("%H:%M")
    cal = first["calendar"].split(" · ")[-1]
    s = f"{label} first: {when} {first['summary'] or '(untitled)'}"
    if first.get("location"):
        s += f" · {first['location']}"
    s += f" ({cal})"
    if n > 1:
        s += f", then {n - 1} more"
    return s


def evening_push(conn: sqlite3.Connection, cfg: dict, tz: ZoneInfo, now: dt.datetime | None = None, dry: bool = False, log=print) -> str | None:
    """Send tonight's notice if it is time and it has not gone yet. Returns the text sent, else None."""
    at = cfg.get("evening_push")
    if not at or not schedules.enabled("calendar-evening"):
        return None
    now = now or dt.datetime.now(tz)
    if now.time() < dt.time.fromisoformat(str(at)):
        return None
    today = now.date().isoformat()
    if conn.execute("SELECT 1 FROM calendar_notices WHERE day = ? AND kind = 'evening'", (today,)).fetchone():
        return None
    tomorrow = now.date() + dt.timedelta(days=1)
    first, n = tomorrow_first(conn, tz, tomorrow, int(cfg.get("low_threshold", 5)))
    text = evening_text(first, n, tomorrow)
    if dry:
        log(f"  evening push (dry): {text}")
    else:
        from core.notify import push

        ok, failed = push.send(conn, tomorrow.strftime("%A"), text, url="work-calendar.html", tag="calendar-evening", log=log)
        log(f"  evening push: {text!r} → {ok} delivered, {failed} failed")
    conn.execute("INSERT OR REPLACE INTO calendar_notices(day, kind, text) VALUES (?, 'evening', ?)", (today, text))
    conn.commit()
    return text
