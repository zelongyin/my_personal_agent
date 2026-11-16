"""Morning briefing: assemble today's context → one paragraph from a stronger model → briefings table → Home.

    python -m apps.briefing.run           # scheduled 06:20 (ops/systemd/briefing.timer); skips if today's exists
    python -m apps.briefing.run --force   # rewrite today's
    python -m apps.briefing.run --dry     # mock writer, isolated db/site
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core import db, runs, schedules
from core.config import settings

from . import context, write
from .build import build

APP = "briefing"
APP_YAML = Path(__file__).with_name("app.yaml")


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text()) or {}


def announce(conn, day: str, headline: str, text: str, log=print) -> None:
    """Tell the house the day's briefing is written (signal briefing.written), so a piece showing a chat can say it.
    Origin outside: the writer read mail and feeds. Keyed on the text, so a rewrite (--force) is said again, once."""
    import hashlib

    from core import signals
    try:
        signals.send(conn, "briefing.written", {"day": day, "headline": headline[:300], "text": text[:4000]}, sender="briefing",
                     origin="outside", record=f"briefing:{day}", key=f"briefing:{day}:{hashlib.sha1(text.encode()).hexdigest()[:10]}")
        signals.deliver(conn, kinds=["briefing.written"], log=log)
    except Exception as e:  # noqa: BLE001  (the briefing is written either way; the card shows it)
        log(f"  briefing: signal not sent: {type(e).__name__}: {e}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    conn = db.connect(args.db or ("data/pa-dry.sqlite" if args.dry else None))
    db.init(conn)
    site = Path(args.site) if args.site else (Path("data/site-dry") if args.dry else None)
    c, s = cfg(), settings()
    day = context.local_day(ZoneInfo(s.tz))
    if not args.force and conn.execute("SELECT 1 FROM briefings WHERE day = ?", (day,)).fetchone():
        log(f"briefing for {day} exists; nothing to do (use --force to rewrite)")
        build(conn, site_root=site, log=log)
        return 0
    if not args.dry and not getattr(args, "force", False) and not schedules.enabled("briefing"):
        log("briefing: paused in Settings; nothing run")
        return 0
    run_id = runs.start(conn, APP, "dry" if args.dry else "daily")
    log(f"briefing run {run_id} for {day}{' (dry)' if args.dry else ''}")
    try:
        data, trace = context.assemble(conn, int(c.get("lookback_hours", 24)))
        system, version = write.system_prompt(context.profile_text(), int(c.get("max_words", 140)))
        model = c.get("model", "claude-sonnet-5-5")
        prices = dict((s.llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
        res = write.make_writer(args.dry, model, c.get("effort", "medium"), prices).write(system, data)
        if res.briefing is None:
            raise RuntimeError(res.error or "writer returned nothing")
        conn.execute("INSERT INTO briefings(day, headline, text, model, prompt_version, cost_usd, context, data) VALUES (?,?,?,?,?,?,?,?)"
                     " ON CONFLICT(day) DO UPDATE SET headline=excluded.headline, text=excluded.text, model=excluded.model,"
                     " prompt_version=excluded.prompt_version, cost_usd=excluded.cost_usd, context=excluded.context, data=excluded.data,"
                     " created_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                     (day, res.briefing.headline, res.briefing.text, res.model, version, res.cost_usd, json.dumps(trace), data))
        runs.finish(conn, run_id, status="ok", n_items=1, tokens_in=res.tokens_in, tokens_out=res.tokens_out, cost_usd=res.cost_usd)
        announce(conn, day, res.briefing.headline, res.briefing.text, log=log)
        build(conn, site_root=site, log=log)
        log(f"briefing run {run_id} ok: \"{res.briefing.headline}\" ({len(res.briefing.text.split())} words, {res.model}, ${res.cost_usd:.3f})")
        return 0
    except Exception as e:  # noqa: BLE001
        runs.finish(conn, run_id, status="failed", error=f"{type(e).__name__}: {e}")
        log(f"briefing run {run_id} FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
