"""Calendar sync: CalDAV (iCloud) → events table → the Work page. No LLM, read-only.

    python -m apps.calendar.run          # scheduled (calendar.timer, every 15 minutes)
    python -m apps.calendar.run --dry    # a fixture instead of the account, built into data/site-dry
"""
from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from core import db
from core.config import ROOT, scrub, secret, settings

from . import ical, store
from .build import build
from .caldav import CalDAVError, Calendar, Client

APP = "calendar"
FIXTURE = Path(__file__).with_name("tests") / "fixtures" / "sample.ics"
CLIENT = None  # tests inject a client here


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


class FixtureClient:
    """--dry: one calendar from tests/fixtures/sample.ics, dated relative to today."""

    def __init__(self, tz: ZoneInfo):
        self.tz = tz

    def calendars(self) -> list[Calendar]:
        return [Calendar("Sample", "fixture:/sample/", ["VEVENT"]), Calendar("Reminders", "fixture:/todo/", ["VTODO"])]

    def events(self, cal: Calendar, start: dt.datetime, end: dt.datetime) -> list[tuple[str, str, str]]:
        today = dt.datetime.now(self.tz).date()
        text = FIXTURE.read_text(encoding="utf-8")
        for k, delta in (("{TODAY}", 0), ("{TOMORROW}", 1), ("{NEXTWEEK}", 7)):
            text = text.replace(k, (today + dt.timedelta(days=delta)).strftime("%Y%m%d"))
        return [("fixture:/sample/1.ics", '"1"', text)]

    def close(self) -> None:
        pass


def sync(conn: sqlite3.Connection, client, cfg: dict, tz: ZoneInfo, log=log) -> tuple[int, list[str]]:
    """Fetch the window for every wanted event calendar and replace its cache. Returns (events stored, errors)."""
    today = dt.datetime.now(tz).date()
    start = dt.datetime.combine(today - dt.timedelta(days=int(cfg.get("days_back", 1))), dt.time.min, tz)
    end = dt.datetime.combine(today + dt.timedelta(days=int(cfg.get("days_ahead", 14)) + 1), dt.time.min, tz)
    n, errors = 0, []
    cals = [c for c in client.calendars() if c.has_events and store.wanted(cfg, c.name)]
    if not cals:
        errors.append("no event calendars matched apps/calendar/app.yaml: calendars/exclude")
    for cal in cals:
        try:
            objs = client.events(cal, start, end)
            evs, hrefs = [], {}
            for href, etag, text in objs:
                for ev in ical.events(text, tz):
                    evs.append(ev)
                    hrefs[ev.uid] = (href, etag)
            k = store.replace(conn, cal.name, evs, hrefs)
            n += k
            log(f"  {cal.name}: {k} events in the window")
        except (CalDAVError, OSError, ValueError) as e:
            errors.append(f"{cal.name}: {scrub(str(e))}")
            log(f"  {cal.name}: FAILED {scrub(str(e))}")
    return n, errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="fixture calendar, site-dry")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    s = settings()
    tz = ZoneInfo(s.tz)
    conn = db.connect(args.db or (Path(s.paths.db).with_name("pa-dry.sqlite") if args.dry and not args.db else None))
    db.init(conn)
    cfg = store.load_cfg()
    site_root = Path(args.site) if args.site else (ROOT / "data" / "site-dry" if args.dry else None)
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, ?)", (APP, "dry" if args.dry else "daily"))
    conn.commit()
    run_id = cur.lastrowid
    log(f"calendar run {run_id}{' (dry)' if args.dry else ''}")
    status, err = "ok", None
    try:
        if CLIENT is not None:
            client = CLIENT
        elif args.dry:
            client = FixtureClient(tz)
        else:
            client = Client(secret("APPLE_ID", required=True), secret("APPLE_APP_PASSWORD", required=True))
        try:
            n, errors = sync(conn, client, cfg, tz, log=log)
        finally:
            client.close()
        if errors:
            status, err = ("failed" if n == 0 else "partial"), "; ".join(errors)
        conn.execute("UPDATE runs SET finished_at = strftime('%Y-%m-%dT%H:%M:%fZ','now'), status = ?, n_items = ?, error = ? WHERE id = ?",
                     (status, n, err, run_id))
        conn.commit()
        build(conn, site_root=site_root, log=log)
        log(f"calendar run {run_id} {status}: {n} events" + (f" ({err})" if err else ""))
        return 0 if status == "ok" else 1
    except Exception as e:  # noqa: BLE001  (a run must record its failure)
        err = scrub(f"{type(e).__name__}: {e}")
        conn.execute("UPDATE runs SET finished_at = strftime('%Y-%m-%dT%H:%M:%fZ','now'), status = 'failed', error = ? WHERE id = ?", (err, run_id))
        conn.commit()
        log(f"calendar run {run_id} FAILED: {err}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
