"""Diary: each evening, one short entry about the house's day → wiki/diary/<day>.md → the Wiki's Diary tab.

    python -m apps.diary.run                 # today's entry (ops/systemd/diary.timer, 23:30); skips if it exists
    python -m apps.diary.run --day 2026-11-09 --force
    python -m apps.diary.run --dry           # mock writer, isolated db/site
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core import db, schedules
from core.config import ROOT, settings
from core.items import utcnow

from . import collect, write

APP = "diary"
APP_YAML = Path(__file__).with_name("app.yaml")
DIARY_DIR = ROOT / "wiki" / "diary"


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text()) or {}


def render(day: str, text: str, footer: str) -> str:
    d = dt.date.fromisoformat(day)
    return f"# {d:%A, %B %-d}\n\n{text}\n\n<p class=\"small muted\">{footer.replace(chr(10), '<br>')}</p>\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--day", default=None)
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    ap.add_argument("--out", default=None, help="diary folder (default wiki/diary)")
    ap.add_argument("--max-words", type=int, default=None, help="override app.yaml max_words (a busy day deserves more)")
    ap.add_argument("--weekly", action="store_true", help="write the week-in-review entry (the default on Sundays)")
    ap.add_argument("--daily", action="store_true", help="write a plain day entry even on a Sunday")
    args = ap.parse_args(argv)
    conn = db.connect(args.db or ("data/pa-dry.sqlite" if args.dry else None))
    db.init(conn)
    s, c = settings(), cfg()
    day = args.day or dt.datetime.now(ZoneInfo(s.tz)).date().isoformat()
    out_dir = Path(args.out) if args.out else (Path("data/site-dry/diary") if args.dry else DIARY_DIR)
    path = out_dir / f"{day}.md"
    if path.exists() and not args.force:
        log(f"diary for {day} exists at {path}; nothing to do (--force to rewrite)")
        return 0
    if not args.dry and not getattr(args, "force", False) and not schedules.enabled("diary"):
        log("diary: paused in Settings; nothing run")
        return 0
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, ?)", (APP, "dry" if args.dry else "daily"))
    conn.commit()
    run_id = cur.lastrowid
    weekly = args.weekly or (dt.date.fromisoformat(day).weekday() == 6 and not args.daily)  # Sundays look back over the week
    try:
        data, footer, trace = collect.collect(conn, day, weekly=weekly)
        words = int(args.max_words or (c.get("weekly_max_words", 260) if weekly else c.get("max_words", 150)))
        system, _version = write.system_prompt(words, weekly=weekly)
        res = write.make_writer(args.dry, c.get("model", "claude-sonnet-5-5"), c.get("effort", "low")).write(system, data)
        if res.briefing is None:
            raise RuntimeError(res.error or "writer returned nothing")
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(render(day, res.briefing.text, footer), encoding="utf-8")
        conn.execute("UPDATE runs SET finished_at=?, status='ok', n_items=1, tokens_in=?, tokens_out=?, cost_usd=? WHERE id=?",
                     (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), res.tokens_in, res.tokens_out, res.cost_usd, run_id))
        conn.commit()
        if not args.dry or args.site:
            from apps.wiki.build import build as wiki_build

            wiki_build(conn, site_root=Path(args.site) if args.site else None, log=log)
        log(f"diary {day}{' (week in review)' if weekly else ''} ok: {len(res.briefing.text.split())} words, {trace['commits']} commits, {res.model}, ${res.cost_usd:.3f} → {path}")
        return 0
    except Exception as e:  # noqa: BLE001
        conn.execute("UPDATE runs SET finished_at=?, status='failed', error=? WHERE id=?",
                     (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), f"{type(e).__name__}: {e}", run_id))
        conn.commit()
        log(f"diary {day} FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
