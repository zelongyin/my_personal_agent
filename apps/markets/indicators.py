"""Common technical figures from a daily close series. Pure Python; newest value last."""
from __future__ import annotations

import datetime as dt
import math


def sma(xs: list[float], n: int) -> float | None:
    return sum(xs[-n:]) / n if len(xs) >= n else None


def ema_series(xs: list[float], n: int) -> list[float]:
    if not xs:
        return []
    k = 2 / (n + 1)
    out = [xs[0]]
    for x in xs[1:]:
        out.append(x * k + out[-1] * (1 - k))
    return out


def rsi(xs: list[float], n: int = 14) -> float | None:
    if len(xs) < n + 1:
        return None
    gains, losses = [], []
    for a, b in zip(xs[-n - 1:-1], xs[-n:], strict=True):
        d = b - a
        gains.append(max(d, 0))
        losses.append(max(-d, 0))
    ag, al = sum(gains) / n, sum(losses) / n
    if al == 0:
        return 100.0
    return 100 - 100 / (1 + ag / al)


def macd(xs: list[float]) -> tuple[float, float, float] | None:
    """(macd, signal, histogram) with 12/26/9."""
    if len(xs) < 35:
        return None
    line = [a - b for a, b in zip(ema_series(xs, 12), ema_series(xs, 26), strict=True)]
    sig = ema_series(line[25:], 9)  # start the signal once the 26-EMA is meaningful
    return line[-1], sig[-1], line[-1] - sig[-1]


def bollinger(xs: list[float], n: int = 20, k: float = 2.0) -> tuple[float, float, float] | None:
    if len(xs) < n:
        return None
    w = xs[-n:]
    m = sum(w) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in w) / n)
    return m - k * sd, m, m + k * sd


def pct(a: float | None, b: float | None) -> float | None:
    return None if not a or b is None else (b / a - 1) * 100


def figures(dates: list[str], closes: list[float]) -> dict:
    """All figures for the table and the detail card. Lists are oldest→newest."""
    if not closes:
        return {}
    last = closes[-1]
    year = dates[-1][:4]
    ytd_base = next((c for d, c in zip(dates, closes, strict=True) if d >= f"{year}-01-01"), None)
    hi52, lo52 = max(closes[-252:]), min(closes[-252:])  # over the available range when < 252 bars
    range_days = min(len(closes), 252)
    peak, mdd = closes[0], 0.0
    for c in closes:
        peak = max(peak, c)
        mdd = min(mdd, c / peak - 1)
    s20, s50, s200 = sma(closes, 20), sma(closes, 50), sma(closes, 200)
    bb = bollinger(closes)
    m = macd(closes)
    return {
        "last": last, "date": dates[-1],
        "chg_1d": pct(closes[-2], last) if len(closes) > 1 else None,
        "chg_1w": pct(closes[-6], last) if len(closes) > 5 else None,
        "chg_1m": pct(closes[-22], last) if len(closes) > 21 else None,
        "chg_3m": pct(closes[-64], last) if len(closes) > 63 else None,
        "chg_ytd": pct(ytd_base, last),
        "chg_1y": pct(closes[-253], last) if len(closes) > 252 else None,
        "sma20": s20, "sma50": s50, "sma200": s200,
        "vs_sma50": pct(s50, last), "vs_sma200": pct(s200, last),
        "rsi14": rsi(closes),
        "macd": m[0] if m else None, "macd_signal": m[1] if m else None, "macd_hist": m[2] if m else None,
        "bb_low": bb[0] if bb else None, "bb_high": bb[2] if bb else None,
        "bb_pos": None if not bb or bb[2] == bb[0] else (last - bb[0]) / (bb[2] - bb[0]) * 100,
        "hi52": hi52, "lo52": lo52, "off_hi52": pct(hi52, last), "max_drawdown": mdd * 100, "range_days": range_days,
        "trend": "up" if s50 and s200 and s50 > s200 else ("down" if s50 and s200 else None),
        "stale_days": (dt.date.today() - dt.date.fromisoformat(dates[-1])).days,
    }


def sparkline(closes: list[float], w: int = 120, h: int = 32) -> str:
    """Inline SVG path of the last `n` closes, colored by the period's direction."""
    xs = closes[-126:]  # ~6 months
    if len(xs) < 2:
        return ""
    lo, hi = min(xs), max(xs)
    span = (hi - lo) or 1.0
    pts = [f"{i * w / (len(xs) - 1):.1f},{h - (x - lo) / span * (h - 2) - 1:.1f}" for i, x in enumerate(xs)]
    color = "var(--ok)" if xs[-1] >= xs[0] else "var(--bad)"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" preserveAspectRatio="none">'
            f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{" ".join(pts)}"/></svg>')


def sma_series(xs: list[float], n: int) -> list[float | None]:
    """Simple moving average aligned to xs (None during the warm-up)."""
    out: list[float | None] = [None] * len(xs)
    if len(xs) < n:
        return out
    s = sum(xs[:n])
    out[n - 1] = s / n
    for i in range(n, len(xs)):
        s += xs[i] - xs[i - n]
        out[i] = s / n
    return out


MA_WINDOWS = (20, 50, 200)


def ma_read(dates: list[str], closes: list[float]) -> str:
    """One plain sentence on price vs. the moving averages and the latest 20/50 cross."""
    if len(closes) < 21:
        return "Not enough history for moving averages yet."
    last = closes[-1]
    mas = {n: sma_series(closes, n) for n in MA_WINDOWS}
    above = [f"{n}d" for n in MA_WINDOWS if mas[n][-1] is not None and last > mas[n][-1]]
    below = [f"{n}d" for n in MA_WINDOWS if mas[n][-1] is not None and last <= mas[n][-1]]
    parts = []
    if above and not below:
        parts.append("Price above all available averages")
    elif below and not above:
        parts.append("Price below all available averages")
    else:
        parts.append(f"Price above the {', '.join(above)} but below the {', '.join(below)} average")
    s20, s50 = mas[20], mas[50]
    cross = None
    for i in range(len(closes) - 1, 0, -1):
        if s20[i] is None or s50[i] is None or s20[i - 1] is None or s50[i - 1] is None:
            break
        if (s20[i] > s50[i]) != (s20[i - 1] > s50[i - 1]):
            cross = ("up" if s20[i] > s50[i] else "down", dates[i])
            break
    if s20[-1] is not None and s50[-1] is not None:
        rel = "above" if s20[-1] > s50[-1] else "below"
        parts.append(f"20d {rel} 50d" + (f" since {cross[1]} ({'bullish' if cross[0] == 'up' else 'bearish'} cross)" if cross else ""))
    return ". ".join(parts) + "."


def chart(dates: list[str], closes: list[float], w: int = 640, h: int = 240, show: int = 252) -> str:
    """Inline SVG: the last `show` closes (~1 year) with 20/50/200-day SMAs computed on the full history."""
    if len(closes) < 2:
        return ""
    pad_l, pad_r, pad_t, pad_b = 6, 46, 8, 22
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    series = {n: sma_series(closes, n)[-show:] for n in MA_WINDOWS}
    dates, closes = dates[-show:], closes[-show:]
    ys = closes + [v for s in series.values() for v in s if v is not None]
    lo, hi = min(ys), max(ys)
    span = (hi - lo) or 1.0
    lo -= span * 0.04
    hi += span * 0.04
    span = hi - lo
    n = len(closes)

    def x(i: int) -> float:
        return pad_l + i * pw / (n - 1)

    def y(v: float) -> float:
        return pad_t + (hi - v) / span * ph

    def path(vals: list[float | None]) -> str:
        pts = [(x(i), y(v)) for i, v in enumerate(vals) if v is not None]
        return " ".join(f"{'M' if k == 0 else 'L'}{px:.1f},{py:.1f}" for k, (px, py) in enumerate(pts))

    out = [f'<svg class="mkc" viewBox="0 0 {w} {h}" role="img" aria-label="Close price with 20, 50 and 200-day moving averages">']
    # gridlines + y labels (4 steps)
    for k in range(4):
        v = lo + span * (k + 0.5) / 4
        out.append(f'<line class="grid" x1="{pad_l}" x2="{w - pad_r}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                   f'<text class="lbl" x="{w - pad_r + 4}" y="{y(v) + 3:.1f}">{v:,.{0 if hi >= 100 else 2}f}</text>')
    # x labels at month changes
    for i in range(1, n):
        if dates[i][:7] != dates[i - 1][:7]:
            out.append(f'<text class="lbl" x="{x(i):.1f}" y="{h - 6}" text-anchor="middle">'
                       f'{dt.date.fromisoformat(dates[i]).strftime("%b")}</text>')
    for nn in MA_WINDOWS:
        p = path(series[nn])
        if p:
            out.append(f'<path class="ma ma{nn}" d="{p}"/>')
    out.append(f'<path class="px" d="{path(closes)}"/>')
    # end labels: price (left of the right gutter) sits on the price line
    out.append(f'<circle class="dot" cx="{x(n - 1):.1f}" cy="{y(closes[-1]):.1f}" r="3"/>')
    # hover layer: data embedded for the page script
    rows = [f"{d}|{c:.2f}|" + "|".join("" if series[nn][i] is None else f"{series[nn][i]:.2f}" for nn in MA_WINDOWS)
            for i, (d, c) in enumerate(zip(dates, closes, strict=True))]
    out.append(f'<g class="hover" data-rows="{";".join(rows)}" data-pl="{pad_l}" data-pw="{pw}">'
               f'<line class="cross" x1="0" x2="0" y1="{pad_t}" y2="{pad_t + ph}" visibility="hidden"/></g>')
    out.append(f'<rect class="hit" x="{pad_l}" y="{pad_t}" width="{pw}" height="{ph}" fill="transparent"/></svg>')
    return "".join(out)
