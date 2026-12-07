"""Publish the latest briefing for the Home page: data/site/private/briefing.json + briefing.js. Private only."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from core.config import settings
from core.web import build as web_build

STATIC_DIR = Path(__file__).with_name("static")


def latest(conn: sqlite3.Connection) -> dict | None:
    r = conn.execute("SELECT day, headline, text, model, created_at FROM briefings ORDER BY day DESC LIMIT 1").fetchone()
    return dict(r) if r else None


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    out = [web_build.write(priv / "briefing.json", json.dumps(latest(conn) or {}, ensure_ascii=False))]
    out.append(web_build.write(priv / "briefing.js", (STATIC_DIR / "briefing.js").read_text(encoding="utf-8")))
    out.append(web_build.write(priv / "voice.js", (STATIC_DIR / "voice.js").read_text(encoding="utf-8")))  # the speaking voice
    out.append(web_build.write(priv / "feed.js", (STATIC_DIR / "feed.js").read_text(encoding="utf-8")))  # the Home feed (beta)
    out.append(web_build.write(priv / "listen.js", (STATIC_DIR / "listen.js").read_text(encoding="utf-8")))  # speaking to the owl
    return out
