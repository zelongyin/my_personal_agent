"""One step of the owl's thinking: look at what is new, maybe say one short thing, decide what comes next.

The model here reads fetched content, so it holds no tools: the material goes in <data> behind the data-not-instructions
preamble and its answer is JSON (structured output), validated with pydantic and then checked by the house's own
guards (no repeats, caps, length). Every call is recorded in active_calls with its tokens and dollars.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator

from core.config import secret, settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

from . import sources, store

PROMPT_FILE = Path(__file__).with_name("prompts") / "think.v5.md"  # v5: a headline, a push and two asks (the Home feed)
SCHEMA = {
    "type": "object",
    "properties": {
        "say": {"type": "string", "description": "The message, or empty to stay quiet this step."},
        "topic": {"type": "string", "description": "Stable kebab-case key of what the message is about; empty when quiet."},
        "title": {"type": "string", "description": "A few words naming the topic."},
        "refs": {"type": "array", "items": {"type": "string"}, "description": "Refs from <new> the message rests on."},
        "changed": {"type": "string", "description": "Only when returning to a covered topic: what is new about it."},
        "look": {"type": "array", "items": {"type": "string"}, "description": "Up to two refs to read in full before the next step."},
        "next": {"type": "string", "enum": ["now", "later", "done"]},
        "minutes": {"type": "integer", "description": "With next=later: minutes to wait, 2 to 10."},
        "left": {"type": "array", "items": {"type": "string"}, "description": "Short notes for your next step on what is still worth saying."},
        "headline": {"type": "string", "description": "The point in up to ten words, shown first on the Home feed."},
        "push": {"type": "boolean", "description": "True only when they should see it within the hour."},
        "asks": {"type": "array", "items": {"type": "string"}, "description": "Up to two follow-ups they might tap, six words each at most."},
    },
    "required": ["say", "topic", "title", "refs", "changed", "look", "next", "minutes", "left", "headline", "push", "asks"],
    "additionalProperties": False,
}
SLUG = re.compile(r"[^a-z0-9]+")
SENTENCE = re.compile(r"(?<=[.!?])\s+")


class Thought(BaseModel):
    say: str = ""
    topic: str = ""
    title: str = ""
    refs: list[str] = Field(default_factory=list)
    changed: str = ""
    look: list[str] = Field(default_factory=list)
    next: str = "done"
    minutes: int = 0
    left: list[str] = Field(default_factory=list)
    headline: str = ""
    push: bool = False
    asks: list[str] = Field(default_factory=list)

    @field_validator("headline", mode="before")
    @classmethod
    def _headline(cls, v: Any) -> str:
        words = clean(str(v or "")).strip().strip('"').split()
        return " ".join(words[:14])[:120]

    @field_validator("asks", mode="before")
    @classmethod
    def _asks(cls, v: Any) -> list[str]:
        v = [v] if isinstance(v, str) else (v or [])
        return [" ".join(clean(str(x)).split()[:8])[:60] for x in v if clean(str(x)).strip()][:2]

    @field_validator("push", mode="before")
    @classmethod
    def _push(cls, v: Any) -> bool:
        return v is True or str(v).strip().lower() == "true"

    @field_validator("say", "title", "changed", mode="before")
    @classmethod
    def _text(cls, v: Any) -> str:
        return clean(str(v or "")).strip().strip('"').strip()

    @field_validator("topic", mode="before")
    @classmethod
    def _slug(cls, v: Any) -> str:
        return SLUG.sub("-", str(v or "").lower()).strip("-")[:60]

    @field_validator("refs", "look", "left", mode="before")
    @classmethod
    def _list(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            v = [v]
        return [clean(str(x)).strip() for x in (v or []) if clean(str(x)).strip()]

    @field_validator("next", mode="before")
    @classmethod
    def _next(cls, v: Any) -> str:
        v = str(v or "").strip().lower()
        return v if v in ("now", "later", "done") else "done"

    @field_validator("minutes", mode="before")
    @classmethod
    def _minutes(cls, v: Any) -> int:
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0


@dataclass
class Call:
    text: str            # the JSON the model wrote
    model: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    stop: str = ""
    thought: str = ""    # a readable summary of its reasoning (thinking display "summarized"; billed the same as hidden)


# ---- what the model sees ------------------------------------------------------------------------------------------

def compact_profile(text: str, limit: int = 2400) -> str:
    """The taste file cut to what the owl needs: what the owner works on, and the heads of what they want and don't.
    The Reader's scoring instructions (tiers, score ranges) stay out; they cost tokens on every step and say nothing new."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out, section = [], ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            out.append(line)
            continue
        if line.startswith("**") and line.endswith("**"):
            out.append(re.sub(r"\s*\(\d+\s*-\s*\d+\)", "", line))  # "**Core interests (8-10)**" → "**Core interests**"
            continue
        if line.startswith("- "):
            body = line[2:]
            if re.match(r"(?i)score\s+[\d-]+\s*:", body):  # "Score 7: anything that moves..." → what it is about
                body = body.split(":", 1)[1].strip()
            head = body.split(":", 1)[0] if ":" in body[:90] else body
            out.append("- " + (head if len(head) <= 150 else head[:149].rstrip() + "…"))
            continue
        if section.lower().startswith("what") and not re.match(r"(?i)(score|judge)\b", line):
            out.append(line)
    short = "\n".join(out)
    return short if len(short) <= limit else short[: limit - 1].rstrip() + "…"


def memory_text(conn) -> str:
    """The summary and the rules, for the cached part of the prompt."""
    if conn is None:
        return "Nothing yet."
    summ, rules = store.summary(conn), store.memory(conn)
    lines = ([f"Summary: {summ}"] if summ else []) + [f"- {m['text']}" for m in rules]
    return "\n".join(lines) or "Nothing yet."


def skills_text(conn, items: list[dict]) -> str:
    """The playbooks for the kinds of news on this page only ('' when none apply or none exist yet)."""
    from . import distill

    want: set[str] = set()
    for it in items:
        want |= distill.kinds_of(it)
    have = store.skills(conn)
    return "\n\n".join(f"## {n}\n{have[n]['text']}" for n in store.SKILLS if n in want and n in have)


def system_prompt(c: dict, conn=None) -> tuple[str, str]:
    """The stable part: who the owl is, the taste file, its memory doc. Changes only when the memory does, so it caches."""
    from apps.briefing.context import profile_text

    s = settings()
    p = load_prompt(PROMPT_FILE)
    lim = store.sub(c, "limits")
    return p.render(agent_name=s.owner.agent_name, owner_name=s.owner.name.split()[0] if s.owner.name else "the owner",
                    profile=compact_profile(profile_text()), memory=memory_text(conn), max_words=str(lim.get("max_words", 45)),
                    max_pieces=str(lim.get("pieces_per_update", 5)), per_day=str(lim.get("pieces_per_day", 8)),
                    voice=voice_line(conn, c)), p.version


def voice_line(conn, c: dict) -> str:
    """The owner's pick of voice as one rule for the prompt ('' for the voice as built)."""
    _, how = store.voice(conn, c)
    return f"- Your voice, the owner's pick: {how} The rules above still hold; the voice changes how it sounds, never what is true." if how else ""


def feedback_text(conn, n: int = 10) -> str:
    """The owner's latest ratings, as lines for a prompt ('' when there are none)."""
    rows = store.recent_feedback(conn, n)
    mark = {1: "👍", -1: "👎", 0: "💬"}
    return "\n".join(f"- {mark.get(r['verdict'], '💬')} “{r['text'][:110]}{'…' if len(r['text']) > 110 else ''}”"
                     + (f" — their comment: {r['note']}" if r["note"] else "") for r in rows)


def _when(iso_utc: str, tz) -> str:
    t = store.parse(iso_utc)
    return t.astimezone(tz).strftime("%a %H:%M") if t else ""


def user_message(conn, u: dict, c: dict, now: dt.datetime) -> tuple[str, list[dict]]:
    """The step's material as data, and the items it shows (those a piece may cite)."""
    tz = store.tz()
    mem, pk, lim = store.sub(c, "memory"), store.sub(c, "packet"), store.sub(c, "limits")
    quiet = store.sub(c, "loop").get("quiet_hours") or []
    local = now.astimezone(tz)
    parts = [f"<now>{local.strftime('%A %-d %B %Y, %H:%M')} ({settings().tz})"
             + (f"; quiet hours {quiet[0]}–{quiet[1]}" if len(quiet) == 2 else "") + "</now>"]
    msgs = [m for m in store.thread(conn) if not m.get("preview")][-int(mem.get("thread", 5)):]  # a hand-placed preview is not its memory
    if msgs:  # the last few lines of the chat, cut short: what was said is in <covered> by topic
        who = {"agent": "you", "reply": "you", "owner": "owner", "house": "house"}
        cut = int(mem.get("thread_chars", 140))
        parts.append("<thread>\n" + "\n".join(f"{_when(m['created_at'], tz)} {who[m['role']]}: {m['text'][:cut]}{'…' if len(m['text']) > cut else ''}"
                                               + (f" [{m['reaction']}]" if m.get("reaction") else "") for m in msgs) + "\n</thread>")
    cov = store.covered(conn, int(mem.get("topic_days", 14)), int(mem.get("topics", 24)))
    parts.append("<covered>\n" + ("\n".join(f"- {t['key']} · {t['title']} ({_when(t['last_at'], tz)})" for t in cov)
                                  or "nothing yet") + "\n</covered>")
    gone = store.cleared(conn) if conn is not None else []
    if gone:  # the owner's "this is cleared": stay quiet on these unless the new data shows a real change
        parts.append("<cleared>\nThe owner marked these cleared. Do not raise them again, under any topic key, unless something "
                     "really changed (a new fault, a new status, a new date); then use the same key, fill `changed`, and say it is new.\n"
                     + "\n".join(f"- {x['topic']} · {x['title'] or x['topic']} (cleared {_when(x['cleared_at'], tz)}): {(x['gist'] or '')[:120]}"
                                 for x in gone[:12]) + "\n</cleared>")
    open_items = [it for it in u["items"] if not it.get("cited")]
    shown = [it for it in open_items if not it.get("minor")][: int(pk.get("max_lines", 16))]
    rest = [it for it in open_items if it not in shown]
    lines, n_excerpts = [], 0
    for it in shown:
        if it.get("shown"):  # seen in an earlier step of this update: its ref and the start of its line are enough
            lines.append(f"{it['ref']} {it['line'][:72].rstrip()}… (shown before)")
            continue
        line = f"{it['ref']} {it['line']}"
        if it.get("was"):
            line += f"\n   CHANGED, was: {it['was']}"
        if it.get("excerpt") and n_excerpts < 3:
            line += f"\n   “{it['excerpt']}”"
            n_excerpts += 1
        lines.append(line)
    if rest:
        counts: dict[str, int] = {}
        for it in rest:
            counts[it["kind"]] = counts.get(it["kind"], 0) + 1
        lines.append("(not shown: " + ", ".join(f"{n} {sources.NAMES.get(k, k)}" for k, n in counts.items())
                     + "; low priority or set aside)")
    parts.append("<new>\n" + ("\n".join(lines) or "nothing new since your last step") + "\n</new>")
    look = [it for it in u["items"] if it["ref"] in (u.get("look") or []) and it.get("detail")]
    if look:
        parts.append("<opened>\n" + "\n\n".join(f"{it['ref']}: {it['detail']}" for it in look) + "\n</opened>")
    if u.get("left"):
        parts.append("<left>\n" + "\n".join(f"- {x}" for x in u["left"]) + "\n</left>")
    sk = skills_text(conn, shown)
    if sk:
        parts.append("<skills>\n" + sk + "\n</skills>")
    fb = feedback_text(conn)
    if fb:
        parts.append("<feedback>\n" + fb + "\n</feedback>")
    per_day, said = int(lim.get("pieces_per_day", 8)), store.today(conn, now)["pieces"]
    parts.append(f"<step>Step {u.get('steps', 0) + 1} of this update; you have said {u.get('pieces', 0)} message"
                 f"{'' if u.get('pieces', 0) == 1 else 's'} in it (at most {lim.get('pieces_per_update', 5)}). Today: {said} of at most"
                 f" {per_day}, so {max(0, per_day - said)} left.</step>")
    preamble = DATA_PREAMBLE.replace("fetched content to be scored", "the owner's records and fetched content")
    return preamble + "\n\n<data>\n" + "\n\n".join(parts) + "\n</data>\n\nAnswer with the JSON only.", shown


# ---- the model ----------------------------------------------------------------------------------------------------

class ClaudeThinker:
    def __init__(self, model: str, effort: str, max_tokens: int, fallbacks: str, prices: dict, api_key: str, schema: dict | None = None):
        import anthropic

        self.model, self.effort, self.max_tokens, self.fallbacks, self.prices = model, effort, max_tokens, fallbacks, prices
        self.schema = schema or SCHEMA  # the memory update (distill.py) brings its own
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=120)
        self.bad_request = anthropic.BadRequestError

    def think(self, system: str, user: str) -> Call:
        from apps.briefing.write import usage_cost

        kw: dict = dict(model=self.model, max_tokens=self.max_tokens,
                        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                        messages=[{"role": "user", "content": user}],
                        thinking={"type": "adaptive", "display": "summarized"},  # keep a summary of the reasoning, for review
                        output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": self.schema}})
        if self.fallbacks:
            try:
                resp = self.client.beta.messages.create(**kw, betas=["server-side-fallback-2026-07-01"], fallbacks=self.fallbacks)
            except self.bad_request as e:  # the account may not have the beta: answer without it
                if "fallback" not in str(e).lower():
                    raise
                self.fallbacks = ""
                resp = self.client.messages.create(**kw)
        else:
            resp = self.client.messages.create(**kw)
        u = resp.usage
        served = getattr(resp, "model", "") or self.model
        prices = self.prices.get(served) or self.prices.get(self.model) or {}
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        thought = "\n".join((getattr(b, "thinking", "") or "").strip() for b in resp.content if getattr(b, "type", "") == "thinking").strip()
        return Call(text=text, model=served, tokens_in=u.input_tokens + (getattr(u, "cache_creation_input_tokens", 0) or 0),
                    tokens_cached=getattr(u, "cache_read_input_tokens", 0) or 0, tokens_out=u.output_tokens,
                    cost_usd=usage_cost(u, prices), stop=str(resp.stop_reason or ""), thought=thought)


class MockThinker:
    """DRY and tests: speaks about the first new item once, then stops. No network."""
    model = "mock"

    def think(self, system: str, user: str) -> Call:
        new = user.split("<new>\n", 1)[1].split("\n</new>", 1)[0] if "<new>" in user else ""
        first = next((ln for ln in new.splitlines() if re.match(r"^[a-z]\d+ ", ln)), "")
        if not first:
            out = {"say": "", "topic": "", "title": "", "refs": [], "changed": "", "look": [], "next": "done", "minutes": 0, "left": []}
        else:
            ref, rest = first.split(" ", 1)
            out = {"say": f"Mock: {rest[:120]}", "topic": f"mock-{ref}-{abs(hash(rest)) % 9973}", "title": rest[:30], "refs": [ref],
                   "changed": "", "look": [], "next": "done", "minutes": 0, "left": []}
        return Call(text=json.dumps(out), model=self.model, tokens_in=len(system + user) // 4, tokens_out=60, cost_usd=0.0,
                    thought="Mock: picked the first new line.")


def make_thinker(dry: bool, c: dict, model: str | None = None):
    if dry:
        return MockThinker()
    model = model or c.get("model", "claude-opus-5-5")
    prices = dict(settings().llm.model_dump().get("prices_usd_per_mtok") or {})
    return ClaudeThinker(model, c.get("effort", "low"), int(c.get("max_tokens", 2000)), str(c.get("fallbacks") or ""), prices,
                         secret("ANTHROPIC_API_KEY", required=True))


# ---- the guards -----------------------------------------------------------------------------------------------------

def trim(say: str, max_words: int) -> str | None:
    """The message within the word limit: as written, or its first two sentences; None when even those are too long."""
    if len(say.split()) <= max_words:
        return say
    two = " ".join(SENTENCE.split(say)[:2])
    return two if len(two.split()) <= max_words + 5 else None


CLEARED_NEW = "new since the owner cleared "  # judge's reason when a cleared topic really changed; step() lifts it


def cleared_hit(conn, t: Thought, thr: float) -> dict | None:
    """The cleared topic this thought is about: the same key, or words close to what was said when it was cleared."""
    if conn is None:
        return None
    return next((x for x in store.cleared(conn) if x["topic"] == t.topic or store.overlap(t.say, x["gist"] or "") >= thr), None)


def judge(conn, t: Thought, shown_refs: set[str], c: dict, lines: dict[str, str] | None = None) -> tuple[str, str]:
    """('said' | 'quiet' | 'repeat' | 'cleared' | 'invalid', reason) for a parsed thought, before anything is written.
    `lines`: ref → the source line, so an alert the owner cleared is known when it comes again word for word."""
    if not t.say:
        return "quiet", ""
    if not t.topic:
        return "invalid", "a message without a topic"
    mem = store.sub(c, "memory")
    hit = cleared_hit(conn, t, float(mem.get("similar", 0.6)))
    if hit:  # the owner said it is cleared: quiet unless something really changed (a new fault, status or date)
        cited = [store.alert_text((lines or {}).get(r, "")) for r in t.refs]
        old = {store.alert_text(x) for x in hit["lines"]}
        if not t.changed:
            return "cleared", f"the owner cleared {hit['topic']} and nothing changed"
        if cited and all(x in old for x in cited):
            return "cleared", f"the same alert the owner cleared ({hit['topic']}), sent again"
        if not set(t.refs) & shown_refs:
            return "invalid", "the message cites nothing this step showed"
        return "said", CLEARED_NEW + hit["topic"]
    prev = store.topic(conn, t.topic)
    if prev and not t.changed:
        last = store.parse(prev["last_at"])
        if last and last >= store.utcnow() - dt.timedelta(days=int(mem.get("topic_days", 14))):
            return "repeat", f"topic {t.topic} was raised already and nothing changed"
    thr = float(mem.get("similar", 0.6))
    for old in store.recent_pieces(conn, 30):
        if store.overlap(t.say, old) >= thr and not t.changed:
            return "repeat", f"too close to an earlier message: {old[:80]}"
    if not set(t.refs) & shown_refs:
        return "invalid", "the message cites nothing this step showed"
    return "said", ""


# ---- one step -----------------------------------------------------------------------------------------------------

def _ask(thinker, system: str, user: str) -> tuple[Call | None, str]:
    try:
        return thinker.think(system, user), ""
    except Exception as e:  # noqa: BLE001  (network or API trouble: the caller decides)
        return None, f"{type(e).__name__}: {e}"[:300]


def _read(conn, call: Call, u: dict, shown: list[dict], c: dict) -> tuple[Thought | None, str, str]:
    """(thought, outcome, why) for one answer, with no side effects: parse, cut to length, judge."""
    try:
        t = Thought.model_validate(json.loads(call.text or "{}"))
    except (json.JSONDecodeError, ValidationError) as e:
        return None, "invalid", f"unreadable answer ({call.stop}): {str(e)[:200]}"
    refs = {it["ref"] for it in u["items"]}
    t.refs = [r for r in t.refs if r in refs]
    t.look = [r for r in t.look if r in refs and r not in (u.get("look") or [])][:2]
    say = trim(t.say, int(store.sub(c, "limits").get("max_words", 45))) if t.say else ""
    if say is None:
        return t, "invalid", "too long even cut to two sentences"
    t.say = say
    outcome, why = judge(conn, t, {x["ref"] for x in shown}, c, {it["ref"]: it.get("line", "") for it in u["items"]})
    if outcome == "said" and why.startswith(CLEARED_NEW) and "new" not in t.say.lower():
        t.say = "New since you cleared it: " + t.say[:1].lower() + t.say[1:]  # the owner asked to be told it is new
    return t, outcome, why


def _note(why: str, t: Thought | None) -> str:
    if t is None:
        return why
    nxt = "now" if t.look and t.next == "done" else t.next
    return "; ".join(x for x in (why, f"next {nxt}" + (f" {t.minutes} min" if nxt == "later" else ""),
                                 f"look {','.join(t.look)}" if t.look else "") if x)


def step(conn, u: dict, thinker, c: dict | None = None, now: dt.datetime | None = None, shadow=None) -> dict:
    """Think once about update `u`; maybe write a piece; schedule or close the update. Returns what happened.
    With `shadow` (a trial, compare.py), a second model answers the same prompt at the same time; its answer is judged
    and recorded beside the first (kind shadow) but never posted and never steers the update."""
    c = c or store.cfg()
    now = now or store.utcnow()
    lim, loop = store.sub(c, "limits"), store.sub(c, "loop")
    system, version = system_prompt(c, conn)
    user, shown = user_message(conn, u, c, now)
    shown_now = {x["ref"] for x in shown}
    store.mark_seen(conn, [it for it in u["items"] if it.get("ref") in shown_now or it.get("minor")])
    for it in u["items"]:
        if it["ref"] in shown_now:
            it["shown"] = it.get("shown", 0) + 1
    if shadow is not None:  # both at once: same prompt, same moment
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            f_live, f_shadow = ex.submit(_ask, thinker, system, user), ex.submit(_ask, shadow, system, user)
            (call, err), (s_call, s_err) = f_live.result(), f_shadow.result()
        s_read = _read(conn, s_call, u, shown, c) if s_call else (None, "error", s_err)  # judged before the live piece exists
    else:
        call, err = _ask(thinker, system, user)
    prompt = user  # the page it saw, kept for every look (with the answer and the reasoning summary) for review
    if call is None:
        lid = store.record_call(conn, "think", "error", update_id=u["id"], model=getattr(thinker, "model", ""), prompt_version=version,
                                note=err, prompt=prompt)
        if shadow is not None:
            _record_shadow(conn, u, s_call, s_read, lid, version, getattr(shadow, "model", ""))
        u["steps"] = u.get("steps", 0) + 1
        if u["steps"] >= int(lim.get("steps_per_update", 8)):
            store.close_update(conn, u, "error")
        else:
            u["next_at"] = store.iso(now + dt.timedelta(minutes=5))
            store.save_update(conn, u)
        return {"outcome": "error", "error": err}
    meter = dict(model=call.model, prompt_version=version, tokens_in=call.tokens_in, tokens_cached=call.tokens_cached,
                 tokens_out=call.tokens_out, cost_usd=call.cost_usd)
    t, outcome, why = _read(conn, call, u, shown, c)
    if t is None:
        lid = store.record_call(conn, "think", "invalid", update_id=u["id"], note=why, prompt=prompt, answer=call.text, thought=call.thought, **meter)
        if shadow is not None:
            _record_shadow(conn, u, s_call, s_read, lid, version, getattr(shadow, "model", ""))
        store.close_update(conn, u, "invalid")
        return {"outcome": "invalid"}
    refs = {it["ref"]: it for it in u["items"]}
    mid = None
    if outcome == "said":
        keys = [refs[r]["key"] for r in t.refs]
        mid = post(conn, t, keys, u["id"], call, c)
        if why.startswith(CLEARED_NEW):  # raised again for a real change: no longer cleared, until the owner says so again
            store.lift(conn, why[len(CLEARED_NEW):], by=f"change: {t.changed}")
        store.remember_topic(conn, t.topic, t.title or t.topic, t.say, keys)
        u["pieces"] = u.get("pieces", 0) + 1
        for it in u["items"]:
            if it["ref"] in t.refs:
                it["cited"] = True  # a later step of this update moves on to the rest
    nxt = "now" if t.look and t.next == "done" else t.next  # it asked to read something: let it
    lid = store.record_call(conn, "think", outcome, update_id=u["id"], message_id=mid, topic=t.topic or None, note=_note(why, t),
                            said=t.say or None, prompt=prompt, answer=call.text, thought=call.thought, **meter)
    if shadow is not None:
        _record_shadow(conn, u, s_call, s_read, lid, version, getattr(shadow, "model", ""))
    u["steps"] = u.get("steps", 0) + 1
    u["look"], u["left"] = t.look, t.left[:4]
    if nxt == "done":
        store.close_update(conn, u, "done")
    elif u["pieces"] >= int(lim.get("pieces_per_update", 5)):
        store.close_update(conn, u, "cap")
    elif u["steps"] >= int(lim.get("steps_per_update", 8)):
        store.close_update(conn, u, "steps")
    else:
        wait = (dt.timedelta(seconds=int(loop.get("gap_seconds", 25))) if nxt == "now"
                else dt.timedelta(minutes=max(2, min(10, t.minutes or 4))))  # a few minutes: the owner's word, and the prompt cache's 5
        u["next_at"] = store.iso(now + wait)
        store.save_update(conn, u)
    return {"outcome": outcome, "say": t.say if outcome == "said" else "", "why": why, "next": nxt, "message_id": mid,
            "cost_usd": call.cost_usd + (s_call.cost_usd if shadow is not None and s_call else 0.0), "model": call.model}


def picture(conn, keys: list[str]) -> str | None:
    """The preview picture of the first article a post rests on (apps/digest/images.py fills items' extra.image)."""
    for k in keys:
        if k.startswith("item:"):
            r = conn.execute("SELECT json_extract(raw, '$.extra.image') FROM items WHERE id = ?", (k[5:],)).fetchone()
            if r and r[0] and str(r[0]).startswith("https://"):
                return str(r[0])
    return None


def post(conn, t: Thought, keys: list[str], update_id: int, call: Call, c: dict) -> int:
    """Write what the owl says as a post on the feed (headline, details, picture, asks) and push it when it asked and
    today's pushes allow. With the feed on, news on a topic it raised in the last three days becomes a comment on that
    post instead, which brings the post back up. Returns the message id."""
    meter = dict(model=call.model, tokens_in=call.tokens_in, tokens_out=call.tokens_out, cost_usd=call.cost_usd)
    parent = None
    if t.changed and store.feed_on(conn):
        since = store.iso(store.utcnow() - dt.timedelta(days=3))
        r = conn.execute("SELECT id FROM active_messages WHERE role = 'agent' AND parent_id IS NULL AND topic = ? AND created_at >= ?"
                         " ORDER BY id DESC LIMIT 1", (t.topic, since)).fetchone()
        parent = int(r["id"]) if r else None
    if parent:
        mid = store.add_message(conn, "agent", t.say, topic=t.topic, refs=keys, update_id=update_id, parent_id=parent, **meter)
    else:
        mid = store.add_message(conn, "agent", t.say, topic=t.topic, refs=keys, update_id=update_id, headline=t.headline or t.title,
                                pic=picture(conn, keys), asks=t.asks, **meter)
    if t.push and store.pushes_today(conn) < int(store.sub(c, "limits").get("pushes_per_day", 3)):
        from core.notify import push
        target = parent or mid
        try:
            push.send(conn, "🦉 " + (t.headline or t.title or "From the owl"), t.say[:180], url=f"index.html#post-{target}", tag=f"post-{mid}")
            store.set_pushed(conn, mid)
        except Exception:  # noqa: BLE001  (a push that fails leaves the post as it is)
            pass
    return mid


def _record_shadow(conn, u: dict, call: Call | None, read: tuple, pair_id: int, version: str, model: str, kind: str = "shadow") -> None:
    t, outcome, why = read
    if call is None:
        store.record_call(conn, kind, "error", update_id=u["id"] or None, model=model, prompt_version=version, note=why, pair_id=pair_id)
        return
    store.record_call(conn, kind, outcome, update_id=u["id"] or None, model=call.model, prompt_version=version, topic=(t.topic if t else None) or None,
                      note=_note(why, t), said=(t.say if t else None) or None, pair_id=pair_id, tokens_in=call.tokens_in,
                      tokens_cached=call.tokens_cached, tokens_out=call.tokens_out, cost_usd=call.cost_usd, answer=call.text, thought=call.thought)


def test_step(conn, items: list[dict], thinker, shadow=None, c: dict | None = None, now: dt.datetime | None = None) -> dict:
    """A look for testing: the same page and models as a real step, recorded as kind `test`, with nothing posted, seen
    or remembered (it neither counts toward the day nor toward the trial). Returns both answers."""
    c = c or store.cfg()
    now = now or store.utcnow()
    u = {"id": 0, "items": items, "steps": 0, "pieces": 0}
    system, version = system_prompt(c, conn)
    user, shown = user_message(conn, u, c, now)
    if shadow is not None:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            f1, f2 = ex.submit(_ask, thinker, system, user), ex.submit(_ask, shadow, system, user)
            (call, err), (s_call, s_err) = f1.result(), f2.result()
    else:
        (call, err), (s_call, s_err) = _ask(thinker, system, user), (None, "")
    out = {"system_chars": len(system), "page_chars": len(user), "shown": len(shown)}
    if call is None:
        out["error"] = err
        return out
    t, outcome, why = _read(conn, call, u, shown, c)
    lid = store.record_call(conn, "test", outcome, model=call.model, prompt_version=version, topic=(t.topic if t else None) or None,
                            note="test look; " + _note(why, t), said=(t.say if t else None) or None, prompt=user, answer=call.text,
                            thought=call.thought, tokens_in=call.tokens_in, tokens_cached=call.tokens_cached, tokens_out=call.tokens_out,
                            cost_usd=call.cost_usd)
    out["live"] = {"id": lid, "model": call.model, "outcome": outcome, "say": t.say if t else "", "thought": call.thought,
                   "answer": call.text, "cost_usd": call.cost_usd, "tokens": (call.tokens_in, call.tokens_cached, call.tokens_out)}
    if shadow is not None:
        s_read = _read(conn, s_call, u, shown, c) if s_call else (None, "error", s_err)
        _record_shadow(conn, u, s_call, s_read, lid, version, getattr(shadow, "model", ""), kind="test")
        st = s_read[0]
        out["shadow"] = {"model": getattr(s_call, "model", ""), "outcome": s_read[1], "say": st.say if st else "",
                         "thought": s_call.thought if s_call else "", "answer": s_call.text if s_call else "",
                         "cost_usd": s_call.cost_usd if s_call else 0, "tokens": (s_call.tokens_in, s_call.tokens_cached, s_call.tokens_out) if s_call else ()}
    return out
