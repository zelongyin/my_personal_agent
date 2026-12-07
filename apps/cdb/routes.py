"""The Chips piece's own routes (mounted by the frame, owner-only; module standard, step 5): the project menu.

Adding a project to the hourly read is the owner's choice from the page; each one adds about one request per chip
an hour to a lab mate's server, so the page says how many chips before it adds one. A read starts at once in its
own process; the page asks the GET until it is done.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import sys
import threading

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.config import ROOT
from core.web.deps import owner_login

from . import api
from .build import snapshot

router = APIRouter()
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,60}$")
_lock = threading.Lock()
_state: dict = {"state": "idle", "error": "", "at": ""}
HEAD = ("# cdb, the lab's chip-fabrication database (a lab mate's service; owner, 2026-12-07). apps/cdb reads it, never writes.\n"
        "# The Chips page's project menu adds and removes projects here (each one read adds about one request per chip an hour).\n")


class Pick(BaseModel):
    name: str
    on: bool = True


def _write(c: dict) -> None:
    tmp = api.CFG.with_suffix(".tmp")
    tmp.write_text(HEAD + yaml.safe_dump(c, sort_keys=False, allow_unicode=True), encoding="utf-8")
    tmp.replace(api.CFG)


def _run() -> None:
    try:
        done = subprocess.run([sys.executable, "-m", "apps.cdb.run"], cwd=ROOT, capture_output=True, text=True, timeout=1200)
        err = "" if done.returncode == 0 else (done.stderr or done.stdout or "the read failed").strip()[-300:]
    except subprocess.TimeoutExpired:
        err = "the read took over 20 minutes"
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    with _lock:
        _state.update(state="done", error=err, at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))


@router.get("/api/cdb/projects")
def projects(login: str = Depends(owner_login)):
    """The projects read every hour, the default, every project cdb has, and whether a read is going."""
    c = api.cfg()
    with _lock:
        st = dict(_state)
    return {"reading": c.get("projects") or [], "default": c.get("default") or "", "all": snapshot().get("all_projects") or [], **st}


@router.post("/api/cdb/projects")
def pick(p: Pick, login: str = Depends(owner_login)):
    """Add a project to the hourly read (or take one off), then read now."""
    name = p.name.strip()
    known = {x["name"] for x in snapshot().get("all_projects") or []}
    if not NAME.match(name) or (known and name not in known):
        raise HTTPException(404, "cdb has no such project")
    c = api.cfg()
    reading = [str(x) for x in c.get("projects") or []]
    if not p.on and name == str(c.get("default") or ""):
        raise HTTPException(400, "the default project stays")
    with _lock:
        if _state.get("state") == "running":
            raise HTTPException(409, "a read is going; try again in a minute")
        if p.on and name not in reading:
            reading.append(name)
        if not p.on:
            reading = [x for x in reading if x != name]
        c["projects"] = reading
        _write(c)
        _state.update(state="running", error="", at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    threading.Thread(target=_run, daemon=True, name="cdb-read").start()
    return {"reading": reading, "state": "running"}
