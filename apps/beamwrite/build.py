"""The Beamwrite page, opened from the CDB page's Beamwrite button (owner, 2026-12-12): one page; the list and the four-step form are drawn by beamwrite.js from the API,
with the fields and steps put in the page from fields.py."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from .fields import HOLDERS, MARKS, STEPS

HERE = Path(__file__).parent
ASSETS = ("beamwrite.js", "beamwrite.css")


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(HERE / "pages"))
    schema = json.dumps({"steps": STEPS, "marks": MARKS, "holders": HOLDERS}, ensure_ascii=False).replace("</", "<\\/")
    out = [web_build.write(priv / "beamwrite.html", e.get_template("beamwrite.html").render(
        public=False, tab="chips", section="lab", root="", archived=False, sections=None, day=None,
        build_id=dt.datetime.now(ZoneInfo(s.tz)).strftime("%Y%m%d%H%M%S"), schema=schema))]
    for name in ASSETS:
        out.append(web_build.write(priv / name, (HERE / "static" / name).read_text(encoding="utf-8")))
    return out
