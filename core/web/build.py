"""Render private and public static sites from the DB and each app's page templates.

Private: data/site/private/  (interactive; served to the tailnet)
Public:  data/site/public/   (read-only; never profile.md, feedback, IMAP bodies, .env)
URLs in templates are relative (ADDENDUM 02 §B).
"""
from __future__ import annotations

import datetime as dt
import importlib
import json
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

from core import sources_cfg
from core.config import ROOT, settings
from core.web import filters
from core.web.cluster import cluster

SHELL_DIR = Path(__file__).with_name("shell")
DIGEST_PAGES = ROOT / "apps" / "digest" / "pages"

BANDS = [  # (key, label, lo, hi) — inclusive score ranges
    ("must", "Must read", 8, 10),
    ("relevant", "Relevant", 6, 7),
    ("glance", "Worth a glance", 4, 5),
    ("rest", "The rest", 0, 3),
]


def env() -> Environment:
    e = Environment(loader=FileSystemLoader([str(DIGEST_PAGES), str(SHELL_DIR), str(ROOT / "apps" / "briefing" / "pages"), str(ROOT / "apps" / "board" / "pages")]),
                    autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    e.filters["authors"] = lambda a, n=3: ", ".join(a[:n]) + (" et al." if len(a) > n else "")
    e.filters["short"] = lambda t, n=300: (t[: n - 1].rsplit(" ", 1)[0] + "…") if t and len(t) > n else (t or "")
    e.filters["tex"] = filters.tex
    e.filters["srcname"] = filters.srcname
    e.filters["shorttags"] = filters.shorttags
    e.filters["dayshort"] = filters.dayshort
    e.globals["hist"] = filters.hist
    e.globals["ap"] = appearance()  # every page (furniture too) gets the site's default look
    o = settings().owner  # config/settings.yaml owner: — the house's name on every page, the manifest and push titles
    e.globals["agent_name"], e.globals["owner_name"] = o.agent_name, o.name
    wc = importlib.import_module("apps.wiki.content")  # the bottom bar's Wiki and Dev buttons and each section's tab row
    e.globals["wiki_tabs"], e.globals["dev_tabs"] = wc.section_tabs("wiki"), wc.dev_row(wc.tabs())  # Dev opens on Feedback
    e.globals["lab_tabs"] = wc.lab_row(wc.tabs())  # Lab opens on Fridges
    return e


def appearance() -> dict:
    """Site default look (config/settings.yaml → web.appearance); the Settings tab overrides it per device."""
    web = getattr(settings(), "web", None)
    return filters.appearance(getattr(web, "appearance", None) if web is not None else None)


def local_day(ts: str, tz: ZoneInfo) -> str:
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz).date().isoformat()


def days(conn: sqlite3.Connection, app: str = "digest", limit: int = 30) -> list[dict]:
    """Local days that have scored items, newest first: [{day, n_items, runs:[ids], cost_usd}]."""
    tz = ZoneInfo(settings().tz)
    rows = conn.execute(
        "SELECT r.id, r.started_at, r.cost_usd, r.status, r.error, COUNT(s.id) AS n"
        " FROM runs r LEFT JOIN scores s ON s.run_id = r.id WHERE r.app = ? GROUP BY r.id ORDER BY r.started_at DESC",
        (app,),
    ).fetchall()
    out: dict[str, dict] = {}
    for r in rows:
        if r["n"] == 0:
            continue
        d = out.setdefault(local_day(r["started_at"], tz), {"day": None, "n_items": 0, "runs": [], "cost_usd": 0.0, "errors": []})
        d["day"] = local_day(r["started_at"], tz)
        d["n_items"] += r["n"]
        d["runs"].append(r["id"])
        d["cost_usd"] += r["cost_usd"] or 0
        if r["status"] == "partial" and r["error"]:
            # Show only problems that affected content; delivery errors belong to the ops report, not the page.
            sep = " | " if " | " in r["error"] else ";"
            d["errors"] += [e.strip() for e in r["error"].split(sep)
                            if e.strip() and not re.match(r"^(email:|SMTP|copy kept|gmail)", e.strip(), re.I)]
    return list(out.values())[:limit]


def day_items(conn: sqlite3.Connection, run_ids: list[int]) -> list[dict]:
    """Items scored by any of these runs; an item scored twice keeps its latest score."""
    if not run_ids:
        return []
    q = ",".join("?" * len(run_ids))
    rows = conn.execute(
        f"SELECT i.id, i.source, i.url, i.title, i.abstract, i.authors, i.published_at, i.raw,"
        f"       s.score, s.reason, s.tags, s.forced, s.run_id,"
        f"       (SELECT verdict FROM feedback f WHERE f.item_id = i.id ORDER BY created_at DESC LIMIT 1) AS verdict"
        f" FROM scores s JOIN items i ON i.id = s.item_id WHERE s.run_id IN ({q})"
        f" ORDER BY s.run_id DESC",
        run_ids,
    ).fetchall()
    seen, out = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        d = dict(r)
        d["authors"] = json.loads(d["authors"] or "[]")
        d["tags"] = json.loads(d["tags"] or "[]")
        raw = json.loads(d.pop("raw") or "{}") or {}
        d["extra"] = raw.get("extra") or {}
        out.append(d)
    out.sort(key=lambda i: (-i["forced"], -i["score"], i["published_at"] or ""), reverse=False)
    return out


def group(items: list[dict]) -> list[dict]:
    """Partition items into score bands; forced (watch-list) items always go to the top band."""
    bands = []
    for key, label, lo, hi in BANDS:
        members = [i for i in items if (lo <= i["score"] <= hi and not i["forced"]) or (key == "must" and i["forced"])]
        bands.append({"key": key, "label": label, "entries": members, "collapsed": key == "rest"})
    return bands


def tab_of(item: dict, kinds: dict[str, str]) -> str:
    """Which tab an item belongs to: arXiv and journal feeds → research, feeds marked `markets` → markets,
    everything else (media feeds, GitHub, Hacker News) → news."""
    if item["source"] == "arxiv":
        return "research"
    if item["source"] == "rss":
        # The live config wins, so re-kinding a feed moves its items at once; the kind stamped on the item at
        # fetch time is the fallback, for feeds that have since been removed.
        kind = kinds.get(item["extra"].get("feed", "")) or item["extra"].get("kind") or "news"
        if kind in ("research", "markets"):
            return kind
    if item["source"] == "newsletter":  # links from newsletter mail: the kind the mailbox stamped (apps/mailbox app.yaml newsletter_kinds)
        kind = item["extra"].get("kind") or "news"
        if kind in ("research", "markets"):
            return kind
    return "news"


def is_research(item: dict, kinds: dict[str, str]) -> bool:
    return tab_of(item, kinds) == "research"


SOURCE_LABELS = {"arxiv": "arXiv", "hn": "Hacker News", "rss": "the feeds", "github_releases": "GitHub", "github_search": "GitHub"}
TAB_SOURCES = {"research": ("arxiv",), "news": ("hn", "rss", "github_releases", "github_search"),
               "markets": ("rss",)}


def source_failures(runs: list[dict], tab: str, tz: ZoneInfo) -> dict | None:
    """The sources of `tab` that failed in the day's latest run, with the local time of that run: {sources, labels, at}.
    None when the latest run had them all. (Errors look like "arxiv: ArxivUnavailable: …", see apps/digest/run.py.)"""
    if not runs:
        return None
    last = max(runs, key=lambda r: r["started_at"] or "")
    if last.get("status") != "partial" or not last.get("error"):
        return None
    sep = " | " if " | " in last["error"] else ";"
    names = {e.split(":", 1)[0].strip() for e in last["error"].split(sep) if ":" in e}
    hit = [n for n in TAB_SOURCES.get(tab, ()) if n in names]
    if not hit:
        return None
    # "empty": the source answered but listed nothing for the window (an arXiv holiday); "refused": it did not answer
    kind = "empty" if "listed nothing" in last["error"] else "refused"
    return {"sources": hit, "labels": [SOURCE_LABELS.get(n, n) for n in hit], "at": local_time(last["started_at"], tz), "kind": kind}


def local_time(iso: str, tz: ZoneInfo) -> str:
    try:
        t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(tz).strftime("%H:%M")
    except (ValueError, AttributeError):
        return ""


def retry_window() -> str | None:
    """`retry.until` from apps/digest/app.yaml ("13:00"), or None when retries are not configured."""
    try:
        cfg = yaml.safe_load((ROOT / "apps" / "digest" / "app.yaml").read_text()) or {}
        return str((cfg.get("retry") or {}).get("until") or "") or None
    except OSError:
        return None


def fallback_picks(conn: sqlite3.Connection, prev: dict | None, tab: str, kinds: dict[str, str], n: int = 8) -> dict | None:
    """When a tab has nothing today, the previous day's best items for it: {day, entries}."""
    if not prev:
        return None
    items = [i for i in day_items(conn, prev["runs"]) if tab_of(i, kinds) == tab]
    items.sort(key=lambda i: (-i["forced"], -i["score"]))
    picks = [i for i in items if i["score"] >= 6] or items[:5]
    return {"day": prev["day"], "entries": picks[:n]} if picks else None


def context(conn: sqlite3.Connection, day: dict, all_days: list[dict]) -> dict:
    s = settings()
    tz = ZoneInfo(s.tz)
    items = day_items(conn, day["runs"])
    date = dt.date.fromisoformat(day["day"])
    counts: dict[str, int] = {}
    for i in items:
        counts[i["source"]] = counts.get(i["source"], 0) + 1
    runs = [dict(r) for r in conn.execute(
        f"SELECT * FROM runs WHERE id IN ({','.join('?' * len(day['runs']))})", day["runs"]).fetchall()]
    kinds = sources_cfg.feed_kinds()
    idx = next((k for k, d in enumerate(all_days) if d["day"] == day["day"]), None)
    prev = all_days[idx + 1] if idx is not None and idx + 1 < len(all_days) else None  # the day before, for an empty tab
    for i in items:
        i["tab"] = tab_of(i, kinds)          # index.html links each top item to the tab it lives on
    raw = {t: [i for i in items if i["tab"] == t] for t in ("research", "news", "markets")}
    # One card per story on the two news tabs; research is left alone (paper titles share their field's words).
    clustered = {t: cluster(raw[t]) for t in ("news", "markets")}
    leads = {i["id"]: i for t in clustered for i in clustered[t]}
    absorbed = {c["id"] for t in clustered for i in clustered[t] for c in i.get("covered_by", ())}
    shown = [leads.get(i["id"], i) for i in items if i["id"] not in absorbed]  # original order, leads enriched

    def section(tab: str, label: str) -> dict:
        entries = raw[tab] if tab == "research" else clustered[tab]
        picks = [i for i in entries if i["score"] >= 6]
        return {"label": label, "entries": entries, "bands": group(entries), "tab": tab,
                "n_picks": len(picks), "n_raw": len(raw[tab]),
                # Research and market news are kept apart everywhere, not only on the tabs: Home's top list and
                # the daily email read these per section rather than pooling the day (owner, 2026-11-12).
                "picks": picks, "glance": [i for i in entries if 4 <= i["score"] < 6],
                "failed": source_failures(runs, tab, tz),
                "fallback": None if entries else fallback_picks(conn, prev, tab, kinds)}
    return {
        "day": day, "items": items, "bands": group(shown), "date": date.strftime("%a %b %-d, %Y"),
        "sections": {"research": section("research", "Research"), "news": section("news", "News"),
                     "markets": section("markets", "Market news")},
        "top": [i for i in shown if i["score"] >= 6][:5],
        "section_order": ["research", "markets", "news"],  # Research first: it is what the house is for
        "today": day["day"] == dt.datetime.now(tz).date().isoformat(), "retry_until": retry_window(),
        "date_short": date.strftime("%b %-d"), "counts": counts, "n_items": len(items),
        "n_picks": sum(1 for i in shown if i["score"] >= 6), "base": s.web.base_path,
        "private_url": s.web.private_url, "public_url": s.web.public_url,
        "built_at": dt.datetime.now(tz).strftime("%H:%M"), "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"),
        "days": all_days[:14], "runs": runs,
        "tokens_in": sum(r["tokens_in"] for r in runs), "tokens_out": sum(r["tokens_out"] for r in runs),
        "cost_usd": sum(r["cost_usd"] for r in runs), "errors": day["errors"],
    }


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


PAGES = [("index.html", "home.html", "home"), ("research.html", "list.html", "research"), ("news.html", "list.html", "news")]
REDIRECTS = {"arxiv.html": "research.html", "feeds.html": "news.html"}  # old tab names
ASSETS = ("app.css", "app.js", "construction.js", "feedback.js", "manifest.json", "sw.js", "cyber.js", "cards.js", "mic.js") + tuple(f"style-{s}.css" for s in filters.APPEARANCE["style"])
FONTS = SHELL_DIR / "fonts"  # self-hosted (no CDN): Literata, Atkinson Hyperlegible Next, SIL OFL
ICONS = SHELL_DIR / "icons"  # app icon: home screen, manifest, browser tab
LOGOS = SHELL_DIR / "logos"  # per-style page logos: logos/<style>/<name>.webp
SCENES = SHELL_DIR / "scenes"  # Home scenes, one versioned folder each (scenes/README.md)
# Furniture whose pages need no data of their own; each module exposes build(conn, site_root, log) -> [Path].
FURNITURE_BUILDERS = ("apps.games.build", "apps.briefing.build", "apps.board.build", "apps.wiki.build", "apps.calendar.build",
                      "apps.mailbox.build", "apps.markets.build", "apps.todo.build", "apps.fridges.build", "apps.gdocs.build")  # every page that extends base.html, so a shell change reaches all of them


def found_builders(apps_dir: Path = ROOT / "apps") -> list[str]:
    """Pieces that bring their own pages without being named here (module standard, step 5; like the routes in
    core/web/api.py): an `apps/<piece>/build.py` whose app.yaml says `site_build: true`."""
    out = []
    for d in sorted(apps_dir.iterdir()):
        if not (d / "build.py").is_file() or f"apps.{d.name}.build" in FURNITURE_BUILDERS:
            continue
        try:
            if (yaml.safe_load((d / "app.yaml").read_text(encoding="utf-8")) or {}).get("site_build") is True:
                out.append(f"apps.{d.name}.build")
        except (OSError, yaml.YAMLError):
            continue
    return out


def build_all(conn: sqlite3.Connection, run_id: int | None = None, site_root: Path | None = None, log=print) -> list[Path]:
    """Render both sites. Root = newest day (index/arxiv/feeds.html); days/<date>/ = archive.
    `site_root` overrides data/site (dry runs use data/site-dry)."""
    s = settings()
    all_days = days(conn)
    if not all_days:
        log("  build: nothing scored yet")
        return []
    e = env()
    out = []
    priv, pub = Path(s.paths.site_private), Path(s.paths.site_public)
    if site_root is not None:
        priv, pub = site_root / "private", site_root / "public"
    build_id = dt.datetime.now(ZoneInfo(s.tz)).strftime("%Y%m%d%H%M%S")
    for n, day in enumerate(all_days[:14]):
        ctx = context(conn, day, all_days)
        ctx["build_id"] = build_id
        for root_dir, public in ((priv, False), (pub, True)):
            for fname, template, tab in PAGES:
                for prefix, root in ((f"days/{day['day']}/", "../../"),) + ((("", ""),) if n == 0 else ()):
                    page = e.get_template(template).render(**ctx, public=public, tab=tab, root=root, archived=bool(prefix))
                    out.append(write(root_dir / prefix / fname, page))
    ctx0 = context(conn, all_days[0], all_days)
    ctx0["build_id"] = build_id
    out.append(write(priv / "feedback.html", e.get_template("feedback.html").render(**ctx0, public=False, tab="feedback", root="", archived=False)))
    from core import costs as costs_mod
    from core import schedules as schedules_mod
    try:
        extra = {"costs": costs_mod.summary(conn), "schedules": {"items": schedules_mod.listing(conn), "pending": schedules_mod.pending()}}
    except Exception as ex:  # noqa: BLE001  (the page still builds; the API fills the panels live)
        log(f"  settings: spend/schedules not built: {type(ex).__name__}: {ex}")
        extra = {"costs": None, "schedules": None}
    out.append(write(priv / "settings.html", e.get_template("settings.html").render(**ctx0, **extra, public=False, tab="settings", root="", archived=False)))
    for root_dir in (priv, pub):
        for old, new in REDIRECTS.items():
            out.append(write(root_dir / old, f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={new}"><a href="{new}">{new}</a>'))
        for name in ASSETS:
            src = SHELL_DIR / name
            if src.exists():
                text = src.read_text(encoding="utf-8")
                if name == "manifest.json":  # the only asset with the house's name in it; plain JSON, safe to template
                    text = e.from_string(text).render()
                out.append(write(root_dir / name, text))
        for src_dir, pattern in ((FONTS, "*.woff2"), (ICONS, "*.png"), (ICONS, "*.svg")):  # binary assets, copied as is
            for f in sorted(src_dir.glob(pattern)):
                dst = root_dir / src_dir.name / f.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(f.read_bytes())
                out.append(dst)
        for f in sorted(p for ext in ("css", "js", "png", "webp") for p in SCENES.glob(f"*/*.{ext}")):
            dst = root_dir / "scenes" / f.parent.name / f.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(f.read_bytes())
            out.append(dst)
        for f in sorted(LOGOS.glob("*/*.webp")):  # not the source sheet
            if f.stem == "sheet":
                continue
            dst = root_dir / "logos" / f.parent.name / f.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(f.read_bytes())
            out.append(dst)
        out.append(write(root_dir / "build.json", json.dumps({"build_id": build_id, "day": all_days[0]["day"]})))
    for mod in [*FURNITURE_BUILDERS, *found_builders()]:
        made = importlib.import_module(mod).build(conn, site_root=site_root, log=log)
        out += made if isinstance(made, list) else [made]  # some builders return their one page
    return out


def email_context(conn: sqlite3.Connection) -> dict | None:
    all_days = days(conn)
    return context(conn, all_days[0], all_days) if all_days else None


if __name__ == "__main__":
    from core import db

    c = db.connect()
    db.init(c)
    for p in build_all(c):
        print(p)
