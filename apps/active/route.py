"""Which model answers the owner in the owl's chat: the owner's pick under the chat (Auto, Opus or Sonnet, kv
active.answer_model), and in Auto a router. The router is Haiku 5.5: it reads only the owner's new message, holds no
tools and returns opus or sonnet with a short reason that code checks. Easy messages go to Sonnet unless only Opus still
has the chat cached (a warm Opus is cheaper than a cold Sonnet); when the router fails, Opus. Design: Dev, Notes, The
owl's reading, Choosing the model (the architect; the owner's yes on 2026-11-25)."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from core.config import secret, settings
from core.llm.prompts import load_prompt
from core.llm.usage import usage_cost

from . import store

OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
MODELS = {"opus": OPUS, "sonnet": SONNET}
PICKS = ("auto", "opus", "sonnet")
PICK_KEY = "active.answer_model"
PROMPT_FILE = Path(__file__).with_name("prompts") / "route.v1.md"
ROUTE_TOOL = {
    "name": "route", "description": "The model that should answer, and why in a few words.",
    "input_schema": {"type": "object", "properties": {"model": {"type": "string", "enum": ["opus", "sonnet"]},
                                                      "reason": {"type": "string"}}, "required": ["model", "reason"]},
}
ROUTER = None  # tests set a stand-in: (question, has_picture, examples) -> (model, reason, meter dict)


class Route(BaseModel):
    model: str = Field(pattern="^(opus|sonnet)$")
    reason: str = Field(min_length=1, max_length=120)


def short(model: str | None) -> str:
    m = str(model or "")
    return "Opus" if "opus" in m else "Sonnet" if "sonnet" in m else "Haiku" if "haiku" in m else m


def labels(effort: str = "") -> dict[str, str]:
    """The switch under the chat, for the owner's eyes (owner, 2026-11-25): each model with its version and the effort the
    answers run at, and Auto naming the two it picks between."""
    def name(m: str) -> str:
        parts = m.removeprefix("claude-").split("-")
        nums = [x for x in parts[1:] if x.isdigit()]
        return parts[0].title() + (" " + ".".join(nums) if nums else "")
    tail = f" · {effort}" if effort else ""
    return {"auto": f"Auto · {name(OPUS).split()[0]} or {name(SONNET).split()[0]}", "opus": name(OPUS) + tail, "sonnet": name(SONNET) + tail}


def picked(conn: sqlite3.Connection | None, c: dict | None = None) -> str:
    """The owner's pick under the chat; app.yaml reply.pick before they pick (sonnet: the owner's choice of 11-24)."""
    from core.db import kv_get

    c = c if c is not None else store.cfg()
    p = (kv_get(conn, PICK_KEY) if conn is not None else None) or str(store.sub(c, "reply").get("pick") or "sonnet")
    return p if p in PICKS else "sonnet"


def warm(conn: sqlite3.Connection, model: str, now: dt.datetime | None = None, minutes: int = 5) -> bool:
    """Has `model` answered within the cache's lifetime, so the chat is still cached for it?"""
    now = now or store.utcnow()
    r = conn.execute("SELECT MAX(created_at) FROM active_calls WHERE kind IN ('reply', 'test') AND model = ?", (model,)).fetchone()
    last = store.parse(r[0]) if r and r[0] else None
    return bool(last) and now - last < dt.timedelta(minutes=minutes)


def examples(conn: sqlite3.Connection, n: int = 5) -> str:
    """The owner's last redos: questions Sonnet answered and the owner asked Opus to answer again."""
    rows = conn.execute("SELECT prompt FROM active_calls WHERE kind = 'reply' AND note LIKE 'redo of %' AND prompt IS NOT NULL"
                        " ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    if not rows:
        return ""
    lines = "\n".join(f"- {' '.join(str(r['prompt']).split())[:160]}" for r in rows)
    return "Sonnet answered these and the owner asked Opus to answer again, so questions like them want opus:\n" + lines


def choose(conn: sqlite3.Connection, q: str, has_picture: bool, c: dict | None = None, dry: bool = False,
           now: dt.datetime | None = None) -> tuple[str, str]:
    """(model id, why) for one answer."""
    c = c if c is not None else store.cfg()
    pick = picked(conn, c)
    if pick != "auto":
        return MODELS[pick], f"you picked {short(MODELS[pick])}"
    want, why = ask(conn, q, has_picture, dry=dry)
    minutes = int(store.sub(c, "reply").get("cache_minutes", 5))
    if want == "sonnet" and warm(conn, OPUS, now, minutes) and not warm(conn, SONNET, now, minutes):
        return OPUS, f"Auto: {why}, but Opus still has the chat cached, which costs less"
    return MODELS[want], f"Auto: {why}"


def ask(conn: sqlite3.Connection, q: str, has_picture: bool, dry: bool = False) -> tuple[str, str]:
    """The router's answer, recorded in active_calls (kind route). Opus whenever it cannot answer."""
    ex = examples(conn)
    try:
        if ROUTER is not None:
            model, reason, meter = ROUTER(q, has_picture, ex)
        elif dry:
            model, reason, meter = _mock(q, has_picture)
        else:
            model, reason, meter = _haiku(q, has_picture, ex)
        r = Route(model=model, reason=" ".join(str(reason).split())[:120] or "no reason given")
    except (ValidationError, ValueError, TypeError) as e:
        store.record_call(conn, "route", "error", model=HAIKU, note=f"router answer refused: {type(e).__name__}")
        return "opus", "the router was unsure"
    except Exception as e:  # noqa: BLE001  (no network, no credit: the answer still goes, on Opus)
        store.record_call(conn, "route", "error", model=HAIKU, note=f"router failed: {type(e).__name__}: {str(e)[:120]}")
        return "opus", "the router could not be reached"
    store.record_call(conn, "route", r.model, model=meter.get("model", HAIKU), note=r.reason, prompt=q,
                      tokens_in=meter.get("tokens_in", 0), tokens_out=meter.get("tokens_out", 0), cost_usd=meter.get("cost_usd", 0.0))
    return r.model, r.reason


def _mock(q: str, has_picture: bool) -> tuple[str, str, dict]:
    hard = has_picture or len(q) > 160 or any(w in q.lower() for w in ("should", "compare", "plan", "why", "which is better", "advice"))
    return ("opus", "a question that needs judgment", {}) if hard else ("sonnet", "a quick one", {})


def _haiku(q: str, has_picture: bool, ex: str) -> tuple[str, str, dict]:
    import anthropic

    system = load_prompt(PROMPT_FILE).render(examples=ex)
    words = ("[a picture came with this message]\n" if has_picture else "") + q[:2000]
    client = anthropic.Anthropic(api_key=secret("ANTHROPIC_API_KEY"), max_retries=1, timeout=20)
    resp = client.messages.create(model=HAIKU, max_tokens=200, system=system, tools=[ROUTE_TOOL],
                                  tool_choice={"type": "tool", "name": "route"},
                                  messages=[{"role": "user", "content": f"The owner's message:\n{words}"}])
    raw = next((b.input for b in resp.content if getattr(b, "type", "") == "tool_use"), {}) or {}
    prices = dict(settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(HAIKU) or {}
    return raw.get("model"), raw.get("reason"), {"model": resp.model, "tokens_in": resp.usage.input_tokens,
                                                  "tokens_out": resp.usage.output_tokens, "cost_usd": usage_cost(resp.usage, prices)}
