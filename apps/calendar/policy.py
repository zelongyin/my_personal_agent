"""The calendar policy: config/calendar-policy.md (the owner's words) applied by the Reader (Haiku, no tools) to every new
or changed event, once. Scores live in event_scores keyed by (calendar, uid, summary); a changed policy re-scores all.

Same wall as the mail triage: events go inside <data> as data, the answer is a forced tool call validated with pydantic."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator

from core.config import ROOT, secret, settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE, chunks

POLICY_FILE = ROOT / "config" / "calendar-policy.md"
PROMPT_FILE = Path(__file__).with_name("prompts") / "policy.v1.md"
BATCH = 25

POLICY_TOOL = {
    "name": "record_calendar_policy",
    "description": "Record a priority and a short reason for every event in the batch.",
    "input_schema": {
        "type": "object",
        "properties": {
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "priority": {"type": "integer", "minimum": 0, "maximum": 10},
                        "reason": {"type": "string", "description": "At most twelve words."},
                    },
                    "required": ["id", "priority", "reason"],
                },
            }
        },
        "required": ["events"],
    },
}


class EventInput(BaseModel):
    id: str
    calendar: str
    summary: str
    when: str = ""
    location: str = ""
    description: str = ""
    recurring: bool = False


class Verdict(BaseModel):
    id: str
    priority: int = Field(ge=0, le=10)
    reason: str = ""

    @field_validator("reason", mode="before")
    @classmethod
    def _trim(cls, v: Any) -> str:
        return " ".join(clean(str(v or "")).split()[:16])


@dataclass
class PolicyResult:
    rows: list[Verdict] = field(default_factory=list)
    n_invalid: int = 0
    n_missing: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    model: str = ""
    errors: list[str] = field(default_factory=list)


def policy_text() -> str:
    return POLICY_FILE.read_text(encoding="utf-8").strip() if POLICY_FILE.exists() else ""


def policy_hash(text: str | None = None) -> str:
    t = policy_text() if text is None else text
    return hashlib.sha1((t + "|" + load_prompt(PROMPT_FILE).version).encode("utf-8")).hexdigest()[:12]


def summary_hash(summary: str, location: str = "", description: str = "") -> str:
    return hashlib.sha1(f"{summary}\n{location}\n{description[:300]}".encode()).hexdigest()[:12]


def event_block(e: EventInput) -> str:
    lines = [f'<event id="{e.id}">', f"Calendar: {e.calendar}", f"Title: {e.summary or '(untitled)'}"]
    if e.when:
        lines.append(f"When: {e.when}" + (" (recurring)" if e.recurring else ""))
    if e.location:
        lines.append(f"Where: {e.location}")
    if e.description:
        lines.append("Notes: " + e.description[:300])
    lines.append("</event>")
    return "\n".join(lines)


def user_message(evs: list[EventInput]) -> str:
    return DATA_PREAMBLE.replace("to be scored", "to be ranked") + "\n\n<data>\n" + "\n\n".join(event_block(e) for e in evs) + "\n</data>\n\nRank every event."


def parse(raw: Any, wanted: set[str]) -> tuple[list[Verdict], int, int]:
    value = raw.get("events", []) if isinstance(raw, dict) else []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            value = []
    out, invalid, seen = [], 0, set()
    for entry in value if isinstance(value, list) else []:
        try:
            v = Verdict.model_validate(entry)
        except ValidationError:
            invalid += 1
            continue
        if v.id not in wanted or v.id in seen:
            invalid += 1
            continue
        seen.add(v.id)
        out.append(v)
    return out, invalid, len(wanted - seen)


def system_prompt() -> tuple[str, str]:
    p = load_prompt(PROMPT_FILE)
    return p.render(policy=policy_text() or "(no policy written yet: rank everything 6)"), p.version


class ClaudePolicy:
    def __init__(self, model: str, system: str, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.system, self.prices = model, system, prices or {}
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=5, timeout=180)
        self.fatal = (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError, anthropic.BadRequestError)

    def _cost(self, u) -> float:
        p = self.prices
        cached = getattr(u, "cache_read_input_tokens", 0) or 0
        written = getattr(u, "cache_creation_input_tokens", 0) or 0
        return (u.input_tokens / 1e6 * p.get("input", 0) + written / 1e6 * p.get("cache_write", p.get("input", 0) * 1.25)
                + cached / 1e6 * p.get("cached_input", 0) + u.output_tokens / 1e6 * p.get("output", 0))

    def rank(self, evs: list[EventInput]) -> PolicyResult:
        res = PolicyResult(model=self.model)
        for batch in chunks(evs, BATCH):
            try:
                resp = self.client.messages.create(
                    model=self.model, max_tokens=60 * len(batch) + 300,
                    system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                    tools=[POLICY_TOOL], tool_choice={"type": "tool", "name": POLICY_TOOL["name"]},
                    messages=[{"role": "user", "content": user_message(batch)}],
                )
            except self.fatal as e:
                res.errors.append(f"{type(e).__name__}: {e}")
                break
            except Exception as e:  # noqa: BLE001
                res.errors.append(f"{type(e).__name__}: {e}")
                continue
            raw = next((b.input for b in resp.content if getattr(b, "type", "") == "tool_use"), {})
            rows, inv, miss = parse(raw, {e.id for e in batch})
            res.rows += rows
            res.n_invalid += inv
            res.n_missing += miss
            res.tokens_in += resp.usage.input_tokens
            res.tokens_out += resp.usage.output_tokens
            res.cost_usd += self._cost(resp.usage)
        return res


class MockPolicy:
    """Dry runs and tests: a crude reading of the owner's rules."""

    model = "mock"

    def rank(self, evs: list[EventInput]) -> PolicyResult:
        res = PolicyResult(model=self.model)
        for e in evs:
            t = e.summary.lower()
            if "zelong" in t or " zy" in f" {t}":
                res.rows.append(Verdict(id=e.id, priority=9, reason="Named after the owner"))
            elif "plassys" in e.calendar.lower():
                res.rows.append(Verdict(id=e.id, priority=3, reason="Plassys run without the owner's name"))
            elif "wednesday" in t:
                res.rows.append(Verdict(id=e.id, priority=3, reason="Wednesday meeting; check Slack instead"))
            else:
                res.rows.append(Verdict(id=e.id, priority=6, reason="Normal by default"))
        return res


RANKER = None  # tests inject a ranker here


def make_policy(dry: bool):
    if RANKER is not None:
        return RANKER
    if dry:
        return MockPolicy()
    s = settings()
    model = s.llm.reader_model
    prices = dict((s.llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
    system, _ = system_prompt()
    return ClaudePolicy(model, system, prices=prices, api_key=secret("ANTHROPIC_API_KEY", required=True))


def _pending(conn: sqlite3.Connection, phash: str) -> list[sqlite3.Row]:
    rows = conn.execute("SELECT calendar, uid, summary, location, description, MIN(start_utc) AS start_utc, all_day, COUNT(*) AS n, MIN(id) AS id"
                        " FROM events GROUP BY calendar, uid, summary, location, description").fetchall()
    scored = {(r["calendar"], r["uid"], r["summary_hash"]) for r in conn.execute("SELECT calendar, uid, summary_hash FROM event_scores WHERE policy_hash = ?", (phash,))}
    return [r for r in rows if (r["calendar"], r["uid"], summary_hash(r["summary"] or "", r["location"] or "", r["description"] or "")) not in scored]


def apply_scores(conn: sqlite3.Connection, phash: str) -> int:
    """Copy the current policy's scores onto the cached events (priority, reason). Returns rows updated."""
    cur = conn.execute(
        "UPDATE events SET priority = (SELECT s.priority FROM event_scores s WHERE s.calendar = events.calendar AND s.uid = events.uid"
        "   AND s.policy_hash = ? ORDER BY s.scored_at DESC LIMIT 1),"
        " reason = (SELECT s.reason FROM event_scores s WHERE s.calendar = events.calendar AND s.uid = events.uid"
        "   AND s.policy_hash = ? ORDER BY s.scored_at DESC LIMIT 1)", (phash, phash))
    conn.commit()
    return cur.rowcount


def rank_new(conn: sqlite3.Connection, dry: bool, tz, cap_usd: float, log=print) -> PolicyResult:
    """Score every unscored (calendar, uid, summary) under the current policy, store, and apply to the cache."""
    phash = policy_hash()
    todo = _pending(conn, phash)
    res = PolicyResult()
    if todo:
        import datetime as dt
        from zoneinfo import ZoneInfo

        tz = tz or ZoneInfo(settings().tz)
        inputs = []
        for r in todo:
            when = r["start_utc"]
            if not r["all_day"]:
                try:
                    when = dt.datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC).astimezone(tz).strftime("%a %b %-d %H:%M")
                except ValueError:
                    pass
            inputs.append(EventInput(id=str(r["id"]), calendar=r["calendar"], summary=r["summary"] or "", when=when, location=r["location"] or "",
                                     description=(r["description"] or "")[:300], recurring=r["n"] > 1))
        reader = make_policy(dry)
        res = reader.rank(inputs)
        by_id = {str(r["id"]): r for r in todo}
        for v in res.rows:
            r = by_id[v.id]
            conn.execute("INSERT INTO event_scores(calendar, uid, summary_hash, priority, reason, policy_hash, model) VALUES (?,?,?,?,?,?,?)",
                         (r["calendar"], r["uid"], summary_hash(r["summary"] or "", r["location"] or "", r["description"] or ""), v.priority, v.reason, phash, res.model))
        conn.commit()
        log(f"  policy: ranked {len(res.rows)} of {len(todo)} new event(s)" + (f", {res.n_invalid} invalid, {res.n_missing} missing" if res.n_invalid or res.n_missing else "")
            + f", ${res.cost_usd:.4f}")
        if res.cost_usd > cap_usd:
            res.errors.append(f"policy ranking cost ${res.cost_usd:.3f}, over the cap ${cap_usd:.2f}")
    apply_scores(conn, phash)
    return res
