"""Render the To-do page of the Work tab (work-todo.html) from the owner's list file (apps/todo/todo.py). The page
carries the parsed list inline and refreshes it live from GET /api/todo; edits go through POST /api/todo. Private only."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import todo

PAGES_DIR = Path(__file__).with_name("pages")


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    now = dt.datetime.now(ZoneInfo(s.tz))
    data = todo.read(today=now.date())
    ctx = {"data": data, "data_json": json.dumps(data, ensure_ascii=False), "file": Path(data["file"]).name,
           "public": False, "tab": "work", "sub": "todo", "root": "", "archived": False, "sections": None, "day": None,
           "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M")}
    out = [web_build.write(priv / "work-todo.html", e.get_template("work_todo.html").render(**ctx))]
    log(f"  todo: {data['n_open']} open, {data['n_done']} done in {len(data['sections'])} lists" if data["exists"] else "  todo: no list file yet")
    return out
