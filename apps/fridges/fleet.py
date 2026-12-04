"""Read the lab's cryostat fleet from its own JSON API and shape it for one page.

`fleet.circuitqed.com` is the owner's lab site: a single-page app over an open JSON API, so the house reads
the API and lays the numbers out itself rather than embedding their page. No model, no key. `/api/logbook`
needs a sign-in and is left alone; everything here is what the site serves to anyone.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import yaml

from core.config import ROOT

CFG = ROOT / "config" / "fridges.yaml"
SNAPSHOT = ROOT / "data" / "fridges.json"
# how far through a cooldown each phase is, for sorting and for the colour of the chip
PHASES = {"base": 0, "cooling": 1, "precool": 2, "warming": 3, "warm": 4, "": 5}
ROLE_ORDER = ("base", "still", "4k", "50k", "p_ovc", "p_still", "flow", "compressor")


def cfg(path: Path | None = None) -> dict:
    path = path or CFG
    return (yaml.safe_load(path.read_text()) or {}) if path.exists() else {}


def fetch_sparks(client, base_url: str) -> dict:
    """24 h of base and 4 K per fridge, as the site serves it: {id: {series: {t: [...], v: [...]}}}."""
    r = client.get(base_url.rstrip("/") + "/api/fleet/sparks")
    r.raise_for_status()
    d = r.json()
    return d if isinstance(d, dict) else {}


def fetch(client, base_url: str) -> dict:
    """The fleet as the site serves it. Raises on a bad answer; the caller records it as a failed run."""
    r = client.get(base_url.rstrip("/") + "/api/fleet")
    r.raise_for_status()
    d = r.json()
    if not isinstance(d, dict) or "cryostats" not in d:
        raise ValueError("unexpected answer from /api/fleet")
    return d


def temp(value, unit: str) -> str:
    """A temperature a physicist reads at a glance: millikelvin under 1 K, kelvin above."""
    if value is None:
        return "–"
    if unit == "K":
        return f"{value * 1000:.1f} mK" if value < 1 else (f"{value:.1f} K" if value < 100 else f"{value:.0f} K")
    return f"{value:g} {unit}".strip()


def reading(roles: dict, role: str) -> dict | None:
    r = (roles or {}).get(role)
    if not isinstance(r, dict) or r.get("value") is None:
        return None
    return {"label": r.get("label") or role, "text": temp(r["value"], r.get("unit") or ""),
            "value": r["value"], "unit": r.get("unit") or "", "kind": r.get("kind") or ""}


def shape(raw: dict, stale_minutes: int = 20, now: float | None = None, sparks: dict | None = None) -> list[dict]:
    """One row per cryostat, worst news first: alarms, then stale, then furthest from base, then by name."""
    now = raw.get("now") if now is None else now
    out = []
    for c in raw.get("cryostats") or []:
        roles = c.get("roles") or {}
        last = c.get("last_data") or c.get("last_seen")
        age_min = ((now - last) / 60) if (now and last) else None
        alarms = [a for a in (c.get("alarms") or [])]
        out.append({
            "id": c.get("id") or "", "name": c.get("name") or c.get("id") or "?",
            "type": c.get("type") or "", "location": c.get("location") or "",
            "phase": c.get("phase") or "", "message": (c.get("message") or "").strip(),
            "error": (c.get("error") or "").strip(),
            "base": reading(roles, "base"),
            "others": [r for r in (reading(roles, k) for k in ROLE_ORDER[1:]) if r],
            "age_min": age_min,
            "stale": bool(age_min is not None and age_min > stale_minutes),
            "alarms": alarms, "n_alarms": len(alarms),
            "spark": spark(((sparks or {}).get(c.get("id") or "") or {}).get("base")),
            "spark_4k": spark(((sparks or {}).get(c.get("id") or "") or {}).get("4k")),
        })
    out.sort(key=lambda r: (r["name"] or "").lower())
    out.sort(key=lambda r: PHASES.get(r["phase"], 9))
    out.sort(key=lambda r: (not r["n_alarms"], not r["error"], not r["stale"]))
    return out


# A sparkline is the trend half of a stat tile: 2px line, de-emphasised, with the current value as an end dot
# (dataviz: marks-and-anatomy). Geometry is worked out here so the page is plain SVG and needs no script.
SPARK_W, SPARK_H, SPARK_PAD = 72.0, 22.0, 3.0
FLAT_REL = 0.004                      # a range under 0.4% of the value is noise, not a trend
CHART_W, CHART_H = 320.0, 64.0        # the same trace, opened out behind a tap


def spark(series: dict | None, w: float = SPARK_W, h: float = SPARK_H, pad: float = SPARK_PAD) -> dict | None:
    """One series -> {d, x2, y2, lo, hi, first, last, change} in an SVG viewBox w×h, or None if there is nothing to draw.

    Flat traces are drawn down the middle rather than at an edge: a fridge holding base is the common case and
    a line pinned to the floor would read as a fall."""
    v = [x for x in ((series or {}).get("v") or []) if isinstance(x, (int, float))]
    if len(v) < 2:
        return None
    lo, hi = min(v), max(v)
    span = hi - lo
    n = len(v)
    # A trace whose whole range is a rounding error on the value is noise: autoscaling it draws a mountain
    # range out of ±0.3 K on 296 K. Below this it is drawn flat, which is what it is.
    if span <= FLAT_REL * max(abs(hi), abs(lo)):
        span = 0.0

    def y(val: float) -> float:
        if span <= 0:
            return h / 2
        return pad + (h - 2 * pad) * (1 - (val - lo) / span)
    pts = [(pad + (w - 2 * pad) * i / (n - 1), y(val)) for i, val in enumerate(v)]
    d = "M" + " L".join(f"{x:.1f},{yy:.1f}" for x, yy in pts)
    return {"d": d, "x2": round(pts[-1][0], 1), "y2": round(pts[-1][1], 1), "lo": lo, "hi": hi,
            "first": v[0], "last": v[-1], "change": v[-1] - v[0], "n": n}


def change_text(change: float | None, unit: str, value: float | None = None) -> str:
    """How far it moved over the window, in the scale of the reading it sits beside.

    The scale follows the reading, not the change: a warm fridge that drifted 0.95 K reads "+0.9 K", not
    "+953.1 mK" beside a value of 98 K."""
    if change is None:
        return ""
    if unit == "K":
        # millikelvin only when both the reading and the move are small: a fridge at 79 mK that fell 4.5 K
        # reads "-4.5 K", not "-4511.9 mK"
        scale_mk = abs(change) < 1 and (value is None or abs(value) < 1)
        if scale_mk:
            mk = change * 1000
            return "steady" if abs(mk) < 0.05 else f"{mk:+.1f} mK"
        return "steady" if abs(change) < 0.05 else f"{change:+.1f} K"
    return f"{change:+g}".rstrip("0").rstrip(".") + (f" {unit}" if unit else "")


def summary(rows: list[dict]) -> dict:
    return {"n": len(rows), "at_base": sum(1 for r in rows if r["phase"] == "base"),
            "alarms": sum(r["n_alarms"] for r in rows), "stale": sum(1 for r in rows if r["stale"]),
            "errors": sum(1 for r in rows if r["error"])}


def age_text(minutes: float | None) -> str:
    if minutes is None:
        return "–"
    if minutes < 1:
        return "just now"
    if minutes < 90:
        return f"{minutes:.0f} min ago"
    return f"{minutes / 60:.0f} h ago" if minutes < 48 * 60 else f"{minutes / 1440:.0f} d ago"


def taken_at(ts: float | None, tz) -> str:
    return dt.datetime.fromtimestamp(ts, tz).strftime("%H:%M") if ts else ""
