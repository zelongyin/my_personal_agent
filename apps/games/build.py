"""Render the private Games page (Minesweeper) and copy its script. No data, no LLM.

Called from core/web/build.build_all on every site build, so the page is always present.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

PAGES_DIR = Path(__file__).with_name("pages")
STATIC_DIR = Path(__file__).with_name("static")
ASSETS = ("minesweeper.js",)


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    now = dt.datetime.now(ZoneInfo(s.tz))
    ctx = {
        "public": False, "tab": "games", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M"),
    }
    out = [web_build.write(priv / "games.html", e.get_template("games.html").render(**ctx))]
    for name in ASSETS:
        out.append(web_build.write(priv / name, (STATIC_DIR / name).read_text(encoding="utf-8")))
    return out


if __name__ == "__main__":
    for p in build():
        print(p)
