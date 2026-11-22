"""The Wiki piece's own routes (mounted by the frame, owner-only; module standard, step 5): pin a note to the top of
Dev, Notes. The pins are a list of slugs in kv (`wiki.pinned_notes`), newest pin first; the pages are rebuilt after."""
from __future__ import annotations

import json
import threading

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.db import kv_set
from core.web.deps import conn, owner_login

from . import content, edit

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


class RecipeIn(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    base: str = Field(default="", max_length=40)  # the digest the page loaded; a save over a newer file is refused


class RestoreIn(BaseModel):
    sha: str = Field(min_length=4, max_length=40)


def _recipe(fn, *a, **k):
    try:
        return fn(*a, **k)
    except edit.EditError as e:
        raise HTTPException(404 if str(e).startswith("no such") else 409 if "changed since" in str(e) else 422, str(e)) from e


@router.get("/api/wiki/recipes/{slug}")
def recipe_source(slug: str, login: str = Depends(owner_login)):
    """A recipe's file to edit, with its kept versions, newest first (request #33)."""
    return {**_recipe(edit.source, slug), "versions": _recipe(edit.versions, slug)}


@router.post("/api/wiki/recipes/{slug}")
def recipe_save(slug: str, m: RecipeIn, login: str = Depends(owner_login)):
    """The owner's edit: checked, written and kept as a version in git; the pages are rebuilt."""
    out = _recipe(edit.save, slug, m.text, m.base, login=login)
    if out["changed"]:
        (REBUILD or _rebuild)()
    return {**out, "versions": _recipe(edit.versions, slug)}


@router.post("/api/wiki/recipes/{slug}/restore")
def recipe_restore(slug: str, m: RestoreIn, login: str = Depends(owner_login)):
    """Bring an earlier version of the recipe back, as a new version."""
    out = _recipe(edit.restore, slug, m.sha, login=login)
    if out["changed"]:
        (REBUILD or _rebuild)()
    return {**out, "versions": _recipe(edit.versions, slug)}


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
