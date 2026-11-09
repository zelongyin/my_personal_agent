import httpx

from apps.markets import run as mrun
from apps.markets import store
from apps.markets.indicators import figures, macd, rsi, sma, sparkline
from apps.markets.provider import AlphaVantage, ProviderError, RateLimited
from core import db


def av_payload(n=300, start=100.0):
    import datetime as dt
    ts, d, p = {}, dt.date(2026, 11, 6), start
    for i in range(n):
        while d.weekday() >= 5:
            d -= dt.timedelta(days=1)
        p = p * (1 + (0.002 if i % 3 else -0.003))
        ts[d.isoformat()] = {"1. open": f"{p:.2f}", "2. high": f"{p*1.01:.2f}", "3. low": f"{p*0.99:.2f}", "4. close": f"{p:.2f}", "5. volume": "1000"}
        d -= dt.timedelta(days=1)
    return {"Meta Data": {}, "Time Series (Daily)": ts}


def transport(payload=None, status=200):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=payload if payload is not None else av_payload())
    return httpx.MockTransport(handler)


def test_provider_parses_and_sorts():
    bars = AlphaVantage("k", transport()).fetch_daily("SPY", full=True)
    assert len(bars) == 300 and bars[0].date < bars[-1].date and bars[-1].date == "2026-11-06"


def test_provider_errors():
    try:
        AlphaVantage("k", transport({"Information": "Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day."})).fetch_daily("X")
    except RateLimited:
        pass
    else:
        raise AssertionError("expected RateLimited")
    try:
        AlphaVantage("k", transport({"Error Message": "Invalid API call"})).fetch_daily("X")
    except ProviderError:
        pass
    else:
        raise AssertionError("expected ProviderError")


def test_indicators_basic():
    xs = [float(i) for i in range(1, 301)]
    assert sma(xs, 20) == 290.5 and rsi(xs) == 100.0 and macd(xs)[0] > 0
    f = figures([f"2026-{(i % 12) + 1:02d}-01" for i in range(300)], xs)
    assert f["last"] == 300 and f["trend"] == "up" and f["hi52"] == 300 and f["max_drawdown"] == 0
    assert sparkline(xs).startswith("<svg") and "var(--ok)" in sparkline(xs)


def test_run_and_add_remove(tmp_path, monkeypatch):
    cfg = tmp_path / "markets.yaml"
    cfg.write_text("provider: alphavantage\nwatchlist:\n- symbol: SPY\n  name: S&P\n")
    monkeypatch.setattr(store, "CFG", cfg)
    provider = AlphaVantage("k", transport())
    dbp, site = tmp_path / "m.sqlite", tmp_path / "site"
    monkeypatch.setattr(mrun, "PROVIDER", provider)
    assert mrun.main(["--db", str(dbp), "--site", str(site)]) == 0
    conn = db.connect(dbp)
    assert conn.execute("SELECT status, n_new FROM runs WHERE app='markets'").fetchone()[:2] == ("ok", 300)
    n2, _ = mrun.refresh(conn, ["SPY"], provider, pause=0)   # idempotent upsert: no new rows
    assert conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 300
    page = mrun.build(conn, site_root=site, log=lambda *_: None)
    html = page.read_text()
    assert "SPY" in html and "RSI 14" in html and "<svg" in html
    assert store.add_symbol("qqq", "Nasdaq")[1]["symbol"] == "QQQ"
    assert [w["symbol"] for w in store.remove_symbol("spy")] == ["QQQ"]
