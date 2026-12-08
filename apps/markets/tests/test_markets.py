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
    bars = AlphaVantage("k", transport()).fetch_daily("SPY")
    assert len(bars) == 300 and bars[0].date < bars[-1].date and bars[-1].date == "2026-11-06"


def test_provider_errors():
    try:
        AlphaVantage("k", transport({"Information": "Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day."})).fetch_daily("X")
    except RateLimited:
        pass
    else:
        raise AssertionError("expected RateLimited")
    try:
        AlphaVantage("k", transport({"Information": "We have detected your API key as K and our standard API rate limit is 25 requests per day. Please subscribe to any of the premium plans"})).fetch_daily("X")
    except RateLimited:
        pass
    else:
        raise AssertionError("expected RateLimited (daily cap message mentioning premium)")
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


def test_sma_series_and_read():
    from apps.markets.indicators import ma_read, sma_series

    xs = [float(i) for i in range(1, 61)]
    s = sma_series(xs, 20)
    assert s[18] is None and s[19] == 10.5 and s[-1] == 50.5
    dates = [f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(60)]
    assert "Price above all available averages" in ma_read(dates, xs)
    assert ma_read(dates[:5], xs[:5]).startswith("Not enough history")


def td_payload(n=1200, start=50.0):
    import datetime as dt
    vals, d, p = [], dt.date(2026, 11, 9), start
    for i in range(n):
        while d.weekday() >= 5:
            d -= dt.timedelta(days=1)
        p = p * (1 + (0.001 if i % 4 else -0.002))
        vals.append({"datetime": d.isoformat(), "open": f"{p:.2f}", "high": f"{p*1.01:.2f}", "low": f"{p*0.99:.2f}", "close": f"{p:.2f}", "volume": "500"})
        d -= dt.timedelta(days=1)
    return {"meta": {"symbol": "X"}, "values": vals, "status": "ok"}


def test_twelvedata_parses_full_and_errors():
    from apps.markets.provider import TwelveData

    bars = TwelveData("k", transport(td_payload())).fetch_daily("X", full=True)
    assert len(bars) == 1200 and bars[0].date < bars[-1].date and bars[-1].date == "2026-11-09"
    try:
        TwelveData("k", transport({"code": 429, "message": "You have run out of API credits", "status": "error"})).fetch_daily("X")
    except RateLimited:
        pass
    else:
        raise AssertionError("expected RateLimited")
    try:
        TwelveData("k", transport({"code": 400, "message": "symbol not found", "status": "error"})).fetch_daily("X")
    except ProviderError:
        pass
    else:
        raise AssertionError("expected ProviderError")


class Counting:
    supports_full = True

    def __init__(self):
        self.calls = []

    def fetch_daily(self, symbol, full=False):
        self.calls.append((symbol, full))
        from apps.markets.provider import TwelveData
        return TwelveData("k", transport(td_payload(400))).fetch_daily(symbol, full=True)


def test_backfill_runs_once_per_symbol_and_keeps_deleted(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    hist = Counting()
    n, errors = mrun.backfill(conn, ["AAA", "BBB"], hist, pause=0, log=lambda *_: None)
    assert n == 800 and not errors and hist.calls == [("AAA", True), ("BBB", True)]
    n, errors = mrun.backfill(conn, ["AAA", "BBB", "CCC"], hist, pause=0, log=lambda *_: None)
    assert n == 400 and hist.calls[-1] == ("CCC", True)  # only the new symbol is pulled
    store.remove_symbol("AAA", path=tmp_path / "m.yaml")
    assert conn.execute("SELECT COUNT(*) FROM prices WHERE symbol='AAA'").fetchone()[0] == 400  # archive kept
    n, _ = mrun.backfill(conn, ["AAA"], hist, force=True, pause=0, log=lambda *_: None)
    assert hist.calls[-1] == ("AAA", True)


def test_watchlist_reorder_keeps_unnamed_at_the_end(tmp_path):
    from apps.markets import store
    f = tmp_path / "markets.yaml"
    f.write_text("watchlist:\n- symbol: SPY\n- symbol: QQQ\n  name: Nasdaq\n- symbol: NVDA\n- symbol: IBM\n")
    wl = store.reorder(["nvda", "SPY"], f)
    assert [w["symbol"] for w in wl] == ["NVDA", "SPY", "QQQ", "IBM"] and wl[2]["name"] == "Nasdaq"
    assert [w["symbol"] for w in store.watchlist(f)] == ["NVDA", "SPY", "QQQ", "IBM"]


# --- intraday refresh during market hours -------------------------------------------------------------

def quote_payload(symbols, price=100.0, open_now=True):
    def one(sym, i):
        return {"symbol": sym, "close": f"{price + i:.2f}", "previous_close": f"{price:.2f}",
                "datetime": "2026-11-13", "is_market_open": open_now}
    if len(symbols) == 1:
        return one(symbols[0], 0)
    return {s: one(s, i) for i, s in enumerate(symbols)}


def quote_transport(open_now=True, seen=None):
    def handler(req: httpx.Request) -> httpx.Response:
        syms = req.url.params["symbol"].split(",")
        if seen is not None:
            seen.append(syms)
        return httpx.Response(200, json=quote_payload(syms, open_now=open_now))
    return httpx.MockTransport(handler)


def test_quotes_are_batched_to_the_per_minute_credit_cap():
    from apps.markets.provider import TwelveData

    seen, naps = [], []
    td = TwelveData("k", quote_transport(seen=seen))
    syms = [f"S{i}" for i in range(9)]
    quotes = td.fetch_quotes(syms, sleep=naps.append)
    assert [len(c) for c in seen] == [8, 1]          # 9 symbols = 9 credits, over the cap of 8 a minute
    assert naps == [td.batch_pause]                   # one pause, between the two chunks
    assert [q.symbol for q in quotes] == syms


def test_a_shut_exchange_costs_one_request_and_writes_nothing(tmp_path):
    from apps.markets import run as mrun
    from apps.markets.provider import TwelveData

    seen = []
    td = TwelveData("k", quote_transport(open_now=False, seen=seen))
    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    n, errors, open_now = mrun.intraday(conn, [f"S{i}" for i in range(9)], td, log=lambda *_: None)
    assert (n, errors, open_now) == (0, [], False)
    assert len(seen) == 1                             # stopped after the first chunk
    assert conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 0


def test_intraday_updates_todays_row_without_losing_the_days_range(tmp_path):
    from apps.markets import run as mrun
    from apps.markets.provider import Bar, TwelveData

    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    store.upsert_bars(conn, "SPY", [Bar("2026-11-13", 90.0, 95.0, 88.0, 94.0, 10)])
    td = TwelveData("k", quote_transport())           # quote returns 100.00 for the first symbol
    n, errors, open_now = mrun.intraday(conn, ["SPY"], td, log=lambda *_: None)
    assert (n, errors, open_now) == (1, [], True)
    r = conn.execute("SELECT open, high, low, close FROM prices WHERE symbol='SPY'").fetchone()
    assert r["close"] == 100.0        # last price so far
    assert r["high"] == 100.0         # the day's high widened
    assert r["low"] == 88.0           # the low and the open are kept
    assert r["open"] == 90.0


def test_an_implausible_newest_volume_waits_for_the_settled_count(tmp_path):
    """The provider's newest daily bar carried about ten times the real volume (NVDA 2.9 billion, 2026-12-07), which
    a post read as a 9x day. It is stored as unknown until a later run settles it; older bars and sane days are kept."""
    from apps.markets import store as mstore
    from apps.markets.provider import Bar
    from core import db

    c = db.connect(tmp_path / "m.sqlite")
    db.init(c)
    days = [Bar(f"2026-11-{d:02d}", 1, 1, 1, 1, 300_000_000) for d in range(2, 28)]
    mstore.upsert_bars(c, "NVDA", days + [Bar("2026-11-30", 1, 1, 1, 1, 2_900_000_000)])
    vol = lambda d: c.execute("SELECT volume FROM prices WHERE symbol='NVDA' AND date=?", (d,)).fetchone()[0]  # noqa: E731
    assert vol("2026-11-30") == 0 and vol("2026-11-27") == 300_000_000
    mstore.upsert_bars(c, "NVDA", [Bar("2026-11-30", 1, 1, 1, 1, 340_000_000), Bar("2026-12-01", 1, 1, 1, 1, 900_000_000)])
    assert vol("2026-11-30") == 340_000_000 and vol("2026-12-01") == 900_000_000  # settled; a 3x day is real
