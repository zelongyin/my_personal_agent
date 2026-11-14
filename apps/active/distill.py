"""The owl's memory update: when enough of the owner's ratings are waiting, fold them into its memory.

The memory has three parts (store.py): a short summary (the high-level picture every look reads), rules (one standing
wish each) and skills (a playbook per kind of news, read only when that kind is on the page). One model call, no tools,
reads the memory and the waiting ratings and proposes edits as JSON; the house checks them, applies them as new
versions (nothing is overwritten: old versions are retired and stay on record), notes which ratings it folded, and
posts one small system line in the chat. The owner can undo an update (Settings → Agent), which restores the previous
versions and returns its ratings to the waiting pile. The ratings themselves are never changed.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator

from core.config import settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

from . import store

PROMPT_FILE = Path(__file__).with_name("prompts") / "distill.v1.md"
TRY_KEY = "active.distill.last_try"
SEMINAR = re.compile(r"seminar|colloqui|\btalks?\b|defen[cs]e|workshop|lecture|symposium", re.I)
SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "The full new summary, or empty to keep it."},
        "rules": {"type": "array", "items": {"type": "object", "properties": {
            "op": {"type": "string", "enum": ["add", "drop", "rewrite"]},
            "id": {"type": "integer", "description": "The rule's id for drop and rewrite; 0 for add."},
            "text": {"type": "string", "description": "The rule for add and rewrite; empty for drop."}},
            "required": ["op", "id", "text"], "additionalProperties": False}},
        "skills": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string", "enum": list(store.SKILLS)},
            "text": {"type": "string", "description": "The skill's full new text; empty drops it."}},
            "required": ["name", "text"], "additionalProperties": False}},
        "note": {"type": "string", "description": "One line for the owner: what changed and why."},
    },
    "required": ["summary", "rules", "skills", "note"],
    "additionalProperties": False,
}


class RuleOp(BaseModel):
    op: str
    id: int = 0
    text: str = ""

    @field_validator("text", mode="before")
    @classmethod
    def _t(cls, v: Any) -> str:
        return clean(str(v or "")).strip()[:200]


class SkillOp(BaseModel):
    name: str
    text: str = ""

    @field_validator("text", mode="before")
    @classmethod
    def _t(cls, v: Any) -> str:
        return str(v or "").strip()[:1200]


class Proposal(BaseModel):
    summary: str = ""
    rules: list[RuleOp] = Field(default_factory=list)
    skills: list[SkillOp] = Field(default_factory=list)
    note: str = ""

    @field_validator("summary", mode="before")
    @classmethod
    def _s(cls, v: Any) -> str:
        return str(v or "").strip()[:900]

    @field_validator("note", mode="before")
    @classmethod
    def _n(cls, v: Any) -> str:
        return clean(str(v or "")).strip()[:240]


# ---- kinds of news ------------------------------------------------------------------------------------------------

def kinds_of(item: dict) -> set[str]:
    """Which skills an item on the owl's page calls for."""
    k, line = item.get("kind"), item.get("line") or ""
    out = {"mail": {"mail"}, "event": {"calendar"}, "soon": {"calendar"}, "todo": {"todo"}, "market": {"markets"}}.get(k, set())
    if k == "pick":
        out = {"markets"} if line.startswith("market news") else {"papers"} if line.startswith("paper") else {"news"}
    if k in ("mail", "event", "soon") and SEMINAR.search(line):
        out = out | {"seminars"}
    return out


def message_kinds(conn: sqlite3.Connection, update_id: int | None, refs: str | None, role: str) -> set[str]:
    """The kinds of news one of the owl's messages was about (from the items it rested on)."""
    if role == "reply" or not update_id:
        return set()
    u = store.get_update(conn, update_id)
    keys = set(json.loads(refs or "[]"))
    out: set[str] = set()
    for it in (u or {}).get("items", []):
        if it["key"] in keys:
            out |= kinds_of(it)
    return out


# ---- the call -----------------------------------------------------------------------------------------------------

def material(conn: sqlite3.Connection, waiting: list[dict]) -> str:
    tz = store.tz()
    rules = store.memory(conn)
    sk = store.skills(conn)
    mark = {1: "👍", -1: "👎", 0: "💬"}
    lines = []
    for r in waiting:
        t = store.parse(r["created_at"])
        kinds = sorted(message_kinds(conn, r["update_id"], r["refs"], r["role"])) or (["chat answer"] if r["role"] == "reply" else ["other"])
        lines.append(f"- rating #{r['rating_id']} {mark.get(r['verdict'], '💬')} on a message about {', '.join(kinds)}"
                     f" ({t.astimezone(tz).strftime('%a %H:%M') if t else ''}): “{r['text']}”" + (f"\n  their comment: {r['note']}" if r["note"] else ""))
    parts = ["<summary>\n" + (store.summary(conn) or "(empty)") + "\n</summary>",
             "<rules>\n" + ("\n".join(f"- #{m['id']} [{m['source']}] {m['text']}" for m in rules) or "(none)") + "\n</rules>",
             "<skills>\n" + ("\n\n".join(f"## {n}\n{v['text']}" for n, v in sk.items()) or "(none)") + "\n</skills>",
             "<ratings>\n" + "\n".join(lines) + "\n</ratings>"]
    return (DATA_PREAMBLE.replace("fetched content to be scored", "the owl's memory and the owner's ratings of its messages")
            + "\n\n<data>\n" + "\n\n".join(parts) + "\n</data>\n\nAnswer with the JSON only.")


def make(dry: bool, c: dict):
    from . import think

    d = store.sub(c, "distill")
    if dry:
        return MockDistiller()
    from core.config import secret
    prices = dict(settings().llm.model_dump().get("prices_usd_per_mtok") or {})
    return think.ClaudeThinker(str(d.get("model") or c.get("model")), str(d.get("effort", "medium")), int(d.get("max_tokens", 4000)),
                               str(c.get("fallbacks") or ""), prices, secret("ANTHROPIC_API_KEY", required=True), schema=SCHEMA)


class MockDistiller:
    """DRY and tests: one rule from the latest comment, a papers skill when a paper was rated. No network."""
    model = "mock"

    def think(self, system: str, user: str):
        from . import think

        notes = re.findall(r"their comment: (.+)", user)
        out = {"summary": "Wants fewer, sharper messages.", "rules": ([{"op": "add", "id": 0, "text": notes[0][:150]}] if notes else []),
               "skills": ([{"name": "papers", "text": "Only papers squarely in superconducting hardware."}] if "about papers" in user else []),
               "note": "Folded the latest ratings."}
        return think.Call(text=json.dumps(out), model=self.model, tokens_in=len(user) // 4, tokens_out=80)


def run(conn: sqlite3.Connection, c: dict | None = None, distiller=None, force: bool = False, log=print) -> dict | None:
    """Fold the waiting ratings into the memory when there are enough (or `force`). Returns the update, or None."""
    c = c or store.cfg()
    d = store.sub(c, "distill")
    every = int(d.get("every", 15))
    if not force and store.waiting_count(conn) < every:
        return None
    waiting = store.recent_feedback(conn, int(d.get("max_ratings", 40)))
    if not waiting:
        return None
    s = settings()
    p = load_prompt(PROMPT_FILE)
    from apps.briefing.context import profile_text

    from .think import compact_profile
    system = p.render(agent_name=s.owner.agent_name, owner_name=s.owner.name.split()[0] if s.owner.name else "the owner",
                      profile=compact_profile(profile_text()), skills=", ".join(store.SKILLS), max_rules=str(store.MEMORY_MAX))
    distiller = distiller or make(False, c)
    try:
        call = distiller.think(system, material(conn, waiting))
    except Exception as e:  # noqa: BLE001  (try again later; the ratings stay waiting)
        store.record_call(conn, "distill", "error", model=getattr(distiller, "model", ""), prompt_version=p.version, note=f"{type(e).__name__}: {e}"[:300])
        return {"status": "error", "error": str(e)}
    meter = dict(model=call.model, prompt_version=p.version, tokens_in=call.tokens_in, tokens_cached=call.tokens_cached,
                 tokens_out=call.tokens_out, cost_usd=call.cost_usd)
    try:
        prop = Proposal.model_validate(json.loads(call.text or "{}"))
    except (json.JSONDecodeError, ValidationError) as e:
        rid = conn.execute("INSERT INTO active_distills(model, n_ratings, note, proposal, status, tokens_in, tokens_out, cost_usd)"
                           " VALUES (?,?,?,?, 'failed', ?,?,?)", (call.model, len(waiting), f"unreadable answer: {str(e)[:150]}",
                                                                  call.text, call.tokens_in, call.tokens_out, call.cost_usd)).lastrowid
        conn.commit()
        store.record_call(conn, "distill", "invalid", note=f"run #{rid}: unreadable answer", **meter)
        return {"status": "failed", "run": rid}
    return apply(conn, prop, waiting, call, meter, log=log)


def apply(conn: sqlite3.Connection, prop: Proposal, waiting: list[dict], call, meter: dict, log=print) -> dict:
    run_id = conn.execute("INSERT INTO active_distills(model, n_ratings, note, proposal, tokens_in, tokens_out, cost_usd) VALUES (?,?,?,?,?,?,?)",
                          (call.model, len(waiting), prop.note, call.text, call.tokens_in, call.tokens_out, call.cost_usd)).lastrowid
    conn.commit()
    added, retired, changed_skills = [], [], []
    live = {m["id"]: m for m in store.memory(conn)}
    for op in prop.rules:
        if op.op in ("drop", "rewrite") and op.id in live:
            if op.op == "rewrite" and not op.text:
                continue
            m = store.forget(conn, op.id, run_id=run_id)
            if m:
                retired.append(m["id"])
        if op.op in ("add", "rewrite") and op.text:
            m = store.remember(conn, op.text, source="distill", origin=f"memory update #{run_id}", run_id=run_id)
            if m:
                added.append(m["id"])
    before = {n: v["id"] for n, v in store.skills(conn).items()}
    for sk in prop.skills:
        if sk.name not in store.SKILLS:
            continue
        if before.get(sk.name):
            retired.append(before[sk.name])
        row = store.set_doc(conn, "skill", sk.name, sk.text, run_id)
        if row:
            added.append(row["id"])
        changed_skills.append(sk.name)
    if prop.summary:
        old = conn.execute("SELECT id FROM active_memory WHERE kind = 'summary' AND retired_at IS NULL").fetchone()
        if old:
            retired.append(old["id"])
        row = store.set_doc(conn, "summary", "global", prop.summary, run_id)
        if row:
            added.append(row["id"])
    conn.executemany("INSERT OR IGNORE INTO active_distill_inputs(run_id, rating_id) VALUES (?,?)", [(run_id, r["rating_id"]) for r in waiting])
    conn.execute("UPDATE active_distills SET proposal = ? WHERE id = ?",
                 (json.dumps({"answer": call.text, "added": added, "retired": retired}, ensure_ascii=False), run_id))
    conn.commit()
    store.record_call(conn, "distill", "applied", note=f"run #{run_id}: {prop.note}"[:300], **meter)
    n_add = sum(1 for op in prop.rules if op.op == "add")
    n_drop = sum(1 for op in prop.rules if op.op == "drop")
    n_rew = sum(1 for op in prop.rules if op.op == "rewrite")
    bits = [f"{n_add} rule{'s' if n_add != 1 else ''} added" if n_add else "", f"{n_rew} rewritten" if n_rew else "",
            f"{n_drop} dropped" if n_drop else "", ("skills: " + ", ".join(changed_skills)) if changed_skills else "",
            "summary refreshed" if prop.summary else ""]
    line = f"Memory updated from {len(waiting)} ratings: " + ("; ".join(b for b in bits if b) or "no changes") + "."
    store.add_message(conn, "house", line)
    log(f"active: {line}")
    return {"status": "applied", "run": run_id, "added": added, "retired": retired, "note": prop.note, "line": line}


def undo(conn: sqlite3.Connection, run_id: int) -> dict | None:
    """Revert one memory update: what it wrote is retired, what it retired comes back, and the ratings it folded wait
    again. The update stays on record, marked undone."""
    r = conn.execute("SELECT * FROM active_distills WHERE id = ? AND status = 'applied'", (run_id,)).fetchone()
    if r is None:
        return None
    now = store.iso(store.utcnow())
    conn.execute("UPDATE active_memory SET retired_at = ? WHERE run_id = ? AND retired_at IS NULL", (now, run_id))
    conn.execute("UPDATE active_memory SET retired_at = NULL, retired_by = NULL WHERE retired_by = ?", (run_id,))
    conn.execute("UPDATE active_distills SET status = 'undone', undone_at = ? WHERE id = ?", (now, run_id))
    conn.commit()
    store.add_message(conn, "house", f"Undid the memory update of {store.parse(r['created_at']).astimezone(store.tz()).strftime('%a %H:%M')}; "
                                     f"its {r['n_ratings']} ratings wait for the next one.")
    return dict(conn.execute("SELECT * FROM active_distills WHERE id = ?", (run_id,)).fetchone())


def runs(conn: sqlite3.Connection, limit: int = 10) -> list[dict]:
    return [{k: r[k] for k in ("id", "model", "n_ratings", "note", "status", "cost_usd", "created_at", "undone_at")}
            for r in conn.execute("SELECT * FROM active_distills ORDER BY id DESC LIMIT ?", (limit,))]


def maybe(conn: sqlite3.Connection, c: dict, log=print, distiller=None) -> dict | None:
    """The loop's check: run when enough ratings wait, at most once every `retry_minutes` (a failed try waits too)."""
    from core.db import kv_get, kv_set

    from . import compare
    d = store.sub(c, "distill")
    if store.waiting_count(conn) < int(d.get("every", 15)) or compare.budget(conn, c) == "over":
        return None
    last = store.parse(kv_get(conn, TRY_KEY))
    if last and store.utcnow() - last < dt.timedelta(minutes=int(d.get("retry_minutes", 30))):
        return None
    kv_set(conn, TRY_KEY, store.iso(store.utcnow()))
    return run(conn, c, distiller=distiller, log=log)
