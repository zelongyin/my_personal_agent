"""The owner's to-do list: one markdown file (app.yaml `file`, default data/todo.md), read and edited in place.

The file is the owner's; it is parsed leniently and only the touched line ever changes:
  # or ## heading            → a list (section); everything before the first heading is "To do"
  - [ ] text / - [x] text    → an open / done item (also `* `, `+ `, `1.`; a bare `- text` is open; indented → sub-item)
  any other non-blank line   → an open item too (a plain list of lines works)
tokens inside an item (all optional, stripped from the shown title):
  @2026-11-15, @2026-11-15T14:00, @11/15, @11/15/26, @today, @tomorrow, @fri   its due date (and time)
  @yearly @monthly @weekly @daily, @every 2 weeks                              it repeats: ticking it moves the due date on
  ! (one or more)                                                              flagged
  (added 2026-11-12 14:00)                                                     when it was added from the app (written automatically)
Edits (toggle, add, edit, remove) check the line still reads as the page saw it (`expect`), else raise Stale."""
from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import re
from pathlib import Path

import yaml

from core.config import ROOT

APP_YAML = Path(__file__).with_name("app.yaml")


def _file_from_yaml() -> Path:
    cfg = yaml.safe_load(APP_YAML.read_text(encoding="utf-8")) or {}
    p = Path(cfg.get("file") or "data/todo.md")
    return p if p.is_absolute() else ROOT / p


FILE = _file_from_yaml()  # tests point this at a tmp file
DEFAULT_SECTION = "To do"
HEAD_RE = re.compile(r"^(#{1,6})\s+(?P<title>.*\S)\s*$")
ITEM_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<bullet>[-*+]|\d+[.)])\s+(?:\[(?P<box>[ xX])\]\s*)?(?P<text>.*\S)\s*$")
DONE_PREFIX_RE = re.compile(r"^(?:\[[xX]\]|[x✓✔])\s+")
DUE_RE = re.compile(r"(?<!\S)@(?P<d>\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2})?|\d{1,2}/\d{1,2}(?:/\d{2,4})?|today|tomorrow|mon|tue|wed|thu|fri|sat|sun)(?!\S)", re.I)
REPEAT_RE = re.compile(r"(?<!\S)@(?P<r>daily|weekly|monthly|yearly|every\s+(?P<n>\d+)\s+(?P<u>days?|weeks?|months?|years?))(?!\S)", re.I)
ADDED_RE = re.compile(r"\(added (?P<t>\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)\)")
FLAG_RE = re.compile(r"(?<!\S)!+(?!\S)|!+$")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
REPEATS = ("daily", "weekly", "monthly", "yearly")


class Stale(Exception):
    """The line the page saw is no longer there: the file changed underneath (reload and try again)."""


def path() -> Path:
    return FILE


def due_of(token: str, today: dt.date) -> tuple[dt.date, str | None] | None:
    """A due token → (date, 'HH:MM' or None), or None when it is not a date."""
    t = token.lower()
    if t == "today":
        return today, None
    if t == "tomorrow":
        return today + dt.timedelta(days=1), None
    if t in WEEKDAYS:
        return today + dt.timedelta(days=(WEEKDAYS.index(t) - today.weekday()) % 7), None
    try:
        if "/" in t:
            parts = [int(x) for x in t.split("/")]
            m, d = parts[0], parts[1]
            if len(parts) == 3:
                y = parts[2] + (2000 if parts[2] < 100 else 0)
                return dt.date(y, m, d), None
            due = dt.date(today.year, m, d)
            return (due if due >= today - dt.timedelta(days=90) else dt.date(today.year + 1, m, d)), None  # month/day: the coming one
        if "T" in token:
            x = dt.datetime.strptime(token, "%Y-%m-%dT%H:%M")
            return x.date(), x.strftime("%H:%M")
        return dt.date.fromisoformat(t), None
    except ValueError:
        return None


def repeat_of(m: re.Match) -> str:
    r = m.group("r").lower()
    if r in REPEATS:
        return r
    n, u = int(m.group("n")), m.group("u").rstrip("s")
    return f"every {n} {u}{'s' if n != 1 else ''}"


def next_due(due: dt.date, repeat: str, after: dt.date) -> dt.date:
    """The first occurrence of a repeating item strictly after `after` (ticking a repeat moves it on, never back)."""
    n, u = (1, repeat[:-2]) if repeat in REPEATS else (int(repeat.split()[1]), repeat.split()[2].rstrip("s"))
    u = {"dai": "day", "week": "week", "month": "month", "year": "year"}.get(u, u)
    d = due
    for _ in range(5000):
        if u == "day":
            d = d + dt.timedelta(days=n)
        elif u == "week":
            d = d + dt.timedelta(weeks=n)
        else:
            months = (d.month - 1) + (n if u == "month" else 12 * n)
            y, mo = d.year + months // 12, months % 12 + 1
            d = dt.date(y, mo, min(due.day, calendar.monthrange(y, mo)[1]))
        if d > after:
            return d
    return d


def parse_item(raw: str, line: int, section: str, today: dt.date) -> dict | None:
    """One line → an item, or None for blank lines, rules and headings."""
    s = raw.rstrip("\n")
    if not s.strip() or re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", s) or HEAD_RE.match(s):
        return None
    m = ITEM_RE.match(s)
    if m:
        indent, text, box = m.group("indent"), m.group("text"), m.group("box")
        depth = len(indent.replace("\t", "    ")) // 2
        done = bool(box and box.lower() == "x")
    else:
        indent, text, depth, done = s[: len(s) - len(s.lstrip())], s.strip(), 0, False
    if not done and DONE_PREFIX_RE.match(text):
        done, text = True, DONE_PREFIX_RE.sub("", text, count=1)
    if text.startswith("~~") and text.endswith("~~") and len(text) > 4:
        done, text = True, text[2:-2].strip()
    due, time = None, None
    dm = DUE_RE.search(text)
    if dm and (parsed := due_of(dm.group("d"), today)):
        due, time = parsed
    rm = REPEAT_RE.search(text)
    repeat = repeat_of(rm) if rm else None
    am = ADDED_RE.search(text)
    created = am.group("t") if am else None
    flag = bool(FLAG_RE.search(text))
    title = text
    for rx in (DUE_RE, REPEAT_RE, ADDED_RE, FLAG_RE):
        title = rx.sub("", title)
    title = re.sub(r"\s{2,}", " ", title).strip() or text
    return {"line": line, "id": f"{line}:{hashlib.sha1(s.encode()).hexdigest()[:8]}", "raw": s, "text": text, "title": title,
            "done": done, "depth": min(depth, 3), "due": due.isoformat() if due else None, "time": time, "repeat": repeat,
            "created": created, "overdue": bool(due and due < today and not done), "today": bool(due and due == today),
            "flag": flag, "section": section}


def compose(title: str, done: bool = False, due: str | None = None, time: str | None = None, repeat: str | None = None,
            flag: bool = False, created: str | None = None, indent: str = "", bullet: str = "-") -> str:
    """An item's line from its parts: `- [ ] title @due[Ttime] ! @repeat (added …)`."""
    parts = [" ".join(title.split())]
    if due:
        parts.append("@" + due + (f"T{time}" if time else ""))
    if flag:
        parts.append("!")
    if repeat:
        parts.append("@" + repeat)
    if created:
        parts.append(f"(added {created})")
    return f"{indent}{bullet} [{'x' if done else ' '}] {' '.join(parts)}"


def read(p: Path | None = None, today: dt.date | None = None) -> dict:
    """The whole list: sections in file order, each with its items; `now` = open items due by today or flagged."""
    p = p or path()
    today = today or dt.date.today()
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    sections: list[dict] = []
    cur = {"title": DEFAULT_SECTION, "line": None, "items": [], "end": len(lines)}
    for i, raw in enumerate(lines):
        h = HEAD_RE.match(raw)
        if h:
            cur["end"] = i
            if cur["items"] or cur["line"] is not None:
                sections.append(cur)
            cur = {"title": h.group("title"), "line": i, "items": [], "end": len(lines)}
            continue
        it = parse_item(raw, i, cur["title"], today)
        if it:
            cur["items"].append(it)
    if cur["items"] or cur["line"] is not None or not sections:
        sections.append(cur)
    items = [it for s in sections for it in s["items"]]
    for s in sections:
        s["n_open"] = sum(not it["done"] for it in s["items"])
        s["n_done"] = sum(it["done"] for it in s["items"])
    now = sorted((it for it in items if not it["done"] and (it["overdue"] or it["today"] or it["flag"])),
                 key=lambda it: (it["due"] or "9999", it["time"] or "", not it["flag"], it["line"]))
    soon = sorted((it for it in items if not it["done"] and it["due"] and today < dt.date.fromisoformat(it["due"]) <= today + dt.timedelta(days=7)),
                  key=lambda it: (it["due"], it["time"] or "", it["line"]))
    return {"file": str(p), "exists": p.exists(), "sections": sections, "now": now, "soon": soon, "today": today.isoformat(),
            "n_open": sum(not it["done"] for it in items), "n_done": sum(it["done"] for it in items), "n_lines": len(lines)}


def _lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def _write(p: Path, lines: list[str]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _check(lines: list[str], line: int, expect: str) -> dict:
    if line < 0 or line >= len(lines) or lines[line].rstrip("\n") != expect:
        raise Stale(f"line {line} changed")
    it = parse_item(lines[line], line, "", dt.date.today())
    if it is None:
        raise Stale("not an item")
    return it


def _shape(raw: str) -> tuple[str, str]:
    m = ITEM_RE.match(raw)
    return (m.group("indent"), m.group("bullet")) if m else (raw[: len(raw) - len(raw.lstrip())], "-")


def _recompose(raw: str, it: dict, **changes) -> str:
    indent, bullet = _shape(raw)
    f = {"title": it["title"], "done": it["done"], "due": it["due"], "time": it["time"], "repeat": it["repeat"], "flag": it["flag"], "created": it["created"]}
    f.update(changes)
    return compose(indent=indent, bullet=bullet, **f)


def toggle(line: int, expect: str, done: bool, p: Path | None = None, today: dt.date | None = None) -> None:
    """Tick or untick. Ticking a repeating item with a due date moves the date to the next occurrence instead."""
    p = p or path()
    lines = _lines(p)
    it = _check(lines, line, expect)
    if done and it["repeat"] and it["due"]:
        today = today or dt.date.today()
        nxt = next_due(dt.date.fromisoformat(it["due"]), it["repeat"], max(today, dt.date.fromisoformat(it["due"])))
        lines[line] = _recompose(lines[line], it, done=False, due=nxt.isoformat())
    else:
        lines[line] = _recompose(lines[line], it, done=done)
    _write(p, lines)


def _fields(text: str | None, due, time, repeat, flag, today: dt.date) -> dict:
    """Edit/add fields → compose() keywords. None leaves a field alone, "" clears it; tokens typed in `text` count too."""
    out: dict = {}
    if text is not None:
        probe = parse_item("- [ ] " + text, 0, "", today) or {"title": text, "due": None, "time": None, "repeat": None, "flag": False}
        out["title"] = probe["title"]
        for k in ("due", "time", "repeat"):
            if probe[k]:
                out[k] = probe[k]
        if probe["flag"]:
            out["flag"] = True
    if due is not None:
        out["due"] = due or None
        if not due:
            out["time"] = None
    if time is not None:
        out["time"] = time or None
    if repeat is not None:
        out["repeat"] = repeat or None
    if flag is not None:
        out["flag"] = flag
    if out.get("repeat") and out["repeat"] not in REPEATS and not re.fullmatch(r"every \d+ (days?|weeks?|months?|years?)", out["repeat"]):
        raise ValueError("repeat must be daily, weekly, monthly, yearly or 'every N days/weeks/months/years'")
    if out.get("due"):
        dt.date.fromisoformat(out["due"])
    if out.get("time"):
        dt.datetime.strptime(out["time"], "%H:%M")
    return out


def edit(line: int, expect: str, text: str | None = None, due: str | None = None, time: str | None = None, repeat: str | None = None,
         flag: bool | None = None, section: int | None = None, p: Path | None = None) -> int:
    """Change an item's text or properties; an empty text removes it; `section` (a heading line) moves it to that list.
    Returns the item's line afterwards."""
    p = p or path()
    lines = _lines(p)
    it = _check(lines, line, expect)
    if text is not None and not text.strip():
        del lines[line]
        _write(p, lines)
        return -1
    new = _recompose(lines[line], it, **_fields(text, due, time, repeat, flag, dt.date.today()))
    if section is not None and not _in_section(lines, line, section):
        del lines[line]
        at = _slot(lines, section - 1 if line < section else section)  # the heading moved up when the line above it went
        lines.insert(at, new.lstrip())
        _write(p, lines)
        return at
    lines[line] = new
    _write(p, lines)
    return line


def _in_section(lines: list[str], line: int, section: int) -> bool:
    heads = [i for i, raw in enumerate(lines) if HEAD_RE.match(raw)]
    mine = max((h for h in heads if h <= line), default=None)
    return mine == section


def remove(line: int, expect: str, p: Path | None = None) -> None:
    edit(line, expect, text="", p=p)


def add(text: str, section: int | None = None, p: Path | None = None, created: str | None = "", done: bool = False,
        due: str | None = None, time: str | None = None, repeat: str | None = None, flag: bool | None = None) -> int:
    """Append an item to the list whose heading is at line `section` (None: the first list, which is the file's end when
    it has no headings). `created=""` stamps now to the hour; None leaves no stamp. Returns the new item's line."""
    p = p or path()
    if not text.strip():
        raise ValueError("empty")
    now = dt.datetime.now()
    f = _fields(text, due, time, repeat, flag, now.date())
    if created == "":
        created = now.strftime("%Y-%m-%d %H:00")
    lines = _lines(p)
    end = _slot(lines, section)
    lines.insert(end, compose(done=done, created=created, **f))
    _write(p, lines)
    return end


def _slot(lines: list[str], section: int | None) -> int:
    """Where a new item goes: right after the last item of the list whose heading is at `section` (None: the first
    list, which is the file's end when it has no headings), before any rule or blank lines."""
    heads = [i for i, raw in enumerate(lines) if HEAD_RE.match(raw)]
    if section is None:
        section = heads[0] if heads and heads[0] == 0 else None  # the first list: the leading heading's, or the block before any heading
    elif section not in heads:
        raise Stale("no such list")
    later = [h for h in heads if section is None or h > section] if heads else []
    stop = later[0] if later else len(lines)
    floor = (section if section is not None else -1) + 1
    today = dt.date.today()
    last = [i for i in range(floor, stop) if parse_item(lines[i], i, "", today)]
    return last[-1] + 1 if last else floor
