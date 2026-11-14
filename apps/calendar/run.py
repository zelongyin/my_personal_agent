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

from core import db, schedules
from core.config import ROOT, scrub, secret, settings

from . import ical, notify, policy, store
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


def make_clients(cfg: dict, dry: bool, tz: ZoneInfo) -> list:
    """One client per configured account (apps/calendar/app.yaml: accounts). Accounts whose secrets are missing are skipped."""
    if CLIENT is not None:
        return [CLIENT]
    if dry:
        return [FixtureClient(tz)]
    out = []
    for acc in cfg.get("accounts") or [{"kind": "icloud"}]:
        kind = acc.get("kind")
        if kind == "icloud" and secret("APPLE_ID") and secret("APPLE_APP_PASSWORD"):
            c = Client(secret("APPLE_ID"), secret("APPLE_APP_PASSWORD"))
            c.label = acc.get("label", "iCloud")
            out.append(c)
        elif kind == "google" and secret("GMAIL_REFRESH_TOKEN"):
            from .google import Client as Google
            g = Google(secret("GMAIL_CLIENT_ID"), secret("GMAIL_CLIENT_SECRET"), secret("GMAIL_REFRESH_TOKEN"))
            g.label = acc.get("label", "Google")
            out.append(g)
        elif kind == "feed" and secret(acc.get("url_env", "")):
            from .feed import Client as Feed
            out.append(Feed(acc.get("label", "Feed"), secret(acc["url_env"])))
    return out


def _events(client, cal: Calendar, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> tuple[list[ical.Event], dict]:
    if hasattr(client, "events_parsed"):
        evs = client.events_parsed(cal, start, end, tz)
        return evs, {e.uid: (e.extra.get("href", ""), e.extra.get("etag", "")) for e in evs}
    evs, hrefs = [], {}
    for href, etag, text in client.events(cal, start, end):
        for ev in ical.events(text, tz):
            evs.append(ev)
            hrefs[ev.uid] = (href, etag)
    return evs, hrefs


def sync(conn: sqlite3.Connection, clients: list, cfg: dict, tz: ZoneInfo, log=log) -> tuple[int, list[str], int]:
    """Fetch the window for every wanted event calendar of every account and replace its cache. Returns (events, errors, calendars synced)."""
    today = dt.datetime.now(tz).date()
    start = dt.datetime.combine(today - dt.timedelta(days=int(cfg.get("days_back", 1))), dt.time.min, tz)
    end = dt.datetime.combine(today + dt.timedelta(days=int(cfg.get("days_ahead", 14)) + 1), dt.time.min, tz)
    n, errors, seen, own = 0, [], [], []
    many = len(clients) > 1
    for client in clients:
        label = getattr(client, "label", "")
        try:
            cals = [c for c in client.calendars() if c.has_events and store.wanted(cfg, c.name)]
        except Exception as e:  # noqa: BLE001  (one account down, httpx errors included, never spoils the others' sync and ranking)
            errors.append(f"{label}: {scrub(f'{type(e).__name__}: {e}' if not isinstance(e, CalDAVError) else str(e))}")
            log(f"  {label}: FAILED {errors[-1]}")
            continue
        for cal in cals:
            name = f"{label} · {cal.name}" if many and label and cal.name != label else cal.name
            try:
                evs, hrefs = _events(client, cal, start, end, tz)
                k = store.replace(conn, name, evs, hrefs)
                n += k
                seen.append(name)
                if getattr(cal, "own", False):
                    own.append(name)
                log(f"  {name}: {k} events in the window")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{name}: {scrub(f'{type(e).__name__}: {e}' if not isinstance(e, CalDAVError) else str(e))}")
                log(f"  {name}: FAILED {errors[-1]}")
    if not seen and not errors:
        errors.append("no event calendars matched apps/calendar/app.yaml: accounts/calendars/exclude")
    if seen and not errors:
        store.set_own(conn, own)
    if seen and not errors:  # a renamed or removed calendar leaves rows behind; drop them, but only after a clean run
        gone = [c for c in store.calendars_seen(conn) if c not in seen]
        for c in gone:
            conn.execute("DELETE FROM events WHERE calendar = ?", (c,))
        if gone:
            conn.commit()
            log(f"  dropped cached rows of {len(gone)} calendar(s) no longer read: {', '.join(gone)}")
    return n, errors, len(seen)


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
    if not args.dry and not schedules.enabled("calendar"):
        log("calendar: paused in Settings; nothing run")
        return 0
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, ?)", (APP, "dry" if args.dry else "daily"))
    conn.commit()
    run_id = cur.lastrowid
    log(f"calendar run {run_id}{' (dry)' if args.dry else ''}")
    status, err = "ok", None
    try:
        clients = make_clients(cfg, args.dry, tz)
        if not clients:
            raise RuntimeError("no calendar account is configured: APPLE_ID/APPLE_APP_PASSWORD, GMAIL_REFRESH_TOKEN or a feed URL in .env")
        try:
            n, errors, synced = sync(conn, clients, cfg, tz, log=log)
        finally:
            for c in clients:
                c.close()
        pol = policy.rank_new(conn, args.dry, tz, float((cfg.get("budgets") or {}).get("run_cost_cap_usd", 0.05)), log=log)
        errors += [scrub(e) for e in pol.errors]
        if errors:
            status, err = ("failed" if synced == 0 else "partial"), "; ".join(errors)
        conn.execute("UPDATE runs SET finished_at = strftime('%Y-%m-%dT%H:%M:%fZ','now'), status = ?, n_items = ?, n_new = ?, tokens_in = ?,"
                     " tokens_out = ?, cost_usd = ?, error = ? WHERE id = ?",
                     (status, n, len(pol.rows), pol.tokens_in, pol.tokens_out, pol.cost_usd, err, run_id))
        conn.commit()
        build(conn, site_root=site_root, log=log)
        try:
            notify.evening_push(conn, cfg, tz, dry=args.dry, log=log)
        except Exception as e:  # noqa: BLE001  (a push problem never fails the sync)
            log(f"  evening push FAILED: {scrub(f'{type(e).__name__}: {e}')}")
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
