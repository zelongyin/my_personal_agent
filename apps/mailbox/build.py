"""Render the private Mailbox page: Priority, Inbox, Completed. Never built into the public site."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import settings
from core.web import build as web_build

from . import store

PAGES_DIR = Path(__file__).with_name("pages")
APP_YAML = Path(__file__).with_name("app.yaml")


def cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text()) or {}


def _local(ts: str | None, tz: ZoneInfo) -> str:
    if not ts:
        return ""
    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz)
    today = dt.datetime.now(tz).date()
    if t.date() == today:
        return t.strftime("%H:%M")
    if (today - t.date()).days < 7:
        return t.strftime("%a %H:%M")
    return t.strftime("%b %-d")


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> Path:
    s = settings()
    c = cfg()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    tz = ZoneInfo(s.tz)
    rows = store.mark_on_calendar(conn, store.listing(conn))
    thr = int(c.get("priority_threshold", 7))
    for r in rows:
        r["when"] = _local(r["published_at"], tz)
        r["done_when"] = _local(r["done_at"], tz)
        r["body"] = (r.get("body_text") or "")[:20000]
    open_rows = [r for r in rows if r["status"] == "open"]
    # messages the triage found a dated event in (today or later), with what became of it (apps/mailbox/events.py)
    outcome = {r["item_id"]: dict(r) for r in conn.execute("SELECT item_id, google_id, note FROM mail_events")}
    cal_name = str(c.get("events_calendar") or "From the agent")
    today = dt.datetime.now(tz).date().isoformat()
    events = []
    for r in rows:
        if not r.get("event"):
            continue
        try:
            ev = json.loads(r["event"])
        except (TypeError, json.JSONDecodeError):
            continue
        if ev.get("date", "") < today:
            continue
        o = outcome.get(r["item_id"])
        state = (f"waiting for the “{cal_name}” calendar" if o is None else f"on your “{cal_name}” calendar" if o["google_id"]
                 else "already on a calendar" if (o.get("note") or "").startswith("already") else "not written: " + (o.get("note") or ""))
        day = dt.date.fromisoformat(ev["date"])
        when = ("Today" if ev["date"] == today else day.strftime("%a %b %-d")) + (f" {ev['start']}" + (f"–{ev['end']}" if ev.get("end") else "") if ev.get("start") else ", all day")
        events.append({**r, "ev": ev, "ev_when": when, "ev_state": state, "ev_ok": bool(o and o["google_id"]),
                       "ev_day": "Today" if ev["date"] == today else day.strftime("%a %b %-d"), "ev_time": ev.get("start") or "all day",
                       "ev_on": bool(o and (o["google_id"] or (o.get("note") or "").startswith("already")))})
    events.sort(key=lambda m: (m["ev"]["date"], m["ev"].get("start") or ""))  # soonest first
    # the last triage that called the model: votes and notes older than it were in its examples (triage.examples)
    learned = conn.execute("SELECT started_at FROM runs WHERE app='mailbox' AND status='ok' AND cost_usd > 0 ORDER BY started_at DESC LIMIT 1").fetchone()
    ctx = {
        "learned_at": learned[0] if learned else "",
        "events": events,
        "priority": [r for r in open_rows if (r["priority"] or 0) >= thr],
        "inbox": [r for r in open_rows if (r["priority"] or 0) < thr],
        "done": [r for r in rows if r["status"] == "done"],
        "untriaged": sum(1 for r in open_rows if r["priority"] is None),
        "threshold": thr, "public": False, "tab": "work", "sub": "mail", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"), "built_at": dt.datetime.now(tz).strftime("%H:%M"),
        "last_run": (lambda r: dict(r) if r else None)(conn.execute("SELECT * FROM runs WHERE app='mailbox' ORDER BY started_at DESC LIMIT 1").fetchone()),
        "account": s.notify.model_dump().get("email_to", ""),
    }
    bodies(priv / "mailbody", rows)
    return web_build.write(priv / "mailbox.html", e.get_template("mailbox.html").render(**ctx))


def bodies(folder: Path, rows: list[dict]) -> int:
    """Each message's text in its own small file (mailbody/<item_id>.txt, private site), fetched when the owner opens
    it. The page used to carry all of them inline, about 1.4 of its 1.9 MB. Files of messages no longer listed are removed.
    Returns how many were written or changed."""
    folder.mkdir(parents=True, exist_ok=True)
    keep, n = set(), 0
    for r in rows:
        f = folder / f"{int(r['item_id'])}.txt"
        keep.add(f.name)
        text = r.get("body") or "(no text in this message)"
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
            n += 1
    for f in folder.glob("*.txt"):
        if f.name not in keep:
            f.unlink()
    return n
