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


def shape(raw: dict, stale_minutes: int = 20, now: float | None = None) -> list[dict]:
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
        })
    out.sort(key=lambda r: (r["name"] or "").lower())
    out.sort(key=lambda r: PHASES.get(r["phase"], 9))
    out.sort(key=lambda r: (not r["n_alarms"], not r["error"], not r["stale"]))
    return out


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
