"""The feedback piece's routes (mounted by the frame behind its owner check)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from core.web.deps import conn, owner_login

from . import feed

router = APIRouter()


@router.get("/api/feedback/all")
def all_feedback(days: int = 30, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's feedback of the last `days` days (7 to 365), grouped by day, each with where it went."""
    return feed.timeline(c, max(7, min(365, int(days))))


@router.get("/api/feedback/search")
def search_feedback(q: str = "", login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's own words of the last year that hold every word of `q`."""
    return feed.search(c, q[:200])
