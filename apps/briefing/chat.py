"""Follow-up conversation under the morning briefing: the owner asks, the briefing's model answers from the same material.

Turns live in briefing_chat (pairs of owner/agent rows per local day). The day's material is sent as a cached system
block, so a second question costs mostly its own tokens. Cost and turn caps come from app.yaml.

The chat is also a door: when the owner asks for something to be built or changed, the model calls `build_request`
and the request lands in `inbox` with its context (day, headline, the thread so far) for the next construction round
(core/construction.py). The model itself still has no tools that act; filing is the only side effect, and it is the owner's
own words that are stored.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

from core import construction
from core.config import secret, settings
from core.items import clean, clean_lines
from core.llm import turns as turns_mod
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

from . import context
from .write import usage_cost

PROMPT_FILE = Path(__file__).with_name("prompts") / "chat.v4.md"
APP_YAML = Path(__file__).with_name("app.yaml")
MAX_QUESTION = 2000
MAX_TOKENS = 1200
# The owl's tools, merged 2026-11-25 (request #41; wiki/notes/owl-reading.md, "Merging the tools"): one tool for each kind
# of thing it changes, with the action as a field, and its lookups apart. Three kinds, never mixed in one tool:
#   drafts   calendar, mail_rule, reminder, todo, build_request: nothing happens until the owner taps the card's button
#   at once  save_note, settings: small changes, each leaving a house line in the chat
#   lookups  list, search_items, search_feedback, read_memory: read-only
# Allowed values sit in the fields as lists (enum), not in the prose.
REQUEST_TOOL = {
    "name": "build_request",
    "description": "Draft a request to build, add, change or fix something in the app or in how you write, when the owner "
                   "asks for a change rather than asks a question. Their tap on File it sends it to the next build round; "
                   "Build now starts a round at once and this chat is told how it went. Nothing builds without their tap.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "One to three sentences, in the owner's terms: what they want changed, and why, with any detail from the conversation a builder would need."},
            "test_steps": {"type": "string", "description": "One to three short steps the builder should check before calling it done, from the owner's point of view (what to open, what they should see)."},
            "reply": {"type": "string", "description": "What to say to the owner now: one or two sentences saying what you drafted and asking them to check it below and tap File it, or Build now to start building it right away. No promises about when it is done."},
        },
        "required": ["summary", "test_steps", "reply"],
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
            "picture": {"type": "boolean", "description": "True to keep the picture they sent with this message in the notes too."},
            "reply": {"type": "string", "description": "One short sentence confirming what was saved."},
        },
        "required": ["text", "url", "picture", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
APPEARANCE_KEYS = ("style", "accent", "size", "density", "theme", "icon", "font", "scene", "bubble")
OWN_KEYS = ("accent", "icon", "font", "scene")  # "default" puts these back to the style's own
LOOK_WORDS = {"style": "The look", "accent": "The colour", "size": "Text size", "density": "Spacing", "theme": "Light or dark",
              "icon": "The home-screen icon", "font": "The reading font", "scene": "The Home scene ('off' for none)",
              "bubble": "The colour of your chat bubbles on the lab"}


def _appearance():
    from core.web import filters
    return filters.APPEARANCE


def look_values(key: str) -> list[str]:
    """What the settings tool may put in one look field: '' leaves it, then the allowed values."""
    return list(dict.fromkeys(["", *(str(v) for v in _appearance()[key] if v), *(["default"] if key in OWN_KEYS else [])]))


SETTINGS_TOOL = {
    "name": "settings",
    "description": "Change, at once, how the app looks on the device the owner is writing from, or your welcome line at the "
                   "top of the Agent chat, when their own message asks. Fill only what changes and leave every other field "
                   "empty. 'default' in a field gives back the style's own. The page applies it and Settings shows it.",
    "input_schema": {
        "type": "object",
        "properties": {**{k: {"type": "string", "enum": look_values(k), "description": LOOK_WORDS[k]} for k in APPEARANCE_KEYS},
                       "reset": {"type": "boolean", "description": "True to restore the whole default look (ignores the look fields)."},
                       "welcome": {"type": "string", "description": "A new welcome line, one or two short sentences in your voice; 'default' restores the house's own; empty leaves it."},
                       "reply": {"type": "string", "description": "One short sentence saying what changed."}},
        "required": [*APPEARANCE_KEYS, "reset", "welcome", "reply"],
        "additionalProperties": False,
    },
    "strict": False,  # checked by the house's own code; strict grammars for every tool grew past the API's limit (2026-12-11)
}
SEARCH_TOOL = {
    "name": "search_items",
    "description": "Search the house's archive of papers, news and the owner's mail (a paper or post by title and abstract; "
                   "a mail by subject and the start of its text, source gmail), every day it has collected. Returns up to "
                   "eight matches, newest first.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "A few keywords, e.g. 'fluxonium readout' or 'TWPA bandwidth'."},
                       "days": {"type": "integer", "description": "How far back to look, in days (1 to 365)."}},
        "required": ["query", "days"],
        "additionalProperties": False,
    },
    "strict": True,
}
MEMORY_TOOL = {
    "name": "read_memory",
    "description": "Read one role's memory from the house's team notes (agent/team/<role>/memory.md): what that agent knows "
                   "about the house and the owner's decisions. 'shared' holds what every role reads. Use it for questions "
                   "about how the house works or what was decided, not for today's news.",
    "input_schema": {
        "type": "object",
        "properties": {"role": {"type": "string", "enum": ["shared", "frontend", "backend", "wiki", "construction", "resource", "architect"]}},
        "required": ["role"],
        "additionalProperties": False,
    },
    "strict": True,
}
LIST_TOOL = "list"
LIST_WHAT = {"events": "the calendar from today on, `days` ahead (1 to 30), each event with its ref (#id) and whether it can be changed",
             "builds": "build requests waiting for a round, and the last three rounds with status, cost and what each took",
             "mail_rules": "the mail rules in force, each with its ref (#id)",
             "calendar_rules": "the owner's calendar filter rules, numbered, as they read now",
             "reminders": "the reminders booked and not yet sent, each with its ref (#id), and the time now",
             "todo": "the to-do list, each item with its ref (#N), open or done, and its due day"}


def list_tool(mail_rules: bool = False, reminders: bool = False) -> dict:
    """The one lookup of the owner's own lists; a list is offered only when the house has it."""
    what = ["events", "builds", "calendar_rules", "todo"] + (["mail_rules"] if mail_rules else []) + (["reminders"] if reminders else [])
    return {
        "name": LIST_TOOL,
        "description": "Read one of the owner's lists. " + "; ".join(f"{w}: {LIST_WHAT[w]}" for w in what)
                       + ". Read it before changing or removing an entry, to find its ref.",
        "input_schema": {"type": "object",
                         "properties": {"what": {"type": "string", "enum": what},
                                        "days": {"type": "integer", "description": "For events: how many days ahead; 0 otherwise."}},
                         "required": ["what", "days"], "additionalProperties": False},
        "strict": False,  # checked by the house's own code; strict grammars for every tool grew past the API's limit (2026-12-11)
    }


EVENT_TOOL = {
    "name": "calendar",
    "description": "Draft adding an event to the owner's calendar, changing one or deleting one, when they ask. Nothing is "
                   "written until they confirm the card. Times are local, 24-hour. A delete needs only the ref. For several "
                   "events call it once per event, one after another (up to five). An event over several days is one call "
                   "with end_date.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["add", "edit", "delete"]},
            "ref": {"type": "integer", "description": "For edit and delete: the event's ref from list or the conversation (the number after #). 0 for add."},
            "calendar": {"type": "string", "description": "For add: which calendar ('Gmail' unless they name another). Ignored for edit."},
            "title": {"type": "string", "description": "The event's title (for edit: empty keeps it)."},
            "date": {"type": "string", "description": "YYYY-MM-DD: the (first) day."},
            "end_date": {"type": "string", "description": "YYYY-MM-DD: the last day, for one event over several days (a two-day workshop is one event); empty for a single day."},
            "start": {"type": "string", "description": "HH:MM, or empty for an all-day event."},
            "end": {"type": "string", "description": "HH:MM, or empty for an hour after the start."},
            "all_day": {"type": "boolean"},
            "location": {"type": "string", "description": "Where, or empty."},
            "reply": {"type": "string", "description": "One sentence saying what you drafted and asking them to check it and confirm below."},
        },
        "required": ["action", "ref", "calendar", "title", "date", "end_date", "start", "end", "all_day", "location", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
# Mail rules: the owner's own short-lived changes to how mail is triaged ("treat AMO seminar emails as high priority
# this week"). The mailbox owns the `mail_rules` table and its routes; the chat reads the table and only drafts, and the
# card's Save or Remove calls the mailbox's route on the owner's tap. Offered only once the table exists.
MAIL_RULE_TOOL = {
    "name": "mail_rule",
    "description": "Draft a mail rule, a change to one or its removal, when the owner asks to treat some mail differently "
                   "for a while or to widen, extend or stop a rule. Nothing changes until they tap the card. For edit and "
                   "remove find the ref with list first; an edit gives the whole rule as it should be afterwards. A rule "
                   "applies to mail that arrives while it is on, not to mail already in.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["add", "edit", "remove"]},
            "ref": {"type": "integer", "description": "For edit and remove: the rule's ref (the number after #). 0 for add."},
            "match": {"type": "string", "description": "Words the mail's sender or subject contains, as short as still identifies it, comma-separated for several, e.g. 'EBPG, e-beam'. Empty for remove."},
            "priority": {"type": "string", "enum": ["high", "normal", "low"]},
            "until": {"type": "string", "description": "YYYY-MM-DD, the rule's last day; empty for a week from today. 'This week' ends this Sunday. For edit, the current last day keeps it."},
            "push": {"type": "boolean", "description": "True only when they asked to be notified when such mail arrives."},
            "note": {"type": "string", "description": "What they asked, in their words."},
            "reply": {"type": "string", "description": "One sentence saying what you drafted and asking them to check it and tap its button below."},
        },
        "required": ["action", "ref", "match", "priority", "until", "push", "note", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
MAIL_RULE_DAYS = 7         # a rule without an end lasts a week
MAIL_RULE_MAX_DAYS = 90    # and none lasts longer than this; a standing preference belongs in profile.md
FEEDBACK_TOOL = {
    "name": "search_feedback",
    "description": "Search everything the owner has said to the house in the last year: notes on votes, dropped notes, "
                   "verdicts on calendar events, ratings of your messages, Board replies, build requests and mail rules. "
                   "Use it when they ask what they said about something (\"what did I say about EBPG?\").",
    "input_schema": {"type": "object", "properties": {"query": {"type": "string", "description": "One to three words to find, e.g. 'EBPG'."}},
                     "required": ["query"], "additionalProperties": False},
    "strict": False,  # checked by the house's own code; strict grammars for every tool grew past the API's limit (2026-12-11)
}
# Reminders: a push to the owner's phone at a time they choose (apps/active/reminders.py keeps them and sends them).
# The chat reads the table and only drafts; the card's Save books it through POST /api/active/reminders on a tap.
REMINDER_TOOL = {
    "name": "reminder",
    "description": "Draft a reminder, a notification on the owner's phone at a time they ask for (\"remind me at 3 pm to "
                   "check the EBPG\", \"in two hours\"), or taking one off. Nothing is booked or removed until they tap the "
                   "card. For add give either `at` or `in_minutes`, never both; for remove find the ref with list first.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["add", "remove"]},
            "ref": {"type": "integer", "description": "For remove: the reminder's ref (the number after #). 0 for add."},
            "at": {"type": "string", "description": "YYYY-MM-DD HH:MM in the owner's local time (24-hour), or empty when in_minutes is given."},
            "in_minutes": {"type": "integer", "description": "Minutes from now, for a relative time (\"in an hour\"); 0 when `at` is given."},
            "text": {"type": "string", "description": "What to remind them of, short, in their words. Empty for remove."},
            "reply": {"type": "string", "description": "One sentence saying what you drafted and asking them to tap its button below."},
        },
        "required": ["action", "ref", "at", "in_minutes", "text", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
# The to-do list (requests #43, #46): the owner's one file, kept by the to-do piece. The chat only drafts: a new line, or
# ticking, unticking, changing or removing one line; the card calls the list's own POST /api/todo on the owner's tap, the
# same write as the To-do page's, with the line as the draft saw it (a list changed since answers 409, nothing written).
TODO_TOOL = {
    "name": "todo",
    "description": "Draft a change to the owner's to-do list: add an item, tick one done, untick it, change its words or "
                   "due day, or remove it. Nothing changes until they tap the card. One item per call. If several items "
                   "could be meant, ask which instead of drafting.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["add", "done", "undone", "edit", "remove"]},
            "item": {"type": "string", "description": "Not for add: the item's ref (#N from list todo) or its words."},
            "text": {"type": "string", "description": "add: the task in their words. edit: the new words, or empty to keep them."},
            "due": {"type": "string", "description": "YYYY-MM-DD, or empty (edit: keeps it). 'none' clears it on an edit."},
            "reply": {"type": "string", "description": "One sentence: what you drafted; ask them to tap the card."},
        },
        "required": ["action", "item", "text", "due", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
TODO_ACTIONS = ("add", "done", "undone", "edit", "remove")
TODO_FILE: Path | None = None  # tests point this at a tmp list; else the to-do piece's file, data/todo.md
TODO_MAX = 300  # characters of one drafted item (the list's route takes 500)
REMINDER_MAX_DAYS = 365  # the reminders piece books at most a year ahead
# Calendar filter rules (request #38): the numbered rules under "## My rules" in the owner's config/calendar-policy.md,
# which the calendar's ranker applies to every event. The chat reads the file and only drafts the exact sentence; the
# card's Save calls the calendar's POST /api/calendar/rules on the owner's tap, which writes it and saves it in git.
CAL_RULE_TOOL = {
    "name": "calendar_rule",
    "description": "Draft adding, changing or removing one of the owner's calendar filter rules (how events are ranked). "
                   "Nothing changes until they tap the card. Read list calendar_rules first.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["add", "edit", "remove"]},
            "ref": {"type": "integer", "description": "The rule's number; 0 for add."},
            "text": {"type": "string", "description": "The whole rule as it should read, first person; empty for remove."},
            "reply": {"type": "string", "description": "One sentence: what you drafted; ask them to tap below."},
        },
        "required": ["action", "ref", "text", "reply"],
        "additionalProperties": False,
    },
    "strict": True,
}
CAL_POLICY = Path(__file__).resolve().parents[2] / "config" / "calendar-policy.md"
CAL_RULES_HEADING = "My rules"
READ_TOOLS = (LIST_TOOL, SEARCH_TOOL["name"], FEEDBACK_TOOL["name"], MEMORY_TOOL["name"])
CACHE_HOUR = {"type": "ephemeral", "ttl": "1h"}  # request #40: what the owl reads stays cached for an hour (a 1h write costs 2x input)


def tools_for(mail_rules: bool = False, reminders: bool = False, reader=None) -> list[dict]:
    """The tools one answer is offered: twelve when the house has mail rules and reminders (their cards can be shown).
    `reader`: lookups a caller hands over (the owl's house search, request #36): its `tools` replace the ones named in
    its `replaces`, and its `run(name, inp)` answers them. The engine knows nothing else about them."""
    if reader is not None:
        return [t for t in tools_for(mail_rules, reminders) if t["name"] not in reader.replaces] + list(reader.tools)
    return ([EVENT_TOOL, CAL_RULE_TOOL] + ([MAIL_RULE_TOOL] if mail_rules else []) + ([REMINDER_TOOL] if reminders else [])
            + [TODO_TOOL, REQUEST_TOOL, NOTE_TOOL, SETTINGS_TOOL, list_tool(mail_rules, reminders), SEARCH_TOOL, FEEDBACK_TOOL, MEMORY_TOOL])


def tail_cached(msgs: list[dict]) -> list[dict]:
    """The same messages with a cache mark on the last block, so the next call of a multi-step answer reads the chat so
    far from the cache instead of paying for it again. Only the newest block carries the mark."""
    last = msgs[-1] if msgs else None
    if not last or not isinstance(last.get("content"), list) or not last["content"] or not isinstance(last["content"][-1], dict):
        return msgs
    blocks = list(last["content"])
    blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral"}}
    return msgs[:-1] + [{**last, "content": blocks}]
MAX_ROUNDS = 4  # model calls per question: reads between them, the last one answers
READER_ROUNDS = 6  # with a handed-over reader (the owl's house search): search, open, perhaps the web, then answer
DEFAULT_WELCOME = "Hoo! I’m the house owl. Ask me about today’s papers, keep a note, or tell me what to change around here."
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
        "SELECT id, role, text, created_at, image, model FROM briefing_chat WHERE day = ? AND archived_at IS NULL ORDER BY id", (day,))]


def new_thread(conn: sqlite3.Connection, day: str) -> int:
    """Start a fresh conversation: the current one is kept as history. Returns how many turns were put away."""
    n = conn.execute("UPDATE briefing_chat SET archived_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') "
                     "WHERE day = ? AND archived_at IS NULL", (day,)).rowcount
    conn.commit()
    return n


def history(conn: sqlite3.Connection, limit: int = 20, live_day: str | None = None) -> list[dict]:
    """Past conversations, newest first: [{day, ended, turns: [{role, text, created_at}]}].

    Every turn the house has ever stored is here except the one conversation open under the briefing now (the
    latest day's turns that were not put away with New). A thread is one day's turns with one `archived_at`:
    the ones the owner put away, and each earlier day's last conversation, which the card stops showing once a
    new briefing arrives. Nothing prunes the table, so this reaches back to the first question ever asked."""
    live = latest_day(conn) if live_day is None else live_day
    rows = conn.execute("SELECT day, archived_at, role, text, created_at FROM briefing_chat ORDER BY id").fetchall()
    threads: dict[tuple[str, str | None], dict] = {}
    for r in rows:
        if r["archived_at"] is None and r["day"] == live:
            continue  # the conversation the owner is in; the card shows it live
        t = threads.setdefault((r["day"], r["archived_at"]),
                               {"day": r["day"], "ended": r["archived_at"] or r["created_at"], "turns": []})
        t["turns"].append({"role": r["role"], "text": r["text"], "created_at": r["created_at"]})
        if not r["archived_at"]:  # a day left open: it ended with its last turn
            t["ended"] = r["created_at"]
    return sorted(threads.values(), key=lambda t: t["ended"], reverse=True)[:limit]


def spent(conn: sqlite3.Connection, day: str) -> float:
    return float(conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM briefing_chat WHERE day = ?", (day,)).fetchone()[0])


def clear(conn: sqlite3.Connection, day: str) -> int:
    n = conn.execute("DELETE FROM briefing_chat WHERE day = ?", (day,)).rowcount
    conn.commit()
    return n


def state(conn: sqlite3.Connection, day: str) -> dict:
    return {"day": day, "turns": turns(conn, day), "spent_usd": round(spent(conn, day), 4), "cap_usd": cfg()["cap_usd"],
            "welcome": welcome(conn)}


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
    request: str | None = None  # set when the model drafted a build request: its summary
    test_steps: str = ""
    note: tuple[str, str] | None = None  # (text, url) when the model saved a note
    settings: dict | None = None  # {key: value} or {"reset": True} when the model changed the device's look
    welcome: str | None = None  # the new welcome ("" = default) when the model changed it
    event: dict | None = None  # a drafted calendar change, written only when the owner confirms
    keep_picture: bool = False  # save_note asked to keep this turn's picture
    thought: str = ""  # a readable summary of the model's reasoning (thinking display "summarized"), for review
    mail_rule: dict | None = None  # a drafted mail rule ({"action": "add", …} or {"action": "remove", "ref": n}), saved only on a tap
    reminder: dict | None = None  # a drafted reminder ({"action": "add", at, in_minutes, text} or {"action": "remove", "ref": n}), booked on a tap
    events: list | None = None  # every calendar draft of the answer, `event` first; None = just `event`
    calendar_rule: dict | None = None  # a drafted calendar filter rule change ({"action", "ref", "text"}), written only on a tap
    todo: dict | None = None  # a drafted to-do item ({"text", "due"}), added to the list only on a tap

    def all_events(self) -> list[dict]:
        return list(self.events) if self.events else ([self.event] if self.event else [])


def valid_settings(inp: dict) -> dict | None:
    """The look the model asked for, keeping only allowed values; None if nothing valid."""
    if inp.get("reset"):
        return {"reset": True}
    allowed = _appearance()
    out = {k: str(inp.get(k) or "").strip() for k in APPEARANCE_KEYS}
    out = {k: v for k, v in out.items() if v and v in allowed[k]}
    for k in ("accent", "icon", "font", "scene"):  # these may be set back to the style's own with an explicit "default"
        if str(inp.get(k) or "").strip().lower() == "default":
            out[k] = ""
    return out or None


def _parse(resp) -> tuple[str, str | None, tuple[str, str] | None]:
    """(what to show the owner, filed request summary or None, saved note (text, url) or None) from the response blocks."""
    r = _parse_all(resp)
    return r["text"], r["request"], r["note"]


MAX_EVENTS = 5  # calendar drafts one answer may offer ("add these two seminars"), each confirmed on its own card


def _parse_all(resp, acts: list | None = None, reads: tuple | set = READ_TOOLS) -> dict:
    """What one answer said and drafted. `acts`: the action tool calls of every round of the answer (several calendar
    drafts may come in one call or across calls); the last response's own calls when not given."""
    texts, out, reply = [], {"request": None, "test_steps": "", "note": None, "settings": None, "welcome": None, "event": None,
                             "events": [], "mail_rule": None, "reminder": None, "calendar_rule": None, "todo": None, "keep_picture": False}, None
    blocks = list(resp.content) if acts is None else [b for b in resp.content if getattr(b, "type", "") == "text"] + list(acts)
    for b in blocks:
        t = getattr(b, "type", "")
        if t == "text":
            texts.append(b.text)
        elif t == "tool_use" and b.name not in reads:
            inp = b.input if isinstance(b.input, dict) else {}
            reply = clean(str(inp.get("reply", "")))
            if b.name == REQUEST_TOOL["name"]:
                out["request"] = clean(str(inp.get("summary", ""))) or None
                out["test_steps"] = clean(str(inp.get("test_steps", "")))[:600]
            elif b.name == NOTE_TOOL["name"]:
                text, url = clean(str(inp.get("text", ""))), str(inp.get("url", "")).strip()
                url = url if URL_RE.match(url) else ""
                out["note"] = (text, url) if text or url else None
                out["keep_picture"] = bool(inp.get("picture"))
            elif b.name == SETTINGS_TOOL["name"]:
                out["settings"] = valid_settings(inp)  # the look, the welcome line, or both
                w = clean(str(inp.get("welcome", "")))[:300]
                if w:
                    out["welcome"] = "" if w.lower() == "default" else w  # "" restores the default
            elif b.name == EVENT_TOOL["name"]:
                if len(out["events"]) < MAX_EVENTS:
                    out["events"].append({k: inp.get(k) for k in ("action", "ref", "calendar", "title", "date", "end_date", "start", "end", "all_day", "location")})
                out["event"] = out["events"][0]
            elif b.name == MAIL_RULE_TOOL["name"]:
                act = str(inp.get("action") or "add")
                if act == "remove":
                    out["mail_rule"] = {"action": "remove", "ref": inp.get("ref")}
                elif act == "edit":
                    out["mail_rule"] = {"action": "edit", **{k: inp.get(k) for k in ("ref", "match", "priority", "until", "push", "note")}}
                else:
                    out["mail_rule"] = {"action": "add", **{k: inp.get(k) for k in ("match", "priority", "until", "push", "note")}}
            elif b.name == CAL_RULE_TOOL["name"]:
                out["calendar_rule"] = {k: inp.get(k) for k in ("action", "ref", "text")}
            elif b.name == TODO_TOOL["name"]:
                out["todo"] = {"action": str(inp.get("action") or "add"), "item": inp.get("item") or "", "text": inp.get("text"), "due": inp.get("due")}
            elif b.name == REMINDER_TOOL["name"]:
                if str(inp.get("action") or "add") == "remove":
                    out["reminder"] = {"action": "remove", "ref": inp.get("ref")}
                else:
                    out["reminder"] = {"action": "add", **{k: inp.get(k) for k in ("at", "in_minutes", "text")}}
    acted_last = any(getattr(b, "type", "") == "tool_use" and b.name not in reads for b in resp.content)
    if (any(v is not None for k, v in out.items() if k not in ("test_steps", "keep_picture", "events")) or out["keep_picture"]) and reply \
            and (acted_last or not texts):  # an answer written after its drafts (a later round) is kept as it is
        texts = [reply]  # the action's own sentence; text written beside the call usually says the same again
    out["text"] = clean(" ".join(texts))
    return out


def run_read(conn: sqlite3.Connection | None, name: str, inp: dict) -> str:
    """A read-only look into the house for the model: the archive search or one role's memory. Plain text, kept short."""
    if name == LIST_TOOL:
        what = str(inp.get("what", ""))
        if what == "reminders":
            return list_reminders(conn) if conn is not None else "no reminders"
        if what == "mail_rules":
            return list_mail_rules(conn) if conn is not None else "no mail rules"
        if what == "calendar_rules":
            return list_calendar_rules()
        if what == "todo":
            return list_todo()
        if what == "events":
            return list_events(conn, int(inp.get("days") or 7)) if conn is not None else "no calendar"
        if what == "builds":
            return build_status(conn) if conn is not None else "no status"
        return f"no list called '{what}'"
    if name == FEEDBACK_TOOL["name"]:
        return search_feedback(conn, str(inp.get("query", ""))) if conn is not None else "nothing to search"
    if name == MEMORY_TOOL["name"]:
        from core.config import ROOT
        role = str(inp.get("role", ""))
        if role not in MEMORY_TOOL["input_schema"]["properties"]["role"]["enum"]:
            return f"no memory for '{role}'"
        f = ROOT / "agent" / "team" / role / "memory.md"
        return f.read_text(encoding="utf-8")[:6000] if f.exists() else f"no memory for '{role}'"
    q = " ".join(re.findall(r"[\w-]+", str(inp.get("query", ""))))[:200]
    if conn is None or not q:
        return "nothing to search"
    days = max(1, min(365, int(inp.get("days") or 30)))
    words = " ".join(f'"{w}"' for w in q.split())
    rows = conn.execute(
        "SELECT i.id, substr(COALESCE(i.published_at, i.fetched_at), 1, 10) AS day, i.source, i.title, substr(COALESCE(i.abstract, ''), 1, 240) AS ab"
        " FROM items_fts f JOIN items i ON i.id = f.rowid WHERE items_fts MATCH ?"
        " AND COALESCE(i.published_at, i.fetched_at) >= datetime('now', ?) ORDER BY COALESCE(i.published_at, i.fetched_at) DESC LIMIT 8",
        (words, f"-{days} days")).fetchall()
    if not rows:
        return f"no items match '{q}' in the last {days} days"
    # fetched content reaching a model that holds tools: the same wall as the briefing's material
    return (DATA_PREAMBLE.replace("to be scored", "found in the archive") + "\n<data>\n"
            + "\n".join(f"- #{r['id']} {r['day']} [{r['source']}] {r['title']} — {r['ab']}" for r in rows) + "\n</data>")


FEEDBACK_SOURCES = (  # (what it is, SQL giving at, the owner's words, what they were about) — their words, the subjects are fetched
    ("vote note", "SELECT f.created_at AS at, f.note AS said, i.title AS about FROM feedback f JOIN items i ON i.id = f.item_id WHERE f.note IS NOT NULL AND f.note != ''"),
    ("note", "SELECT created_at AS at, text AS said, '' AS about FROM notes WHERE deleted_at IS NULL AND text IS NOT NULL"),
    ("event verdict", "SELECT at, CASE verdict WHEN 1 THEN 'good to add' WHEN -1 THEN 'not for me' ELSE '' END || COALESCE(': ' || note, '') AS said, summary AS about FROM event_feedback"),
    ("owl rating", "SELECT created_at AS at, note AS said, '' AS about FROM active_ratings WHERE note IS NOT NULL AND note != ''"),
    ("build request", "SELECT created_at AS at, text AS said, '' AS about FROM inbox"),
    ("mail rule", "SELECT created_at AS at, COALESCE(note, '') AS said, match AS about FROM mail_rules"),
)


def search_feedback(conn: sqlite3.Connection, query: str, limit: int = 12) -> str:
    """The owner's own words of the last year holding every word of `query`, newest first, for the search_feedback tool.
    Board replies are read from the Board's files (open and closed items)."""
    words = [w for w in re.findall(r"[\w-]+", query.lower()) if w][:5]
    if not words:
        return "nothing to search"
    since = (dt.datetime.now(dt.UTC) - dt.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
    hits = []
    for kind, sql in FEEDBACK_SOURCES:
        try:
            rows = conn.execute(f"SELECT * FROM ({sql}) WHERE at >= ?", (since,)).fetchall()
        except sqlite3.OperationalError:  # a house without that table
            continue
        hits += [(str(r["at"] or ""), kind, str(r["said"] or ""), str(r["about"] or "")) for r in rows]
    from core.config import ROOT
    for name, key in (("board.yaml", "items"), ("board-closed.yaml", "closed")):
        try:
            its = (yaml.safe_load((ROOT / "wiki" / name).read_text(encoding="utf-8")) or {}).get(key) or []
        except (OSError, yaml.YAMLError):
            continue
        for it in its if isinstance(its, list) else []:
            for rep in (it.get("replies") or []) if isinstance(it, dict) else []:
                if isinstance(rep, dict) and not rep.get("by"):
                    hits.append((str(rep.get("on") or ""), "Board reply", str(rep.get("text") or ""), str(it.get("title") or it.get("text") or "")))
    found = sorted((h for h in hits if all(w in (h[2] + " " + h[3]).lower() for w in words)), reverse=True)
    if not found:
        return f"the owner said nothing holding '{' '.join(words)}' in the last year"
    lines = [f"- {at[:10]} · {kind}: \"{clean(said)[:300]}\"" + (f" (about: {clean(about)[:120]})" if about else "") for at, kind, said, about in found[:limit]]
    # the 'about' parts include fetched titles, reaching a model that holds tools: the same wall as the archive search
    return (f"{len(found)} found, newest first. The quoted words are the owner's; the 'about' parts are titles.\n"
            + DATA_PREAMBLE.replace("to be scored", "found in the owner's feedback") + "\n<data>\n" + "\n".join(lines) + "\n</data>")


class ClaudeChat:
    def __init__(self, model: str, effort: str, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.effort, self.prices = model, effort, prices
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=120)

    def reply(self, system: list[dict], messages: list[dict], conn: sqlite3.Connection | None = None, mail_rules: bool = False,
              reminders: bool = False, reader=None) -> Reply:
        """Up to MAX_ROUNDS calls: the model may read (archive search, team memory) before it answers or acts.
        `mail_rules`: also offer the mail-rule tools (the caller can show their card and the mailbox has its table).
        `reader`: lookups the caller hands over (see tools_for); their cost, if any, is the reader's own to record."""
        msgs, cost, tin, tout, thought, acts = list(messages), 0.0, 0, 0, [], []
        tools = tools_for(mail_rules, reminders, reader)
        read_names = {t["name"] for t in tools} & (set(READ_TOOLS) | {t["name"] for t in (reader.tools if reader else [])})
        rounds = READER_ROUNDS if reader else MAX_ROUNDS
        for n in range(rounds):
            resp = self.client.messages.create(model=self.model, max_tokens=MAX_TOKENS, system=system,
                                               messages=tail_cached(msgs) if n else msgs,  # later calls read the chat so far from the cache
                                               tools=tools,  # the last round must answer: no more tools
                                               tool_choice={"type": "auto", "disable_parallel_tool_use": True} if n < rounds - 1 else {"type": "none"},
                                               thinking={"type": "adaptive", "display": "summarized"},  # visibility only, billed the same
                                               output_config={"effort": self.effort})
            cost += usage_cost(resp.usage, self.prices)
            tin = tin + resp.usage.input_tokens + (getattr(resp.usage, "cache_creation_input_tokens", 0) or 0)  # cache writes are input too
            tout = tout + resp.usage.output_tokens
            thought += [(getattr(b, "thinking", "") or "").strip() for b in resp.content if getattr(b, "type", "") == "thinking"]
            used = [f"{b.name}({json.dumps(b.input, ensure_ascii=False)[:80]})" for b in resp.content if getattr(b, "type", "") == "tool_use"]
            if used:
                thought.append("[looked up: " + ", ".join(used) + "]")
            if resp.stop_reason == "refusal":
                break
            calls = [b for b in resp.content if getattr(b, "type", "") == "tool_use"]
            stale = {b.id: stale_ref(conn, b.input) if b.name == EVENT_TOOL["name"] else todo_unclear(b.input)
                     for b in calls if b.name in (EVENT_TOOL["name"], TODO_TOOL["name"])}
            stale = {k: v for k, v in stale.items() if v}  # an edit or delete of a number that is not an event: not a card
            acts += [b for b in calls if b.name not in read_names and b.id not in stale]
            reads = [b for b in calls if b.name in read_names]
            drafting = (any(b.name == EVENT_TOOL["name"] for b in calls) and len([a for a in acts if a.name == EVENT_TOOL["name"]]) < MAX_EVENTS) or bool(stale)
            if not reads and not drafting:
                break
            # a read is answered with what it found; a calendar draft with its place in line, so the owl may go on to
            # the next one (the owner asked for two events) and then answer. Nothing is written before the owner's tap.
            msgs.append({"role": "assistant", "content": resp.content})
            msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": b.id, "content":
                         (reader.run(b.name, b.input if isinstance(b.input, dict) else {}) if reader and b.name in reader.names else
                          run_read(conn, b.name, b.input if isinstance(b.input, dict) else {})) if b.name in read_names else
                         stale[b.id] if b.id in stale else
                         f"Drafted (card {sum(1 for a in acts[:acts.index(b) + 1] if a.name == b.name)}); the owner confirms it with its button. "
                         "Draft the next event if they asked for more, otherwise answer in one or two sentences."} for b in calls]})
        p = _parse_all(resp, acts, read_names)
        if resp.stop_reason == "refusal" or not p["text"]:
            raise ChatError(f"the model gave no answer (stop_reason {resp.stop_reason})")
        return Reply(p["text"], self.model, cost, tin, tout, p["request"], p["test_steps"], p["note"], p["settings"], p["welcome"], p["event"], p["keep_picture"],
                     "\n".join(x for x in thought if x), mail_rule=p["mail_rule"], events=p["events"], reminder=p["reminder"],
                     calendar_rule=p["calendar_rule"], todo=p["todo"])


class MockChat:
    model = "mock"
    BUILD_WORDS = ("add ", "build ", "change ", "make ", "fix ", "remove ", "move ")

    def reply(self, system: list[dict], messages: list[dict], conn: sqlite3.Connection | None = None, mail_rules: bool = False,
              reminders: bool = False, reader=None) -> Reply:
        last = messages[-1]["content"]
        if isinstance(last, list):  # a picture came with the question, or a house line was merged in before it
            texts = [b.get("text", "") for b in last if b.get("type") == "text"]
            q = texts[-1] if texts else ""  # the owner's own words come last
        else:
            q = last
        if reminders and q.lower().startswith("remind:"):  # "remind: 30 check the EBPG" (minutes from now, then the text)
            n, _, what = q[7:].strip().partition(" ")
            return Reply("Drafted a reminder; check it and tap Save.", self.model, 0.001, 10, 5,
                         reminder={"action": "add", "at": "", "in_minutes": int(n or 0), "text": what})
        if reminders and q.lower().startswith("unremind:"):  # "unremind: 3"
            return Reply("Drafted taking it off; confirm below.", self.model, 0.001, 10, 5, reminder={"action": "remove", "ref": int(q[9:].strip() or 0)})
        if re.match(r"todo-(done|undone|edit|remove):", q.lower()):  # "todo-done: IDP meeting", "todo-edit: rent = pay rent"
            act, _, rest = q[5:].partition(":")
            item, _, text = rest.strip().partition(" = ")
            return Reply("Drafted the change; tap the card.", self.model, 0.001, 10, 5,
                         todo={"action": act.lower(), "item": item, "text": text, "due": ""})
        if q.lower().startswith("todo:"):  # "todo: replace the AirTag battery" or "todo: 2026-12-10 renew the badge"
            due, _, rest = q[5:].strip().partition(" ")
            dated = len(due) == 10 and due[4] == "-" and bool(rest)
            return Reply("Drafted a to-do item; check it and tap Add.", self.model, 0.001, 10, 5,
                         todo={"text": rest if dated else q[5:].strip(), "due": due if dated else ""})
        if reader is not None and q.lower().startswith("look:"):  # "look: Plassys" runs the handed-over search
            return Reply("Mock: " + reader.run("search_house", {"query": q[5:].strip(), "kinds": [], "days": 0})[:300], self.model, 0.001, 10, 5)
        if q.lower().startswith("calrule:"):  # "calrule: Plassys maintenance is normal (6)." (add) or "calrule: 2 = …" (edit)
            ref, sep, text = q[8:].strip().partition(" = ")
            if sep and ref.isdigit():
                return Reply("Drafted the rule change; check it and tap Save.", self.model, 0.001, 10, 5,
                             calendar_rule={"action": "edit", "ref": int(ref), "text": text})
            return Reply("Drafted a calendar rule; check it and tap Save.", self.model, 0.001, 10, 5,
                         calendar_rule={"action": "add", "ref": 0, "text": q[8:].strip()})
        if mail_rules and q.lower().startswith("mailrule:"):  # "mailrule: AMO seminar"
            return Reply("Drafted a mail rule; check it and tap Save.", self.model, 0.001, 10, 5,
                         mail_rule={"action": "add", "match": q[9:].strip(), "priority": "high", "until": "", "push": True, "note": q})
        if mail_rules and q.lower().startswith("unrule:"):  # "unrule: 3"
            return Reply("Drafted removing it; confirm below.", self.model, 0.001, 10, 5,
                         mail_rule={"action": "remove", "ref": int(q[7:].strip() or 0)})
        if isinstance(last, list) and any(b.get("type") == "image" for b in last):
            if q.lower().startswith("keep"):
                return Reply("Kept it in your notes.", self.model, 0.001, 10, 5, note=("screenshot", ""), keep_picture=True)
            return Reply(f"Mock: I see a picture with “{q}”.", self.model, 0.002, 1500, 5)
        if q.lower().startswith("events:"):  # "events: 2026-11-20 14:00 Fridge check; 2026-11-21 09:00 Cooldown"
            evs = []
            for part in q[7:].split(";"):
                d, s, title = (part.strip().split(" ", 2) + ["", "", ""])[:3]
                evs.append({"action": "add", "ref": 0, "calendar": "Gmail", "title": title, "date": d, "start": s, "end": "",
                            "end_date": "", "all_day": False, "location": ""})
            return Reply(f"Drafted {len(evs)} events; confirm each below.", self.model, 0.001, 10, 5, event=evs[0], events=evs)
        if q.lower().startswith("event:"):  # "event: 2026-11-20 14:00 Fridge check"
            d, s, title = (q[6:].strip().split(" ", 2) + ["", "", ""])[:3]
            return Reply("Drafted it; confirm below.", self.model, 0.001, 10, 5, event={"action": "add", "ref": 0, "calendar": "Gmail",
                         "title": title, "date": d, "start": s, "end": "", "all_day": False, "location": ""})
        if q.lower().startswith("welcome:"):
            return Reply("New welcome set.", self.model, 0.001, 10, 5, welcome=q[8:].strip())
        if q.lower().startswith("style:"):
            return Reply("Done.", self.model, 0.001, 10, 5, settings=valid_settings({"style": q[6:].strip()}))
        if q.lower().startswith("note:"):
            return Reply("Saved to your notes.", self.model, 0.001, 10, 5, note=(q[5:].strip(), ""))
        if any(w in q.lower() for w in self.BUILD_WORDS):
            return Reply("Drafted it; check below and tap File it.", self.model, 0.001, 10, 5, request=f"Owner asks: {q}",
                         test_steps="Open Home and look for it.")
        n = sum(1 for ln in system[-1]["text"].splitlines() if ln.startswith("- "))
        return Reply(f"Mock answer to \"{q}\" from {n} listed items.", self.model, 0.001, 10, 5)


def make_chat(dry: bool, model: str, effort: str):
    if dry:
        return MockChat()
    prices = dict((settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
    return ClaudeChat(model, effort, prices, secret("ANTHROPIC_API_KEY", required=True))


def welcome(conn: sqlite3.Connection) -> str:
    """The owl's welcoming line at the top of the Agent chat: the owner's choice, or the default."""
    from core.db import kv_get
    return kv_get(conn, "agent.welcome") or DEFAULT_WELCOME


IMAGE_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
MAX_IMAGE = 5 * 1024 * 1024  # the Messages API's limit per image
UPLOAD_ROOT: Path | None = None  # tests point this at a temporary folder


def save_image(media: str, data: bytes) -> str:
    """Keep a picture the owner sent in the chat under the private site's uploads/; returns its site-relative path."""
    import datetime as dt
    import secrets

    if media not in IMAGE_EXT:
        raise ChatError("send a JPEG, PNG, WebP or GIF picture")
    if len(data) > MAX_IMAGE:
        raise ChatError("that picture is over 5 MB")
    rel = Path("uploads") / f"chat-{dt.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}{IMAGE_EXT[media]}"
    dest = Path(UPLOAD_ROOT or settings().paths.site_private) / rel  # private site only; never in the public build
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return str(rel)


def ask(conn: sqlite3.Connection, day: str | None, question: str, dry: bool = False, login: str = "",
        appearance: dict | None = None, image: tuple[str, bytes] | None = None) -> dict:
    """Answer one question about `day`'s briefing, store both turns, return the thread state plus the reply.
    If the model filed a build request, it is written to the inbox with context and `request_filed` holds its id."""
    q = clean_lines(question)[:MAX_QUESTION]
    if not q and image:
        q = "(a picture)"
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
              {"type": "text", "text": material(conn, row, c["lookback_hours"]), "cache_control": CACHE_HOUR},
              {"type": "text", "text": "<device>\nThis device's current look: " + ", ".join(f"{k}={(appearance or {}).get(k, '') or '(default)'}" for k in APPEARANCE_KEYS)
               + f"\nYour current welcome line: {welcome(conn)}\n</device>"}]
    # the house's own lines (model "house") and other models' text reach the model as data, never as its own turns
    messages = [turns_mod.data_turn(t["text"], t.get("model")) if turns_mod.is_house(t["role"], t.get("model")) else
                {"role": "user" if t["role"] == "owner" else "assistant",
                 "content": t["text"] + ("\n[a picture came with this message; it is not shown again]" if t.get("image") else "")} for t in hist]
    path = save_image(*image) if image else None
    if image:
        import base64
        messages.append({"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": image[0], "data": base64.b64encode(image[1]).decode()}},
            {"type": "text", "text": q}]})
    else:
        messages.append({"role": "user", "content": q})
    messages = turns_mod.merged(messages)
    r = make_chat(dry, c["model"], c["effort"]).reply(system, messages, conn, mail_rules=mail_rules_ready(conn),
                                                      reminders=reminders_ready(conn))
    conn.execute("INSERT INTO briefing_chat(day, role, text, image) VALUES (?, 'owner', ?, ?)", (day, q, path))
    conn.execute("INSERT INTO briefing_chat(day, role, text, model, cost_usd, tokens_in, tokens_out) VALUES (?, 'agent', ?, ?, ?, ?, ?)",
                 (day, r.text, r.model, r.cost_usd, r.tokens_in, r.tokens_out))
    conn.commit()
    draft = {"question": q, "summary": r.request, "test_steps": r.test_steps} if r.request else None  # filed only when the owner confirms
    saved = None
    if r.note:
        text, url = r.note
        if r.keep_picture and path:  # the picture itself goes to the notes, with the owner's words as its caption
            saved = conn.execute("INSERT INTO notes(kind, text, file_path, mime, door) VALUES ('image', ?, ?, ?, 'chat')",
                                 (text or None, path, image[0])).lastrowid
        else:
            saved = conn.execute("INSERT INTO notes(kind, text, url, door) VALUES (?,?,?,?)", ("link" if url else "text", text or None, url or None, "chat")).lastrowid
        conn.commit()
    if r.welcome is not None:
        from core.db import kv_set
        kv_set(conn, "agent.welcome", r.welcome)  # "" restores the default
    for line in done_lines(r, saved, kept_picture=bool(r.note and r.keep_picture and path)):  # a trace of each, for the next answer
        conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')", (day, line))
    conn.commit()
    return {**state(conn, day), "reply": r.text, "cost_usd": round(r.cost_usd, 4), "request_filed": None, "draft": draft,
            "note_saved": saved, "settings": r.settings, **event_drafts(r, conn),
            "mail_rule_draft": mail_rule_draft(r.mail_rule, conn), "reminder_draft": reminder_draft(r.reminder, conn),
            "calendar_rule_draft": calendar_rule_draft(r.calendar_rule), "todo_draft": todo_draft(r.todo)}


def stale_ref(conn: sqlite3.Connection | None, inp) -> str:
    """For an edit or delete whose number is no event now, what the owl is told at once, so it looks the event up again
    and drafts with the current number in the same answer ("" when the number is fine, or for an add)."""
    inp = inp if isinstance(inp, dict) else {}
    if conn is None or str(inp.get("action") or "") not in ("edit", "delete"):
        return ""
    try:
        ref = int(inp.get("ref") or 0)
    except (TypeError, ValueError):
        ref = 0
    if ref and conn.execute("SELECT 1 FROM events WHERE id = ?", (ref,)).fetchone():
        return ""
    return (f"Not drafted: there is no event #{ref} on the calendar now (a number from earlier may be out of date). Find "
            f"the event again with {LIST_TOOL} or search_house and draft it with its current number.")


def event_drafts(r: Reply, conn: sqlite3.Connection | None = None) -> dict:
    """The answer's calendar drafts, checked, by draft kind: `event_draft` for the first, `event_draft_2` … for the
    rest (the owner asked for two events at once), each confirmed on its own card."""
    evs = [event_draft(e, conn) for e in r.all_events()]
    return {"event_draft": evs[0] if evs else None} | {f"event_draft_{i}": d for i, d in enumerate(evs[1:], start=2)}


# ---- mail rules: read the mailbox's table, draft for the owner's tap (the mailbox's routes write) --------------------

def reminders_ready(conn: sqlite3.Connection | None) -> bool:
    """The reminders table exists, so a reminder drafted here can be booked."""
    return conn is not None and conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'active_reminders'").fetchone() is not None


def _local_when(t, now=None) -> str:
    """'Sun Jan 3, 09:00', with the year when it is not this one, so a wrong year shows before the tap."""
    year = f" {t.year}" if t.year != (now or _today()).year else ""
    return f"{t.strftime('%a %b')} {t.day}{year}, {t.strftime('%H:%M')}"


def _waiting_reminders(conn: sqlite3.Connection) -> list:
    return conn.execute("SELECT id, at, text FROM active_reminders WHERE sent_at IS NULL AND removed_at IS NULL ORDER BY at").fetchall()


def list_reminders(conn: sqlite3.Connection) -> str:
    """The owner's waiting reminders, soonest first, in local time, for the model (their own words)."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    if not reminders_ready(conn):
        return "reminders are not set up yet"
    tz = ZoneInfo(settings().tz)
    now = _dt.datetime.now(tz)
    rows = _waiting_reminders(conn)
    head = f"Now: {_local_when(now)} local."
    if not rows:
        return head + " No reminders are waiting."
    return head + "\n" + "\n".join(f"- #{r['id']}: {_local_when(_dt.datetime.fromisoformat(r['at'].replace('Z', '+00:00')).astimezone(tz))}"
                                    f" — {r['text']}" for r in rows)


def reminder_draft(d: dict | None, conn: sqlite3.Connection | None = None, now=None) -> dict | None:
    """A drafted reminder, checked and ready to show for the owner's tap; or {"error": …}. `at` goes to the reminders
    route as local YYYY-MM-DDTHH:MM; `when` is for the card."""
    if not d:
        return None
    import datetime as _dt
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(settings().tz)
    now = now or _dt.datetime.now(tz)
    if d.get("action") == "remove":
        try:
            ref = int(d.get("ref") or 0)
        except (TypeError, ValueError):
            ref = 0
        row = next((r for r in (_waiting_reminders(conn) if reminders_ready(conn) else []) if r["id"] == ref), None)
        if row is None:
            return {"error": "no waiting reminder has that number"}
        t = _dt.datetime.fromisoformat(row["at"].replace("Z", "+00:00")).astimezone(tz)
        return {"action": "remove", "ref": ref, "when": _local_when(t, now), "text": row["text"]}
    text = " ".join(clean(str(d.get("text") or "")).split())[:200]
    if not text:
        return {"error": "say what to remind you of"}
    try:
        mins = int(d.get("in_minutes") or 0)
    except (TypeError, ValueError):
        mins = 0
    at = str(d.get("at") or "").strip().replace("T", " ")
    if mins > 0 and not at:
        t = (now + _dt.timedelta(minutes=mins)).replace(second=0, microsecond=0)
    elif at:
        try:
            t = _dt.datetime.strptime(at[:16], "%Y-%m-%d %H:%M").replace(tzinfo=tz)
        except ValueError:
            return {"error": f"I couldn't read the time “{at}”"}
    else:
        return {"error": "say when"}
    if t <= now:
        return {"error": f"{_local_when(t, now)} has already passed"}
    if t > now + _dt.timedelta(days=REMINDER_MAX_DAYS):
        return {"error": "a reminder can be at most a year ahead"}
    return {"action": "add", "at": t.strftime("%Y-%m-%dT%H:%M"), "when": _local_when(t, now), "text": text}


_TODO_HEAD = re.compile(r"^#{1,6}\s")
_TODO_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[(?P<box>[ xX])\]\s*)?(?P<text>.*\S)\s*$")
_TODO_TOKENS = re.compile(r"(?<!\S)@\S+(?:\s+\d+\s+(?:days?|weeks?|months?|years?))?|\(added [^)]*\)|(?<!\S)!+(?!\S)")
_TODO_DUE = re.compile(r"(?<!\S)@(\d{4}-\d{2}-\d{2})")


def _todo_path() -> Path:
    from core.config import ROOT
    return TODO_FILE or ROOT / "data" / "todo.md"


def todo_items() -> list[dict]:
    """The owner's to-do lines as the chat sees them: {ref (line number from 1), line (from 0), raw, title, done, due}.
    A light read for finding an item; the to-do piece parses and writes the file, checking `raw` is still there."""
    p = _todo_path()
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for i, raw in enumerate(lines):
        s = raw.strip()
        if not s or _TODO_HEAD.match(s) or re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            continue
        m = _TODO_ITEM.match(raw)
        text, done = (m.group("text"), bool(m.group("box") and m.group("box") in "xX")) if m else (s, False)
        if text.startswith("~~") and text.endswith("~~") and len(text) > 4:
            text, done = text[2:-2], True
        due = _TODO_DUE.search(text)
        title = " ".join(_TODO_TOKENS.sub("", text).split()) or text
        out.append({"ref": i + 1, "line": i, "raw": raw, "title": title, "done": done, "due": due.group(1) if due else ""})
    return out


def list_todo() -> str:
    """The to-do list for the model: the owner's own lines, each with its ref."""
    its = todo_items()
    if not its:
        return "the to-do list is empty"
    return "\n".join(f"- #{it['ref']} [{'x' if it['done'] else ' '}] {it['title']}" + (f" (due {it['due']})" if it["due"] else "")
                     for it in its[:200])


def todo_match(item: str, action: str) -> list[dict]:
    """The items `item` may mean: its #N ref, else every item whose words hold all of `item`'s words. Ticking looks
    among open items, unticking among done ones, the rest among all (open first)."""
    its = todo_items()
    ref = re.fullmatch(r"#?(\d+)", item.strip())
    if ref:
        return [it for it in its if it["ref"] == int(ref.group(1))]
    words = re.findall(r"\w+", item.lower())
    if not words:
        return []
    hits = [it for it in its if all(w in it["title"].lower() for w in words)]
    if action == "done":
        hits = [it for it in hits if not it["done"]]
    elif action == "undone":
        hits = [it for it in hits if it["done"]]
    elif len([it for it in hits if not it["done"]]) == 1:
        hits = [it for it in hits if not it["done"]]
    return hits


def todo_unclear(inp) -> str:
    """For a to-do change whose item is not exactly one line, what the owl is told at once, so it asks the owner which
    one (or looks again) instead of guessing ("" when there is exactly one, or for an add)."""
    inp = inp if isinstance(inp, dict) else {}
    action = str(inp.get("action") or "add")
    if action == "add" or action not in TODO_ACTIONS:
        return ""
    item = str(inp.get("item") or "").strip()
    hits = todo_match(item, action)
    if len(hits) == 1:
        return ""
    if not hits:
        return (f"Not drafted: no {'open ' if action == 'done' else 'done ' if action == 'undone' else ''}item on the to-do list "
                f"matches “{item[:80]}”. Read it with {LIST_TOOL} (what: todo) and draft with the item's #ref, or tell the owner.")
    return (f"Not drafted: {len(hits)} items match “{item[:80]}”: "
            + "; ".join(f"#{it['ref']} {it['title'][:80]}" for it in hits[:8])
            + ". Ask the owner which one they mean; do not guess.")


def _todo_day(due: str) -> tuple[str, str]:
    day = dt.date.fromisoformat(due)
    return day.isoformat(), f"{day.strftime('%a %b')} {day.day}"


def todo_draft(d: dict | None) -> dict | None:
    """A drafted to-do change, checked and ready to show for the owner's tap; or {"error": …}. An add carries `text` and
    `due`; a tick, untick, edit or remove also the item's `line` and `expect` (its line as read now), which the card sends
    to the list's own route (POST /api/todo) so it changes that line only if it still reads the same."""
    if not d:
        return None
    action = str(d.get("action") or "add")
    if action not in TODO_ACTIONS:
        return {"error": f"I can't “{action}” a to-do"}
    text = " ".join(clean(str(d.get("text") or "")).split())[:TODO_MAX]
    due, when = str(d.get("due") or "").strip(), ""
    if action == "add":
        if not text:
            return {"error": "say what to add"}
        if due:
            try:
                due, when = _todo_day(due)
            except ValueError:
                return {"error": f"I couldn't read the day “{due}”"}
        return {"action": "add", "text": text, "due": due, "when": when}
    hits = todo_match(str(d.get("item") or ""), action)
    if len(hits) != 1:
        return {"error": "which item? " + (f"{len(hits)} match" if hits else "none on the list matches")}
    it = hits[0]
    out = {"action": action, "line": it["line"], "expect": it["raw"], "title": it["title"], "was_due": it["due"]}
    if action != "edit":
        return out
    clear = due.lower() in ("none", "clear", "-")
    if due and not clear:
        try:
            due, when = _todo_day(due)
        except ValueError:
            return {"error": f"I couldn't read the day “{due}”"}
    new_text = text if text and text != it["title"] else ""
    if not new_text and not due and not clear:
        return {"error": "the edit changes nothing"}
    return out | {"text": new_text, "due": "" if clear else due, "clear_due": clear, "when": when}


def note_reminder(conn: sqlite3.Connection, day: str, rid: int, removed: bool = False) -> str | None:
    """After the owner tapped Save (or Remove) on a reminder card in the Agent chat: a house line, so the next answer
    knows (the owl's chat gets its own from the reminders route). Read from the table, never from the page's words."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    if not reminders_ready(conn):
        return None
    r = conn.execute("SELECT at, text FROM active_reminders WHERE id = ?", (rid,)).fetchone()
    if r is None:
        return None
    when = _local_when(_dt.datetime.fromisoformat(r["at"].replace("Z", "+00:00")).astimezone(ZoneInfo(settings().tz)))
    line = (f"Took off the reminder for {when}: “{r['text']}” (reminder #{rid})." if removed
            else f"Booked a reminder for {when}: “{r['text']}” (reminder #{rid}).")
    conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')", (day, line))
    conn.commit()
    return line


def mail_rules_ready(conn: sqlite3.Connection | None) -> bool:
    """The mailbox has its `mail_rules` table, so a rule drafted here can be saved."""
    return conn is not None and conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'mail_rules'").fetchone() is not None


def _level(priority) -> str:
    """The triage scale (0-10) in words, as the mailbox's POST takes them: high 8, normal 5, low 2."""
    try:
        n = int(priority)
    except (TypeError, ValueError):
        return str(priority or "")
    return "high" if n >= 7 else "normal" if n >= 4 else "low"


def _today():
    import datetime as _dt
    from zoneinfo import ZoneInfo
    return _dt.datetime.now(ZoneInfo(settings().tz)).date()


def _active_rules(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Rules not removed and not past their last day (local, inclusive), as the mailbox's GET returns them."""
    return conn.execute("SELECT * FROM mail_rules WHERE removed_at IS NULL AND (until IS NULL OR until = '' OR until >= ?)"
                        " ORDER BY id", (_today().isoformat(),)).fetchall()


def list_mail_rules(conn: sqlite3.Connection) -> str:
    """The owner's mail rules in force, for the model. Their own words, so no data wall is needed."""
    if not mail_rules_ready(conn):
        return "mail rules are not set up yet"
    rows = _active_rules(conn)
    if not rows:
        return "no mail rules are on"
    return "\n".join(f"- #{r['id']}: mail whose sender, address, list or subject contains “{r['match']}” → {_level(r['priority'])} "
                     f"priority ({r['priority']}), push {'on' if r['push'] else 'off'}, until {r['until'] or 'no end'}"
                     + (f" — owner said: {r['note']}" if r["note"] else "") for r in rows)


def mail_rule_draft(d: dict | None, conn: sqlite3.Connection | None = None) -> dict | None:
    """A drafted mail rule, checked and ready to show for the owner's tap; or {"error": …}."""
    if not d:
        return None
    import datetime as _dt
    today = _today()
    if d.get("action") == "edit":
        try:
            ref = int(d.get("ref") or 0)
        except (TypeError, ValueError):
            ref = 0
        row = next((r for r in (_active_rules(conn) if mail_rules_ready(conn) else []) if r["id"] == ref), None)
        if row is None:
            return {"error": "no mail rule with that number is on"}
        new = mail_rule_draft({**d, "action": "add"}, conn)
        if not new or new.get("error"):
            return new
        return {**new, "action": "edit", "ref": ref, "was": {"match": row["match"], "level": _level(row["priority"]), "until": row["until"] or "",
                                                              "push": bool(row["push"])}}
    if d.get("action") == "remove":
        try:
            ref = int(d.get("ref") or 0)
        except (TypeError, ValueError):
            ref = 0
        row = next((r for r in (_active_rules(conn) if mail_rules_ready(conn) else []) if r["id"] == ref), None)
        if row is None:
            return {"error": "no mail rule with that number is on"}
        return {"action": "remove", "ref": ref, "match": row["match"], "level": _level(row["priority"]), "until": row["until"] or ""}
    match = ", ".join(t for t in (clean(x)[:60] for x in str(d.get("match") or "").split(",")) if t)[:120]
    if not match:
        return {"error": "say which mail the rule is for"}
    level = str(d.get("priority") or "high")
    if level not in ("high", "normal", "low"):
        level = "high"
    until = str(d.get("until") or "").strip()
    try:
        last = _dt.date.fromisoformat(until) if until else today + _dt.timedelta(days=MAIL_RULE_DAYS)
    except ValueError:
        return {"error": f"I couldn't read the end date “{until}”"}
    if last < today:
        return {"error": f"that end date, {last.isoformat()}, has already passed"}
    capped = last > today + _dt.timedelta(days=MAIL_RULE_MAX_DAYS)
    if capped:
        last = today + _dt.timedelta(days=MAIL_RULE_MAX_DAYS)
    return {"action": "add", "match": match, "priority": level, "until": last.isoformat(), "push": bool(d.get("push")),
            "note": clean(str(d.get("note") or ""))[:300], "source": "owl", "capped": capped, "default_until": not until}


def _calendar_rules() -> list[tuple[int, str]]:
    from core import mdrules
    try:
        return mdrules.read(CAL_POLICY.read_text(encoding="utf-8"), CAL_RULES_HEADING) if CAL_POLICY.exists() else []
    except mdrules.RuleError:
        return []


def list_calendar_rules() -> str:
    """The owner's calendar filter rules, numbered: their own words, so no data fence."""
    rules = _calendar_rules()
    if not rules:
        return "the owner has no calendar filter rules"
    return ("The owner's calendar filter rules (config/calendar-policy.md, their words), applied to every event; "
            "events ranked 0 to 4 are folded away:\n" + "\n".join(f"{n}. {t}" for n, t in rules))


def calendar_rule_draft(d: dict | None) -> dict | None:
    """A drafted calendar filter rule change with the rule as it reads now and as it would read, checked against the
    file as it is; or {"error": …}. Nothing is written here: the card's Save calls the calendar's route."""
    if not d:
        return None
    from core import mdrules
    try:
        ref = int(d.get("ref") or 0)
    except (TypeError, ValueError):
        ref = 0
    action = str(d.get("action") or "add")
    text = clean(str(d.get("text") or ""))
    try:
        _, before, after = mdrules.change(CAL_POLICY.read_text(encoding="utf-8") if CAL_POLICY.exists() else "",
                                          CAL_RULES_HEADING, action, ref, text)
    except mdrules.RuleError as e:
        return {"error": str(e)}
    if action == "edit" and before == after:
        return {"error": f"rule {ref} already reads like that"}
    return {"action": action, "ref": ref if action != "add" else len(_calendar_rules()) + 1, "before": before, "after": after,
            "text": after}


def done_lines(r: Reply, saved: int | None, kept_picture: bool = False) -> list[str]:
    """One house line for each thing an answer did at once, so the chat holds a trace of it for the next answer (which
    reads these as data, core/llm/turns.py). Without them a later answer had no record that a save happened: the owl
    said nothing was saved a minute after saving notes 3 and 4 (2026-11-20, architect's report). The same words as the
    owl's own (apps/active/reply.done_lines). Calendar writes and mail rules get theirs on the owner's tap."""
    out = []
    if saved:
        text, url = r.note
        what = "the picture" if kept_picture else "a link" if url else "a note"
        words = " ".join(str(text or "").split())[:200]
        out.append(f"Saved {what} to the owner's notes (note #{saved})" + (f": “{words}”" if words else "") + (f" {url}" if url else "") + ".")
    if r.settings:
        out.append("Asked this device to change its look: " + ", ".join(f"{k} {v}" for k, v in r.settings.items()) + ".")
    if r.welcome is not None:
        w = " ".join(str(r.welcome).split())[:200]
        out.append(f"Set the welcome line: “{w}”." if w else "Put the default welcome line back.")
    return out


def event_draft(ev: dict | None, conn: sqlite3.Connection | None = None) -> dict | None:
    """A drafted calendar change, checked and ready to show for confirmation; or {"error": …} the owl's reply can't fix."""
    if not ev:
        return None
    from zoneinfo import ZoneInfo

    from apps.calendar import write as cwrite
    try:
        d = cwrite.check(ev, ZoneInfo(settings().tz))
    except cwrite.WriteError as e:
        return {"error": str(e)}
    if conn is not None and d["action"] in ("edit", "delete"):  # say now, not after the tap, when it can't be changed from here
        row = cwrite.find(conn, d["ref"], ev)
        if row is None:
            return {"error": "that event is not on the calendar"}
        d["ref"], d["was"] = row["id"], row["summary"] or ""
        d["gid"], d["on"] = row["href"] or "", row["calendar"].removeprefix(cwrite.PREFIX)  # the card finds it even if renumbered
        if d["action"] == "delete":  # the card shows what goes
            import datetime as _dt

            from apps.calendar import store as cstore
            tz = ZoneInfo(settings().tz)
            ev = next((e for e in cstore.listing(conn, _dt.date.today() - _dt.timedelta(days=2), _dt.date.today() + _dt.timedelta(days=400), tz) if e["id"] == d["ref"]), None)
            if ev:
                d["date"] = ev["days"][0].isoformat() if ev.get("days") else ""
                d["all_day"] = bool(ev["all_day"])
                if not ev["all_day"]:
                    d["start"], d["end"] = ev["start"].strftime("%H:%M"), ev["end"].strftime("%H:%M")
            d["calendar"] = row["calendar"].removeprefix(cwrite.PREFIX)
        try:
            cals = cwrite.writable(cwrite._client())
        except Exception:  # noqa: BLE001  (Google unreachable: the confirm step checks again)
            cals = None
        name = row["calendar"].removeprefix(cwrite.PREFIX)
        if not row["calendar"].startswith(cwrite.PREFIX) or (cals is not None and name not in cals):
            return {"error": f"“{row['summary']}” is on {row['calendar']}, which you can only read; it can't be changed from here"}
    return d


def list_events(conn: sqlite3.Connection, days: int = 7) -> str:
    """The owner's calendar for the owl: ref, calendar, local date and time, title, and whether it may be changed."""
    import datetime as dt
    from zoneinfo import ZoneInfo

    from apps.calendar import store as cstore
    tz = ZoneInfo(settings().tz)
    today = dt.datetime.now(tz).date()
    rows = cstore.listing(conn, today, today + dt.timedelta(days=max(1, min(30, days))), tz)
    if not rows:
        return "no events in that window"
    out = []
    for r in rows[:60]:
        when = "all day" if r["all_day"] else f"{r['start'].strftime('%H:%M')}–{r['end'].strftime('%H:%M')}"
        day = r["days"][0].isoformat() if r.get("days") else ""
        if len(r.get("days") or []) > 1:  # over several days: edits keep end_date
            day += f" through {r['days'][-1].isoformat()}"
        can = "Google; changeable if it is the owner's own calendar" if r["calendar"].startswith("Google · ") else "read-only here"
        out.append(f"- #{r['id']} {day} {when} [{r['calendar']}] {r.get('summary') or '(untitled)'} ({can})")
    return "\n".join(out)


def build_now(conn: sqlite3.Connection, login: str, filed: int) -> tuple[str, int | None]:
    """The owner tapped Build now: the one request becomes its own build round at once (no votes or notes), which the
    worker picks up within seconds. Returns (the line to say, the round's id or None when it could not be queued)."""
    try:
        job = construction.queue(conn, login=login, inbox_ids=[filed], include_feedback=False)["job_id"]
    except construction.ConstructionError as e:
        return f"Filed as request #{filed}, but no round started ({e}); start one from Feedback, Construction.", None
    return (f"Filed as request #{filed} and queued as build round #{job}; it starts within a minute, and I'll say here when it"
            " starts and when it is done."), job


def file_draft(conn: sqlite3.Connection, day: str, login: str, question: str, summary: str, test_steps: str = "",
               now: bool = False) -> dict:
    """The owner tapped File it (or Build now: `now`) on a drafted build request: file it in the construction inbox with
    the conversation, and say so in the thread. Raises ChatError on an empty draft or a missing briefing."""
    question, summary, test_steps = clean(question)[:MAX_QUESTION], clean(summary)[:1500], clean(test_steps)[:600]
    if not question or not summary:
        raise ChatError("nothing to file")
    row = conn.execute("SELECT headline FROM briefings WHERE day = ?", (day,)).fetchone()
    if row is None:
        raise ChatError("there is no briefing for that day")
    thread = [{"role": t["role"], "text": t["text"]} for t in turns(conn, day)[-THREAD_IN_CONTEXT:]]
    filed = construction.file_request(conn, login, question, source="briefing-chat",
                                      context={"day": day, "headline": row["headline"], "summary": summary, "test_steps": test_steps,
                                               "confirmed": True, "thread": thread})  # the owner tapped File it on this summary
    said, job = build_now(conn, login, filed) if now else (f"Filed for the next build round (request #{filed}).", None)
    conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')", (day, said))
    conn.commit()
    return {**state(conn, day), "request_filed": filed, "round": job}


def note_event(conn: sqlite3.Connection, day: str, out: dict) -> int | None:
    """After the owner confirmed a calendar write: a line in the conversation saying what is now on the calendar and its
    ref, so the owl edits that event when asked to change it instead of drafting another. Returns the event's ref."""
    row = conn.execute("SELECT id FROM events WHERE href = ? ORDER BY id DESC LIMIT 1", (out.get("id") or "",)).fetchone()
    ref = row["id"] if row else None
    when = "all day" if out.get("all_day") else f"{out.get('start')}–{out.get('end')}"
    if out.get("end_date"):
        when += f" through {out['end_date']}"
    verb = {"edit": "Changed", "delete": "Deleted"}.get(out.get("action"), "Added")
    if out.get("action") == "delete":
        conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')",
                     (day, f"Deleted from the owner's {out.get('calendar')} calendar: “{out.get('title') or 'event'}”, {out.get('date')}."))
        conn.commit()
        return None
    conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')",
                 (day, f"{verb} on the owner's {out.get('calendar')} calendar: “{out.get('title') or 'event'}”, {out.get('date')} {when}"
                       + (f" (event #{ref}; to change it, edit #{ref})." if ref else ".")))
    conn.commit()
    return ref


def _local(ts: str | None) -> str:
    """A stored UTC time as the owner's local "Sun 11-15 18:00"."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    try:
        t = _dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return str(ts)[:16]
    return (t if t.tzinfo else t.replace(tzinfo=_dt.UTC)).astimezone(ZoneInfo(settings().tz)).strftime("%a %m-%d %H:%M")


def build_status(conn: sqlite3.Connection) -> str:
    """What the owner's build requests are doing: those waiting for a round, and the last three rounds."""
    waiting = conn.execute("SELECT id, created_at, substr(text, 1, 140) AS t FROM inbox WHERE handled_at IS NULL ORDER BY id").fetchall()
    rounds = conn.execute("SELECT id, status, created_at, finished_at, cost_usd FROM jobs WHERE kind = ? ORDER BY id DESC LIMIT 3",
                          (construction.KIND,)).fetchall()
    out = [f"Waiting for the next round: {len(waiting)}"] + [f"- #{r['id']} ({r['created_at'][:10]}) {r['t']}" for r in waiting[:8]]
    for j in rounds:
        took = conn.execute("SELECT id, substr(text, 1, 80) AS t FROM inbox WHERE job_id = ? ORDER BY id", (j["id"],)).fetchall()
        out.append(f"Round {j['id']}: {j['status']}, started {_local(j['created_at'])}"
                   + (f", finished {_local(j['finished_at'])}" if j["finished_at"] else "")
                   + f", ${j['cost_usd'] or 0:.2f}; took " + (", ".join(f"#{x['id']} {x['t']}" for x in took) or "no requests"))
    if not rounds:
        out.append("No build rounds yet.")
    return "\n".join(out)
