"""The calendar's own API routes (mounted by the frame, owner-only): the Calendar page's Add and Edit, and a 👎 that takes
a From the agent event off at once, with Undo. Every write goes through write.py and lands in event_writes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import gitsave, mdrules
from core.web.deps import conn, owner_login

from . import build as cbuild
from . import policy, signals, store, write

router = APIRouter()


class PageEventIn(BaseModel):
    action: str = Field(pattern="^(add|edit|delete)$")
    ref: int = 0
    calendar: str = Field(default="", max_length=120)
    title: str = Field(default="", max_length=200)
    date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    end_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    start: str = Field(default="", max_length=5)
    end: str = Field(default="", max_length=5)
    all_day: bool = False
    location: str = Field(default="", max_length=200)
    notes: str | None = Field(default=None, max_length=8000)  # the Notes box, sent only when changed
    exact: bool = False  # an edit from the page: its Place is written as given, even empty


class RemoveIn(BaseModel):
    google_id: str = Field(min_length=1, max_length=200)


def _rebuild(c) -> None:
    try:
        cbuild.build(c, log=lambda *_: None)
    except Exception:  # noqa: BLE001  (the write is done; the pages catch up at the next sync)
        pass


def _contained() -> str:
    return str(store.load_cfg().get("contained_calendar") or signals.DEFAULT_CONTAINED)


@router.get("/api/calendar/writable")
def calendar_writable(login: str = Depends(owner_login)):
    """The calendars the Add form may write to: the owner's own Google calendars (owner or writer access)."""
    try:
        client = write._client()
        try:
            return {"calendars": list(write.writable(client))}
        finally:
            if client is not write.CLIENT:
                client.close()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Google could not be reached: {type(e).__name__}") from e


@router.post("/api/calendar/page/event")
def calendar_page_event(m: PageEventIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Add, change or delete an event from the Calendar page (the owner typed it; no chat involved)."""
    try:
        out = write.apply(c, m.model_dump(), login=login, source="page")
    except write.WriteError as e:
        raise HTTPException(422, str(e)) from e
    _rebuild(c)
    return out


@router.post("/api/calendar/event/remove")
def calendar_event_remove(m: RemoveIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's 👎 on an event the agent added: off the From the agent calendar now; Undo puts it back."""
    try:
        out = write.remove_contained(c, m.google_id, _contained(), login=login)
    except write.WriteError as e:
        raise HTTPException(422, str(e)) from e
    _rebuild(c)
    return out


@router.post("/api/calendar/event/restore/{write_id}")
def calendar_event_restore(write_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    """Undo a 👎 removal."""
    try:
        out = write.restore(c, write_id, login=login)
    except write.WriteError as e:
        raise HTTPException(422, str(e)) from e
    _rebuild(c)
    return out


MARK_COLORS = ("red", "amber", "yellow", "green", "blue", "violet")  # and "none": no colour, even where the calendar has one


class MarkIn(BaseModel):
    key: str = Field(min_length=3, max_length=600)
    color: str = Field(default="", pattern="^(|none|red|amber|yellow|green|blue|violet)$")
    summary: str = Field(default="", max_length=200)


@router.post("/api/calendar/mark")
def calendar_mark(m: MarkIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's highlight on one event (a colour, or "" to clear), shown on the Calendar page; kept in the house."""
    if m.color:
        c.execute("INSERT INTO event_marks(key, color, summary) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET color = excluded.color,"
                  " summary = excluded.summary, at = strftime('%Y-%m-%dT%H:%M:%fZ','now')", (m.key, m.color, m.summary or None))
    else:
        c.execute("DELETE FROM event_marks WHERE key = ?", (m.key,))
    c.commit()
    _rebuild(c)
    return {"ok": True, "key": m.key, "color": m.color}


# Calendar filter rules (request #38, the architect's design 5c33ab3): the numbered rules under "## My rules" in the
# owner's config/calendar-policy.md. The owl only drafts a change on a card; this route writes it on the owner's tap,
# refuses when the rule no longer reads as the card showed, and saves the file in git as the owner's change (Undo in
# Dev, Changes). The next sync (within 15 minutes) re-ranks every event under the changed policy.
RULES_HEADING = "My rules"


class RuleIn(BaseModel):
    action: str = Field(pattern="^(add|edit|remove)$")
    ref: int = 0
    text: str = Field(default="", max_length=600)
    before: str = Field(default="", max_length=2000)  # the rule as the card showed it, for edit and remove


def _rule_rows(text: str) -> list[dict]:
    try:
        return [{"ref": n, "text": t} for n, t in mdrules.read(text, RULES_HEADING)]
    except mdrules.RuleError:
        return []


@router.get("/api/calendar/rules")
def calendar_rules(login: str = Depends(owner_login)):
    """The calendar filter rules as they read now, numbered."""
    return {"rules": _rule_rows(policy.policy_text())}


@router.post("/api/calendar/rules")
def calendar_rule_change(m: RuleIn, login: str = Depends(owner_login)):
    """Add, change or remove one calendar filter rule, as the owner confirmed it on the owl's card."""
    text = policy.POLICY_FILE.read_text(encoding="utf-8") if policy.POLICY_FILE.exists() else ""
    try:
        if m.action != "add" and " ".join(m.before.split()) != dict(mdrules.read(text, RULES_HEADING)).get(m.ref):
            raise mdrules.RuleError(f"rule {m.ref} has changed since the card was drafted; ask again")
        new, before, after = mdrules.change(text, RULES_HEADING, m.action, m.ref, m.text)
    except mdrules.RuleError as e:
        raise HTTPException(422, str(e)) from e
    what = {"add": "added", "edit": f"rule {m.ref} changed", "remove": f"rule {m.ref} removed"}[m.action]
    with gitsave.owner_change([policy.POLICY_FILE], f"owner: calendar filter rule {what} (Agent chat card)"):
        policy.POLICY_FILE.write_text(new, encoding="utf-8")
    return {"ok": True, "action": m.action, "before": before, "after": after, "rules": _rule_rows(new)}
