"""The active agent's own API routes (mounted by the frame, owner-only). The rest of its routes still live in the frame's
core/web/api.py, listed as debt; new ones go here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.auth import entrance
from core.web.deps import conn, owner_login

from . import reminders, store

router = APIRouter()


@router.post("/api/active/drafts/{message_id}/{kind}")
def draft_done(message_id: int, kind: str, saved: bool = False, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner answered a draft in the active chat (saved it, or Not now): it stops being shown again. `saved` on a
    to-do draft (the list's own route has just added it) leaves a house line, from the kept draft, so the next answer knows."""
    if kind not in store.DRAFT_KINDS:
        raise HTTPException(404, "no such draft kind")
    d, parent = store.pending_draft(c, message_id, kind) if saved and kind == "todo_draft" else (None, None)
    ok = store.resolve_draft(c, message_id, kind)
    if ok and d:
        line = todo_line(d)
        if line:
            store.add_message(c, "house", line, parent_id=parent)
    return {"ok": ok}


def todo_line(d: dict) -> str:
    """The house line for a to-do draft the owner saved (request #46: ticks, edits and removals too), from the kept draft."""
    act, title = str(d.get("action") or "add"), str(d.get("title") or "")
    if act == "add":
        return (f"Added to the owner's to-do list: “{d['text']}”" + (f", due {d['due']}" if d.get("due") else "") + ".") if d.get("text") else ""
    if not title:
        return ""
    if act == "edit":
        what = ([f"now reads “{d['text']}”"] if d.get("text") else []) + \
               (["no due day"] if d.get("clear_due") else [f"due {d['due']}"] if d.get("due") else [])
        return f"Changed on the owner's to-do list: “{title}”, " + " and ".join(what) + "."
    said = {"done": "Ticked done on", "undone": "Unticked on", "remove": "Removed from"}.get(act)
    return f"{said} the owner's to-do list: “{title}”." if said else ""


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


# ---- the Home feed: posts and their threads (feedview.py, wiki/notes/home-feed.md) -------------------------------------

class FeedOn(BaseModel):
    on: bool


@router.get("/api/active/feed")
def feed(login: str = Depends(owner_login), c=Depends(conn)):
    """The owl's posts for the Home feed, newest first, with their sources and price lines; and the ones the owner
    marked done, folded underneath."""
    from . import feedview

    done = [{k: p.get(k) for k in ("id", "headline", "created_at", "done_at", "comments")} for p in store.feed_done(c)]
    return {"on": store.feed_on(c), "posts": [feedview.dress(c, p) for p in store.feed(c)], "done": done}


@router.post("/api/active/feed")
def feed_switch(m: FeedOn, login: str = Depends(owner_login), c=Depends(conn)):
    """Settings, Home, Feed (beta): Home shows the owl's posts, and the chat opens from the button at the top right."""
    from core.db import kv_set

    kv_set(c, store.FEED_KEY, "1" if m.on else "0")
    return {"on": m.on}


@router.get("/api/active/posts/{post_id}")
def post_view(post_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    from . import feedview

    p = store.post(c, post_id)
    if p is None:
        raise HTTPException(404, "no such post")
    return feedview.dress(c, p)


class PostIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/api/active/posts")
def post_new(m: PostIn, login: str = Depends(owner_login), via: str = Depends(entrance), c=Depends(conn)):
    """The owner's own post on the feed (owner, 2026-12-04): written at once, then the owl answers in its thread with the
    chat's tools, so what it can do (a calendar entry, a reminder, a look in the house or on the web) shows there. If it
    cannot answer now, the thread says why."""
    from core.items import clean_lines

    from . import feedview, reply

    q = clean_lines(m.text)[:2000]
    if not q:
        raise HTTPException(422, "say something")
    pid = store.add_message(c, "owner", q, model=store.OWNER_POST, via=via)
    try:
        reply.say(c, q, login=login, thread_of=pid, asked_id=pid, via=via)
    except reply.ReplyError as e:
        store.add_message(c, "house", f"Not answered yet: {e}", parent_id=pid)
    return feedview.dress(c, store.post(c, pid))


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    voice: str = Field(default="af_heart", max_length=20)
    speed: float = Field(default=1.0, ge=0.7, le=1.4)


@router.post("/api/active/speak")
def speak(m: SpeakIn, login: str = Depends(owner_login)):
    """One sentence in the owl's Kokoro voice (kokoro.py), as MP3: from the cache, or from the pa-voice service on this
    machine. 503 when that service is not running, so the phone falls back to its own voice."""
    import httpx
    from fastapi.responses import Response

    from . import kokoro

    try:
        text, voice, speed = kokoro.check(m.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    path, head = kokoro.cached(text, voice, speed), {"Cache-Control": "private, max-age=86400"}
    if path.exists():
        return Response(path.read_bytes(), media_type="audio/mpeg", headers=head)
    try:
        r = httpx.post(f"http://127.0.0.1:{kokoro.PORT}/speak", json={"text": text, "voice": voice, "speed": speed}, timeout=90)
    except httpx.HTTPError as e:
        raise HTTPException(503, "the Kokoro voice is not running") from e
    if r.status_code != 200 or r.headers.get("content-type", "") != "audio/mpeg":
        raise HTTPException(502, "the Kokoro voice could not say that")
    return Response(r.content, media_type="audio/mpeg", headers=head)


@router.get("/api/active/kokoro")
def kokoro_state(login: str = Depends(owner_login)):
    """Whether the Kokoro voice is running here, and its voices, for the picker in Settings. Reads only."""
    import httpx

    from . import kokoro

    try:
        on = httpx.get(f"http://127.0.0.1:{kokoro.PORT}/", timeout=2).status_code == 200
    except httpx.HTTPError:
        on = False
    return {"on": on, "voices": [{"id": k, "label": v} for k, v in kokoro.VOICES.items()]}


class SpokenIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/api/active/voice/clean")
def voice_clean(m: SpokenIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The second pass on a spoken message: the phone heard `text`; Haiku fixes misheard names and lab words with the
    house's own words (voice.py). It writes nothing but its cost; the owner still taps Send."""
    from . import voice

    return voice.clean(c, m.text)


class CommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/api/active/posts/{post_id}/comment")
def post_comment(post_id: int, m: CommentIn, login: str = Depends(owner_login), via: str = Depends(entrance), c=Depends(conn)):
    """The owner's comment under a post; the owl answers in the thread (reply.say with thread_of)."""
    from . import feedview, reply

    try:
        out = reply.say(c, m.text, login=login, thread_of=post_id, via=via)
    except reply.ReplyError as e:
        raise HTTPException(422, str(e)) from e
    if out.get("post"):
        out["post"] = feedview.dress(c, out["post"])
    return out


class DoneIn(BaseModel):
    done: bool = True


@router.post("/api/active/posts/{post_id}/done")
def post_done(post_id: int, m: DoneIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's Done on a post: it folds away under the feed (Done), and Undo brings it back. The owl's next look
    sees it marked done."""
    from . import feedview

    if not store.set_done(c, post_id, m.done):
        raise HTTPException(404, "no such post")
    return feedview.dress(c, store.post(c, post_id))


class ActIn(BaseModel):
    action: str = Field(pattern="^(remind|less)$")
    when: str = Field(default="1h", pattern="^(1h|tonight|tomorrow)$")


@router.post("/api/active/posts/{post_id}/act")
def post_act(post_id: int, m: ActIn, login: str = Depends(owner_login), c=Depends(conn)):
    """One tap under a post that acts at once: Remind me (a reminder with the headline, booked on this tap) or Less like
    this (the topic goes quiet and the owl's ratings learn it). Said in the thread, so the owl's next answer knows."""
    import datetime as dt

    from . import feedview

    p = store.post(c, post_id)
    if p is None:
        raise HTTPException(404, "no such post")
    if m.action == "remind":
        now = dt.datetime.now(store.tz())
        at = {"1h": now + dt.timedelta(hours=1),
              "tonight": now.replace(hour=20, minute=0, second=0, microsecond=0) + (dt.timedelta(days=1) if now.hour >= 20 else dt.timedelta(0)),
              "tomorrow": (now + dt.timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)}[m.when]
        try:
            r = reminders.add(c, at.strftime("%Y-%m-%dT%H:%M"), p["headline"], "app")
        except reminders.ReminderError as e:
            raise HTTPException(422, str(e)) from e
        store.add_message(c, "house", f"⏰ Reminder booked for {r['when']}: {r['text']} (reminder #{r['id']}).", parent_id=post_id)
    else:
        if p.get("topic"):
            store.clear(c, post_id, source="feed")
        store.set_feedback(c, post_id, -1, "less like this")
        store.add_message(c, "house", "The owner asked for less like this: the topic goes quiet unless it really changes.", parent_id=post_id)
    return feedview.dress(c, store.post(c, post_id))
