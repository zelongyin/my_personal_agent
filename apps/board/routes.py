"""The Board piece's own routes (mounted by the frame, owner-only; module standard, step 5): the agents' ideas, what
became of each yes, and the owner's answers. The Board's own routes still live in the frame for now (apps/debt.yaml)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import construction, gitsave
from core.auth import entrance
from core.notify import sessions
from core.web.deps import conn, owner_login

from . import suggestions as sg

router = APIRouter()


class SuggestionReview(BaseModel):
    status: str = Field(pattern=r"^(open|yes|no)$")
    reply: str = Field(default="", max_length=2000)


@router.get("/api/suggestions")
def ideas(login: str = Depends(owner_login), c=Depends(conn)):
    """The agents' ideas (wiki/suggestions.yaml) with the owner's answers so far, and for each yes what became of it:
    waiting for a round, building, built and waiting for Deploy, deployed (from the inbox and the rounds)."""
    return {"items": sg.progress(c, sg.load())}


@router.post("/api/suggestions/{sid}")
def review(sid: str, r: SuggestionReview, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner answers an idea: yes, no, or open (reopen, or feedback alone), with an optional line of feedback. Written
    back to the YAML; feedback alone is also sent to the posting role; a yes files a request in the construction inbox."""
    try:
        with gitsave.owner_change([sg.FILE], f"owner: answer on Idea {sid}: {r.status}" + (" with a note" if r.reply.strip() else "")):
            it = sg.review(sid, r.status, r.reply)
    except KeyError:
        raise HTTPException(404, "no such suggestion") from None
    if r.status == "open" and it["reply"]:  # feedback without a verdict: kept on the item and sent to the role that posted it
        sessions.notify_role(it["who"], f"Feedback on your idea “{it['id']}” ({it.get('title') or it['text'][:60]}): {it['reply']}", source="ideas")
    if r.status == "yes":
        text = f"Approved idea “{it['id']}” (posted by the {it['who']} role): {it['text']}"
        if it["reply"]:
            text += f" Owner's note: {it['reply']}"
        role = it["who"] if it["who"] in ("backend", "frontend", "wiki", "construction", "resource") else None
        it["inbox_id"] = construction.file_request(c, login, text, source="ideas", context={"idea": it["id"], "who": it["who"]}, role=role)
    return sg.progress(c, [it])[0]


# ---- the owner's own tickets (owner, 2026-12-04): raised from Home, sent to one role, answered in the ticket's thread --

class TicketIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    role: str = Field(pattern="^(backend|frontend|wiki|construction|resource|architect)$")
    route: str = Field(default="now", pattern="^(now|queue)$")  # now: the role's live session; queue: the next build round


@router.post("/api/tickets")
def raise_ticket(t: TicketIn, login: str = Depends(owner_login), via: str = Depends(entrance), c=Depends(conn)):
    """The owner raises a ticket on the Board for one role. "now" sends it to that role's live session (and its inbox
    file), which acts and answers in the ticket's thread; "queue" files it for the next build round instead, and the
    role only hears that it is queued. Saved in git as the owner's change."""
    import datetime as dt

    from core.items import clean_lines

    from . import board

    said = clean_lines(t.text)
    if not said:
        raise HTTPException(422, "say something")
    public = via == "public"  # through the public entrance: kept on the Board, stamped, never sent or queued from here
    queue = t.route == "queue" and not public
    with gitsave.owner_change([board.FILE], f"owner: new Board ticket for {t.role}" + (" (via public)" if public else "")):
        it = board.raise_ticket(said, t.role, queue=queue, at=dt.datetime.now().strftime("%H:%M"), via=via)
        if queue:  # the request's id stays on the item, so the round's news answers the ticket (signals.py)
            inbox_id = construction.file_request(c, login, f"A ticket the owner raised on the Board (“{it['title']}”, {it['id']}): {said}",
                                                 source="board", context={"board_item": it["id"]}, role=t.role)
            it = board.mark(it["id"], inbox_id=inbox_id)
    if public:
        it["notified"] = {"kept": "on the Board, via public: the role reads it at its next task; nothing is sent or queued from here"}
        return it
    if queue:
        note = (f"FYI, the owner raised Board ticket “{it['title']}” ({it['id']}) for the next build round, as request "
                f"#{it['inbox_id']}: {said} Do not work on it in this session; the build round takes it.")
    else:
        note = (f"The owner raised a ticket for you on the Board; act on it now: “{it['title']}” ({it['id']}): {said} "
                f"Answer in its thread when done or when you need them: python -m apps.board.say {it['id']} {t.role} \"…\", "
                f"then make site.")
    it["notified"] = sessions.notify_role(t.role, note)
    return it
