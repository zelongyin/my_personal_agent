"""The beam-write log's routes (mounted by the frame, owner-only): list, open, new (or Copy last), save a field,
delete and undo. Tailnet only for the writes: the public entrance carries messages, not records."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.config import settings
from core.web.deps import conn, owner_login

from . import store

router = APIRouter()


class NewIn(BaseModel):
    copy_from: int | str | None = None   # a write's id, or "last"


class PatchIn(BaseModel):
    fields: dict[str, str | int | float | None] = Field(max_length=60)


def _today() -> str:
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(settings().tz)).date().isoformat()


@router.get("/api/beamwrite/writes")
def writes(login: str = Depends(owner_login), c=Depends(conn)):
    return {"writes": store.listing(c)}


@router.get("/api/beamwrite/writes/{wid}")
def write(wid: int, login: str = Depends(owner_login), c=Depends(conn)):
    w = store.one(c, wid)
    if not w:
        raise HTTPException(404, "no such write")
    return w


@router.post("/api/beamwrite/writes")
def new(body: NewIn, login: str = Depends(owner_login), c=Depends(conn)):
    src = body.copy_from
    if src == "last":
        src = store.last_id(c)
    elif src is not None and not isinstance(src, int):
        raise HTTPException(422, "copy_from is a write's id or \"last\"")
    try:
        return store.one(c, store.create(c, _today(), src))
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/api/beamwrite/writes/{wid}")
def save(wid: int, body: PatchIn, login: str = Depends(owner_login), c=Depends(conn)):
    try:
        return store.patch(c, wid, body.fields)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/api/beamwrite/writes/{wid}/delete")
def delete(wid: int, undo: bool = False, login: str = Depends(owner_login), c=Depends(conn)):
    try:
        store.delete(c, wid, undo=undo)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    return {"id": wid, "deleted": not undo}
