"""The mailbox's own API routes (mounted by the frame, owner-only): the owner's temporary mail rules (rules.py)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.web.deps import conn, owner_login

from . import rules

router = APIRouter()


class RuleIn(BaseModel):
    match: str = Field(min_length=2, max_length=300)
    priority: int | str = "high"  # 0-10, or high | normal | low
    until: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")  # local date, inclusive; empty = a week
    push: bool = False
    note: str = Field(default="", max_length=500)
    source: str = Field(default="app", pattern="^(app|owl)$")


@router.get("/api/mail/rules")
def mail_rules(login: str = Depends(owner_login), c=Depends(conn)):
    """The rules in force today."""
    return {"rules": rules.active(c)}


@router.post("/api/mail/rules")
def mail_rule_add(m: RuleIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Save a rule (the app's form, or the owl's draft once the owner taps Save)."""
    try:
        return rules.add(c, m.match, m.priority, m.until, m.push, m.note, m.source)
    except rules.RuleError as e:
        raise HTTPException(422, str(e)) from e


@router.put("/api/mail/rules/{rule_id}")
def mail_rule_change(rule_id: int, m: RuleIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Change a rule (the owl's edit draft once the owner taps Save change): the old one stays on record, taken off."""
    try:
        return rules.change(c, rule_id, m.match, m.priority, m.until, m.push, m.note, m.source)
    except KeyError:
        raise HTTPException(404, "no such rule") from None
    except rules.RuleError as e:
        raise HTTPException(422, str(e)) from e


@router.delete("/api/mail/rules/{rule_id}")
def mail_rule_remove(rule_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    if not rules.remove(c, rule_id):
        raise HTTPException(404, "no such rule")
    return {"ok": True}
