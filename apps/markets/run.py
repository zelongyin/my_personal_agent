"""Markets pipeline: fetch daily closes for the watchlist → prices table → Markets page. No LLM.

    python -m apps.markets.run            # scheduled (markets.timer 06:10)
    python -m apps.markets.run --symbol X # one symbol now (used when the owner adds a ticker)
"""
from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
import time

from core import db
from core.config import secret
from core.items import utcnow

from . import store
from .build import build
from .provider import ProviderError, RateLimited, make_provider

APP = "markets"
PROVIDER = None  # tests inject a provider here


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def refresh(conn: sqlite3.Connection, symbols: list[str], provider, pause: float = 1.0, log=log) -> tuple[int, list[str]]:
    """Fetch each symbol (full history on first sight, else the compact last 100 days). Returns (bars written, errors)."""
    n, errors = 0, []
    for i, sym in enumerate(symbols):
        if i:
            time.sleep(pause)
        try:
            full = store.last_date(conn, sym) is None
            bars = provider.fetch_daily(sym, full=full)
            n += store.upsert_bars(conn, sym, bars)
            log(f"  {sym}: {len(bars)} bars ({'full' if full else 'compact'}), latest {bars[-1].date if bars else '-'}")
        except RateLimited as e:
            errors.append(str(e))
            log(f"  {sym}: rate limited; stopping for today")
            break
        except (ProviderError, OSError, ValueError) as e:
            errors.append(f"{sym}: {e}")
            log(f"  {sym}: FAILED {e}")
    return n, errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", help="refresh one symbol only")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    conn = db.connect(args.db)
    db.init(conn)
    cfg = store.load_cfg()
    symbols = [args.symbol.upper()] if args.symbol else [w["symbol"] for w in cfg.get("watchlist", [])]
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, 'daily')", (APP,))
    conn.commit()
    run_id = cur.lastrowid
    log(f"markets run {run_id}: {len(symbols)} symbols")
    try:
        provider = PROVIDER or make_provider(cfg.get("provider", "alphavantage"), secret("ALPHAVANTAGE_API_KEY"))
        n, errors = refresh(conn, symbols, provider)
        from pathlib import Path

        build(conn, site_root=Path(args.site) if args.site else None, log=log)
        status = "ok" if not errors else ("failed" if n == 0 and errors else "partial")
        conn.execute("UPDATE runs SET finished_at=?, status=?, n_items=?, n_new=?, error=? WHERE id=?",
                     (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), status, len(symbols), n, " | ".join(errors) or None, run_id))
        conn.commit()
        log(f"markets run {run_id} {status}: {n} bars written" + (f" — {' | '.join(errors)}" if errors else ""))
        return 0 if status != "failed" else 1
    except Exception as e:  # noqa: BLE001
        conn.execute("UPDATE runs SET finished_at=?, status='failed', error=? WHERE id=?",
                     (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), f"{type(e).__name__}: {e}", run_id))
        conn.commit()
        log(f"markets run {run_id} FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
