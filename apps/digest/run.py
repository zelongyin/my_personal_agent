"""Digest pipeline: fetch → normalize/dedupe → rank → build site → notify.

Plain Python, no agent. Scheduled by systemd (apps/digest/app.yaml → digest.timer).
    python -m apps.digest.run            # the real thing
    python -m apps.digest.run --dry      # no LLM calls, mock scores, email written to data/outbox/
    python -m apps.digest.run --retry    # only the sources that failed earlier today; sends the held email once they answer

When a source in app.yaml `retry.hold_email_for` (arXiv) fails, the morning email is held: the Research tab shows the
status and yesterday's picks meanwhile, digest-retry.timer runs `--retry` hourly, and the first retry that gets the
source back (or the first one after `retry.until`) sends the day's email.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sqlite3
import sys
import time
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core import db, runs, schedules, signals
from core.config import ROOT, secret, settings
from core.items import get_watermark, load_items, set_watermark, unscored_ids, upsert_items, utcnow
from core.notify import email as notify_email
from core.web import build as web_build

from . import images
from .rank.score import score_items
from .sources import build_fetchers
from .sources.rules import Rules

APP = "digest"
APP_YAML = Path(__file__).with_name("app.yaml")


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def load_app() -> dict:
    return yaml.safe_load(APP_YAML.read_text()) or {}


def load_sources() -> dict:
    src = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text()) or {}
    feeds_file = ROOT / "config" / "feeds.yaml"
    src["rss"] = (yaml.safe_load(feeds_file.read_text()) or {}).get("rss", []) if feeds_file.exists() else []
    return src


def start_run(conn: sqlite3.Connection, kind: str) -> int:
    return runs.start(conn, APP, kind)


def finish_run(conn: sqlite3.Connection, run_id: int, **fields) -> None:
    fields.pop("finished_at", None)  # always now, as before
    runs.finish(conn, run_id, **fields)


def failed_sources(conn: sqlite3.Connection) -> list[str]:
    """Sources whose last fetch raised (source_state.last_error), oldest failure first."""
    return [r["source"] for r in conn.execute(
        "SELECT source FROM source_state WHERE app = ? AND last_error IS NOT NULL ORDER BY source", (APP,))]


def local_now(tz: ZoneInfo) -> dt.datetime:
    return dt.datetime.now(tz)


def fetch_all(conn: sqlite3.Connection, fetchers, now: dt.datetime, limit: int = 0) -> tuple[list[int], int, list[str], list[str]]:
    """Run every fetcher; one failing fetcher never fails the run. Returns (new ids, n fetched, errors, failed sources)."""
    new_ids: list[int] = []
    n_fetched = 0
    errors: list[str] = []
    failed: list[str] = []
    for f in fetchers:
        since = get_watermark(conn, APP, f.name)
        t0 = time.monotonic()
        try:
            res = f.fetch(since, now)
        except Exception as e:  # noqa: BLE001 — recorded, not raised
            msg = f"{f.name}: {type(e).__name__}: {e}"
            errors.append(msg)
            failed.append(f.name)
            set_watermark(conn, APP, f.name, None, error=msg)
            log(f"  {f.name}: FAILED {msg}")
            continue
        items = res.items[:limit] if limit else res.items
        ids, dups = upsert_items(conn, items)
        new_ids += ids
        n_fetched += len(res.items)
        if res.error:
            errors.append(f"{f.name}: {res.error}")
        set_watermark(conn, APP, f.name, res.complete_until, error=res.error)
        log(f"  {f.name}: {len(res.items)} fetched, {len(ids)} new, {dups} dup ({time.monotonic() - t0:.0f}s)")
    return new_ids, n_fetched, errors, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the digest pipeline.")
    ap.add_argument("--dry", action="store_true", help="no LLM calls, no email; mock scores")
    ap.add_argument("--limit", type=int, default=0, help="per source, only keep the first N items (testing)")
    ap.add_argument("--no-notify", action="store_true", help="skip the email even on a real run")
    ap.add_argument("--retry", action="store_true", help="re-fetch only the sources that failed earlier; send the held email once they answer")
    ap.add_argument("--db", default=None, help="override DB path (tests)")
    ap.add_argument("--site", default=None, help="override site output root (tests)")
    args = ap.parse_args(argv)

    s = settings()
    app = load_app()
    # Dry runs never touch the real archive or its watermarks: separate DB and site dir.
    db_path = args.db or (str(Path(s.paths.db).with_name("pa-dry.sqlite")) if args.dry else None)
    site_root = Path(args.site) if args.site else (Path(s.paths.site_private).parent.with_name("site-dry") if args.dry else None)
    conn = db.connect(db_path)
    db.init(conn)
    retry_cfg = app.get("retry") or {}
    hold_for = set(retry_cfg.get("hold_email_for") or [])
    until = dt.time.fromisoformat(str(retry_cfg.get("until") or "13:00"))
    only: set[str] | None = None
    if args.retry:
        only = set(failed_sources(conn))
        if not only:
            log("retry: every source is fine; nothing to do")
            return 0
    kind = "retry" if args.retry else "dry" if args.dry else "daily"
    if not args.dry and not schedules.enabled("digest-retry" if args.retry else "digest"):
        log(f"{'digest-retry' if args.retry else 'digest'}: paused in Settings; nothing run")
        return 0
    run_id = start_run(conn, kind)
    now = utcnow()
    log(f"run {run_id} ({kind}) started · db {db_path or s.paths.db}" + (f" · retrying {', '.join(sorted(only))}" if only else ""))
    status, error = "ok", None
    try:
        fetchers = build_fetchers(load_sources(), github_token=secret("GITHUB_TOKEN"), log=log)
        if only is not None:
            fetchers = [f for f in fetchers if f.name in only]
            for f in fetchers:  # a retry waits less for arXiv: short, frequent tries worked best in arxiv-digest
                if hasattr(f, "max_wait_minutes"):
                    f.max_wait_minutes = min(f.max_wait_minutes, float(retry_cfg.get("max_wait_minutes", 10)))
        new_ids, n_fetched, errors, failed = fetch_all(conn, fetchers, now, limit=args.limit)
        if not args.dry:  # links other pieces found and could not hand over at once (core/signals.py; signals.py here)
            errors += [f"signals: {w}" for w in signals.deliver(conn, to="digest", log=log).waiting]
        backlog = [i for i in unscored_ids(conn, APP) if i not in set(new_ids)]
        if backlog:
            log(f"  {len(backlog)} unscored items from earlier runs added to this run")
        rows = load_items(conn, new_ids + backlog)
        rules = Rules(load_sources().get("rules"))
        from core.items import Item  # local: rebuild Items from rows only for the rule check

        forced, kept = set(), []
        for r in rows:
            it = Item(source=r["source"], external_id=r["external_id"], url=r["url"], title=r["title"],
                      abstract=r["abstract"] or "", authors=json.loads(r["authors"] or "[]"))
            if rules.excluded(it):
                continue
            if rules.forced(it):
                forced.add(r["id"])
            kept.append(r)
        log(f"  {n_fetched} fetched, {len(new_ids)} new, {len(rows) - len(kept)} excluded by rules")

        res = score_items(conn, run_id, kept, forced, app.get("tags", []), dry=args.dry, log=log)
        cap = float(app.get("budgets", {}).get("run_cost_cap_usd", s.budgets.daily_cost_cap_usd))
        if res.cost_usd > cap:
            errors.append(f"run cost ${res.cost_usd:.3f} exceeded cap ${cap}")

        # Preview pictures for the cards whose feed published none: one read of each article's head, no model.
        # Caps live in app.yaml (`images`); limit 0 turns it off.
        img_cfg = app.get("images") or {}
        if not args.dry and int(img_cfg.get("limit", images.LIMIT)) > 0:
            try:
                images.fill(conn, min_score=int(img_cfg.get("min_score", images.MIN_SCORE)),
                            limit=int(img_cfg.get("limit", images.LIMIT)), log=log)
            except Exception as e:  # noqa: BLE001 - never lose a digest over a picture
                log(f"  images: skipped, {type(e).__name__}: {e}")

        if errors:  # the pages read the run's status while they are built, so record the fetch problems now
            runs.update(conn, run_id, status="partial", error=" | ".join(errors))
            conn.commit()
        pages = web_build.build_all(conn, run_id=run_id, site_root=site_root, log=log)
        log(f"  site built: {', '.join(str(p) for p in pages)}")

        # the email: held while a source in retry.hold_email_for is down (a later --retry sends it), unless the day's
        # retry window is over. A retry that brought the held source back sends it even when nothing new was scored.
        held = sorted(n for n in failed if n in hold_for)
        past_deadline = local_now(ZoneInfo(s.tz)).time() >= until
        want_email = not args.no_notify and (kept or (args.retry and not held))
        if want_email and held and not past_deadline:
            log(f"  email held: {', '.join(held)} did not answer; digest-retry tries again hourly until {until:%H:%M}")
        elif want_email:
            try:
                log(f"  email: {notify_email.send_digest(conn, run_id, dry=args.dry, log=log)}")
            except Exception as e:  # noqa: BLE001 — a notification failure never fails the run
                errors.append(f"email: {e}")
                log(f"  email FAILED: {e}")
        elif not kept:
            log("  nothing new; no email")

        if errors:
            status, error = "partial", " | ".join(errors)
        finish_run(conn, run_id, status=status, n_items=n_fetched, n_new=len(new_ids),
                   tokens_in=res.tokens_in, tokens_out=res.tokens_out, cost_usd=res.cost_usd, error=error)
        if not args.dry:
            notify_email.failure_over(conn)
        log(f"run {run_id} {status}: {len(new_ids)} new items, {len(res.scores)} scored, ${res.cost_usd:.3f}"
            + (f" — {error}" if error else ""))
        return 0
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc(limit=3)
        finish_run(conn, run_id, status="failed", error=f"{type(e).__name__}: {e}")
        log(f"run {run_id} FAILED: {e}\n{tb}")
        try:
            log(f"  failure email: {notify_email.send_failure(conn, run_id, f'{type(e).__name__}: {e}', tb, dry=args.dry, log=log)}")
        except Exception as e2:  # noqa: BLE001
            log(f"  (failure notice not sent: {e2})")
        return 1


if __name__ == "__main__":
    sys.exit(main())
