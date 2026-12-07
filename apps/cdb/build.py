"""Render the private Chips pages from the last cdb snapshot. Never built into the public site.

The snapshot is written by `apps.cdb.run` on its timer, which then calls this, so the pages need no network work
here: this only reads `data/cdb/snapshot.json`. The frame does not name this piece (constitution rule 6), so a
site build leaves these pages alone and the hourly run rebuilds them; each page carries a fingerprint of its own
content (meta pa-keep), so an open page reloads when its chips changed rather than on every site build.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import api

PAGES_DIR = Path(__file__).with_name("pages")
STATIC_DIR = Path(__file__).with_name("static")
ASSETS = ("chips.css",)


def snapshot(path: Path | None = None) -> dict:
    path = path or api.SNAPSHOT
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print, snap_path: Path | None = None) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    tz = ZoneInfo(s.tz)
    now = dt.datetime.now(tz)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    snap = snapshot(snap_path)
    rows = api.shape(snap, now.date())
    taken = dt.datetime.fromtimestamp(snap["taken_at"], tz) if snap.get("taken_at") else None
    base = {
        "public": False, "tab": "chips", "section": "lab", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": now.strftime("%Y%m%d%H%M%S"), "cdb": str(snap.get("base_url") or api.cfg().get("base_url") or "").rstrip("/"),
        "projects": snap.get("projects") or api.cfg().get("projects") or [], "error": snap.get("error") or "",
        "synced": api.day_text(taken, now.date()) + (taken.strftime(" %H:%M") if taken else "") if taken else "",
    }
    by_id = {r["id"]: r for r in rows}

    def sig(x) -> str:
        return hashlib.sha1(json.dumps(x, default=str, sort_keys=True).encode()).hexdigest()[:12]
    base["sig"] = sig([(r["id"], r["name"], r["n_done"], r["last"] and r["last"]["id"], r["next"] and r["next"]["id"]) for r in rows]
                      + [base["error"]])
    out = [web_build.write(priv / "chips.html", e.get_template("chips.html").render(
        **base, rows=api.fold(rows), busy=[r for r in rows if r["next"]], n=len(rows)))]
    for r in rows:
        twins = [t for t in rows if t["sig"] == r["sig"] and t["id"] != r["id"]] if r["sig"] else []
        out.append(web_build.write(priv / f"chip-{r['id']}.html", e.get_template("chip.html").render(
            **{**base, "sig": sig([r["steps"], [x["id"] for x in twins], base["error"]])}, r=r, twins=twins, known=by_id)))
    for name in ASSETS:
        out.append(web_build.write(priv / name, (STATIC_DIR / name).read_text(encoding="utf-8")))
    log(f"  cdb: {len(rows)} chip pages" + (f" (last sync failed: {base['error'][:80]})" if base["error"] else ""))
    return out
