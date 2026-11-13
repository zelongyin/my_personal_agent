"""Store fetched mail: an items row (app='mailbox', searchable) plus the mail row with body and triage."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3

from core.items import Item, iso, utcnow

from .imap import Mail
from .text import snippet

APP = "mailbox"
_PREFIX = re.compile(r"^((re|fwd?|aw|wg)\s*:\s*)+", re.I)


def dupe_key(from_addr: str | None, title: str | None) -> tuple[str, str]:
    """Messages from the same address with the same subject (ignoring Re:/Fwd: and spacing) are copies of one another,
    e.g. Google's four identical "Security alert" mails for one sign-in."""
    subject = _PREFIX.sub("", " ".join((title or "").split())).strip().lower()
    return ((from_addr or "").lower(), subject)


COPY_WINDOW_HOURS = 48  # a weekly newsletter with a constant subject must not fold across weeks


def _ts(s: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None
    except ValueError:
        return None


def _near(a: str | None, b: str | None) -> bool:
    ta, tb = _ts(a), _ts(b)
    return ta is None or tb is None or abs(ta - tb) <= dt.timedelta(hours=COPY_WINDOW_HOURS)


def collapse(rows: list[dict]) -> list[dict]:
    """Fold copies (same `dupe_key`, same status, sent within `COPY_WINDOW_HOURS` of each other) into the first row seen,
    which gains `copies` (total count) and `copy_ids` (the item ids folded in). Rows are expected newest first."""
    first: dict[tuple, dict] = {}
    out: list[dict] = []
    for r in rows:
        k = (*dupe_key(r.get("from_addr"), r.get("title")), r.get("status"))
        if k[1] and k in first and _near(first[k].get("published_at"), r.get("published_at")):
            first[k]["copies"] += 1
            first[k]["copy_ids"].append(r["item_id"])
            continue
        r.setdefault("copies", 1)
        r.setdefault("copy_ids", [])
        first[k] = r
        out.append(r)
    return out


def last_uid(conn: sqlite3.Connection, account: str, folder: str, uidvalidity: int | None = None) -> int | None:
    if uidvalidity is None:
        r = conn.execute("SELECT MAX(uid) AS u FROM mail WHERE account=? AND folder=?", (account, folder)).fetchone()
    else:
        r = conn.execute("SELECT MAX(uid) AS u FROM mail WHERE account=? AND folder=? AND uidvalidity=?", (account, folder, uidvalidity)).fetchone()
    return r["u"] if r and r["u"] is not None else None


def save(conn: sqlite3.Connection, account: str, folder: str, mails: list[Mail]) -> list[int]:
    """Insert new messages; returns the new item ids. Duplicates (same Message-ID or uid) are skipped."""
    new_ids: list[int] = []
    for m in mails:
        if conn.execute("SELECT 1 FROM mail WHERE account=? AND folder=? AND uidvalidity=? AND uid=?",
                        (account, folder, m.uidvalidity, m.uid)).fetchone():
            continue
        it = Item(app=APP, source="gmail", external_id=m.external_id, url=m.gmail_url, title=m.subject,
                  abstract=snippet(m.text, 1500), authors=[m.from_name or m.from_addr], published_at=m.date,
                  raw=None, extra={"from": m.from_addr, "from_name": m.from_name, "list": m.list_name, "labels": m.labels,
                                   "thread": m.thread_id, "account": account})
        row = conn.execute("SELECT id FROM items WHERE app=? AND source=? AND external_id=?", (APP, "gmail", it.external_id)).fetchone()
        if row:
            continue
        cur = conn.execute(
            "INSERT INTO items(app, source, external_id, url, title, abstract, authors, published_at, content_hash, raw)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (it.app, it.source, it.external_id, it.url, it.title, it.abstract, json.dumps(it.authors, ensure_ascii=False),
             iso(it.published_at), f"mail:{m.uidvalidity}:{m.uid}", json.dumps({"raw": None, "extra": it.extra}, ensure_ascii=False, default=str)))
        item_id = cur.lastrowid
        conn.execute(
            "INSERT INTO mail(item_id, account, folder, uidvalidity, uid, thread_id, message_id, from_addr, from_name, to_addrs,"
            " list_id, labels, body_text, body_html) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (item_id, account, folder, m.uidvalidity, m.uid, m.thread_id, m.message_id, m.from_addr, m.from_name,
             json.dumps(m.to), m.list_id, json.dumps(m.labels, ensure_ascii=False), m.text[:60000], m.html[:400000] if m.html else None))
        new_ids.append(item_id)
    conn.commit()
    return new_ids


def untriaged_ids(conn: sqlite3.Connection, limit: int = 300) -> list[int]:
    return [r["item_id"] for r in conn.execute("SELECT item_id FROM mail WHERE priority IS NULL ORDER BY item_id LIMIT ?", (limit,))]


def apply_triage(conn: sqlite3.Connection, run_id: int, rows, model: str, prompt_version: str) -> None:
    for t in rows:
        conn.execute("UPDATE mail SET priority=?, kind=?, summary=?, needs_reply=?, event=? WHERE item_id=?",
                     (t.priority, t.kind, t.summary, 1 if t.needs_reply else 0,
                      json.dumps(t.event.model_dump(), ensure_ascii=False) if getattr(t, "event", None) else None, int(t.id)))
        conn.execute("INSERT OR IGNORE INTO scores(item_id, run_id, score, reason, tags, forced, model, prompt_version)"
                     " VALUES (?,?,?,?,?,0,?,?)", (int(t.id), run_id, t.priority, t.summary, json.dumps([t.kind]), model, prompt_version))
    conn.commit()


def copies_of(conn: sqlite3.Connection, item_id: int) -> list[int]:
    """Item ids of the other messages shown folded into this one (same sender, subject and status)."""
    me = conn.execute("SELECT m.account, m.from_addr, m.status, i.title, i.published_at FROM mail m JOIN items i ON i.id=m.item_id"
                      " WHERE m.item_id=?", (item_id,)).fetchone()
    if not me:
        return []
    key = dupe_key(me["from_addr"], me["title"])
    if not key[1]:
        return []
    rows = conn.execute("SELECT m.item_id, i.title, i.published_at FROM mail m JOIN items i ON i.id=m.item_id"
                        " WHERE m.account=? AND lower(m.from_addr)=? AND m.status=? AND m.item_id<>?",
                        (me["account"], key[0], me["status"], item_id)).fetchall()
    return [r["item_id"] for r in rows if dupe_key(key[0], r["title"]) == key and _near(me["published_at"], r["published_at"])]


def set_status(conn: sqlite3.Connection, item_id: int, done: bool, with_copies: bool = True) -> dict:
    """Mark a message done (or reopen it). Copies shown folded into it on the page move with it."""
    ids = [item_id, *(copies_of(conn, item_id) if with_copies else [])]
    conn.execute(f"UPDATE mail SET status=?, done_at=? WHERE item_id IN ({','.join('?' * len(ids))})",
                 ("done" if done else "open", iso(utcnow()) if done else None, *ids))
    conn.commit()
    r = conn.execute("SELECT status, done_at FROM mail WHERE item_id=?", (item_id,)).fetchone()
    return dict(r) if r else {}


def on_calendar(conn: sqlite3.Connection) -> set[int]:
    """Messages whose event is on a calendar: written to it by the house, or found there already."""
    return {r[0] for r in conn.execute("SELECT item_id FROM mail_events WHERE google_id <> '' OR note LIKE 'already%'")}


def mark_on_calendar(conn: sqlite3.Connection, rows: list[dict]) -> list[dict]:
    """Set `on_cal` on each listed row (a folded copy counts for the row it was folded into)."""
    ids = on_calendar(conn)
    for r in rows:
        r["on_cal"] = r["item_id"] in ids or any(i in ids for i in r.get("copy_ids") or [])
    return rows


def listing(conn: sqlite3.Connection, limit_done: int = 60) -> list[dict]:
    """Newest first; copies of one message (see `dupe_key`) folded into one row with `copies`."""
    rows = conn.execute(
        "SELECT m.*, i.title, i.url, i.published_at, i.abstract,"
        " (SELECT verdict FROM feedback f WHERE f.item_id = m.item_id) AS verdict"
        " FROM mail m JOIN items i ON i.id = m.item_id ORDER BY i.published_at DESC, m.item_id DESC").fetchall()
    out, n_done = [], 0
    for r in collapse([dict(r) for r in rows]):
        r["labels"] = json.loads(r.get("labels") or "[]")
        r["to_addrs"] = json.loads(r.get("to_addrs") or "[]")
        r.pop("body_html", None)
        if r["status"] == "done":
            n_done += 1
            if n_done > limit_done:
                continue
        out.append(r)
    return out
