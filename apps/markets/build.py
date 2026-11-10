"""Render the private Markets page from stored prices."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import store
from .indicators import figures, ma_read, sparkline

PAGES_DIR = Path(__file__).with_name("pages")
EPOCH = dt.date(1970, 1, 1)


def rows(conn: sqlite3.Connection) -> list[dict]:
    out = []
    for w in store.watchlist():
        dates, closes = store.series(conn, w["symbol"])
        f = figures(dates, closes) if closes else {}
        out.append({"symbol": w["symbol"], "name": w.get("name", ""), "f": f, "spark": sparkline(closes), "n": len(closes),
                    "read": ma_read(dates, closes) if closes else "",
                    "d": [(dt.date.fromisoformat(x) - EPOCH).days for x in dates], "c": [round(x, 2) for x in closes]})
    return out


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> Path:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    tz = ZoneInfo(s.tz)
    last_run = conn.execute("SELECT * FROM runs WHERE app='markets' ORDER BY started_at DESC LIMIT 1").fetchone()
    ctx = {
        "rows": rows(conn), "public": False, "tab": "markets", "root": "", "archived": False,
        "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"), "built_at": dt.datetime.now(tz).strftime("%H:%M"),
        "last_run": dict(last_run) if last_run else None, "sections": None, "day": None,
    }
    return web_build.write(priv / "markets.html", e.get_template("markets.html").render(**ctx))
