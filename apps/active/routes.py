"""The active agent's own API routes (mounted by the frame, owner-only). The rest of its routes still live in the frame's
core/web/api.py, listed as debt; new ones go here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.web.deps import conn, owner_login

from . import reminders, store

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


# ---- reminders the owner books (reminders.py): drafted by the owl, booked on the owner's tap, sent by the loop ----------

class ReminderIn(BaseModel):
    at: str = Field(min_length=10, max_length=25)  # local time, YYYY-MM-DDTHH:MM
    text: str = Field(min_length=1, max_length=500)
    source: str = Field(default="app", pattern="^(owl|chat|app)$")


@router.get("/api/active/reminders")
def reminders_list(login: str = Depends(owner_login), c=Depends(conn)):
    """Reminders waiting, soonest first, and those sent in the last week."""
    return {"reminders": reminders.upcoming(c), "recent": reminders.recent(c)}


@router.post("/api/active/reminders")
def reminder_add(m: ReminderIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Book a reminder (the owl's card on the owner's Save, or the app). Said in the owl's chat, so its next answer knows."""
    try:
        r = reminders.add(c, m.at, m.text, m.source)
    except reminders.ReminderError as e:
        raise HTTPException(422, str(e)) from e
    store.add_message(c, "house", f"Booked a reminder for {r['when']}: {r['text']} (reminder #{r['id']}).")
    return r


@router.delete("/api/active/reminders/{rid}")
def reminder_remove(rid: int, login: str = Depends(owner_login), c=Depends(conn)):
    row = c.execute("SELECT at, text FROM active_reminders WHERE id = ?", (rid,)).fetchone()
    if row is None or not reminders.remove(c, rid):
        raise HTTPException(404, "no such waiting reminder")
    store.add_message(c, "house", f"Took off the reminder for {reminders.when_words(row['at'])}: {row['text']} (reminder #{rid}).")
    return {"ok": True}


# ---- the owl's voice (app.yaml voices; the owner's pick is kv active.voice) ----------------------------------------------

class VoiceIn(BaseModel):
    voice: str = Field(min_length=1, max_length=40)


@router.get("/api/active/voices")
def voices_list(login: str = Depends(owner_login), c=Depends(conn)):
    """The voices the owl can write in, each with a sample line, and the one it uses now."""
    now, _ = store.voice(c)
    return {"current": now, "voices": [{"name": k, "label": v["label"], "sample": v["sample"]} for k, v in store.voices().items()]}


@router.post("/api/active/voice")
def voice_set(m: VoiceIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner picks the owl's voice. Said in the chat, so it is on record and the next answer knows."""
    from core.db import kv_set

    vs = store.voices()
    if m.voice not in vs:
        raise HTTPException(422, "no such voice")
    was, _ = store.voice(c)
    kv_set(c, store.VOICE_KEY, m.voice)
    if m.voice != was:
        store.add_message(c, "house", f"The owner switched the owl's voice to “{vs[m.voice]['label']}”.")
    return {"current": m.voice}


# ---- which model answers (route.py): the owner's pick under the chat, and Redo with Opus -------------------------------

class PickIn(BaseModel):
    model: str = Field(pattern="^(auto|opus|sonnet)$")


@router.post("/api/active/answer-model")
def answer_model(m: PickIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Auto, Opus or Sonnet for the owl's answers. Said in the chat, so it is on record."""
    from core.db import kv_set

    from . import route

    was = route.picked(c)
    kv_set(c, route.PICK_KEY, m.model)
    if m.model != was:
        store.add_message(c, "house", "Answers now come from " + ({"auto": "Auto: the house picks Opus or Sonnet for each message",
                                                                    "opus": "Opus", "sonnet": "Sonnet"}[m.model]) + ".")
    return store.state(c)


class RedoIn(BaseModel):
    message_id: int


@router.post("/api/active/redo")
def redo(m: RedoIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Ask the question behind an answer again, on Opus; the new answer goes below the old one."""
    from . import reply

    try:
        return reply.redo(c, m.message_id)
    except reply.ReplyError as e:
        raise HTTPException(422, str(e)) from e
