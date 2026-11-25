"""The Board piece's own routes (mounted by the frame, owner-only; module standard, step 5): the agents' ideas, what
became of each yes, and the owner's answers. The Board's own routes still live in the frame for now (apps/debt.yaml)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import construction, gitsave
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
