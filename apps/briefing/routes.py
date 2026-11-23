"""The Agent chat's own routes (mounted by the frame, owner-only). Its older routes still live in core/web/api.py, listed
as debt; new ones go here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.web.deps import conn, owner_login

from . import chat

router = APIRouter()


class ReminderNoted(BaseModel):
    id: int
    removed: bool = False


@router.post("/api/brief/chat/reminder-noted")
def reminder_noted(m: ReminderNoted, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner tapped Save (or Remove) on a reminder card in the Agent chat: a house line in that day's chat, so the next
    answer knows. The line is written from the reminders table, not from anything the page sends."""
    day = chat.latest_day(c)
    line = chat.note_reminder(c, day, m.id, removed=m.removed) if day else None
    if line is None:
        raise HTTPException(404, "no such reminder")
    return {"ok": True, "line": line}
