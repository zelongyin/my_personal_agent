"""The owner's to-do list: one markdown file (app.yaml `file`, default data/todo.md), read and edited in place.

The file is the owner's; it is parsed leniently and only the touched line ever changes:
  # or ## heading            → a list (section); everything before the first heading is "To do"
  - [ ] text / - [x] text    → an open / done item (also `* `, `+ `, `1.`; a bare `- text` is open; indented → sub-item)
  any other non-blank line   → an open item too (a plain list of lines works)
  @2026-11-15, @11/15, @today, @tomorrow, @fri in an item → its due date; one or more `!` → flagged
Edits (toggle, add, edit, remove) check the line still reads as the page saw it (`expect`), else raise Stale."""
from __future__ import annotations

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


FILE = _file_from_yaml()  # tests point this at a tmp file (tests/conftest.py)
DEFAULT_SECTION = "To do"
HEAD_RE = re.compile(r"^(#{1,6})\s+(?P<title>.*\S)\s*$")
ITEM_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<bullet>[-*+]|\d+[.)])\s+(?:\[(?P<box>[ xX])\]\s*)?(?P<text>.*\S)\s*$")
DONE_PREFIX_RE = re.compile(r"^(?:\[[xX]\]|[x✓✔])\s+")
DUE_RE = re.compile(r"(?<!\S)@(?P<d>\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}|today|tomorrow|mon|tue|wed|thu|fri|sat|sun)\b", re.I)
FLAG_RE = re.compile(r"(?<!\S)!+(?!\S)|!+$")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class Stale(Exception):
    """The line the page saw is no longer there: the file changed underneath (reload and try again)."""


def path() -> Path:
    return FILE


def due_of(token: str, today: dt.date) -> dt.date | None:
    t = token.lower()
    if t == "today":
        return today
    if t == "tomorrow":
        return today + dt.timedelta(days=1)
    if t in WEEKDAYS:
        return today + dt.timedelta(days=(WEEKDAYS.index(t) - today.weekday()) % 7)
    try:
        if "/" in t:
            m, d = (int(x) for x in t.split("/"))
            due = dt.date(today.year, m, d)
            return due if due >= today - dt.timedelta(days=90) else dt.date(today.year + 1, m, d)  # month/day: the coming one
        return dt.date.fromisoformat(t)
    except ValueError:
        return None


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
    due = None
    dm = DUE_RE.search(text)
    if dm:
        due = due_of(dm.group("d"), today)
    flag = bool(FLAG_RE.search(text))
    title = FLAG_RE.sub("", DUE_RE.sub("", text)).strip()
    title = re.sub(r"\s{2,}", " ", title)
    return {"line": line, "id": f"{line}:{hashlib.sha1(s.encode()).hexdigest()[:8]}", "raw": s, "text": text, "title": title or text,
            "done": done, "depth": min(depth, 3), "due": due.isoformat() if due else None,
            "overdue": bool(due and due < today and not done), "today": bool(due and due == today), "flag": flag, "section": section}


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
                 key=lambda it: (it["due"] or "9999", not it["flag"], it["line"]))
    return {"file": str(p), "exists": p.exists(), "sections": sections, "now": now, "today": today.isoformat(),
            "n_open": sum(not it["done"] for it in items), "n_done": sum(it["done"] for it in items), "n_lines": len(lines)}


def _lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def _write(p: Path, lines: list[str]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _check(lines: list[str], line: int, expect: str) -> None:
    if line < 0 or line >= len(lines) or lines[line].rstrip("\n") != expect:
        raise Stale(f"line {line} changed")


def _rewrite(raw: str, text: str, done: bool) -> str:
    """The same line with new text and box; a plain line becomes a `- [ ]` bullet, its indent kept."""
    m = ITEM_RE.match(raw)
    indent, bullet = (m.group("indent"), m.group("bullet")) if m else (raw[: len(raw) - len(raw.lstrip())], "-")
    return f"{indent}{bullet} [{'x' if done else ' '}] {text}"


def toggle(line: int, expect: str, done: bool, p: Path | None = None) -> None:
    p = p or path()
    lines = _lines(p)
    _check(lines, line, expect)
    it = parse_item(lines[line], line, "", dt.date.today())
    if it is None:
        raise Stale("not an item")
    lines[line] = _rewrite(lines[line], it["text"], done)
    _write(p, lines)


def edit(line: int, expect: str, text: str, p: Path | None = None) -> None:
    p = p or path()
    lines = _lines(p)
    _check(lines, line, expect)
    it = parse_item(lines[line], line, "", dt.date.today())
    if it is None:
        raise Stale("not an item")
    text = " ".join(text.split())
    if not text:
        del lines[line]
    else:
        lines[line] = _rewrite(lines[line], text, it["done"])
    _write(p, lines)


def remove(line: int, expect: str, p: Path | None = None) -> None:
    edit(line, expect, "", p)


def add(text: str, section: int | None = None, p: Path | None = None) -> int:
    """Append `- [ ] text` to the list whose heading is at line `section` (None: the first list, which is the file's end
    when it has no headings). Returns the new item's line."""
    p = p or path()
    text = " ".join(text.split())
    if not text:
        raise ValueError("empty")
    lines = _lines(p)
    heads = [i for i, raw in enumerate(lines) if HEAD_RE.match(raw)]
    if section is None:
        section = heads[0] if heads and heads[0] == 0 else None  # the first list: the leading heading's, or the block before any heading
    elif section not in heads:
        raise Stale("no such list")
    later = [h for h in heads if section is None or h > section] if heads else []
    stop = later[0] if later else len(lines)
    floor = (section if section is not None else -1) + 1
    last = [i for i in range(floor, stop) if parse_item(lines[i], i, "", dt.date.today())]
    end = last[-1] + 1 if last else floor  # right after the list's last item (before any rule or blank lines)
    lines.insert(end, f"- [ ] {text}")
    _write(p, lines)
    return end
