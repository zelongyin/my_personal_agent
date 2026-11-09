"""Daily price providers. Only Alpha Vantage for now (official API, free key). Interface: fetch_daily(symbol, full)."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import httpx

AV_URL = "https://www.alphavantage.co/query"


@dataclass(frozen=True)
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class ProviderError(RuntimeError):
    pass


class RateLimited(ProviderError):
    pass


class AlphaVantage:
    name = "alphavantage"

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
            if ("rate limit" in msg.lower() or "25 requests" in msg or "call frequency" in msg.lower()) and "premium" not in msg.lower():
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


def make_provider(name: str, api_key: str, transport=None):
    if name == "alphavantage":
        return AlphaVantage(api_key, transport)
    raise ProviderError(f"unknown provider {name!r}")


def today() -> str:
    return dt.date.today().isoformat()
