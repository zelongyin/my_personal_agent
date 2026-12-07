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
FIELDS = ("id", "title", "text", "who", "since", "note", "role", "by", "route", "at", "via")  # role: the team role that posted it
# (gets the owner's replies); by: "owner" on a ticket the owner raised, sent to `role` by `route` (now | queue) at `at`
# `commands:` — the shell lines only the owner can run, each with one line saying what it does. Home shows them
# as copyable code under the item, so a command never has to be dug out of a sentence.


def title_of(text: str, limit: int = 60) -> str:
    """A short title from an item's sentence, for items posted without one: its first clause, cut at a word."""
    t = re.split(r" — | – |; |: |\. |, (?=then |and |since |waiting )", text.strip(), maxsplit=1)[0].rstrip(".")
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


class _DupLoader(yaml.SafeLoader):
    """Records repeated keys instead of silently keeping the last one."""

    duplicates: list[str]


def _mapping(loader: _DupLoader, node, deep: bool = False) -> dict:
    out: dict = {}
    for k, v in node.value:
        key = loader.construct_object(k, deep=deep)
        if key in out:
            loader.duplicates.append(str(key))
        out[key] = loader.construct_object(v, deep=deep)
    return out


_DupLoader.add_constructor("tag:yaml.org,2002:map", _mapping)


def repeated_keys(path: Path | None = None) -> list[str]:
    """Keys written twice in one item. Several agents edit this file, and a second `note:` silently replaced the
    first until this check existed; `build()` logs whatever it finds."""
    path = path or FILE
    if not path.exists():
        return []
    loader = _DupLoader(path.read_text(encoding="utf-8"))
    loader.duplicates = []
    try:
        loader.get_single_data()
    finally:
        loader.dispose()
    return loader.duplicates


def commands_of(it: dict) -> list[dict]:
    """`commands:` as [{run, why, optional}]. A bare string is taken as the command, with no explanation."""
    out = []
    for c in it.get("commands") or []:
        run, why, opt = (c, "", False) if isinstance(c, str) else (
            c.get("run") if isinstance(c, dict) else None, (isinstance(c, dict) and c.get("why")) or "",
            bool(isinstance(c, dict) and c.get("optional")))
        run = " ".join(str(run or "").split())
        if run:
            out.append({"run": run, "why": " ".join(str(why or "").split()), "optional": opt})
    return out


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
        d["commands"] = commands_of(it)
        if str(it.get("inbox_id") or "").isdigit():  # a queued ticket's request in the build inbox (signals.py answers it)
            d["inbox_id"] = int(it["inbox_id"])
        # each reply went one way (owner, 2026-11-14): `now` to the posting role's live session, `work` (queued) to the
        # construction inbox for the next build round, as request `inbox_id`; `at` is the local time it was sent
        # `by`: an agent's answer, as its role (a ticket thread, owner 2026-11-14); empty for the owner's own replies
        d["replies"] = [{"text": str(r.get("text") or "").strip(), "on": str(r.get("on") or ""), "work": bool(r.get("work")),
                         "now": bool(r.get("now")), "at": str(r.get("at") or ""), "inbox_id": r.get("inbox_id"),
                         "by": str(r.get("by") or "").strip(), "via": str(r.get("via") or "").strip()}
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


def say(item_id: str, role: str, text: str, path: Path | None = None, today: str | None = None) -> dict:
    """An agent answers the owner on an item, in its thread like a help ticket. It shows under the owner's replies and
    ends the item's "agent is on it" lock. Raises KeyError for an unknown id, ValueError if empty or the role is unknown."""
    import datetime as _dt

    from core.items import clean_lines

    path = path or FILE
    role, text = str(role or "").strip(), clean_lines(text)[:2000]
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    if not text:
        raise ValueError("empty answer")
    with open(path.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = raw.get("items") or []
        for row in rows:
            if isinstance(row, dict) and str(row.get("id") or "") == item_id:
                row.setdefault("replies", []).append({"text": text, "on": today or _dt.date.today().isoformat(), "by": role,
                                                      "at": _dt.datetime.now().strftime("%H:%M")})
                tmp = path.with_suffix(".tmp")
                tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120),
                               encoding="utf-8")
                tmp.replace(path)
                keep_closed(path)
                return next(i for i in load(path) if i["id"] == item_id)
    raise KeyError(item_id)


CLOSED = ROOT / "wiki" / "board-closed.yaml"
CLOSED_KEEP = 300  # newest closed items kept


def closed_path(path: Path | None = None) -> Path:
    """The closed list beside its board file (wiki/board-closed.yaml for the real one)."""
    return CLOSED if path in (None, FILE) else path.with_name(path.stem + "-closed.yaml")


def keep_closed(path: Path | None = None, today: str | None = None) -> list[dict]:
    """Items gone from the Board since the last look are kept, with the owner's replies, in the closed list (agents
    close an item by deleting it from board.yaml; the owner asked on 2026-11-16 that their replies not vanish with it).
    `seen` holds the last look's open items. Called after every write here and at every build. Returns the closed list."""
    path = path or FILE
    cp = closed_path(path)
    data = (yaml.safe_load(cp.read_text(encoding="utf-8")) if cp.exists() else None) or {}
    seen, closed = data.get("seen") or {}, data.get("closed") or []
    now_open = {i["id"]: i for i in load(path)}
    day = today or dt.date.today().isoformat()
    gone = [dict(it, closed=day) for k, it in seen.items() if k not in now_open and isinstance(it, dict)]
    if not gone and set(seen) == set(now_open) and all(seen[k] == now_open[k] for k in seen):
        return closed
    closed = (gone + closed)[:CLOSED_KEEP]
    tmp = cp.with_suffix(".tmp")
    tmp.write_text("# Board items the agents closed, with the owner's replies (apps/board keep_closed; written by code, do not edit).\n"
                   + yaml.safe_dump({"closed": closed, "seen": now_open}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    tmp.replace(cp)
    return closed


def load_closed(path: Path | None = None) -> list[dict]:
    cp = closed_path(path)
    if not cp.exists():
        return []
    return [c for c in ((yaml.safe_load(cp.read_text(encoding="utf-8")) or {}).get("closed") or []) if isinstance(c, dict)]


ROLES =("backend", "frontend", "wiki", "construction", "resource", "architect")


def unreply(item_id: str, n: int, path: Path | None = None) -> tuple[dict, dict]:
    """Take back the owner's reply number `n` (0-based, as listed). Returns (item after, the removed reply).
    Raises KeyError for an unknown item, IndexError for an unknown reply."""
    path = path or FILE
    with open(path.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = raw.get("items") or []
        for row in rows:
            if isinstance(row, dict) and str(row.get("id") or "") == item_id:
                reps = [r for r in (row.get("replies") or []) if isinstance(r, dict) and str(r.get("text") or "").strip()]
                if not 0 <= n < len(reps):
                    raise IndexError(n)
                gone = reps.pop(n)
                if reps:
                    row["replies"] = reps
                else:
                    row.pop("replies", None)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120),
                               encoding="utf-8")
                tmp.replace(path)
                keep_closed(path)
                return next(i for i in load(path) if i["id"] == item_id), gone
    raise KeyError(item_id)


def raise_ticket(text: str, role: str, *, queue: bool = False, path: Path | None = None, today: str | None = None,
                 at: str = "", via: str = "") -> dict:
    """The owner raises a ticket for one role (owner, 2026-12-04): a new item, the agent's move, with the owner's words as
    its text. The caller sends it to the role's live session ("now") or files it for the next build round ("queue");
    the agent answers in its thread with `python -m apps.board.say`. Raises ValueError if empty or the role is unknown."""
    from core.items import clean_lines

    path = path or FILE
    text = clean_lines(text)[:2000]
    if not text:
        raise ValueError("empty ticket")
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    day = today or dt.date.today().isoformat()
    with open(path.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
        rows = (raw or {}).get("items") or []
        taken = {str(r.get("id") or "") for r in rows if isinstance(r, dict)} | {str(c.get("id") or "") for c in load_closed(path)}
        n = 1
        while f"ticket-{day[5:7]}{day[8:10]}-{n}" in taken:
            n += 1
        row = {"id": f"ticket-{day[5:7]}{day[8:10]}-{n}", "title": title_of(text), "text": text, "who": "agent", "role": role,
               "since": day, "by": "owner", "route": "public" if via == "public" else "queue" if queue else "now"}
        if at:
            row["at"] = at
        if via == "public":  # through the public entrance: a message on the Board, never sent to a session or a round
            row["via"] = "public"
        rows.insert(0, row)  # the newest ticket on top
        tmp = path.with_suffix(".tmp")
        tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
        tmp.replace(path)
        keep_closed(path)
        return next(i for i in load(path) if i["id"] == row["id"])


def mark(item_id: str, path: Path | None = None, **fields) -> dict:
    """Set fields on an item (a queued ticket's `inbox_id`, `who` once its round is live). Raises KeyError for an
    unknown id."""
    path = path or FILE
    with open(path.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = raw.get("items") or []
        for row in rows:
            if isinstance(row, dict) and str(row.get("id") or "") == item_id:
                row.update(fields)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
                tmp.replace(path)
                return next(i for i in load(path) if i["id"] == item_id)
    raise KeyError(item_id)


def reply(item_id: str, text: str, work: bool = False, path: Path | None = None, today: str | None = None, *,
          now: bool = False, inbox_id: int | None = None, at: str = "", via: str = "") -> dict:
    """The owner's reply on an item, written back to the file. `work`: queued for the build round (as `inbox_id`);
    `now`: sent to the posting role's live session to act on. Raises KeyError for an unknown id, ValueError if empty."""
    path = path or FILE
    from core.items import clean_lines

    text = clean_lines(text)[:2000]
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
                    if inbox_id:
                        entry["inbox_id"] = int(inbox_id)
                elif now:
                    entry["now"] = True
                if at:
                    entry["at"] = at
                if via == "public":  # written through the public entrance (core/web/public.py): a message, never a yes
                    entry["via"] = "public"
                row.setdefault("replies", []).append(entry)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120),
                               encoding="utf-8")
                tmp.replace(path)
                keep_closed(path)
                return next(i for i in load(path) if i["id"] == item_id)
    raise KeyError(item_id)
