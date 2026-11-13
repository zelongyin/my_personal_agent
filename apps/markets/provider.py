"""Daily price providers (official APIs, free keys). Interface: fetch_daily(symbol, full).

- Alpha Vantage: daily refresh; the free tier returns the last 100 trading days only (full history is premium).
- Twelve Data: one-time history backfill (free tier: up to 5000 daily bars per request, 8 requests/minute, 800/day).
"""
from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass

import httpx

AV_URL = "https://www.alphavantage.co/query"
TD_URL = "https://api.twelvedata.com/time_series"
TD_QUOTE = "https://api.twelvedata.com/quote"
KEY_ENV = {"alphavantage": "ALPHAVANTAGE_API_KEY", "twelvedata": "TWELVEDATA_API_KEY"}


@dataclass(frozen=True)
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass(frozen=True)
class Quote:
    """One symbol's last price while the session runs."""

    symbol: str
    price: float
    previous_close: float | None
    at: str           # exchange-local stamp the provider put on it
    market_open: bool


class ProviderError(RuntimeError):
    pass


class RateLimited(ProviderError):
    pass


class AlphaVantage:
    name = "alphavantage"
    supports_full = False
    pause = 1.0  # seconds between requests

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        if not api_key:
            raise ProviderError("ALPHAVANTAGE_API_KEY is not set in .env")
        self.key = api_key
        self.transport = transport

    def fetch_daily(self, symbol: str, full: bool = False) -> list[Bar]:
        # `full` (20 years) is a premium feature since 2026; the free tier returns the last 100 trading days.
        # History accumulates in the prices table from daily runs, so the 200-day figures fill in over time.
        params = {"function": "TIME_SERIES_DAILY", "symbol": symbol, "apikey": self.key,
                  "outputsize": "compact", "datatype": "json"}
        with httpx.Client(timeout=30, transport=self.transport) as c:
            r = c.get(AV_URL, params=params)
        if r.status_code != 200:
            raise ProviderError(f"{symbol}: HTTP {r.status_code}")
        data = r.json()
        if "Time Series (Daily)" not in data:
            msg = data.get("Note") or data.get("Information") or data.get("Error Message") or str(data)[:200]
            low = msg.lower()
            if "rate limit" in low or "requests per day" in low or "call frequency" in low:
                raise RateLimited(f"{symbol}: {msg[:160]}")
            raise ProviderError(f"{symbol}: {msg[:160]}")
        bars = []
        for date, v in data["Time Series (Daily)"].items():
            try:
                bars.append(Bar(date, float(v["1. open"]), float(v["2. high"]), float(v["3. low"]),
                                float(v["4. close"]), int(float(v.get("5. volume", 0)))))
            except (KeyError, ValueError):
                continue
        bars.sort(key=lambda b: b.date)
        return bars


class TwelveData:
    name = "twelvedata"
    supports_full = True
    pause = 7.5  # free tier: 8 credits per minute

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        if not api_key:
            raise ProviderError("TWELVEDATA_API_KEY is not set in .env")
        self.key = api_key
        self.transport = transport

    # One credit per symbol and 8 a minute on the basic plan, so a longer watchlist goes in chunks a minute
    # apart. Measured 2026-11-12: a 9-symbol batch returns 429, an 8-symbol one does not.
    batch = 8
    batch_pause = 61.0

    def fetch_quotes(self, symbols: list[str], sleep=time.sleep) -> list[Quote]:
        """Last price for each symbol, in as few requests as the per-minute credit cap allows.

        Stops after the first chunk when it says the exchange is shut, so a holiday costs one request
        rather than one per symbol."""
        out: list[Quote] = []
        chunks = [symbols[i:i + self.batch] for i in range(0, len(symbols), self.batch)]
        for n, chunk in enumerate(chunks):
            if n:
                sleep(self.batch_pause)
            with httpx.Client(timeout=30, transport=self.transport) as c:
                r = c.get(TD_QUOTE, params={"symbol": ",".join(chunk), "apikey": self.key})
            try:
                data = r.json()
            except ValueError as e:
                raise ProviderError(f"quote: HTTP {r.status_code}, not JSON") from e
            if isinstance(data, dict) and data.get("status") == "error":
                msg = str(data.get("message") or data)[:160]
                raise (RateLimited if data.get("code") == 429 else ProviderError)(f"quote: {msg}")
            # one symbol comes back flat, several come back keyed by symbol
            rows = list(data.values()) if len(chunk) > 1 else [data]
            for v in rows:
                if not isinstance(v, dict) or v.get("status") == "error" or v.get("close") in (None, ""):
                    continue
                try:
                    out.append(Quote(v["symbol"], float(v["close"]),
                                     float(v["previous_close"]) if v.get("previous_close") else None,
                                     str(v.get("datetime") or ""), bool(v.get("is_market_open"))))
                except (KeyError, ValueError):
                    continue
            if out and not any(q.market_open for q in out):
                break
        return out

    def fetch_daily(self, symbol: str, full: bool = False) -> list[Bar]:
        params = {"symbol": symbol, "interval": "1day", "outputsize": 5000 if full else 100, "apikey": self.key}
        with httpx.Client(timeout=60, transport=self.transport) as c:
            r = c.get(TD_URL, params=params)
        try:
            data = r.json()
        except ValueError as e:
            raise ProviderError(f"{symbol}: HTTP {r.status_code}, not JSON") from e
        if data.get("status") == "error" or "values" not in data:
            msg = str(data.get("message") or data)[:160]
            if data.get("code") == 429:
                raise RateLimited(f"{symbol}: {msg}")
            raise ProviderError(f"{symbol}: {msg}")
        bars = []
        for v in data["values"]:
            try:
                bars.append(Bar(v["datetime"][:10], float(v["open"]), float(v["high"]), float(v["low"]),
                                float(v["close"]), int(float(v.get("volume") or 0))))
            except (KeyError, ValueError):
                continue
        bars.sort(key=lambda b: b.date)
        return bars


def make_provider(name: str, api_key: str, transport=None):
    if name == "alphavantage":
        return AlphaVantage(api_key, transport)
    if name == "twelvedata":
        return TwelveData(api_key, transport)
    raise ProviderError(f"unknown provider {name!r}")


def today() -> str:
    return dt.date.today().isoformat()
