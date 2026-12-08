"""Mail triage by the Reader (Haiku, no tools): priority 0-10, kind, one-line summary, needs_reply.

Same read/do wall as the digest Reader: message text goes inside <data> as data, output is a forced tool call
validated with pydantic. Invalid or missing entries are dropped and counted.
"""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from core.config import ROOT, secret, settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE, chunks

from . import rules

PROMPT_FILE = Path(__file__).with_name("prompts") / "triage.v6.md"
KINDS = ("personal", "work", "action", "newsletter", "notification", "promotion", "other")

TRIAGE_TOOL = {
    "name": "record_triage",
    "description": "Record priority, kind, summary, needs_reply and, when the message announces one dated event, that event, for every message in the batch.",
    "input_schema": {
        "type": "object",
        "properties": {
            "messages": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "priority": {"type": "integer", "minimum": 0, "maximum": 10},
                        "kind": {"type": "string", "enum": list(KINDS)},
                        "summary": {"type": "string", "description": "One sentence, at most 25 words."},
                        "needs_reply": {"type": "boolean"},
                        "event": {
                            "type": ["object", "null"],
                            "description": "Only when the message announces one specific event with a definite date the reader might attend or must meet (seminar, talk, meeting, appointment, deadline). Otherwise null.",
                            "properties": {
                                "title": {"type": "string", "description": "Short, as a calendar entry: 'AMO seminar: Scarlett Yu (Harvard)'."},
                                "date": {"type": "string", "description": "YYYY-MM-DD, the event's local date."},
                                "start": {"type": "string", "description": "HH:MM 24h local, or '' for an all-day event or a deadline without a time."},
                                "end": {"type": "string", "description": "HH:MM, or '' when unknown."},
                                "location": {"type": "string"},
                                "tz": {"type": "string", "description": "The IANA zone the message gives the time in when it is not the reader's own ('America/New_York' for a flight out of JFK); '' otherwise."},
                            },
                            "required": ["title", "date", "start", "end", "location", "tz"],
                        },
                    },
                    "required": ["id", "priority", "kind", "summary", "needs_reply", "event"],
                },
            }
        },
        "required": ["messages"],
    },
}


class MailInput(BaseModel):
    id: str
    from_: str
    subject: str
    date: str = ""
    list_name: str = ""
    labels: list[str] = Field(default_factory=list)
    text: str = ""


class MailEvent(BaseModel):
    """One dated event a message announces; apps/mailbox/events.py copies it to the owner's "From the agent" calendar."""

    title: str = Field(min_length=1, max_length=200)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start: str = Field(default="", pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    end: str = Field(default="", pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    location: str = Field(default="", max_length=200)
    tz: str = Field(default="", max_length=64)  # the zone the mail gives the time in, when not the owner's (events.localize)

    @field_validator("tz", mode="before")
    @classmethod
    def _zone(cls, v: Any) -> str:
        """An IANA zone the house knows, else '' (the time is then taken as the owner's own, as before)."""
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        z = str(v or "").strip()
        if not z or not re.fullmatch(r"[A-Za-z_]+(?:/[A-Za-z0-9_+-]+){0,2}", z):
            return ""
        try:
            ZoneInfo(z)
        except (ZoneInfoNotFoundError, ValueError):
            return ""
        return z

    @field_validator("title", "location", mode="before")
    @classmethod
    def _clean(cls, v: Any) -> str:
        return " ".join(clean(str(v or "")).split())[:200]


class Triage(BaseModel):
    id: str
    priority: int = Field(ge=0, le=10)
    kind: Literal["personal", "work", "action", "newsletter", "notification", "promotion", "other"] = "other"
    summary: str = ""
    needs_reply: bool = False
    event: MailEvent | None = None

    @model_validator(mode="before")
    @classmethod
    def _event_or_none(cls, data: Any) -> Any:
        """A malformed event never costs the message its triage: it is dropped, the rest kept."""
        if isinstance(data, dict) and data.get("event") is not None:
            try:
                MailEvent.model_validate(data["event"])
            except ValidationError:
                data = {**data, "event": None}
        return data

    @field_validator("summary", mode="before")
    @classmethod
    def _trim(cls, v: Any) -> str:
        return " ".join(clean(str(v or "")).split()[:30])


@dataclass
class TriageResult:
    rows: list[Triage] = field(default_factory=list)
    n_invalid: int = 0
    n_missing: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    model: str = ""
    errors: list[str] = field(default_factory=list)


def local_date(published_at: str | None) -> str:
    """A message's send time in the owner's own zone, with its weekday and offset ("Sun 2026-11-15 18:00 PST (UTC-08:00)"),
    so "today", "tonight" and "8 PM" resolve to the sender's day. Times are stored in UTC: given raw, a Sunday-evening
    reminder read as Monday (2026-11-15, the NEMO booking)."""
    if not published_at:
        return ""
    import datetime as _dt
    from zoneinfo import ZoneInfo

    from core.config import settings
    try:
        t = _dt.datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    except ValueError:
        return published_at[:16]
    if t.tzinfo is None:
        t = t.replace(tzinfo=_dt.UTC)
    t = t.astimezone(ZoneInfo(settings().tz))
    off = t.strftime("%z")
    return t.strftime("%a %Y-%m-%d %H:%M %Z") + f" (UTC{off[:3]}:{off[3:]})"


def mail_block(m: MailInput, max_chars: int = 1800) -> str:
    lines = [f'<mail id="{m.id}">', f"From: {m.from_}", f"Subject: {m.subject}"]
    if m.date:
        lines.append(f"Date: {m.date}")
    if m.list_name:
        lines.append(f"List: {m.list_name}")
    if m.labels:
        lines.append("Labels: " + ", ".join(m.labels[:6]))
    body = m.text[:max_chars] + (" […]" if len(m.text) > max_chars else "")
    lines += ["Body:", body, "</mail>"]
    return "\n".join(lines)


def user_message(mails: list[MailInput]) -> str:
    return DATA_PREAMBLE + "\n\n<data>\n" + "\n\n".join(mail_block(m) for m in mails) + "\n</data>\n\nTriage every message."


def parse(raw: Any, wanted: set[str]) -> tuple[list[Triage], int, int]:
    value = raw.get("messages", []) if isinstance(raw, dict) else []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            value = []
    out, invalid, seen = [], 0, set()
    for entry in value if isinstance(value, list) else []:
        try:
            t = Triage.model_validate(entry)
        except ValidationError:
            invalid += 1
            continue
        if t.id not in wanted or t.id in seen:
            invalid += 1
            continue
        seen.add(t.id)
        out.append(t)
    return out, invalid, len(wanted - seen)


EXAMPLES = 30  # the owner's most recent Done marks and mail votes shown to the Reader


def examples(conn: sqlite3.Connection | None, limit: int = EXAMPLES) -> str:
    """What the owner did with earlier mail, newest first: Done marks (sender, subject, the priority given) and votes on
    mail items, one per line. Sender and subject are fetched text; the prompt fences them as data."""
    if conn is None:
        return "(nothing yet)"
    done = conn.execute(
        "SELECT m.item_id, m.from_name, m.from_addr, m.priority, m.kind, m.done_at AS at, i.title FROM mail m JOIN items i ON i.id = m.item_id"
        " WHERE m.status = 'done' AND m.done_at IS NOT NULL ORDER BY m.done_at DESC LIMIT ?", (int(limit),)).fetchall()
    votes = conn.execute(
        "SELECT f.id, f.verdict, f.note, f.created_at AS at, m.from_name, m.from_addr, m.priority, i.title FROM feedback f"
        " JOIN items i ON i.id = f.item_id JOIN mail m ON m.item_id = i.id WHERE f.verdict != 0 OR (f.note IS NOT NULL AND f.note != '')"
        " ORDER BY f.created_at DESC LIMIT ?", (int(limit),)).fetchall()
    lines = []
    for r in done:
        lines.append((r["at"], ("done", r["item_id"]), f"- done (given {r['priority'] if r['priority'] is not None else '?'}, {r['kind'] or 'other'}): "
                               f"{clean(r['from_name'] or r['from_addr'] or '')[:60]}: {clean(r['title'])[:120]}"))
    for r in votes:
        lines.append((r["at"], ("vote", r["id"]), f"- {'useful' if r['verdict'] > 0 else 'not useful' if r['verdict'] < 0 else 'note'} (given {r['priority'] if r['priority'] is not None else '?'}): "
                               f"{clean(r['from_name'] or r['from_addr'] or '')[:60]}: {clean(r['title'])[:120]}"
                               + (f" — they wrote: \"{clean(r['note'])[:200]}\"" if r["note"] else "")))
    lines.sort(key=lambda x: x[0] or "", reverse=True)
    shown = lines[:limit]
    from core.feedback_uses import used
    for kind in ("done", "vote"):
        used(conn, "mail triage", kind, [ref for _, (k, ref), _ in shown if k == kind])
    return "\n".join(ln for _, _, ln in shown) or "(nothing yet)"


EVENT_EXAMPLES = 20  # the owner's most recent verdicts on events the triage put on the From the agent calendar


def event_examples(conn: sqlite3.Connection | None, limit: int = EVENT_EXAMPLES) -> str:
    """What the owner said about events added from mail (the calendar's event_feedback: Good to add / Not for me and a
    note), newest first, with the message each came from. Notes are the owner's words; titles and headers are fetched."""
    if conn is None:
        return "(none yet)"
    try:
        rows = conn.execute(
            "SELECT ef.google_id, ef.verdict, ef.note, ef.summary, m.from_name, m.from_addr, i.title, i.published_at, me.event"
            " FROM event_feedback ef"
            " LEFT JOIN mail m ON m.item_id = ef.item_id LEFT JOIN items i ON i.id = ef.item_id LEFT JOIN mail_events me ON me.item_id = ef.item_id"
            " WHERE ef.verdict != 0 OR (ef.note IS NOT NULL AND ef.note != '') ORDER BY ef.at DESC LIMIT ?", (int(limit),)).fetchall()
    except sqlite3.OperationalError:  # a database from before event feedback
        return "(none yet)"
    out = []
    for r in rows:
        verdict = "wanted" if r["verdict"] > 0 else "not wanted" if r["verdict"] < 0 else "a note"
        frm = clean(r["from_name"] or r["from_addr"] or "")[:60]
        try:  # the date it was put on and the day the mail was sent, so "wrong date" can be checked against them
            ev = json.loads(r["event"] or "{}")
        except ValueError:
            ev = {}
        when = (f" on {ev['date']}" + (f" {ev['start']}" if ev.get("start") else " (all day)")) if ev.get("date") else ""
        sent = f", sent {local_date(r['published_at'])}" if r["published_at"] else ""
        out.append(f"- {verdict}: event “{clean(r['summary'] or '')[:120]}”{when}" + (f", from {frm}{sent}: {clean(r['title'] or '')[:120]}" if frm else "")
                   + (f" — they wrote: \"{clean(r['note'])[:300]}\"" if r["note"] else ""))
    from core.feedback_uses import used
    used(conn, "mail event finder", "event", [r["google_id"] for r in rows])
    return "\n".join(out) or "(none yet)"


def rules_text(conn: sqlite3.Connection | None) -> str:
    """The owner's live mail rules (rules.py), for the prompt: their own words, outside <data>."""
    if conn is None:
        return "(none in force)"
    try:
        return rules.prompt_text(rules.active(conn))
    except sqlite3.OperationalError:  # a database from before the rules table
        return "(none in force)"


def system_prompt(conn: sqlite3.Connection | None = None) -> tuple[str, str]:
    p = load_prompt(PROMPT_FILE)
    from core.profile import readable  # without vote receipts and expired (until …) lines
    return p.render(profile=readable((ROOT / "profile.md").read_text(encoding="utf-8")), examples=examples(conn),
                    rules=rules_text(conn), event_examples=event_examples(conn)), p.version


class ClaudeTriage:
    def __init__(self, model: str, system: str, chunk: int, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.system, self.chunk, self.prices = model, system, chunk, prices or {}
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=5, timeout=180)
        self.fatal = (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError, anthropic.BadRequestError)

    def _cost(self, u) -> float:
        p = self.prices
        cached = getattr(u, "cache_read_input_tokens", 0) or 0
        written = getattr(u, "cache_creation_input_tokens", 0) or 0
        return (u.input_tokens / 1e6 * p.get("input", 0) + written / 1e6 * p.get("cache_write", p.get("input", 0) * 1.25)
                + cached / 1e6 * p.get("cached_input", 0) + u.output_tokens / 1e6 * p.get("output", 0))

    def triage(self, mails: list[MailInput]) -> TriageResult:
        res = TriageResult(model=self.model)
        for batch in chunks(mails, self.chunk):
            try:
                resp = self.client.messages.create(
                    model=self.model, max_tokens=140 * len(batch) + 400,
                    system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                    tools=[TRIAGE_TOOL], tool_choice={"type": "tool", "name": "record_triage"},
                    messages=[{"role": "user", "content": user_message(batch)}],
                )
            except self.fatal as e:
                res.errors.append(f"{type(e).__name__}: {e}")
                break
            except Exception as e:  # noqa: BLE001
                res.errors.append(f"{type(e).__name__}: {e}")
                continue
            raw = next((b.input for b in resp.content if getattr(b, "type", "") == "tool_use"), {})
            rows, inv, miss = parse(raw, {m.id for m in batch})
            res.rows += rows
            res.n_invalid += inv
            res.n_missing += miss
            res.tokens_in += resp.usage.input_tokens
            res.tokens_out += resp.usage.output_tokens
            res.cost_usd += self._cost(resp.usage)
        return res


class MockTriage:
    """Dry runs and tests: newsletters by List-Id, otherwise priority by a crude heuristic."""

    model = "mock"

    def triage(self, mails: list[MailInput]) -> TriageResult:
        res = TriageResult(model=self.model)
        for m in mails:
            if "seminar" in m.subject.lower():  # a dated talk: the mock proposes an event (apps/mailbox/events.py copies it to the calendar)
                import datetime as dt
                day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
                res.rows.append(Triage(id=m.id, priority=6, kind="notification", summary="Seminar announcement.", needs_reply=False,
                                       event=MailEvent(title=m.subject[:120], date=day, start="13:00", end="14:00", location="")))
            elif m.list_name:
                res.rows.append(Triage(id=m.id, priority=3, kind="newsletter", summary=f"Newsletter from {m.list_name}.", needs_reply=False))
            elif "noreply" in m.from_ or "no-reply" in m.from_:
                res.rows.append(Triage(id=m.id, priority=2, kind="notification", summary="Automated notification.", needs_reply=False))
            else:
                res.rows.append(Triage(id=m.id, priority=6, kind="personal", summary=f"Message from {m.from_} about {m.subject[:40]}.", needs_reply=True))
        return res


def make_triage(dry: bool, conn: sqlite3.Connection | None = None):
    if dry:
        return MockTriage()
    s = settings()
    model = s.llm.reader_model
    prices = dict((s.llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
    system, _ = system_prompt(conn)
    return ClaudeTriage(model, system, chunk=12, prices=prices, api_key=secret("ANTHROPIC_API_KEY", required=True))


def inputs_for(conn: sqlite3.Connection, item_ids: list[int]) -> list[MailInput]:
    if not item_ids:
        return []
    q = ",".join("?" * len(item_ids))
    rows = conn.execute(f"SELECT m.item_id, m.from_name, m.from_addr, m.list_id, m.labels, m.body_text, i.title, i.published_at"
                        f" FROM mail m JOIN items i ON i.id = m.item_id WHERE m.item_id IN ({q})", item_ids).fetchall()
    out = []
    from .imap import list_display

    for r in rows:
        list_name = list_display(r["list_id"] or "")
        out.append(MailInput(id=str(r["item_id"]), from_=f"{r['from_name']} <{r['from_addr']}>", subject=r["title"],
                             date=local_date(r["published_at"]), list_name=list_name,
                             labels=json.loads(r["labels"] or "[]"), text=r["body_text"] or ""))
    return out
