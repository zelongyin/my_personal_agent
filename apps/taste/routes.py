"""The taste piece's routes (the frame mounts this router behind its owner check; listed in module.md)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from core import gitsave
from core.profile import decide
from core.profile import path as profile_path
from core.web.deps import conn, owner_login

router = APIRouter(prefix="/api/taste")


def _row(r) -> dict:
    d = dict(r)
    try:
        d["note"] = json.loads(d.get("note") or "{}")
    except json.JSONDecodeError:
        d["note"] = {"summary": d.get("note")}
    return d


@router.get("/proposal")
def taste_get(login: str = Depends(owner_login), c=Depends(conn)):
    """The newest proposal waiting for the owner, if any, and the last few decided."""
    rows = c.execute("SELECT * FROM profile_versions WHERE approved IN (0, 1, -1) ORDER BY id DESC LIMIT 6").fetchall()
    return {"waiting": next((_row(r) for r in rows if r["approved"] == 0), None),
            "decided": [{k: v for k, v in _row(r).items() if k != "content"} for r in rows if r["approved"] != 0]}


@router.post("/propose")
def taste_propose(login: str = Depends(owner_login), c=Depends(conn)):
    """Propose a revision now (one model call and two Reader passes over the held-out votes; a few cents)."""
    from .run import propose_now
    return propose_now(c, log=lambda *_: None)


@router.post("/{version_id}/{verdict}")
def taste_decide(version_id: int, verdict: str, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's tap: approve writes profile.md (the old text is kept), dismiss sets the proposal aside."""
    if verdict not in ("approve", "dismiss"):
        raise HTTPException(404, "approve or dismiss")
    try:
        with gitsave.owner_change([profile_path()] if verdict == "approve" else [], f"owner: taste change approved (proposal #{version_id}, Dev, Feedback, Taste)"):
            r = decide(c, version_id, verdict == "approve")
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return {"id": r["id"], "approved": r["approved"]}
