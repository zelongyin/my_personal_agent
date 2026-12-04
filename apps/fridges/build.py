"""Render the private Fridges page from the last snapshot. Never built into the public site.

The snapshot is written by `apps.fridges.run` on its timer, so a site build does no network work: this only
reads `data/fridges.json`. A build before the first run shows an empty page rather than failing.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import fleet

PAGES_DIR = Path(__file__).with_name("pages")
STATIC_DIR = Path(__file__).with_name("static")
ASSETS = ("fridges.css",)


def snapshot(path: Path | None = None) -> dict:
    path = path or fleet.SNAPSHOT
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print,
          snap_path: Path | None = None) -> list[Path]:
    s = settings()
    c = fleet.cfg()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    tz = ZoneInfo(s.tz)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    e.filters["agetext"] = fleet.age_text
    snap = snapshot(snap_path)
    raw = snap.get("fleet") or {}
    rows = fleet.shape(raw, stale_minutes=int(c.get("stale_minutes", 20))) if raw else []
    now = dt.datetime.now(tz)
    ctx = {"rows": rows, "sum": fleet.summary(rows), "base_url": str(c.get("base_url", "")).rstrip("/"),
           "taken": fleet.taken_at(snap.get("taken_at"), tz), "failed": snap.get("error") or "",
           "public": False, "tab": "fridges", "section": "lab", "root": "", "archived": False, "sections": None, "day": None,
           "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M")}
    out = [web_build.write(priv / "fridges.html", e.get_template("fridges.html").render(**ctx))]
    for name in ASSETS:
        out.append(web_build.write(priv / name, (STATIC_DIR / name).read_text(encoding="utf-8")))
    return out
