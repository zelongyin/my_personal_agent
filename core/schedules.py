"""The house's recurring schedules in one place: what runs when, whether the owner paused it, and how to change it.

Each piece of furniture is fired by a systemd timer (ops/systemd/*.timer) whose time is written in its app.yaml. This
module lists them for Settings (and the owl), keeps the owner's pause list in config/schedules.yaml, and rewrites a
time in both the app.yaml and the timer file. A paused schedule's timer still fires; the run sees the pause and exits
at once (`enabled()` is checked at the top of every run). A changed time is handed to systemd at once through the
owner-installed helper (`apply_units`, ops/deploy/pa-units); without it, `make install-units` does it and `pending()`
lists it until then.
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
import subprocess
from pathlib import Path

import yaml

from core.config import ROOT, settings

FILE = ROOT / "config" / "schedules.yaml"  # tests point this at a tmp file
BASE = ROOT  # where apps/ and ops/ live; tests point this at a copy
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
EVERY = re.compile(r"^\*:([0-5]\d)/(\d{1,2})$")  # "*:05/15" = every 15 minutes from :05

REGISTRY: list[dict] = [
    {"id": "digest", "title": "Daily digest", "unit": "digest.timer", "yaml": "apps/digest/app.yaml", "key": "schedule",
     "what": "arXiv, feeds, GitHub and Hacker News ranked into Research and News, then the digest email."},
    {"id": "digest-retry", "title": "Digest retry", "unit": "digest-retry.timer", "yaml": "apps/digest/app.yaml", "fixed": "hourly, 07:15–13:15",
     "what": "Fetches again a source that failed at 06:00 and sends the held email once it answers."},
    {"id": "briefing", "title": "Morning briefing", "unit": "briefing.timer", "yaml": "apps/briefing/app.yaml", "key": "schedule",
     "what": "The spoken briefing on Home, from the digest, the mail and the calendar."},
    {"id": "mailbox", "title": "Mail check", "unit": "mailbox.timer", "yaml": "apps/mailbox/app.yaml", "key": "schedule",
     "what": "Reads the Gmail inbox, triages it, pushes key messages, copies dated events to the calendar."},
    {"id": "calendar", "title": "Calendar sync", "unit": "calendar.timer", "yaml": "apps/calendar/app.yaml", "key": "schedule",
     "what": "iCloud, Google and Stanford calendars into the Work tab, ranked by your policy."},
    {"id": "calendar-evening", "title": "Evening push", "unit": None, "yaml": "apps/calendar/app.yaml", "key": "evening_push",
     "what": "Tomorrow's first event to your phone, once, at this time (rides on the calendar sync; applies at once)."},
    {"id": "markets", "title": "Closing prices", "unit": "markets.timer", "yaml": "apps/markets/app.yaml", "key": "schedule",
     "what": "The day's official close for the watchlist."},
    {"id": "markets-intraday", "title": "Intraday prices", "unit": "markets-intraday.timer", "yaml": "apps/markets/app.yaml", "fixed": "every 10 min, 06:30–13:00 Mon–Fri",
     "what": "Prices during trading hours; nothing runs when the market is shut."},
    {"id": "diary", "title": "Diary", "unit": "diary.timer", "yaml": "apps/diary/app.yaml", "key": "schedule",
     "what": "The day's diary entry in the wiki."},
    {"id": "gdocs", "title": "SOP copy", "unit": "pa-gdocs.timer", "yaml": "apps/gdocs/app.yaml", "fixed": "hourly at :05, 07:00-23:00",
     "what": "Copies your Google Docs through your claude.ai connector and rebuilds the SOP pages."},
    {"id": "construction", "title": "Construction reminder", "unit": "construction.timer", "yaml": None, "fixed": "hourly at :07",
     "what": "Checks whether a reminder about waiting changes is due (its cadence is set under Reminders)."},
]
IDS = {e["id"] for e in REGISTRY}


def _cfg() -> dict:
    try:
        return yaml.safe_load(FILE.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}


def paused() -> set[str]:
    return {str(x) for x in (_cfg().get("paused") or [])}


def enabled(sid: str) -> bool:
    """False when the owner paused this schedule in Settings, or revoked the piece it belongs to on Dev, Furniture
    (core/phases.py). Unknown ids are enabled; an id with no row here is read as the piece's own name."""
    if sid in paused():
        return False
    from core import phases
    e = next((x for x in REGISTRY if x["id"] == sid), None)
    parts = str((e or {}).get("yaml") or "").split("/")
    return not phases.off(parts[1] if len(parts) == 3 and parts[0] == "apps" else sid)


def set_enabled(sid: str, on: bool) -> list[str]:
    """Pause or resume one schedule; returns the pause list. Written to config/schedules.yaml."""
    if sid not in IDS:
        raise KeyError(sid)
    p = paused()
    (p.discard if on else p.add)(sid)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    body = "paused: []\n" if not p else "paused:\n" + "".join(f"- {x}\n" for x in sorted(p))
    FILE.write_text("# Schedules the owner paused in Settings (core/schedules.py). A paused run exits at once; its timer keeps firing.\n" + body, encoding="utf-8")
    return sorted(p)


def _yaml_value(entry: dict) -> str | None:
    if not entry.get("yaml") or not entry.get("key"):
        return None
    try:
        v = (yaml.safe_load((BASE / entry["yaml"]).read_text(encoding="utf-8")) or {}).get(entry["key"])
    except FileNotFoundError:
        return None
    return None if v in (None, False) else str(v)


def describe(value: str | None) -> str:
    """"06:00" → "daily at 06:00"; "*:05/15" → "every 15 minutes"."""
    if not value:
        return "off"
    if TIME.match(value):
        return f"daily at {value}"
    m = EVERY.match(value)
    if m:
        return f"every {int(m.group(2))} minutes"
    return value


def on_calendar(value: str, tz: str) -> str:
    if TIME.match(value):
        return f"*-*-* {value}:00 {tz}"
    m = EVERY.match(value)
    if m:
        return f"*-*-* *:{m.group(1)}/{m.group(2)}:00 {tz}"
    raise ValueError("use HH:MM (daily) or *:MM/NN (every NN minutes from :MM)")


def timer_state(unit: str | None) -> dict:
    """{timer_installed, timer_enabled, next, last} from systemd; empty values when systemctl is missing or the unit unknown."""
    out = {"timer_installed": False, "timer_enabled": False, "next": "", "last": ""}
    if not unit:
        return out
    try:
        r = subprocess.run(["systemctl", "show", unit, "-p", "LoadState,UnitFileState,NextElapseUSecRealtime,LastTriggerUSec"],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return out
    props = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    out["timer_installed"] = props.get("LoadState") == "loaded"
    out["timer_enabled"] = props.get("UnitFileState") in ("enabled", "static")
    out["next"], out["last"] = _when(props.get("NextElapseUSecRealtime", "")), _when(props.get("LastTriggerUSec", ""))
    return out


def _when(s: str) -> str:
    """systemd's "Fri 2026-11-13 17:20:33 PST" → "Fri 17:20"; "n/a" or "" → ""."""
    m = re.match(r"^(\w{3}) \d{4}-\d{2}-\d{2} (\d{2}:\d{2})", s or "")
    return f"{m.group(1)} {m.group(2)}" if m else ""


HELPER = Path("/usr/local/sbin/pa-units")  # the owner-installed helper (ops/deploy/pa-units); tests point this elsewhere


def apply_units() -> dict:
    """Hand changed timer files to systemd through the owner-installed helper, if it is installed. Never raises."""
    if not HELPER.exists():
        return {"applied": False, "why": "the helper is not installed yet"}
    try:
        r = subprocess.run(["sudo", "-n", str(HELPER)], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return {"applied": False, "why": f"{type(e).__name__}"}
    return {"applied": r.returncode == 0, "why": (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]}


def pending() -> list[dict]:
    """Schedules whose timer file differs from what systemd runs (changed here, `make install-units` not yet run)."""
    out = []
    for e in REGISTRY:
        if not e.get("unit") or not e.get("key"):
            continue
        want = (BASE / "ops" / "systemd" / e["unit"]).read_text(encoding="utf-8") if (BASE / "ops" / "systemd" / e["unit"]).exists() else ""
        live = Path("/etc/systemd/system") / e["unit"]
        if live.exists() and live.read_text(encoding="utf-8") != want:
            out.append({"id": e["id"], "apply": "cd ~/pa && make install-units"})
    return out


def listing(conn: sqlite3.Connection | None = None) -> list[dict]:
    """Every schedule with its time, pause state, systemd state and last run, for Settings and the owl."""
    p = paused()
    pend = {x["id"] for x in pending()}
    out = []
    for e in REGISTRY:
        value = e.get("fixed") or _yaml_value(e)
        row = {"id": e["id"], "title": e["title"], "what": e["what"], "unit": e.get("unit"), "value": None if e.get("fixed") else value,
               "schedule": e["fixed"] if e.get("fixed") else describe(value), "editable": bool(e.get("key")), "enabled": e["id"] not in p,
               "pending": e["id"] in pend, **timer_state(e.get("unit"))}
        if conn is not None:
            app, kind = _run_key(e["id"])
            r = conn.execute("SELECT status, started_at, cost_usd FROM runs WHERE app = ? AND kind = ? ORDER BY started_at DESC LIMIT 1", (app, kind)).fetchone()
            row["last_run"] = {"status": r["status"], "at": r["started_at"], "cost_usd": r["cost_usd"]} if r else None
        out.append(row)
    return out


def _run_key(sid: str) -> tuple[str, str]:
    return {"digest-retry": ("digest", "retry"), "markets-intraday": ("markets", "intraday"), "calendar-evening": ("calendar", "daily")}.get(sid, (sid, "daily"))


def files_of(sid: str) -> list[Path]:
    """The files a change of this schedule's time writes: its app.yaml, and its timer file when systemd fires it."""
    e = next((x for x in REGISTRY if x["id"] == sid), None)
    if e is None or not e.get("yaml"):
        return []
    return [BASE / e["yaml"]] + ([BASE / "ops" / "systemd" / e["unit"]] if e.get("unit") else [])


def set_schedule(sid: str, value: str) -> dict:
    """Write a new time: app.yaml (always) and the timer file (for systemd-fired ones; applies after make install-units).
    Returns the new listing row's essentials plus `apply` when the owner has a command to run."""
    e = next((x for x in REGISTRY if x["id"] == sid), None)
    if e is None:
        raise KeyError(sid)
    if not e.get("key"):
        raise ValueError(f"{e['title']} has a fixed schedule ({e['fixed']}); it can only be paused here")
    value = value.strip()
    if e["key"] == "evening_push":
        if value.lower() in ("", "off", "null", "none"):
            value = ""
        elif not TIME.match(value):
            raise ValueError("use HH:MM, or off")
    else:
        on_calendar(value, settings().tz)  # validates
    path = BASE / e["yaml"]
    text = path.read_text(encoding="utf-8")
    new = "null" if value == "" else f'"{value}"'
    text, n = re.subn(rf"^({re.escape(e['key'])}:\s*)(\"[^\"]*\"|'[^']*'|\S+)", rf"\g<1>{new}", text, count=1, flags=re.M)
    if n != 1:
        raise ValueError(f"{e['yaml']} has no {e['key']}: line")
    path.write_text(text, encoding="utf-8")
    out = {"id": sid, "value": value or None, "schedule": describe(value or None)}
    if e.get("unit") and value:
        tpath = BASE / "ops" / "systemd" / e["unit"]
        ttext = tpath.read_text(encoding="utf-8")
        ttext, n = re.subn(r"^OnCalendar=.*$", f"OnCalendar={on_calendar(value, settings().tz)}", ttext, count=1, flags=re.M)
        ttext = re.sub(r"^Description=.*$", f"Description=pa {sid} at {value} {settings().tz} ({e['yaml']}: {e['key']})", ttext, count=1, flags=re.M)
        if n != 1:
            raise ValueError(f"{e['unit']} has no OnCalendar line")
        tpath.write_text(ttext, encoding="utf-8")
        out["apply"] = "cd ~/pa && make install-units"
    return out


def local_day(iso: str, tz) -> str:
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(tz).date().isoformat()
