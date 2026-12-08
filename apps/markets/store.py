"""Watchlist config (config/markets.yaml) and price storage helpers."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml

from core.config import ROOT

from .provider import Bar

CFG = ROOT / "config" / "markets.yaml"
HEADER = "# Markets furniture (apps/markets). Watchlist is managed from the Markets tab or by hand.\n"


def load_cfg(path: Path | None = None) -> dict:
    path = path or CFG
    return yaml.safe_load(path.read_text()) or {} if path.exists() else {}


def save_cfg(cfg: dict, path: Path | None = None) -> None:
    path = path or CFG
    tmp = path.with_suffix(".tmp")
    tmp.write_text(HEADER + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    tmp.replace(path)


def watchlist(path: Path | None = None) -> list[dict]:
    return load_cfg(path).get("watchlist", [])


def add_symbol(symbol: str, name: str = "", path: Path | None = None) -> list[dict]:
    cfg = load_cfg(path)
    wl = cfg.setdefault("watchlist", [])
    symbol = symbol.upper().strip()
    if not any(w["symbol"] == symbol for w in wl):
        wl.append({"symbol": symbol, **({"name": name.strip()} if name.strip() else {})})
        save_cfg(cfg, path)
    return wl


def remove_symbol(symbol: str, path: Path | None = None) -> list[dict]:
    cfg = load_cfg(path)
    cfg["watchlist"] = [w for w in cfg.get("watchlist", []) if w["symbol"] != symbol.upper().strip()]
    save_cfg(cfg, path)
    return cfg["watchlist"]


def reorder(symbols: list[str], path: Path | None = None) -> list[dict]:
    """Put the watchlist in the order given (the Markets tab's Edit mode); symbols not named keep their order at the end."""
    cfg = load_cfg(path)
    wl = cfg.get("watchlist", [])
    rank = {s.upper().strip(): i for i, s in enumerate(symbols)}
    cfg["watchlist"] = sorted(wl, key=lambda w: (rank.get(w["symbol"], len(rank)), wl.index(w)))
    save_cfg(cfg, path)
    return cfg["watchlist"]


PROVISIONAL_X = 5  # the newest day's volume above this many times the 20-day median is the provider's provisional count


def _sane_newest(conn: sqlite3.Connection, symbol: str, bars: list[Bar]) -> list[Bar]:
    """The provider's bar for the newest day often carries a volume about ten times the real one (NVDA 2.9 billion on
    2026-12-07; corrected to 342 million by the next run for 12-04). Over PROVISIONAL_X times the median of the 20 days
    before it, that volume is stored as 0, unknown, until a later run brings the settled count."""
    if not bars:
        return bars
    import statistics
    from dataclasses import replace

    newest = max(bars, key=lambda b: b.date)
    prior = [b.volume for b in sorted(bars, key=lambda b: b.date) if b.date < newest.date and b.volume][-20:]
    if len(prior) < 5:
        prior += [r[0] for r in conn.execute("SELECT volume FROM prices WHERE symbol = ? AND date < ? AND volume > 0"
                                             " ORDER BY date DESC LIMIT 20", (symbol, newest.date))]
        prior = prior[:20]
    if len(prior) >= 5 and newest.volume > PROVISIONAL_X * statistics.median(prior):
        return [replace(b, volume=0) if b is newest else b for b in bars]
    return bars


def upsert_bars(conn: sqlite3.Connection, symbol: str, bars: list[Bar]) -> int:
    before = conn.total_changes
    bars = _sane_newest(conn, symbol, bars)
    conn.executemany(
        "INSERT INTO prices(symbol, date, open, high, low, close, volume) VALUES (?,?,?,?,?,?,?)"
        " ON CONFLICT(symbol, date) DO UPDATE SET open=excluded.open, high=excluded.high, low=excluded.low,"
        " close=excluded.close, volume=excluded.volume",
        [(symbol, b.date, b.open, b.high, b.low, b.close, b.volume) for b in bars],
    )
    conn.commit()
    return conn.total_changes - before


def upsert_quote(conn: sqlite3.Connection, symbol: str, date: str, price: float) -> None:
    """Write the last price into today's row: `close` is "so far" until the daily run posts the real close.

    Widens the day's high and low as the session goes; `open` is whatever the first write of the day set."""
    conn.execute(
        "INSERT INTO prices(symbol, date, open, high, low, close, volume) VALUES (?,?,?,?,?,?,0)"
        " ON CONFLICT(symbol, date) DO UPDATE SET close=excluded.close,"
        " high=MAX(COALESCE(prices.high, excluded.close), excluded.close),"
        " low=MIN(COALESCE(prices.low, excluded.close), excluded.close)",
        (symbol, date, price, price, price, price),
    )
    conn.commit()


def series(conn: sqlite3.Connection, symbol: str, limit: int = 1500) -> tuple[list[str], list[float]]:
    rows = conn.execute("SELECT date, close FROM prices WHERE symbol = ? ORDER BY date DESC LIMIT ?", (symbol, limit)).fetchall()
    rows.reverse()
    return [r["date"] for r in rows], [r["close"] for r in rows]


def last_date(conn: sqlite3.Connection, symbol: str) -> str | None:
    r = conn.execute("SELECT MAX(date) AS d FROM prices WHERE symbol = ?", (symbol,)).fetchone()
    return r["d"] if r else None
