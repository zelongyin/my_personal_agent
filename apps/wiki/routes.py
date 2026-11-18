"""The Wiki piece's own routes (mounted by the frame, owner-only; module standard, step 5): pin a note to the top of
Dev, Notes. The pins are a list of slugs in kv (`wiki.pinned_notes`), newest pin first; the pages are rebuilt after."""
from __future__ import annotations

import json
import threading

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.db import kv_set
from core.web.deps import conn, owner_login

from . import content

router = APIRouter()
REBUILD = None  # tests set a stand-in; by default the Wiki and Dev pages are rebuilt in the background
_LOCK = threading.Lock()


class PinIn(BaseModel):
    pinned: bool = True


def _rebuild() -> None:
    def run() -> None:
        from core import db

        from . import build
        with _LOCK:  # one rebuild at a time; a second tap waits for the first
            c = db.connect()
            try:
                build.build(c, log=lambda *_: None)
            finally:
                c.close()
    threading.Thread(target=run, daemon=True).start()


@router.post("/api/wiki/notes/{slug}/pin")
def pin_note(slug: str, m: PinIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Pin a note to the top of Dev, Notes (or unpin it). Returns the pins, newest first."""
    if slug not in {p.stem for p in content.files("notes", content.WIKI_DIR)}:
        raise HTTPException(404, "no such note")
    pins = [s for s in content.pinned(c) if s != slug]
    if m.pinned:
        pins.insert(0, slug)
    kv_set(c, content.PIN_KEY, json.dumps(pins))
    (REBUILD or _rebuild)()
    return {"pinned": pins}
