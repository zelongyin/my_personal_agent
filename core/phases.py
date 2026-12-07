"""Piece phases (module standard, `phase`; owner's yes on Idea piece-phases, 2026-12-04; wiki/notes/piece-phases.md).

A piece is a trial or a workhorse. Its module file says which it started as (no `phase:` = trial); from then on only
the owner's taps on Dev, Furniture move it, and they are kept here, in the record, each with what it was before:
  promote   trial → workhorse
  revoke    trial → off: its clocks stop (core.schedules.enabled), its own routes answer 409, its code and data stay
  back      off or workhorse → trial
Nothing here acts by itself. The frame also counts, per piece and day, how often the owner opened one of its pages and
tapped one of its own routes, so the list can show how much each was used lately. The frame names no piece: pieces are
the folders under apps/ with a module file, and a page's piece comes from the `pages:` of each app.yaml."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path

import yaml

from core.config import ROOT, settings
from core.db import kv_get, kv_set

APPS = ROOT / "apps"  # tests point this at their own folder
PHASES = ("trial", "workhorse")
MOVES = {"workhorse": "promote", "revoked": "revoke", "trial": "back"}  # what a tap may ask for
USE_DAYS = 14
_PHASE_RE = re.compile(r"^phase:\s*([a-z]+)", re.M)


class PhaseError(ValueError):
    """A tap that does not fit the piece's phase (promoting a piece that is off), or no such piece."""


def pieces() -> list[str]:
    return sorted(d.name for d in APPS.iterdir() if (d / "module.md").is_file()) if APPS.is_dir() else []


def declared(piece: str) -> str:
    """The phase the piece's module file gives it; a piece that says nothing is a trial."""
    try:
        head = (APPS / piece / "module.md").read_text(encoding="utf-8").split("\n---", 1)[0]
    except OSError:
        return "trial"
    m = _PHASE_RE.search(head)
    return m.group(1) if m and m.group(1) in PHASES else "trial"


def taps(conn: sqlite3.Connection, piece: str) -> list[dict]:
    """The owner's taps on this piece, oldest first: [{to, was, at}]."""
    try:
        got = json.loads(kv_get(conn, f"phase.{piece}") or "[]")
    except (json.JSONDecodeError, sqlite3.Error):
        return []
    return [t for t in got if isinstance(t, dict)] if isinstance(got, list) else []


def state(conn: sqlite3.Connection | None, piece: str) -> dict:
    """{"phase": trial | workhorse, "off": revoked by the owner, "since": the day of their last tap or None}."""
    last = (taps(conn, piece) or [None])[-1] if conn is not None else None
    to = last["to"] if last else declared(piece)
    return {"phase": "trial" if to == "revoked" else to, "off": to == "revoked", "since": str(last["at"])[:10] if last else None}


def change(conn: sqlite3.Connection, piece: str, to: str) -> dict:
    """One tap of the owner's: promote a trial, revoke a trial, or bring a piece back to trial. Returns the new state."""
    if piece not in pieces():
        raise PhaseError("no such piece")
    if to not in MOVES:
        raise PhaseError("a piece can be made a workhorse, revoked, or put back on trial")
    now = state(conn, piece)
    was = "revoked" if now["off"] else now["phase"]
    if to == was:
        return now
    if to in ("workhorse", "revoked") and was != "trial":
        raise PhaseError("only a trial that is switched on can be promoted or revoked" if to == "workhorse" or now["off"]
                         else "a workhorse goes back on trial first")
    at = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    kv_set(conn, f"phase.{piece}", json.dumps(taps(conn, piece) + [{"to": to, "was": was, "at": at}]))
    return state(conn, piece)


def off(piece: str) -> bool:
    """True when the owner revoked this piece. For code with no connection at hand (a run asking whether its clock is
    on): reads the house's database if there is one, and says no when it cannot tell."""
    path = Path(settings().paths.db)
    if not path.is_file():
        return False
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            return state(conn, piece)["off"]
        finally:
            conn.close()
    except sqlite3.Error:
        return False


# ---- how much the owner used each piece ------------------------------------------------------------------------------

def _today() -> str:
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(settings().tz)).date().isoformat()


def used(conn: sqlite3.Connection, piece: str, what: str) -> None:
    """Count one page opened (`opens`) or one tap on the piece's own routes (`taps`), today. Never fails a request."""
    if what not in ("opens", "taps"):
        return
    key = f"use.{piece}.{_today()}"
    try:
        n = json.loads(kv_get(conn, key) or "{}")
        n[what] = int(n.get(what, 0)) + 1
        kv_set(conn, key, json.dumps(n))
    except (sqlite3.Error, ValueError, TypeError):
        pass


def use(conn: sqlite3.Connection | None, days: int = USE_DAYS) -> dict[str, dict]:
    """{piece: {opens, taps, last}} over the last `days` days; `last` is the latest day with either."""
    out: dict[str, dict] = {}
    if conn is None:
        return out
    since = (dt.date.fromisoformat(_today()) - dt.timedelta(days=days - 1)).isoformat()
    try:
        rows = conn.execute("SELECT key, value FROM kv WHERE key LIKE 'use.%'").fetchall()
    except sqlite3.Error:
        return out
    for r in rows:
        _, _, rest = r["key"].partition(".")
        piece, _, day = rest.rpartition(".")
        if not piece or day < since:
            continue
        try:
            n = json.loads(r["value"])
        except json.JSONDecodeError:
            continue
        u = out.setdefault(piece, {"opens": 0, "taps": 0, "last": ""})
        u["opens"] += int(n.get("opens", 0))
        u["taps"] += int(n.get("taps", 0))
        u["last"] = max(u["last"], day)
    return out


def page_routes() -> list[tuple[str, str]]:
    """(route, piece) for every page a piece declares in its app.yaml, longest route first."""
    out = []
    for name in pieces():
        try:
            cfg = yaml.safe_load((APPS / name / "app.yaml").read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            continue
        out += [(str(p["route"]), name) for p in (cfg.get("pages") or []) if isinstance(p, dict) and p.get("route")]
    return sorted(out, key=lambda x: -len(x[0]))


def piece_of(path: str) -> str | None:
    """The piece whose page this address is: an exact page, or one under a folder a piece declares ("/dev/notes/")."""
    path = "/" + path.split("?")[0].split("#")[0].lstrip("/")
    if path.endswith("/"):
        path += "index.html"
    for route, piece in page_routes():
        if path == route or (route.endswith("/") and path.startswith(route)):
            return piece
    return None


def listing(conn: sqlite3.Connection | None) -> list[dict]:
    """Every piece with its phase and its use, for the Furniture page and GET /api/pieces."""
    u = use(conn)
    return [{"name": p, **state(conn, p), "use": u.get(p, {"opens": 0, "taps": 0, "last": ""})} for p in pieces()]
