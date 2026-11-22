"""The active agent's own API routes (mounted by the frame, owner-only). The rest of its routes still live in the frame's
core/web/api.py, listed as debt; new ones go here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.web.deps import conn, owner_login

from . import store

router = APIRouter()


@router.post("/api/active/drafts/{message_id}/{kind}")
def draft_done(message_id: int, kind: str, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner answered a draft in the active chat (saved it, or Not now): it stops being shown again."""
    if kind not in store.DRAFT_KINDS:
        raise HTTPException(404, "no such draft kind")
    return {"ok": store.resolve_draft(c, message_id, kind)}


class ClearIn(BaseModel):
    message_id: int
    on: bool = True


@router.post("/api/active/cleared")
def cleared(m: ClearIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's "this is cleared" on an unprompted owl message (or taking it back): the owl stays quiet on its topic
    until something really changes. Said in the chat, so it is on record and the next answer knows."""
    row = c.execute("SELECT topic FROM active_messages WHERE id = ? AND role = 'agent'", (m.message_id,)).fetchone()
    if row is None or not row["topic"]:
        raise HTTPException(404, "only the owl's own unprompted messages can be cleared")
    if m.on:
        x = store.clear(c, m.message_id, source="button")
        store.add_message(c, "house", f"The owner marked “{x['title'] or x['topic']}” cleared: quiet on it unless something really changes.")
    elif store.lift(c, row["topic"], "owner"):
        store.add_message(c, "house", f"The owner took back clearing “{row['topic']}”.")
    return store.state(c)


class UncapIn(BaseModel):
    on: bool


@router.post("/api/active/uncap")
def uncap(m: UncapIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner lifts the owl's dollar caps for the rest of today (or puts them back). Said in the chat, so it is on record."""
    was = store.uncapped(c)
    store.set_uncapped(c, m.on)
    if m.on != was:
        store.add_message(c, "house", "No spending cap for the rest of today, at your request; the caps return at midnight."
                          if m.on else "Spending caps are back on.")
    return store.state(c)
