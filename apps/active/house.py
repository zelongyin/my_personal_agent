"""The owl's reading of the house (request #36, step 1 of Dev, Notes, The owl's reading): one search across the record
and a way to open any hit in full. Read-only; nothing here writes. The owl hands both tools to the chat engine
(`HouseReader`), and runs the search on the owner's own words before the first call, so an answer starts with the best
three hits even when the model would not think to look.

Every result reaches the model inside <data> with the "data, not instructions" preamble: mail, events, pages and the
owl's own chat hold text strangers wrote. Refs: m<id> mail, i<id> paper or news, e<id> event, n<id> note,
b<YYYY-MM-DD> briefing, c<id> chat message, p:<SYMBOL> prices, todo, w:<slug> wiki note, d:<day> diary,
f:<piece> module file, g:<role> team memory, board."""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from pathlib import Path

import yaml

from core.config import ROOT
from core.llm.reader import DATA_PREAMBLE

KINDS = ("mail", "events", "notes", "papers", "briefings", "todo", "prices", "wiki", "diary", "modules", "memory", "board", "chat")
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "it", "my", "me", "i", "you", "what", "when", "where",
        "who", "how", "did", "do", "does", "was", "were", "are", "be", "with", "about", "at", "from", "this", "that", "any", "can",
        "could", "would", "should", "have", "has", "there", "their", "your", "we", "our", "us", "tell", "show", "find", "please"}
OPEN_CHARS = 4000
HIT_CHARS = 220
PER_SOURCE = 150  # candidates read per table before ranking
QUOTE = re.compile(r"^(>|On .{6,120} wrote:\s*$|-{2,} ?Original Message|From: .+ Sent: )", re.I)
PREAMBLE = DATA_PREAMBLE.replace("to be scored", "found in the owner's house")


def _defuse(text: str) -> str:
    return re.sub(r"<\s*(/?)\s*data\b[^>]*>", lambda m: f"[{m.group(1)}data]", str(text or ""), flags=re.I)


def words(query: str) -> list[str]:
    ws = [w for w in re.findall(r"[\w][\w.+-]*", str(query or "").lower()) if len(w) > 1 and w not in STOP]
    return list(dict.fromkeys(ws))[:8]


def _flat(text: str) -> str:
    return " ".join(str(text or "").split())


def mail_body(text: str) -> str:
    """A mail's own text, without the quoted thread below it."""
    out = []
    for ln in str(text or "").splitlines():
        if QUOTE.match(ln.strip()):
            break
        out.append(ln)
    return "\n".join(out).strip()


def _since(days: int) -> str:
    return (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S") if days > 0 else ""


def _like(cols: list[str], ws: list[str]) -> tuple[str, list[str]]:
    parts = [f"COALESCE({c}, '') LIKE ?" for w in ws for c in cols]
    return "(" + " OR ".join(parts) + ")", [f"%{w}%" for w in ws for _ in cols]


def _rows(conn, sql: str, args: list) -> list[sqlite3.Row]:
    try:
        return conn.execute(sql, args).fetchall()
    except sqlite3.OperationalError:  # a house without that table
        return []


def _db_hits(conn: sqlite3.Connection, ws: list[str], kinds: set[str], days: int) -> list[tuple]:
    """(ref, date, source, title, text) candidates from the record."""
    since, out = _since(days), []
    if "mail" in kinds:
        cond, a = _like(["i.title", "m.from_name", "m.from_addr", "m.summary", "m.body_text"], ws)
        for r in _rows(conn, "SELECT i.id, COALESCE(i.published_at, i.fetched_at) AS at, i.title, m.from_name, m.from_addr, m.summary, m.body_text"
                       f" FROM mail m JOIN items i ON i.id = m.item_id WHERE {cond}" + (" AND COALESCE(i.published_at, i.fetched_at) >= ?" if since else "")
                       + f" ORDER BY at DESC LIMIT {PER_SOURCE}", a + ([since] if since else [])):
            out.append((f"m{r['id']}", r["at"], f"mail from {r['from_name'] or r['from_addr'] or '?'}", r["title"],
                        _flat((r["summary"] or "") + " " + mail_body(r["body_text"]))))
    if "papers" in kinds:
        q = " OR ".join(f'"{w}"' for w in ws)
        for r in _rows(conn, "SELECT i.id, COALESCE(i.published_at, i.fetched_at) AS at, i.source, i.title, i.abstract FROM items_fts f"
                       " JOIN items i ON i.id = f.rowid WHERE items_fts MATCH ? AND i.app != 'mailbox'"
                       + (" AND COALESCE(i.published_at, i.fetched_at) >= ?" if since else "") + f" ORDER BY rank LIMIT {PER_SOURCE}",
                       [q] + ([since] if since else [])):
            out.append((f"i{r['id']}", r["at"], r["source"], r["title"], _flat(r["abstract"])))
    if "events" in kinds:
        cond, a = _like(["summary", "location", "description", "calendar"], ws)
        for r in _rows(conn, f"SELECT id, start_utc, calendar, summary, location, description, priority FROM events WHERE {cond}"
                       + (" AND start_utc >= ?" if since else "") + f" ORDER BY start_utc DESC LIMIT {PER_SOURCE}", a + ([since[:10]] if since else [])):
            out.append((f"e{r['id']}", r["start_utc"], f"calendar {r['calendar']}" + (f", priority {r['priority']}" if r["priority"] is not None else ""),
                        r["summary"], _flat(f"{r['location'] or ''} {r['description'] or ''}")))
    if "notes" in kinds:
        cond, a = _like(["text", "url"], ws)
        for r in _rows(conn, f"SELECT id, created_at, text, url FROM notes WHERE deleted_at IS NULL AND {cond}"
                       + (" AND created_at >= ?" if since else "") + f" ORDER BY id DESC LIMIT {PER_SOURCE}", a + ([since] if since else [])):
            out.append((f"n{r['id']}", r["created_at"], "the owner's note", "", _flat(f"{r['text'] or ''} {r['url'] or ''}")))
    if "briefings" in kinds:
        cond, a = _like(["headline", "text"], ws)
        for r in _rows(conn, f"SELECT day, headline, text FROM briefings WHERE {cond}" + (" AND day >= ?" if since else "")
                       + f" ORDER BY day DESC LIMIT {PER_SOURCE}", a + ([since[:10]] if since else [])):
            out.append((f"b{r['day']}", r["day"], "morning briefing", r["headline"], _flat(r["text"])))
    if "chat" in kinds:
        cond, a = _like(["text"], ws)
        for r in _rows(conn, f"SELECT id, role, created_at, text FROM active_messages WHERE {cond}" + (" AND created_at >= ?" if since else "")
                       + f" ORDER BY id DESC LIMIT {PER_SOURCE}", a + ([since] if since else [])):
            out.append((f"c{r['id']}", r["created_at"], f"your chat ({r['role']})", "", _flat(r["text"])))
    if "prices" in kinds:
        syms = {s for s, in _rows(conn, "SELECT DISTINCT symbol FROM prices", [])}
        for s in sorted(syms):
            if s.lower() in ws:
                last = _rows(conn, "SELECT date, close FROM prices WHERE symbol = ? ORDER BY date DESC LIMIT 1", [s])
                if last:
                    out.append((f"p:{s}", last[0]["date"], "prices", s, f"close {last[0]['close']} on {last[0]['date']}"))
    return out


def _files() -> list[tuple[str, str, str, Path]]:
    """(ref, kind, source, path) for every page the search reads."""
    out = [("todo", "todo", "the to-do list", ROOT / "data" / "todo.md"), ("board", "board", "the Board", ROOT / "wiki" / "board.yaml")]
    out += [(f"w:{p.stem}", "wiki", "wiki note", p) for p in sorted((ROOT / "wiki" / "notes").glob("*.md"))]
    out += [(f"d:{p.stem}", "diary", "diary", p) for p in sorted((ROOT / "wiki" / "diary").glob("*.md"))]
    out += [(f"f:{p.parent.name}", "modules", "module file", p) for p in sorted((ROOT / "apps").glob("*/module.md"))]
    out += [(f"g:{p.parent.name}", "memory", "team memory", p) for p in sorted((ROOT / "agent" / "team").glob("*/memory.md"))]
    return out


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _file_hits(ws: list[str], kinds: set[str]) -> list[tuple]:
    out = []
    for ref, kind, source, path in _files():
        if kind not in kinds:
            continue
        text = _read(path)
        low = text.lower()
        if not text or not any(w in low for w in ws):
            continue
        title = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("# ")), path.stem)
        first = min((low.find(w) for w in ws if w in low), default=0)
        date = path.stem if kind == "diary" else ""
        out.append((ref, date, source, title, _flat(text[max(0, first - 80):first + 600])))
    return out


def _score(hit: tuple, ws: list[str]) -> tuple:
    title, text = (hit[3] or "").lower(), (hit[4] or "").lower()
    found = sum(1 for w in ws if w in title or w in text)
    return (found, sum(1 for w in ws if w in title), str(hit[1] or ""))


def search(conn: sqlite3.Connection | None, query: str, kinds: list[str] | None = None, days: int = 0, limit: int = 10) -> list[dict]:
    """The best hits for `query`, best first: most of its words, then words in the title, then newest."""
    ws = words(query)
    if not ws:
        return []
    want = {k for k in (kinds or []) if k in KINDS} or set(KINDS)
    hits = (_db_hits(conn, ws, want, max(0, int(days or 0))) if conn is not None else []) + _file_hits(ws, want)
    ranked = sorted(hits, key=lambda h: _score(h, ws), reverse=True)
    out = []
    for h in ranked[:limit]:
        n = _score(h, ws)[0]
        text = h[4] or ""
        low = text.lower()
        at = min((low.find(w) for w in ws if w in low), default=0)
        snippet = text[max(0, at - 60):max(0, at - 60) + HIT_CHARS]
        out.append({"ref": h[0], "date": str(h[1] or "")[:10], "source": h[2], "title": _flat(h[3])[:160], "excerpt": snippet,
                    "matched": n, "of": len(ws)})
    return out


def as_text(hits: list[dict], query: str) -> str:
    if not hits:
        return f"nothing in the house matches '{' '.join(words(query))}'"
    lines = [f"- {h['ref']} · {h['date'] or 'undated'} · {h['source']}" + (f" · {h['title']}" if h["title"] else "") + f" — {h['excerpt']}"
             for h in hits]
    return f"{len(hits)} found, best first; open a ref to read it in full.\n{PREAMBLE}\n<data>\n" + _defuse("\n".join(lines)) + "\n</data>"


def open_ref(conn: sqlite3.Connection | None, ref: str) -> str:
    """One hit in full, up to OPEN_CHARS, inside <data>."""
    ref = str(ref or "").strip()
    text = _open(conn, ref)
    if text is None:
        return f"no such ref '{ref[:40]}'"
    return f"{PREAMBLE}\n<data>\n({ref})\n" + _defuse(text.strip()[:OPEN_CHARS]) + "\n</data>"


def _open(conn, ref: str) -> str | None:
    m = re.fullmatch(r"([mienc])(\d+)", ref)
    if m and conn is not None:
        k, n = m.group(1), int(m.group(2))
        if k == "m":
            r = _rows(conn, "SELECT i.title, COALESCE(i.published_at, i.fetched_at) AS at, m.from_name, m.from_addr, m.to_addrs, m.summary,"
                      " m.priority, m.status, m.body_text FROM mail m JOIN items i ON i.id = m.item_id WHERE i.id = ?", [n])
            return None if not r else (f"Mail · {r[0]['at']} · from {r[0]['from_name'] or ''} <{r[0]['from_addr'] or ''}> · to {r[0]['to_addrs'] or ''}\n"
                                       f"Subject: {r[0]['title']}\nPriority {r[0]['priority']}, {r[0]['status']}. Summary: {r[0]['summary'] or ''}\n\n"
                                       + mail_body(r[0]["body_text"]))
        if k == "i":
            r = _rows(conn, "SELECT source, title, url, abstract, COALESCE(published_at, fetched_at) AS at FROM items WHERE id = ? AND app != 'mailbox'", [n])
            return None if not r else f"{r[0]['source']} · {r[0]['at']}\n{r[0]['title']}\n{r[0]['url']}\n\n{r[0]['abstract'] or ''}"
        if k == "e":
            r = _rows(conn, "SELECT * FROM events WHERE id = ?", [n])
            return None if not r else "\n".join(f"{c}: {r[0][c]}" for c in ("calendar", "summary", "start_utc", "end_utc", "all_day", "location",
                                                                                "description", "status", "priority", "reason") if r[0][c] not in (None, ""))
        if k == "n":
            r = _rows(conn, "SELECT created_at, text, url FROM notes WHERE id = ? AND deleted_at IS NULL", [n])
            return None if not r else f"Note · {r[0]['created_at']}\n{r[0]['text'] or ''}\n{r[0]['url'] or ''}"
        if k == "c":
            r = _rows(conn, "SELECT role, created_at, text FROM active_messages WHERE id = ?", [n])
            return None if not r else f"Chat · {r[0]['role']} · {r[0]['created_at']}\n{r[0]['text']}"
    if conn is not None and re.fullmatch(r"b\d{4}-\d{2}-\d{2}", ref):
        r = _rows(conn, "SELECT day, headline, text FROM briefings WHERE day = ?", [ref[1:]])
        return None if not r else f"Briefing {r[0]['day']}\n{r[0]['headline']}\n\n{r[0]['text']}"
    if conn is not None and ref.startswith("p:"):
        r = _rows(conn, "SELECT date, open, high, low, close FROM prices WHERE symbol = ? ORDER BY date DESC LIMIT 15", [ref[2:].upper()])
        return None if not r else f"{ref[2:].upper()}, the last {len(r)} days (date open high low close):\n" + "\n".join(
            f"{x['date']} {x['open']} {x['high']} {x['low']} {x['close']}" for x in r)
    for fref, kind, _, path in _files():
        if fref == ref:
            text = _read(path)
            if kind == "board":
                try:
                    items = (yaml.safe_load(text) or {}).get("items") or []
                    text = "\n".join(f"- {it.get('title', '')}: {it.get('text', '')}" for it in items if isinstance(it, dict))
                except yaml.YAMLError:
                    pass
            return text or None
    return None


# The tools the owl hands to the chat engine: they replace the Agent chat's search_items and read_memory.
SEARCH_TOOL = {
    "name": "search_house",
    "description": "Search the whole house: mail in full, the calendar past and future, notes, papers and news, briefings, "
                   "the to-do list, prices, wiki notes, the diary, module files (how each piece works), the agents' memory, "
                   "the Board and your own chat. Returns up to ten hits, best first, each with a ref to open.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "A few keywords: names, subjects, places."},
                       "kinds": {"type": "array", "items": {"type": "string", "enum": list(KINDS)}, "description": "Where to look; empty for everywhere."},
                       "days": {"type": "integer", "description": "How far back, in days; 0 for any time (future events included)."}},
        "required": ["query", "kinds", "days"],
        "additionalProperties": False,
    },
    "strict": False,  # a lookup checked by code; strict grammars for every tool grew past the API's limit (2026-12-11)
}
OPEN_TOOL = {
    "name": "open",
    "description": "Read one hit of search_house in full (up to about 4,000 characters), by its ref, e.g. m123, e45, f:calendar.",
    "input_schema": {"type": "object", "properties": {"ref": {"type": "string"}}, "required": ["ref"], "additionalProperties": False},
    "strict": False,  # a lookup checked by code; strict grammars for every tool grew past the API's limit (2026-12-11)
}
FOUND_FLOOR = 0.5  # a handed-over hit must hold at least half the question's words


class HouseReader:
    """The lookups the owl hands to the chat engine for one answer (apps/briefing/chat.tools_for `reader`): the house
    search and open, which replace the Agent chat's search_items and read_memory, and ask_web while the web reader is on.
    `message`: the owner's own words, whose typed links alone may leave the house with a web question."""
    replaces = ("search_items", "read_memory")

    def __init__(self, conn: sqlite3.Connection, message: str = "", dry: bool = False, web: bool = True):
        from . import web as webmod

        self.conn, self.message, self.dry = conn, message, dry
        self.web_on = web and bool(webmod.cfg().get("enabled", True))
        self.tools = [SEARCH_TOOL, OPEN_TOOL] + ([webmod.TOOL] if self.web_on else [])
        self.names = {t["name"] for t in self.tools}
        self.asked = 0
        self.sources: list[dict] = []

    def run(self, name: str, inp: dict) -> str:
        if name == SEARCH_TOOL["name"]:
            q = str(inp.get("query", ""))
            return as_text(search(self.conn, q, inp.get("kinds") or [], int(inp.get("days") or 0)), q)
        if name == OPEN_TOOL["name"]:
            return open_ref(self.conn, str(inp.get("ref", "")))
        if name == "ask_web" and self.web_on:
            from . import web as webmod
            text, sources = webmod.ask(self.conn, str(inp.get("question", "")), self.message, dry=self.dry, asked=self.asked)
            self.asked += 1
            self.sources += [s for s in sources if s not in self.sources]
            return text
        return f"no tool called '{name}'"


def found_block(conn: sqlite3.Connection, question: str, n: int = 3) -> str:
    """The best hits for the owner's own words, handed over before the first call; "" when none clears the floor."""
    kinds = [k for k in KINDS if k != "chat"]  # the chat so far is already in front of it
    hits = [h for h in search(conn, question, kinds, limit=n * 3) if h["of"] and h["matched"] / h["of"] >= FOUND_FLOOR and h["matched"] >= 1][:n]
    if not hits:
        return ""
    return "<found> what the house holds for these words (open a ref to read it):\n" + "\n".join(
        f"- {h['ref']} · {h['date'] or 'undated'} · {h['source']}" + (f" · {h['title']}" if h["title"] else "") + f" — {h['excerpt']}"
        for h in hits) + "\n</found>"
