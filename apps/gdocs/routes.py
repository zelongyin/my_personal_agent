"""The SOP piece's own routes (mounted by the frame, owner-only; module standard, step 5): the Refresh button, and the
Read button on sheet.html, which reads one Google Sheet's layout and formulas (sheet.py) on the owner's tap.

A refresh is a connector run, which costs the owner's Claude login a fraction of a cent and takes about a
minute, so only one runs at a time and only `refresh_per_day` run in a day, the timer's hourly copies counted.
The POST starts it and returns at once; the page asks the GET until it is done.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import sys
import threading

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.config import ROOT
from core.web.deps import conn, owner_login

from .build import cfg

router = APIRouter()
SLUG = re.compile(r"^[a-z0-9-]{1,40}$")
_lock = threading.Lock()
_state: dict[str, dict] = {}          # slug -> {state, error, at}; this process's view of its own runs


def _known(slug: str) -> dict:
    for d in cfg().get("docs") or []:
        if str(d.get("slug")) == slug:
            return d
    raise HTTPException(404, "no such document")


def today_runs(c) -> int:
    """How many copies ran today, the timer's included: a refresh is the same work and shares the ceiling."""
    start = dt.datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    row = c.execute("SELECT COUNT(*) FROM runs WHERE app = 'gdocs' AND kind <> 'dry' AND started_at >= ?",
                    (start.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),)).fetchone()
    return int(row[0] if row else 0)


def _run(slug: str) -> None:
    """One copy, in its own process, so a stuck connector read cannot hold a web worker."""
    try:
        done = subprocess.run([sys.executable, "-m", "apps.gdocs.run", "--only", slug, "--force"],
                              cwd=ROOT, capture_output=True, text=True, timeout=900)
        err = "" if done.returncode == 0 else (done.stderr or done.stdout or "the copy failed").strip()[-300:]
    except subprocess.TimeoutExpired:
        err = "the copy took over 15 minutes"
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    with _lock:
        _state[slug] = {"state": "done", "error": err, "at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}


@router.get("/api/gdocs/{slug}/refresh")
def state(slug: str, login: str = Depends(owner_login)):
    """Whether a refresh this process started is still going, and what became of the last one."""
    if not SLUG.match(slug):
        raise HTTPException(404, "no such document")
    _known(slug)
    with _lock:
        return {"slug": slug, **(_state.get(slug) or {"state": "idle", "error": "", "at": ""})}


@router.post("/api/gdocs/{slug}/refresh")
def refresh(slug: str, login: str = Depends(owner_login), c=Depends(conn)):
    """Copy the document again, now. One at a time, and at most `refresh_per_day` copies a day."""
    if not SLUG.match(slug):
        raise HTTPException(404, "no such document")
    _known(slug)
    cap = int((cfg().get("limits") or {}).get("refresh_per_day", 20))
    with _lock:
        if (_state.get(slug) or {}).get("state") == "running":
            return {"slug": slug, "state": "running"}
        if any(v.get("state") == "running" for v in _state.values()):
            raise HTTPException(409, "another document is being copied; try again in a minute")
        if today_runs(c) >= cap:
            raise HTTPException(429, f"{cap} copies have run today, which is the day's limit")
        _state[slug] = {"state": "running", "error": "", "at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    threading.Thread(target=_run, args=(slug,), daemon=True, name=f"gdocs-{slug}").start()
    return {"slug": slug, "state": "running"}


# ---- one Google Sheet's layout and formulas, on the owner's tap (sheet.py; owner, 2026-12-12) ----
_sheet: dict = {"state": "idle", "error": "", "at": ""}


class SheetIn(BaseModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"^[^\n\r]+$")


def _read_sheet(title: str) -> None:
    try:
        done = subprocess.run([sys.executable, "-m", "apps.gdocs.sheet", "--asked-by", "tap", title],
                              cwd=ROOT, capture_output=True, text=True, timeout=600)
        err = "" if done.returncode == 0 else (done.stderr or done.stdout or "the read failed").strip()[-300:]
    except subprocess.TimeoutExpired:
        err = "the read took over 10 minutes"
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    with _lock:
        _sheet.update(state="done", error=err, at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))


@router.get("/api/gdocs/sheet")
def sheet_state(login: str = Depends(owner_login)):
    """Whether the sheet read this process started is still going, what became of it, and the sheets kept."""
    from .sheet import kept
    with _lock:
        return {**_sheet, "kept": kept()}


@router.post("/api/gdocs/sheet")
def read_sheet(body: SheetIn, login: str = Depends(owner_login)):
    """Read one sheet's layout and formulas now, on the owner's tap. One at a time; about a minute and a few cents."""
    with _lock:
        if _sheet.get("state") == "running":
            return {"state": "running"}
        _sheet.update(state="running", error="", at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    threading.Thread(target=_read_sheet, args=(body.title.strip(),), daemon=True, name="gdocs-sheet").start()
    return {"state": "running"}
