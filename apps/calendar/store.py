"""Events cache (table `events`) and the furniture's config. The cache holds only the fetched window; each run brings a
calendar's rows up to date in place, so an event keeps its number and a deleted one disappears with the next sync."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import settings

from .ical import UTC, Event

APP_YAML = Path(__file__).with_name("app.yaml")


def load_cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text(encoding="utf-8")) or {}


def wanted(cfg: dict, name: str) -> bool:
    inc = cfg.get("calendars", "all")
    if name in (cfg.get("exclude") or []):
        return False
    return inc in (None, "all", "*") or name in inc


def _iso(v: dt.datetime | dt.date | None) -> str | None:
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return v.isoformat()


def replace(conn: sqlite3.Connection, calendar: str, evs: list[Event], hrefs: dict[str, tuple[str, str]] | None = None) -> int:
    """Bring a calendar's cached rows to `evs`. Returns the number stored. Each event keeps its row, and so its id, from
    one sync to the next (calendar, uid, occurrence), so a card or a chat that names an event by its number still finds
    it: a sync used to renumber every event, and the owner's Save change then found nothing (2026-12-04). Rows no longer
    in `evs` go. The policy's priority and reason stay on the row; a new occurrence of a ranked uid starts with its rank."""
    ranked = {r["uid"]: (r["priority"], r["reason"]) for r in conn.execute(
        "SELECT uid, priority, reason FROM events WHERE calendar = ? AND priority IS NOT NULL", (calendar,))}
    stamp = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")  # this sync's mark on every row it keeps
    n = 0
    for ev in evs:
        href, etag = (hrefs or {}).get(ev.uid, ("", ""))
        prio, reason = ranked.get(ev.uid, (None, None))
        conn.execute(
            "INSERT INTO events(calendar, uid, recurrence_id, summary, location, description, url, status, all_day, start_utc, end_utc, href, etag, priority, reason, fetched_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(calendar, uid, recurrence_id) DO UPDATE SET summary = excluded.summary,"
            " location = excluded.location, description = excluded.description, url = excluded.url, status = excluded.status,"
            " all_day = excluded.all_day, start_utc = excluded.start_utc, end_utc = excluded.end_utc, href = excluded.href,"
            " etag = excluded.etag, fetched_at = excluded.fetched_at",
            (calendar, ev.uid, ev.recurrence_id, ev.summary[:500], ev.location[:500], ev.description[:4000], ev.url[:1000], ev.status,
             int(ev.all_day), _iso(ev.start), _iso(ev.end), href, etag, prio, reason, stamp))
        n += 1
    conn.execute("DELETE FROM events WHERE calendar = ? AND fetched_at != ?", (calendar, stamp))
    conn.commit()
    return n


OWNER_MADE_FLOOR = 7  # the least priority an event the owner made or changed can have (above the set-aside threshold)


OWN_KEY = "calendar.own"  # kv: JSON list of the owner's own calendars, as named in `events`, written by each clean sync


def mail_calendar() -> str:
    """The calendar the mail pipeline fills (apps/mailbox events_calendar), named as the sync names it."""
    try:
        from apps.mailbox import build as mbuild
        return "Google · " + str(mbuild.cfg().get("events_calendar") or "From the agent")
    except Exception:  # noqa: BLE001
        return "Google · From the agent"


def set_own(conn: sqlite3.Connection, names: list[str]) -> None:
    import json

    from core import db
    # the primary calendar, plus the mail pipeline's: its events were already chosen when it made them, so they are not
    # filtered again for display (owner, 2026-11-14). Shared calendars (Plassys, QUAC, Family) are still ranked.
    db.kv_set(conn, OWN_KEY, json.dumps(sorted(set(names) | {mail_calendar()})))


def own_calendars(conn: sqlite3.Connection) -> set[str]:
    """The owner's own calendar (Google's primary, where the owl writes by default): everything on it is the owner's
    doing, so the policy never sets it aside; so is the mail pipeline's From the agent, filtered when it was made.
    Shared calendars (Plassys, QUAC, Family) and subscribed ones are still ranked."""
    import json

    from core import db
    try:
        return set(json.loads(db.kv_get(conn, OWN_KEY) or "[]"))
    except (sqlite3.OperationalError, ValueError):
        return set()


def owner_made(conn: sqlite3.Connection) -> set[str]:
    """Google ids of events the owner added or changed by confirming a draft (event_writes with their login; the mailbox's own adds, by_login "mailbox", still go through the policy)."""
    try:
        return {r[0] for r in conn.execute("SELECT google_id FROM event_writes WHERE by_login IS NOT NULL AND by_login <> 'mailbox' AND action IN ('add','edit') AND google_id <> ''")}
    except sqlite3.OperationalError:  # an old database without event_writes
        return set()


def listing(conn: sqlite3.Connection, day_from: dt.date, day_to: dt.date, tz: ZoneInfo | None = None) -> list[dict]:
    """Events touching the local days [day_from, day_to], with local start/end and a `day` key per occurrence day."""
    tz = tz or ZoneInfo(settings().tz)
    lo = dt.datetime.combine(day_from, dt.time.min, tz).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = dt.datetime.combine(day_to + dt.timedelta(days=1), dt.time.min, tz).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute("SELECT * FROM events WHERE (all_day = 0 AND start_utc < ? AND coalesce(end_utc, start_utc) >= ?)"
                        " OR (all_day = 1 AND start_utc <= ? AND coalesce(end_utc, start_utc) > ?) ORDER BY all_day DESC, start_utc",
                        (hi, lo, day_to.isoformat(), day_from.isoformat())).fetchall()
    mine, own = owner_made(conn), own_calendars(conn)
    out = []
    for r in rows:
        d = dict(r)
        if d["calendar"] in own or (d.get("href") and d["href"] in mine):  # the owner's own: never set aside, whatever the policy scored
            d["mine"] = True
            if d.get("priority") is not None:
                d["priority"] = max(d["priority"], OWNER_MADE_FLOOR)
        if d["all_day"]:
            d["start"] = dt.date.fromisoformat(d["start_utc"])
            d["end"] = dt.date.fromisoformat(d["end_utc"]) if d["end_utc"] else d["start"] + dt.timedelta(days=1)
            d["days"] = [d["start"] + dt.timedelta(days=i) for i in range((d["end"] - d["start"]).days)]
        else:
            d["start"] = dt.datetime.strptime(d["start_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).astimezone(tz)
            d["end"] = dt.datetime.strptime(d["end_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).astimezone(tz) if d["end_utc"] else d["start"]
            last = (d["end"] - dt.timedelta(seconds=1)).date() if d["end"] > d["start"] else d["start"].date()
            d["days"] = [d["start"].date() + dt.timedelta(days=i) for i in range((last - d["start"].date()).days + 1)]
        out.append(d)
    return out


def calendars_seen(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT calendar FROM events ORDER BY calendar")]
