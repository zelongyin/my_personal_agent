"""Markets pipeline: fetch daily closes for the watchlist → prices table → Markets page. No LLM.

    python -m apps.markets.run            # scheduled (markets.timer 14:30 PT, after the US close)
    python -m apps.markets.run --symbol X # one symbol now (used when the owner adds a ticker)
    python -m apps.markets.run --backfill # redo the one-time full-history pull for every watchlist symbol

History: the first time a symbol is seen, the history provider (config/markets.yaml: history_provider) pulls its
full daily history once; afterwards the daily provider adds the newest bars. Prices are never deleted, so a symbol
removed from the watchlist keeps its archive and comes back complete if re-added.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
import time

from core import db, schedules
from core.config import scrub, secret
from core.items import get_watermark, set_watermark, utcnow

from . import store
from .build import build
from .provider import KEY_ENV, ProviderError, RateLimited, make_provider

APP = "markets"
PROVIDER = None  # tests inject a provider here
HISTORY_PROVIDER = None


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def providers(cfg: dict):
    """(daily provider, history provider or None). The history provider is optional: no key → None."""
    daily = PROVIDER or make_provider(cfg.get("provider", "alphavantage"), secret(KEY_ENV[cfg.get("provider", "alphavantage")]))
    if HISTORY_PROVIDER:
        return daily, HISTORY_PROVIDER
    name = cfg.get("history_provider")
    if not name or not secret(KEY_ENV.get(name, "")):
        return daily, None
    return daily, make_provider(name, secret(KEY_ENV[name]))


def backfill(conn: sqlite3.Connection, symbols: list[str], provider, force: bool = False, pause: float = 61.0, log=log) -> tuple[int, list[str]]:
    """One full-history pull per symbol, once (remembered in source_state as backfill:SYMBOL). Returns (bars, errors)."""
    n, errors, done = 0, [], 0
    for sym in symbols:
        if not force and get_watermark(conn, APP, f"backfill:{sym}"):
            continue
        if done and done % 8 == 0:
            time.sleep(pause)  # Twelve Data free tier: 8 requests per minute → wait a minute after every 8
        done += 1
        try:
            bars = provider.fetch_daily(sym, full=True)
            n += store.upsert_bars(conn, sym, bars)
            set_watermark(conn, APP, f"backfill:{sym}", utcnow())
            conn.commit()
            log(f"  {sym}: history {len(bars)} bars, {bars[0].date if bars else '-'} → {bars[-1].date if bars else '-'}")
        except RateLimited as e:
            errors.append(str(e))
            log(f"  {sym}: history rate limited; will retry next run")
            break
        except (ProviderError, OSError, ValueError) as e:
            errors.append(f"{sym}: history {e}")
            log(f"  {sym}: history FAILED {e}")
    return n, errors


def refresh(conn: sqlite3.Connection, symbols: list[str], provider, pause: float | None = None, log=log) -> tuple[int, list[str]]:
    """Fetch the newest bars for each symbol (compact: last 100 days). Returns (bars written, errors)."""
    n, errors = 0, []
    pause = getattr(provider, "pause", 1.0) if pause is None else pause
    for i, sym in enumerate(symbols):
        if i and i % 8 == 0 and pause >= 7:
            time.sleep(60)  # Twelve Data: 8 credits per minute
        elif i and pause < 7:
            time.sleep(pause)
        try:
            bars = provider.fetch_daily(sym)
            n += store.upsert_bars(conn, sym, bars)
            log(f"  {sym}: {len(bars)} bars, latest {bars[-1].date if bars else '-'}")
        except RateLimited as e:
            errors.append(str(e))
            log(f"  {sym}: rate limited; stopping for today")
            break
        except (ProviderError, OSError, ValueError) as e:
            errors.append(f"{sym}: {e}")
            log(f"  {sym}: FAILED {e}")
    return n, errors


def intraday(conn: sqlite3.Connection, symbols: list[str], provider, log=log) -> tuple[int, list[str], bool]:
    """Write each symbol's last price into today's row. Returns (written, errors, market_was_open).

    Nothing is written when the exchange is shut: the 14:30 run owns the real close, and a stale quote
    must not overwrite it. That also makes holidays and early closes a no-op without a calendar."""
    if not hasattr(provider, "fetch_quotes"):
        return 0, [f"{provider.name} has no intraday quotes"], False
    quotes = provider.fetch_quotes(symbols)
    if not quotes:
        return 0, ["no quotes returned"], False
    if not any(q.market_open for q in quotes):
        log("  market closed; nothing written")
        return 0, [], False
    n = 0
    for q in quotes:
        day = (q.at or "")[:10] or dt.date.today().isoformat()
        store.upsert_quote(conn, q.symbol, day, q.price)
        n += 1
    missing = sorted(set(symbols) - {q.symbol for q in quotes})
    log(f"  {n} symbols priced, latest stamp {max(q.at for q in quotes)}")
    return n, ([f"no quote for {', '.join(missing)}"] if missing else []), True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", help="refresh one symbol only")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    ap.add_argument("--backfill", action="store_true", help="redo the full-history pull even if done before")
    ap.add_argument("--intraday", action="store_true",
                    help="market hours: refresh today's last price only (no history, no backfill)")
    args = ap.parse_args(argv)
    conn = db.connect(args.db)
    db.init(conn)
    cfg = store.load_cfg()
    symbols = [args.symbol.upper()] if args.symbol else [w["symbol"] for w in cfg.get("watchlist", [])]
    kind = "intraday" if args.intraday else "daily"
    if not schedules.enabled("markets-intraday" if kind == "intraday" else "markets"):
        log(f"markets: {kind} paused in Settings; nothing run")
        return 0
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, ?)", (APP, kind))
    conn.commit()
    run_id = cur.lastrowid
    log(f"markets {kind} run {run_id}: {len(symbols)} symbols")
    try:
        provider, history = providers(cfg)
        if args.intraday:
            from pathlib import Path

            n, errors, open_now = intraday(conn, symbols, provider, log=log)
            errors = [scrub(e) for e in errors]
            if open_now:
                build(conn, site_root=Path(args.site) if args.site else None, log=log)
            status = "ok" if not errors else ("failed" if n == 0 else "partial")
            conn.execute("UPDATE runs SET finished_at=?, status=?, n_items=?, n_new=?, error=? WHERE id=?",
                         (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), status, len(symbols), n,
                          " | ".join(errors) or None, run_id))
            conn.commit()
            log(f"markets {kind} run {run_id} {status}: {n} prices")
            return 0 if status != "failed" else 1
        n, errors = 0, []
        if history:
            n, errors = backfill(conn, symbols, history, force=args.backfill, log=log)
        elif cfg.get("history_provider"):
            log(f"  history backfill skipped: {KEY_ENV.get(cfg['history_provider'], '?')} not set")
        n2, errors2 = refresh(conn, symbols, provider)
        n, errors = n + n2, [scrub(e) for e in errors + errors2]  # provider messages can echo the API key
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
                     (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), scrub(f"{type(e).__name__}: {e}"), run_id))
        conn.commit()
        log(f"markets run {run_id} FAILED: {scrub(str(e))}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
