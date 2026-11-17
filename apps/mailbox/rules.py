"""The owner's temporary mail rules: "mail from Plassys is high priority until Friday, and push it".

A rule names words to look for, a priority on the triage's 0-10 scale, a last day, and whether to push. It applies to
a message when any of its comma-separated terms appears, case-insensitively, in the sender's name, the sender's
address, the list name or the subject. The match is plain substring matching, so what the confirm card says is what
happens. A matching message takes the rule's priority (the highest, when several match), and a push rule pushes it
once through the mailbox's usual alert path, even below alert_threshold. The triage also reads the live rules as the
owner's standing instructions. Rules are set in the app (the Mail page) or by the owl (on the owner's tap), and
expire by themselves: a rule past its day is no longer listed or applied, but stays in the table.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from zoneinfo import ZoneInfo

from core.config import settings
from core.items import clean

LEVELS = {"high": 8, "normal": 5, "low": 2}
MAX_DAYS = 366
SOURCES = ("app", "owl")


class RuleError(ValueError):
    """Something the owner should read: why a rule cannot be saved."""


def today() -> dt.date:
    return dt.datetime.now(ZoneInfo(settings().tz)).date()


def level(priority: int) -> str:
    return "high" if priority >= 7 else "low" if priority <= 3 else "normal"


def _row(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "match": r["match"], "priority": r["priority"], "level": level(r["priority"]), "push": bool(r["push"]),
            "until": r["until"], "note": r["note"] or "", "source": r["source"], "created_at": r["created_at"]}


def active(conn: sqlite3.Connection, on: dt.date | None = None) -> list[dict]:
    """The rules in force on `on` (today, local): not removed, and their last day not past."""
    day = (on or today()).isoformat()
    return [_row(r) for r in conn.execute("SELECT * FROM mail_rules WHERE removed_at IS NULL AND until >= ? ORDER BY id", (day,))]


def add(conn: sqlite3.Connection, match: str, priority: int | str, until: str | None = None, push: bool = False,
        note: str = "", source: str = "app") -> dict:
    """Save one rule; returns it. `priority` is 0-10 or high | normal | low; `until` a local date, today + 7 days if empty."""
    terms = [t for t in (clean(x).strip() for x in str(match or "").split(",")) if len(t) >= 2]
    if not terms:
        raise RuleError("say which mail: a sender, an address, a list or words from the subject")
    if isinstance(priority, str) and priority.strip().lower() in LEVELS:
        prio = LEVELS[priority.strip().lower()]
    else:
        try:
            prio = int(priority)
        except (TypeError, ValueError):
            raise RuleError("priority is 0 to 10, or high, normal or low") from None
    if not 0 <= prio <= 10:
        raise RuleError("priority is 0 to 10, or high, normal or low")
    first = today()
    if until:
        try:
            last = dt.date.fromisoformat(str(until))
        except ValueError:
            raise RuleError("until is a date, YYYY-MM-DD") from None
    else:
        last = first + dt.timedelta(days=7)
    if last < first:
        raise RuleError("that day has already passed")
    if (last - first).days > MAX_DAYS:
        raise RuleError("a rule lasts at most a year")
    src = source if source in SOURCES else "app"
    rid = conn.execute("INSERT INTO mail_rules(match, priority, push, until, note, source) VALUES (?,?,?,?,?,?)",
                       (", ".join(terms), prio, 1 if push else 0, last.isoformat(), clean(note or "")[:500] or None, src)).lastrowid
    conn.commit()
    return _row(conn.execute("SELECT * FROM mail_rules WHERE id = ?", (rid,)).fetchone())


def change(conn: sqlite3.Connection, rule_id: int, match: str, priority: int | str, until: str | None = None, push: bool = False,
           note: str = "", source: str = "app") -> dict:
    """Change a live rule (more words, another priority or end): the old one is taken off and stays on record, the new
    one is saved in its place. KeyError when no such live rule; RuleError on a bad change, and then nothing changes."""
    if conn.execute("SELECT 1 FROM mail_rules WHERE id = ? AND removed_at IS NULL", (rule_id,)).fetchone() is None:
        raise KeyError(rule_id)
    new = add(conn, match, priority, until, push, note, source)  # checks first; a bad change leaves the old rule on
    remove(conn, rule_id)
    return new


def remove(conn: sqlite3.Connection, rule_id: int) -> bool:
    """Take a rule off (it stays on record). False when there is no such live rule."""
    n = conn.execute("UPDATE mail_rules SET removed_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ? AND removed_at IS NULL",
                     (rule_id,)).rowcount
    conn.commit()
    return bool(n)


def matches(rule: dict, sender: str, address: str, list_name: str, subject: str) -> bool:
    hay = " \n ".join(x or "" for x in (sender, address, list_name, subject)).lower()
    return any(t.lower() in hay for t in rule["match"].split(", ") if t)


def stamp(conn: sqlite3.Connection, item_ids: list[int], rules: list[dict] | None = None) -> int:
    """After triage: give the messages the rules match the rules' priority (the highest of them), and note the rules and
    whether one asks for a push, for the alert path. A message the Reader could not rate this run (no API credit, say)
    keeps no priority, so it is read again next run, but its push still goes out. Returns how many messages a rule
    touched."""
    rules = active(conn) if rules is None else rules
    if not rules or not item_ids:
        return 0
    n = 0
    q = ",".join("?" * len(item_ids))
    for r in conn.execute(f"SELECT m.item_id, m.from_name, m.from_addr, m.list_id, i.title FROM mail m JOIN items i ON i.id = m.item_id"
                          f" WHERE m.item_id IN ({q})", item_ids).fetchall():
        hit = [x for x in rules if matches(x, r["from_name"], r["from_addr"], r["list_id"], r["title"])]
        if not hit:
            continue
        conn.execute("UPDATE mail SET priority = CASE WHEN priority IS NULL THEN NULL ELSE ? END, rules = ?, rule_push = ? WHERE item_id = ?",
                     (max(x["priority"] for x in hit), json.dumps([x["id"] for x in hit]), 1 if any(x["push"] for x in hit) else 0, r["item_id"]))
        n += 1
    conn.commit()
    return n


def prompt_text(rules: list[dict]) -> str:
    """The live rules as lines for the triage's system prompt (the owner's words, not fetched text)."""
    if not rules:
        return "(none in force)"
    return "\n".join(f"- #{x['id']}: mail whose sender, address, list or subject contains {' or '.join(repr(t) for t in x['match'].split(', '))}"
                     f" → priority {x['priority']}, until {x['until']} inclusive" + (f" (their words: “{x['note']}”)" if x["note"] else "")
                     for x in rules)


