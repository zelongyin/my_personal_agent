"""Render the private Work page: the calendar for today and the days ahead (apps/calendar). Private only."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import policy as policy_module
from . import store

PAGES_DIR = Path(__file__).with_name("pages")


def days(conn: sqlite3.Connection, tz: ZoneInfo, ahead: int, now: dt.datetime | None = None, low_threshold: int | None = None) -> list[dict]:
    """[{day, label, date, events:[...]}] for today and the next `ahead` days; timed events carry `past` when over.
    With `low_threshold`, events ranked below it by the policy are left out (they go to the folded list, see `low`)."""
    now = now or dt.datetime.now(tz)
    today = now.date()
    rows = store.listing(conn, today, today + dt.timedelta(days=ahead), tz)
    out = []
    for i in range(ahead + 1):
        d = today + dt.timedelta(days=i)
        evs = []
        for r in rows:
            if d not in r["days"]:
                continue
            if low_threshold is not None and r.get("priority") is not None and r["priority"] < low_threshold:
                continue
            e = dict(r)
            if r["all_day"]:
                e["when"] = "all day" if len(r["days"]) == 1 else f"all day, day {r['days'].index(d) + 1} of {len(r['days'])}"
                e["past"] = d < today
            else:
                starts_today, ends_today = r["start"].date() == d, (r["end"] - dt.timedelta(seconds=1)).date() == d
                a = r["start"].strftime("%H:%M") if starts_today else "…"
                b = r["end"].strftime("%H:%M") if ends_today and r["end"] > r["start"] else ("…" if not ends_today else "")
                e["when"] = f"{a}–{b}" if b else a
                e["past"] = r["end"] <= now if r["end"] > r["start"] else r["start"] <= now
                e["now"] = r["start"] <= now < r["end"]
            evs.append(e)
        label = "Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%A")
        out.append({"day": d.isoformat(), "label": label, "date": d.strftime("%a %b %-d"), "events": evs})
    return out


def low(conn: sqlite3.Connection, tz: ZoneInfo, ahead: int, threshold: int, now: dt.datetime | None = None) -> list[dict]:
    """Events the policy set aside (priority below `threshold`), one entry per occurrence, in date order."""
    now = now or dt.datetime.now(tz)
    today = now.date()
    out = []
    for r in store.listing(conn, today, today + dt.timedelta(days=ahead), tz):
        if r.get("priority") is None or r["priority"] >= threshold:
            continue
        d = r["days"][0] if r["days"][0] >= today else today
        when = "all day" if r["all_day"] else r["start"].strftime("%H:%M")
        out.append({**r, "day": d, "date": ("Today" if d == today else "Tomorrow" if d == today + dt.timedelta(days=1) else d.strftime("%a %b %-d")), "when": when})
    return out


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    cfg = store.load_cfg()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    tz = ZoneInfo(s.tz)
    now = dt.datetime.now(tz)
    ahead = int(cfg.get("days_ahead", 14))
    last_run = conn.execute("SELECT * FROM runs WHERE app='calendar' ORDER BY started_at DESC LIMIT 1").fetchone()
    thr = int(cfg.get("low_threshold", 5))
    ds = days(conn, tz, ahead, now, thr)
    aside = low(conn, tz, ahead, thr, now)
    ctx = {
        "days": ds, "n_events": sum(len(d["events"]) for d in ds), "calendars": store.calendars_seen(conn), "ahead": ahead,
        "low": aside, "threshold": thr, "policy": bool(policy_module.policy_text()),
        "public": False, "tab": "work", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M"),
        "last_run": dict(last_run) if last_run else None, "configured": bool(s.paths) and True,
    }
    out = [web_build.write(priv / "work.html", e.get_template("work.html").render(**ctx))]
    log(f"  calendar: {ctx['n_events']} events over {ahead + 1} days from {len(ctx['calendars'])} calendars, {len(aside)} set aside by the policy")
    return out
