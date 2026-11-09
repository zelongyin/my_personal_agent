"""Render private and public static sites from the DB and each app's page templates.

Private: data/site/private/  (interactive; served to the tailnet)
Public:  data/site/public/   (read-only; never profile.md, feedback, IMAP bodies, .env)
URLs in templates are relative (ADDENDUM 02 §B).
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.config import ROOT, settings

SHELL_DIR = Path(__file__).with_name("shell")
DIGEST_PAGES = ROOT / "apps" / "digest" / "pages"

BANDS = [  # (key, label, lo, hi) — inclusive score ranges
    ("must", "Must read", 8, 10),
    ("relevant", "Relevant", 6, 7),
    ("glance", "Worth a glance", 4, 5),
    ("rest", "The rest", 0, 3),
]


def env() -> Environment:
    e = Environment(loader=FileSystemLoader([str(DIGEST_PAGES), str(SHELL_DIR)]),
                    autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    e.filters["authors"] = lambda a, n=3: ", ".join(a[:n]) + (" et al." if len(a) > n else "")
    e.filters["short"] = lambda t, n=300: (t[: n - 1].rsplit(" ", 1)[0] + "…") if t and len(t) > n else (t or "")
    return e


def latest_run_id(conn: sqlite3.Connection, app: str = "digest") -> int | None:
    row = conn.execute(
        "SELECT id FROM runs WHERE app=? AND status IN ('ok','partial') ORDER BY started_at DESC LIMIT 1", (app,)
    ).fetchone()
    return row["id"] if row else None


def run_items(conn: sqlite3.Connection, run_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT i.id, i.source, i.url, i.title, i.abstract, i.authors, i.published_at, i.raw,"
        "       s.score, s.reason, s.tags, s.forced,"
        "       (SELECT verdict FROM feedback f WHERE f.item_id = i.id ORDER BY created_at DESC LIMIT 1) AS verdict"
        " FROM scores s JOIN items i ON i.id = s.item_id WHERE s.run_id = ?"
        " ORDER BY s.forced DESC, s.score DESC, i.published_at DESC",
        (run_id,),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["authors"] = json.loads(d["authors"] or "[]")
        d["tags"] = json.loads(d["tags"] or "[]")
        raw = json.loads(d.pop("raw") or "{}") or {}
        d["extra"] = raw.get("extra") or {}
        out.append(d)
    return out


def group(items: list[dict]) -> list[dict]:
    """Partition items into score bands; forced (watch-list) items always go to the top band."""
    bands = []
    for key, label, lo, hi in BANDS:
        members = [i for i in items if (lo <= i["score"] <= hi and not i["forced"]) or (key == "must" and i["forced"])]
        bands.append({"key": key, "label": label, "entries": members, "collapsed": key == "rest"})
    return bands


def context(conn: sqlite3.Connection, run_id: int) -> dict:
    s = settings()
    run = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
    items = run_items(conn, run_id)
    tz = ZoneInfo(s.tz)
    started = dt.datetime.fromisoformat(run["started_at"].replace("Z", "+00:00")).astimezone(tz)
    counts = {}
    for i in items:
        counts[i["source"]] = counts.get(i["source"], 0) + 1
    return {
        "run": run, "items": items, "bands": group(items), "date": started.strftime("%a %b %-d, %Y"),
        "date_short": started.strftime("%b %-d"), "counts": counts, "n_items": len(items),
        "n_picks": sum(1 for i in items if i["score"] >= 6), "base": s.web.base_path,
        "private_url": s.web.private_url, "public_url": s.web.public_url, "built_at": dt.datetime.now(tz).strftime("%H:%M"),
        "runs": [dict(r) for r in conn.execute(
            "SELECT id, started_at, n_new, status FROM runs WHERE app='digest' AND status IN ('ok','partial')"
            " ORDER BY started_at DESC LIMIT 14").fetchall()],
    }


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def build_all(conn: sqlite3.Connection, run_id: int | None = None, site_root: Path | None = None, log=print) -> list[Path]:
    """Render both sites for a run. `site_root` overrides data/site (dry runs use data/site-dry)."""
    s = settings()
    run_id = run_id or latest_run_id(conn)
    if run_id is None:
        log("  build: no runs yet")
        return []
    e = env()
    ctx = context(conn, run_id)
    out = []
    priv, pub = Path(s.paths.site_private), Path(s.paths.site_public)
    if site_root is not None:
        priv, pub = site_root / "private", site_root / "public"
    out.append(write(priv / "index.html", e.get_template("index.html").render(**ctx, public=False)))
    out.append(write(priv / "runs" / f"{run_id}.html", e.get_template("index.html").render(**ctx, public=False)))
    out.append(write(pub / "index.html", e.get_template("index_public.html").render(**ctx, public=True)))
    out.append(write(pub / "runs" / f"{run_id}.html", e.get_template("index_public.html").render(**ctx, public=True)))
    for name in ("app.css", "app.js", "manifest.json", "sw.js"):
        src = SHELL_DIR / name
        if src.exists():
            for root in (priv, pub):
                out.append(write(root / name, src.read_text(encoding="utf-8")))
    write(priv / "data" / f"{run_id}.json", json.dumps({k: ctx[k] for k in ("date", "n_items", "n_picks", "counts")}))
    return out


if __name__ == "__main__":
    from core import db

    c = db.connect()
    db.init(c)
    for p in build_all(c):
        print(p)
