"""The bulletin board: wiki/board.yaml ↔ the Board card on Home (apps/board).

Agents keep the items (see CLAUDE.md). Each item shows on Home as its title; opened, it shows the full text, the
note and the owner's replies, written back here so the agents read them where they wrote. A reply can also be added
to the agents' work: it is then filed in the construction inbox, so the next build round picks it up."""
from __future__ import annotations

import datetime as dt
import fcntl
import re
from pathlib import Path

import yaml

from core.config import ROOT

FILE = ROOT / "wiki" / "board.yaml"
FIELDS = ("id", "title", "text", "who", "since", "note", "role")  # role: the team role that posted it (gets the owner's replies)


def title_of(text: str, limit: int = 60) -> str:
    """A short title from an item's sentence, for items posted without one: its first clause, cut at a word."""
    t = re.split(r" — | – |; |: |\. |, (?=then |and |since |waiting )", text.strip(), maxsplit=1)[0].rstrip(".")
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def load(path: Path | None = None) -> list[dict]:
    path = path or FILE
    if not path.exists():
        return []
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("items") or []
    out = []
    for n, it in enumerate(raw):
        if not isinstance(it, dict) or not str(it.get("text") or "").strip():
            continue
        d = {k: str(it.get(k) or "").strip() for k in FIELDS}
        d["id"] = d["id"] or f"item-{n + 1}"
        d["who"] = d["who"] if d["who"] in ("owner", "agent") else "agent"
        d["title"] = d["title"] or title_of(d["text"])
        d["replies"] = [{"text": str(r.get("text") or "").strip(), "on": str(r.get("on") or ""), "work": bool(r.get("work"))}
                        for r in (it.get("replies") or []) if isinstance(r, dict) and str(r.get("text") or "").strip()]
        out.append(d)
    return out


def _header(path: Path) -> str:
    """Keep the file's own comment header (the lines before `items:`) across writes."""
    if not path.exists():
        return ""
    head = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("items:"):
            break
        head.append(ln)
    return "\n".join(head) + ("\n" if head else "")


def reply(item_id: str, text: str, work: bool = False, path: Path | None = None, today: str | None = None) -> dict:
    """The owner's reply on an item, written back to the file. Raises KeyError for an unknown id, ValueError if empty."""
    path = path or FILE
    text = " ".join(text.split())[:2000]
    if not text:
        raise ValueError("empty reply")
    with open(path.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = raw.get("items") or []
        for row in rows:
            if isinstance(row, dict) and str(row.get("id") or "") == item_id:
                entry = {"text": text, "on": today or dt.date.today().isoformat()}
                if work:
                    entry["work"] = True
                row.setdefault("replies", []).append(entry)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120),
                               encoding="utf-8")
                tmp.replace(path)
                return next(i for i in load(path) if i["id"] == item_id)
    raise KeyError(item_id)
