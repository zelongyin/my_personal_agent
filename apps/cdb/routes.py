"""The Chips piece's own routes (mounted by the frame, owner-only; module standard, step 5): the project menu.

Adding a project to the hourly read is the owner's choice from the page; each one adds about one request per chip
an hour to a lab mate's server, so the page says how many chips before it adds one. A read starts at once in its
own process; the page asks the GET until it is done.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import threading

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.config import ROOT
from core.db import kv_get, kv_set
from core.web.deps import conn, owner_login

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


# ---- the owner's own entry, saved from the Lab page --------------------------------------------------------------
#
# Owner-only, and never on the public entrance's list: that entrance reads and carries messages, nothing more.
# No model holds a tool that reaches these. The owner fills the form and their tap on Save is the action, so
# rule 9 is met by the tap that is already there; every save still goes in the `cdb_writes` ledger with what
# was sent and what cdb answered. cdb holds our writes in its own review queue as well (`skips_review: false`).

FIELD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_ .:/()%-]{0,60}$")
NODE = re.compile(r"^n-[0-9a-z]+$")
TYPE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
KEY = re.compile(r"^[0-9a-f]{8,64}$")


class Entry(BaseModel):
    key: str                                  # one per form, so a double tap makes one entry
    kind: str = "edge"                        # edge: a process step. char: a measurement
    node: str                                 # the chip or wafer it happened to
    node_name: str = ""
    type: str                                 # the process or measurement type
    date: str = ""
    fields: dict[str, str] = {}
    notes: str = ""
    process_notes: str = ""
    template: str = ""
    planned: bool = False


def _cdb():
    """A client and base url, or a 503 the page can show. Reads the token at call time: it expires."""
    from core.config import secret
    tok = secret("CDB_TOKEN")
    base = str(secret("CDB_URL") or api.cfg().get("base_url") or "").rstrip("/")
    if not tok or not base:
        raise HTTPException(503, "no CDB_TOKEN in .env yet")
    return api.client(tok), base


@router.get("/api/cdb/form")
def cdb_form(project: str = "", login: str = Depends(owner_login)):
    """What the "+" form offers, all of it read from cdb: its process and measurement types with their
    fields, the tool and location names, its saved templates, and recent steps to start from."""
    http, base = _cdb()
    try:
        out = api.form_vocab(http, base, project)
        snap = snapshot()                           # the chips to pick from, from the last read, not a new one
        out["nodes"] = sorted(({"id": str(n.get("id")), "name": str(n.get("name") or n.get("id"))}
                               for n in snap.get("nodes") or [] if n.get("id")),
                              key=lambda n: n["name"].lower())
        return out
    except Exception as e:  # noqa: BLE001 - a lab mate's service being down is not a house error
        raise HTTPException(502, f"cdb did not answer: {type(e).__name__}") from e
    finally:
        http.close()


@router.post("/api/cdb/entry")
def cdb_entry(e: Entry, login: str = Depends(owner_login), c=Depends(conn)):
    """Save one entry the owner filled in. Sends exactly the fields the form showed, nothing added."""
    if not KEY.match(e.key):
        raise HTTPException(400, "bad submission key")
    if e.kind not in ("edge", "char"):
        raise HTTPException(400, "kind is edge or char")
    if not NODE.match(e.node):
        raise HTTPException(400, "that is not a cdb node id")
    if not TYPE.match(e.type):
        raise HTTPException(400, "that is not a step type")
    if e.date and not re.match(r"^\d{4}-\d{2}-\d{2}$", e.date):
        raise HTTPException(400, "the date is YYYY-MM-DD")
    for k in e.fields:
        if not FIELD.match(k):
            raise HTTPException(400, f"field name not allowed: {k[:30]}")
    if len(e.fields) > 60:
        raise HTTPException(400, "too many fields")

    op = "create_edge" if e.kind == "edge" else "create_char"
    # cdb refuses a create with no project ("no project selected"), so say which one, from the chip itself.
    # Its own projects are right even when the house reads several; the config is the fallback.
    here = next((n for n in (snapshot().get("nodes") or []) if str(n.get("id")) == e.node), {})
    projects = [str(p) for p in (here.get("projects") or api.cfg().get("projects") or []) if p]
    args: dict = {"type": e.type}
    if projects:
        args["projects"] = projects
    if e.kind == "edge":
        args["inputs"], args["outputs"] = [e.node], [e.node]   # a step in place on this node
    else:
        args["node"] = e.node
    for key, val in (("date", e.date), ("fields", api.drop_blanks(e.fields) or None), ("notes", e.notes.strip() or None),
                     ("process_notes", e.process_notes.strip() or None), ("template", e.template.strip() or None)):
        if val:
            args[key] = val
    if e.planned:
        args["planned"] = True

    row = c.execute("SELECT entry_id, status FROM cdb_writes WHERE key = ?", (e.key,)).fetchone()
    if row:                                                     # the same form, tapped twice
        return {"ok": row["status"] == "sent", "entry": row["entry_id"], "in_review": True, "again": True}
    c.execute("INSERT INTO cdb_writes(key, op, node, node_name, step_type, template, sent) VALUES (?,?,?,?,?,?,?)",
              (e.key, op, e.node, e.node_name[:120], e.type, e.template[:80], json.dumps(args, ensure_ascii=False)))
    c.commit()

    http, base = _cdb()
    try:
        got = api.write_entry(http, base, op, args)
    except Exception as ex:  # noqa: BLE001
        why = str(ex) if isinstance(ex, api.CdbRefused) else f"{type(ex).__name__}: {ex}"
        c.execute("UPDATE cdb_writes SET status='failed', error=? WHERE key=?", (why[:300], e.key))
        c.commit()
        raise HTTPException(502, why[:300]) from ex
    finally:
        http.close()
    res = got.get("result") if isinstance(got.get("result"), dict) else got
    entry_id = str((res or {}).get("id") or "")
    c.execute("UPDATE cdb_writes SET entry_id=?, answer=? WHERE key=?",
              (entry_id, json.dumps(got, ensure_ascii=False)[:4000], e.key))
    c.commit()
    return {"ok": True, "entry": entry_id, "in_review": True,
            "warnings": (res or {}).get("warnings") or [], "again": False}


@router.post("/api/cdb/read")
def cdb_read(login: str = Depends(owner_login)):
    """Read cdb now, rather than waiting for the timer. The timer runs 07:00-23:00, so a step recorded late
    in the evening was not on the page until the morning (owner, 2026-12-12). One read, the same work the
    timer does, and one at a time."""
    with _lock:
        if _state.get("state") == "running":
            return {"state": "running"}
        _state.update(state="running", error="", at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    threading.Thread(target=_run, daemon=True, name="cdb-read").start()
    return {"state": "running"}


PINS = "cdb.pinned_chips"     # kv: the node ids the owner pinned to the top of Chips, newest pin first


def _pins(c) -> list[str]:
    try:
        v = json.loads(kv_get(c, PINS) or "[]")
    except (ValueError, TypeError):
        return []
    return [str(x) for x in v if isinstance(x, str) and NODE.match(x)][:50]


class Pin(BaseModel):
    on: bool = True


@router.get("/api/cdb/pins")
def cdb_pins(login: str = Depends(owner_login), c=Depends(conn)):
    """The chips the owner pinned to the top of the Chips page, newest pin first."""
    return {"pins": _pins(c)}


@router.post("/api/cdb/pins/{node}")
def cdb_pin(node: str, p: Pin, login: str = Depends(owner_login), c=Depends(conn)):
    """Pin a chip to the top, or unpin it. Kept in the record rather than on one device, so the phone and the
    laptop agree; the page reorders itself, so nothing is rebuilt."""
    if not NODE.match(node):
        raise HTTPException(404, "that is not a cdb node id")
    pins = [x for x in _pins(c) if x != node]
    if p.on:
        pins.insert(0, node)
    kv_set(c, PINS, json.dumps(pins[:50]))
    return {"pins": pins[:50]}


@router.get("/api/cdb/sticker")
def cdb_sticker(code: str = "", login: str = Depends(owner_login)):
    """What a QR sticker is on, and where to go for it. `code` may be the printed number, the full code, or
    the whole link the sticker's QR carries. `page` is this house's own chip page when the chip is one we
    read; otherwise there is only `cdb`, since a chip outside the read projects has no page here."""
    want = api.sticker_code(code)
    if not want:
        raise HTTPException(400, "that does not look like a sticker code")
    http, base = _cdb()
    try:
        got = api.sticker(http, base, want)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"cdb did not answer: {type(e).__name__}") from e
    finally:
        http.close()
    known = {str(n.get("id")) for n in (snapshot().get("nodes") or []) if n.get("id")}
    for n in got["nodes"]:
        n["page"] = f"chip-{n['id']}.html" if n["id"] in known else ""
    got["cdb"] = f"{base}/q/{want}"
    return got


@router.get("/api/cdb/entries")
def cdb_entries(limit: int = 20, login: str = Depends(owner_login), c=Depends(conn)):
    """The ledger: what was saved from here, newest first, with what cdb answered."""
    rows = c.execute("SELECT node_name, step_type, template, sent_at, status, entry_id, in_review, error"
                     " FROM cdb_writes ORDER BY sent_at DESC LIMIT ?", (max(1, min(limit, 100)),)).fetchall()
    return {"entries": [dict(r) for r in rows]}
