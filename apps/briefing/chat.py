"""Follow-up conversation under the morning briefing: the owner asks, the briefing's model answers from the same material.

Turns live in briefing_chat (pairs of owner/agent rows per local day). The day's material is sent as a cached system
block, so a second question costs mostly its own tokens. Cost and turn caps come from app.yaml.

The chat is also a door: when the owner asks for something to be built or changed, the model calls `file_build_request`
and the request lands in `inbox` with its context (day, headline, the thread so far) for the next construction round
(core/construction.py). The model itself still has no tools that act; filing is the only side effect, and it is the owner's
own words that are stored.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

from core import construction
from core.config import secret, settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

from . import context
from .write import usage_cost

PROMPT_FILE = Path(__file__).with_name("prompts") / "chat.v3.md"
APP_YAML = Path(__file__).with_name("app.yaml")
MAX_QUESTION = 2000
MAX_TOKENS = 1200
REQUEST_TOOL = {
    "name": "file_build_request",
    "description": "File a request to build, add, change or fix something in the app or in how the briefing is written. "
                   "Use it when the owner asks for a change rather than asks a question. The request goes to their construction "
                   "inbox; a coding agent works through the inbox in batches when the owner confirms a build round.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "One to three sentences, in the owner's terms: what they want changed, and why, with any detail from the conversation a builder would need."},
            "reply": {"type": "string", "description": "What to say to the owner now: confirm what was filed, in your usual voice, at most two sentences. No promises about when."},
        },
        "required": ["summary", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
NOTE_TOOL = {
    "name": "save_note",
    "description": "Save something the owner wants kept: a thought, a quote, a link. It goes to their notes (the Feedback tab's "
                   "timeline), which feed what the agent learns about their taste. Not for wishes about the app; those are build requests.",
    "input_schema": {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "The owner's words to keep, lightly cleaned; empty if it is only a link."},
            "url": {"type": "string", "description": "The link to keep, starting with http(s)://, or empty."},
            "reply": {"type": "string", "description": "One short sentence confirming what was saved."},
        },
        "required": ["text", "url", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
THREAD_IN_CONTEXT = 6  # turns of the conversation stored with a filed request


URL_RE = re.compile(r"^https?://\S+$")


class ChatError(Exception):
    """Something the owner should read: no briefing, budget spent, empty question, model refused."""


def cfg() -> dict:
    c = yaml.safe_load(APP_YAML.read_text()) or {}
    chat = c.get("chat") or {}
    return {"model": chat.get("model", c.get("model", "claude-sonnet-5-5")), "effort": chat.get("effort", "medium"),
            "max_turns": int(chat.get("max_turns", 30)), "cap_usd": float((c.get("budgets") or {}).get("chat_cost_cap_usd", 0.30)),
            "lookback_hours": int(c.get("lookback_hours", 24))}


def latest_day(conn: sqlite3.Connection) -> str | None:
    r = conn.execute("SELECT day FROM briefings ORDER BY day DESC LIMIT 1").fetchone()
    return r["day"] if r else None


def turns(conn: sqlite3.Connection, day: str) -> list[dict]:
    """The current conversation of `day` (earlier ones, put away with New, are history)."""
    return [dict(r) for r in conn.execute(
        "SELECT id, role, text, created_at FROM briefing_chat WHERE day = ? AND archived_at IS NULL ORDER BY id", (day,))]


def new_thread(conn: sqlite3.Connection, day: str) -> int:
    """Start a fresh conversation: the current one is kept as history. Returns how many turns were put away."""
    n = conn.execute("UPDATE briefing_chat SET archived_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') "
                     "WHERE day = ? AND archived_at IS NULL", (day,)).rowcount
    conn.commit()
    return n


def history(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    """Past conversations, newest first: [{day, ended, turns: [{role, text, created_at}]}]."""
    rows = conn.execute("SELECT day, archived_at, role, text, created_at FROM briefing_chat WHERE archived_at IS NOT NULL "
                        "ORDER BY archived_at DESC, id").fetchall()
    out: list[dict] = []
    for r in rows:
        if not out or out[-1]["ended"] != r["archived_at"]:
            if len(out) == limit:
                break
            out.append({"day": r["day"], "ended": r["archived_at"], "turns": []})
        out[-1]["turns"].append({"role": r["role"], "text": r["text"], "created_at": r["created_at"]})
    return out


def spent(conn: sqlite3.Connection, day: str) -> float:
    return float(conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM briefing_chat WHERE day = ?", (day,)).fetchone()[0])


def clear(conn: sqlite3.Connection, day: str) -> int:
    n = conn.execute("DELETE FROM briefing_chat WHERE day = ?", (day,)).rowcount
    conn.commit()
    return n


def state(conn: sqlite3.Connection, day: str) -> dict:
    return {"day": day, "turns": turns(conn, day), "spent_usd": round(spent(conn, day), 4), "cap_usd": cfg()["cap_usd"]}


def house() -> str:
    """The house's own state for questions about it: the bulletin board and the agents' open ideas (wiki/*.yaml)."""
    try:
        from apps.board import board, suggestions
        lines = [f"- [{i['who']}] {i['title']}: {i['text']}" for i in board.load()]
        ideas = [f"- ({i['who']}) {i['text']}" for i in suggestions.load() if i["status"] == "open"]
    except Exception:  # noqa: BLE001  (a broken wiki file must not stop the chat)
        return ""
    return ("<house>\nBulletin board, open items:\n" + ("\n".join(lines) or "- none") +
            "\nAgents' open ideas awaiting the owner:\n" + ("\n".join(ideas) or "- none") + "\n</house>\n\n")


def material(conn: sqlite3.Connection, row: sqlite3.Row, lookback_hours: int) -> str:
    """The briefing, the house's state, and what the briefing was written from, as data. Briefings written before `data`
    was stored get today's view."""
    data = row["data"] or context.assemble(conn, lookback_hours)[0]
    return (f'<briefing day="{row["day"]}">\n{row["headline"]}\n\n{row["text"]}\n</briefing>\n\n' + house()
            + DATA_PREAMBLE.replace("to be scored", "the briefing was written from") + "\n\n<data>\n" + data + "\n</data>")


@dataclass
class Reply:
    text: str
    model: str
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    request: str | None = None  # set when the model filed a build request: its summary
    note: tuple[str, str] | None = None  # (text, url) when the model saved a note


def _parse(resp) -> tuple[str, str | None, tuple[str, str] | None]:
    """(what to show the owner, filed request summary or None, saved note (text, url) or None) from the response blocks."""
    texts, request, note, reply = [], None, None, None
    for b in resp.content:
        t = getattr(b, "type", "")
        if t == "text":
            texts.append(b.text)
        elif t == "tool_use" and b.name in (REQUEST_TOOL["name"], NOTE_TOOL["name"]):
            inp = b.input if isinstance(b.input, dict) else {}
            reply = clean(str(inp.get("reply", "")))
            if b.name == REQUEST_TOOL["name"]:
                request = clean(str(inp.get("summary", ""))) or None
            else:
                text, url = clean(str(inp.get("text", ""))), str(inp.get("url", "")).strip()
                url = url if URL_RE.match(url) else ""
                note = (text, url) if text or url else None
    if (request or note) and reply:
        texts.append(reply)
    return clean(" ".join(texts)), request, note


class ClaudeChat:
    def __init__(self, model: str, effort: str, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.effort, self.prices = model, effort, prices
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=120)

    def reply(self, system: list[dict], messages: list[dict]) -> Reply:
        resp = self.client.messages.create(model=self.model, max_tokens=MAX_TOKENS, system=system, messages=messages,
                                           tools=[REQUEST_TOOL, NOTE_TOOL], tool_choice={"type": "auto", "disable_parallel_tool_use": True},
                                           output_config={"effort": self.effort})
        text, request, note = _parse(resp)
        cost = usage_cost(resp.usage, self.prices)
        if resp.stop_reason == "refusal" or not text:
            raise ChatError(f"the model gave no answer (stop_reason {resp.stop_reason})")
        return Reply(text, self.model, cost, resp.usage.input_tokens, resp.usage.output_tokens, request, note)


class MockChat:
    model = "mock"
    BUILD_WORDS = ("add ", "build ", "change ", "make ", "fix ", "remove ", "move ")

    def reply(self, system: list[dict], messages: list[dict]) -> Reply:
        q = messages[-1]["content"]
        if q.lower().startswith("note:"):
            return Reply("Saved to your notes.", self.model, 0.001, 10, 5, note=(q[5:].strip(), ""))
        if any(w in q.lower() for w in self.BUILD_WORDS):
            return Reply("Filed for the next build round.", self.model, 0.001, 10, 5, request=f"Owner asks: {q}")
        n = sum(1 for ln in system[-1]["text"].splitlines() if ln.startswith("- "))
        return Reply(f"Mock answer to \"{q}\" from {n} listed items.", self.model, 0.001, 10, 5)


def make_chat(dry: bool, model: str, effort: str):
    if dry:
        return MockChat()
    prices = dict((settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
    return ClaudeChat(model, effort, prices, secret("ANTHROPIC_API_KEY", required=True))


def ask(conn: sqlite3.Connection, day: str | None, question: str, dry: bool = False, login: str = "") -> dict:
    """Answer one question about `day`'s briefing, store both turns, return the thread state plus the reply.
    If the model filed a build request, it is written to the inbox with context and `request_filed` holds its id."""
    q = clean(question)[:MAX_QUESTION]
    if not q:
        raise ChatError("ask something first")
    row = conn.execute("SELECT * FROM briefings WHERE day = ?", (day,)).fetchone() if day else None
    if row is None:
        raise ChatError("there is no briefing for that day")
    c = cfg()
    hist = turns(conn, day)
    if len(hist) >= 2 * c["max_turns"]:
        raise ChatError(f"that is {c['max_turns']} questions today; the thread is closed until tomorrow")
    if spent(conn, day) >= c["cap_usd"]:
        raise ChatError(f"today's follow-up budget (${c['cap_usd']:.2f}) is spent")
    prompt = load_prompt(PROMPT_FILE)
    system = [{"type": "text", "text": prompt.render(profile=context.profile_text())},
              {"type": "text", "text": material(conn, row, c["lookback_hours"]), "cache_control": {"type": "ephemeral"}}]
    messages = [{"role": "user" if t["role"] == "owner" else "assistant", "content": t["text"]} for t in hist]
    messages.append({"role": "user", "content": q})
    r = make_chat(dry, c["model"], c["effort"]).reply(system, messages)
    conn.execute("INSERT INTO briefing_chat(day, role, text) VALUES (?, 'owner', ?)", (day, q))
    conn.execute("INSERT INTO briefing_chat(day, role, text, model, cost_usd, tokens_in, tokens_out) VALUES (?, 'agent', ?, ?, ?, ?, ?)",
                 (day, r.text, r.model, r.cost_usd, r.tokens_in, r.tokens_out))
    conn.commit()
    filed = None
    if r.request:
        thread = [{"role": t["role"], "text": t["text"]} for t in hist[-THREAD_IN_CONTEXT:]]
        filed = construction.file_request(conn, login, q, source="briefing-chat",
                                          context={"day": day, "headline": row["headline"], "summary": r.request, "thread": thread})
    saved = None
    if r.note:
        text, url = r.note
        saved = conn.execute("INSERT INTO notes(kind, text, url, door) VALUES (?,?,?,?)", ("link" if url else "text", text or None, url or None, "chat")).lastrowid
        conn.commit()
    return {**state(conn, day), "reply": r.text, "cost_usd": round(r.cost_usd, 4), "request_filed": filed, "note_saved": saved}
