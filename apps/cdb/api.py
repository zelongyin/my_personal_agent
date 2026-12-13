"""Read cdb, the lab's chip-fabrication database, over its HTTP API (https://linqs-cdb.dev/api/v1/skill), and shape
what was read for the Chips pages. Read only: this piece sends no write, so nothing lands in cdb's review queue.

The token is CDB_TOKEN in .env (the owner made it in cdb, ⋯ → API tokens); it expires after at most 90 days, and a
401 then says so on the page.
"""
from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path

import httpx
import yaml

from core.config import ROOT

CFG = ROOT / "config" / "cdb.yaml"
SNAPSHOT = ROOT / "data" / "cdb" / "snapshot.json"
USER_AGENT = "pa-cdb/0.1 (personal lab dashboard; self-hosted; read-only)"  # honest about who it is (CLAUDE.md)


def cfg(path: Path | None = None) -> dict:
    path = path or CFG
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def client(token: str, timeout: float = 30.0, transport=None) -> httpx.Client:
    return httpx.Client(timeout=timeout, transport=transport, headers={
        "User-Agent": USER_AGENT, "Accept": "application/json", "Authorization": f"Bearer {token}"})


class CdbRefused(RuntimeError):
    """cdb said no, and said why. Its words are worth more than the status code."""


def _call(http: httpx.Client, method: str, url: str, **kw) -> dict:
    for attempt in range(3):  # cdb answers 429 when asked too fast: wait, then go slower (its own rule)
        r = http.request(method, url, **kw)
        if r.status_code != 429:
            break
        time.sleep(5 * (attempt + 1))
    if r.status_code == 401:
        raise PermissionError("cdb refused the token (401): it may have expired; make a new one in cdb, ⋯ → API tokens")
    if r.status_code >= 400:
        # cdb says why in the body ({"error": ...}); raise_for_status alone threw that away and left the page
        # saying only "400 Bad Request", which told the owner nothing (2026-12-12)
        why = ""
        try:
            why = str((r.json() or {}).get("error") or "")
        except ValueError:
            why = (r.text or "")[:200]
        raise CdbRefused(f"cdb refused it ({r.status_code}): {why}" if why else f"cdb answered {r.status_code}")
    return r.json()


def op(http: httpx.Client, base: str, name: str, args: dict) -> dict:
    return (_call(http, "POST", f"{base}/api/v1/ops/{name}", json=args) or {}).get("result") or {}


def all_projects(http: httpx.Client, base: str) -> list[dict]:
    """Every project in cdb with its entry count, for the page's project menu (one request)."""
    got = _call(http, "GET", f"{base}/api/v1/projects")
    return [{"name": str(p.get("name")), "entries": int(p.get("entries") or 0)} for p in got.get("projects") or [] if p.get("name")]


def fetch(http: httpx.Client, base: str, projects: list[str]) -> dict:
    """The projects' nodes (wafers, pieces, chips) with each one's whole process history."""
    nodes: dict[str, dict] = {}
    for p in projects:
        off = 0
        while off is not None and off < 5000:
            page = _call(http, "GET", f"{base}/api/nodes/recent", params={"projects": p, "limit": 200, "offset": off})
            for n in page.get("nodes") or []:
                nodes.setdefault(n["id"], n)
            off = page.get("next_offset")
    history = {}
    for nid in nodes:
        h = op(http, base, "get_history", {"node": nid, "limit": 1000})
        history[nid] = h.get("history") or []
        time.sleep(0.2)  # gentle on a lab mate's server
    return {"nodes": list(nodes.values()), "history": history, "all_projects": all_projects(http, base)}


# ---- shaping, for the pages -------------------------------------------------------------------------------------

def pretty(t: str) -> str:
    """dielectric_deposition → Dielectric deposition"""
    t = (t or "").replace("_", " ").strip()
    return t[:1].upper() + t[1:] if t else "Step"


NODE_REF = re.compile(r"^(.*) \((n-[0-9a-z]+)\)$")


def ref(s: str) -> tuple[str, str]:
    """'MERLIN05_C (n-v7kgkh)' → ('MERLIN05_C', 'n-v7kgkh')"""
    m = NODE_REF.match(s or "")
    return (m.group(1), m.group(2)) if m else (s, "")


def when(s: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def day_text(d: dt.datetime | None, today: dt.date) -> str:
    if not d:
        return ""
    if d.date() == today:
        return "Today"
    if d.date() == today - dt.timedelta(days=1):
        return "Yesterday"
    return d.strftime("%a %b %-d") + ("" if d.year == today.year else d.strftime(" %Y"))


def steps_of(nid: str, hist: list[dict], today: dt.date) -> list[dict]:
    """A node's steps for its page: done ones newest first, then the planned and started ones in their order."""
    out = []
    for s in hist:
        d = when(s.get("date"))
        others = [ref(x) for x in (s.get("inputs") or []) + (s.get("outputs") or [])] if s.get("kind") == "edge" else []
        seen, mates = set(), []
        for name, oid in others:
            if oid and oid != nid and oid not in seen:
                seen.add(oid)
                mates.append({"name": name, "id": oid})
        fields = [(k.replace("_", " "), str(v)) for k, v in (s.get("fields") or {}).items() if v not in (None, "")]
        out.append({"id": s["id"], "kind": s.get("kind"), "type": s.get("type") or "", "title": pretty(s.get("type") or ""),
                    "status": s.get("status") or "done", "date": d, "day": day_text(d, today),
                    "time": d.strftime("%H:%M") if d and (d.hour or d.minute) else "", "fields": fields,
                    "notes": (s.get("notes") or "").strip(), "with": mates, "order": s.get("order")})
    done = sorted([s for s in out if s["status"] in ("done", "started")], key=lambda s: s["date"] or dt.datetime.min, reverse=True)
    todo = sorted([s for s in out if s["status"] == "planned"], key=lambda s: (s["order"] is None, s["order"] or 0))
    skipped = [s for s in out if s["status"] == "skipped"]
    return todo + done + skipped


def shape(snap: dict, today: dt.date) -> list[dict]:
    """One row per node: its last step, its next planned one, and the nodes it shares its whole history with
    (pieces processed together), so the list can fold them into one row."""
    rows = []
    for n in snap.get("nodes") or []:
        hist = (snap.get("history") or {}).get(n["id"]) or []
        steps = steps_of(n["id"], hist, today)
        done = [s for s in steps if s["status"] in ("done", "started") and s["date"]]
        last = max(done, key=lambda s: s["date"]) if done else None
        rows.append({**n, "steps": steps, "last": last, "n_done": len(done),
                     "next": next((s for s in steps if s["status"] in ("planned", "started")), None),
                     "started": any(s["status"] == "started" for s in steps),
                     "sig": tuple(sorted(s["id"] for s in hist)), "active": last["date"] if last else None})
    rows.sort(key=lambda r: (r["active"] or dt.datetime.min, r["name"]), reverse=True)
    return rows


def fold(rows: list[dict]) -> list[dict]:
    """Nodes with the very same history (a wafer's pieces, processed together) as one entry with `twins`."""
    by: dict[tuple, dict] = {}
    out = []
    for r in rows:
        k = r["sig"]
        if k and k in by:
            by[k]["twins"].append(r)
            continue
        r = {**r, "twins": []}
        if k:
            by[k] = r
        out.append(r)
    return out


# ---- writing: the owner's own entry, saved from the Lab page -----------------------------------------------------
#
# cdb holds every write from this token unconfirmed in its review queue (`GET /api/v1` answers
# `skips_review: false`), so the owner reviews it there as well as here, and nothing lands in the lab's
# record on our say-so. No model is involved: the form is filled by the owner, prefilled by code from cdb's
# own process templates, and these functions post exactly the arguments they are given.

WRITE_OPS = ("create_edge", "create_char")   # a process step, or a measurement


def templates(http: httpx.Client, base: str, project: str = "") -> list[dict]:
    """cdb's own process templates, which are what "fill it in from a past run" means here: each carries the
    step type, the field values and the notes, and `create_edge`/`create_char` take one by id."""
    args = {"project": project} if project else {}
    got = op(http, base, "list_process_templates", args)
    out = []
    for t in got.get("templates") or []:
        out.append({"id": str(t.get("id") or ""), "name": str(t.get("name") or ""),
                    "kind": str(t.get("kind") or ""), "type": str(t.get("type") or ""),
                    "fields": t.get("fields") if isinstance(t.get("fields"), dict) else {},
                    "notes": str(t.get("notes") or ""), "uses": int(t.get("uses") or 0)})
    out.sort(key=lambda t: (-t["uses"], t["name"].lower()))
    return out


def drop_blanks(fields: dict) -> dict:
    """Fields the owner left empty are left out, not sent as "". cdb picks `location` and `tool` from its own
    catalogue, so an empty string is an invalid value and the whole entry is refused: the owner's first real
    entry was lost that way (2026-12-12)."""
    return {k: v for k, v in (fields or {}).items() if str(v).strip()}


def write_entry(http: httpx.Client, base: str, name: str, args: dict) -> dict:
    """Post one write op and hand back what cdb answered, whole. Raises ValueError for an op this piece does
    not send, so a caller cannot reach cleave, create_node or anything else through this door."""
    if name not in WRITE_OPS:
        raise ValueError(f"not an op this piece sends: {name}")
    r = _call(http, "POST", f"{base}/api/v1/ops/{name}", json=args)
    return r if isinstance(r, dict) else {"result": r}


def propose(http: httpx.Client, base: str, body: dict) -> dict:
    """Stage a batch of writes for a person to review, rather than writing them one by one.

    cdb's own proposals endpoint: the whole source text travels with the steps (`transcript`), each step
    carries the line it came from (`excerpt`), and the reviewer approves, edits or rejects each one in
    cdb's pending queue. That is the right shape for steps read out of a fab document, because the
    reviewer can check every one against the words it came from (rule 8, and rule 9's reviewed form).

    Raises ValueError for an op this piece does not send, so nothing but a step or a measurement goes."""
    for i, s in enumerate(body.get("steps") or []):
        if str(s.get("op") or "") not in WRITE_OPS:
            raise ValueError(f"step {i}: not an op this piece sends: {s.get('op')}")
    r = _call(http, "POST", f"{base}/api/v1/proposals", json=body)
    return r if isinstance(r, dict) else {"result": r}


def form_vocab(http: httpx.Client, base: str, project: str = "") -> dict:
    """Everything the "+" form offers, all of it cdb's own: the process and measurement types with the fields
    each one declares (`GET /api/v1/schema`), the names `location` and `tool` are picked from
    (`GET /api/v1/catalog`, rule 8), cdb's saved process templates, and the latest real steps to copy.

    The house invents no list here. A type cdb does not know cannot be chosen, and a field a type does not
    declare is only offered when cdb says that type takes open fields."""
    sch = _call(http, "GET", f"{base}/api/v1/schema") or {}
    cat = _call(http, "GET", f"{base}/api/v1/catalog") or {}
    types = {}
    for kind in ("edge", "char"):
        out = []
        for t in (sch.get("types") or {}).get(kind) or []:
            name = str(t.get("type") or "")
            if name:
                out.append({"type": name, "fields": [str(f) for f in t.get("fields") or []],
                            "open": bool(t.get("open_fields"))})
        out.sort(key=lambda t: t["type"])
        types[kind] = out
    names = sorted({str(i.get("name") if isinstance(i, dict) else i) for i in cat.get("items") or []})
    recent = []
    for s in (op(http, base, "list_recent", {"limit": 40}).get("entries")
              or op(http, base, "list_recent", {"limit": 40}).get("recent") or []):
        recent.append({"id": str(s.get("id") or ""), "kind": str(s.get("kind") or ""),
                       "type": str(s.get("type") or ""), "date": str(s.get("date") or "")[:10],
                       "fields": s.get("fields") if isinstance(s.get("fields"), dict) else {},
                       "node": str((s.get("node") or (s.get("outputs") or [""])[0]) or "")})
    recent.reverse()                                   # cdb sends oldest last; newest first reads better
    return {"types": types, "catalog": names, "templates": templates(http, base, project), "recent": recent[:40]}


STICKER = re.compile(r"(?:^|/)([A-Za-z0-9][A-Za-z0-9-]{3,40})\s*$")   # the tail of a code or of its /q/ link


def sticker_code(raw: str) -> str:
    """The code out of what a scanner or a person gives: "098146", "AUTHENTIC/098146", or the whole
    `https://…/q/AUTHENTIC/098146` link a sticker's QR carries. Empty when it is not one."""
    raw = (raw or "").strip().strip("/")
    if not raw or len(raw) > 200 or " " in raw.split("/")[-1]:
        return ""
    tail = raw.split("/q/")[-1] if "/q/" in raw else raw
    tail = tail.split("?")[0].split("#")[0].strip("/")
    parts = [p for p in tail.split("/") if p]
    if not parts or len(parts) > 2:
        return ""
    code = "/".join(parts[-2:]) if len(parts) == 2 else parts[0]
    return code if STICKER.search(code) else ""


def sticker(http: httpx.Client, base: str, code: str) -> dict:
    """What a sticker is on. cdb answers an unused one with no nodes rather than an error."""
    got = op(http, base, "get_sticker", {"code": code})
    return {"code": code, "display": str(got.get("display") or code),
            "nodes": [{"id": str(n.get("id") or ""), "name": str(n.get("name") or ""),
                       "type": str(n.get("type") or "")} for n in got.get("nodes") or [] if n.get("id")]}
