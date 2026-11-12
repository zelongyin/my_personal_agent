"""Render the private Mailbox page: Priority, Inbox, Completed. Never built into the public site."""
from __future__ import annotations

import datetime as dt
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
    rows = store.listing(conn)
    thr = int(c.get("priority_threshold", 7))
    for r in rows:
        r["when"] = _local(r["published_at"], tz)
        r["done_when"] = _local(r["done_at"], tz)
        r["body"] = (r.get("body_text") or "")[:20000]
    open_rows = [r for r in rows if r["status"] == "open"]
    ctx = {
        "priority": [r for r in open_rows if (r["priority"] or 0) >= thr],
        "inbox": [r for r in open_rows if (r["priority"] or 0) < thr],
        "done": [r for r in rows if r["status"] == "done"],
        "untriaged": sum(1 for r in open_rows if r["priority"] is None),
        "threshold": thr, "public": False, "tab": "work", "sub": "mail", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"), "built_at": dt.datetime.now(tz).strftime("%H:%M"),
        "last_run": (lambda r: dict(r) if r else None)(conn.execute("SELECT * FROM runs WHERE app='mailbox' ORDER BY started_at DESC LIMIT 1").fetchone()),
        "account": s.notify.model_dump().get("email_to", ""),
    }
    return web_build.write(priv / "mailbox.html", e.get_template("mailbox.html").render(**ctx))
