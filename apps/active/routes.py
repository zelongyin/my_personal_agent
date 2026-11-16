"""The active agent's own API routes (mounted by the frame, owner-only). The rest of its routes still live in the frame's
core/web/api.py, listed as debt; new ones go here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from core.web.deps import conn, owner_login

from . import store

router = APIRouter()


@router.post("/api/active/drafts/{message_id}/{kind}")
def draft_done(message_id: int, kind: str, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner answered a draft in the active chat (saved it, or Not now): it stops being shown again."""
    if kind not in store.DRAFT_KINDS:
        raise HTTPException(404, "no such draft kind")
    return {"ok": store.resolve_draft(c, message_id, kind)}
