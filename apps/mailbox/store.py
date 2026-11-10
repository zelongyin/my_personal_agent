"""Store fetched mail: an items row (app='mailbox', searchable) plus the mail row with body and triage."""
from __future__ import annotations

import json
import sqlite3

from core.items import Item, iso, utcnow

from .imap import Mail
from .text import snippet

APP = "mailbox"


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
        conn.execute("UPDATE mail SET priority=?, kind=?, summary=?, needs_reply=? WHERE item_id=?",
                     (t.priority, t.kind, t.summary, 1 if t.needs_reply else 0, int(t.id)))
        conn.execute("INSERT OR IGNORE INTO scores(item_id, run_id, score, reason, tags, forced, model, prompt_version)"
                     " VALUES (?,?,?,?,?,0,?,?)", (int(t.id), run_id, t.priority, t.summary, json.dumps([t.kind]), model, prompt_version))
    conn.commit()


def set_status(conn: sqlite3.Connection, item_id: int, done: bool) -> dict:
    conn.execute("UPDATE mail SET status=?, done_at=? WHERE item_id=?",
                 ("done" if done else "open", iso(utcnow()) if done else None, item_id))
    conn.commit()
    r = conn.execute("SELECT status, done_at FROM mail WHERE item_id=?", (item_id,)).fetchone()
    return dict(r) if r else {}


def listing(conn: sqlite3.Connection, limit_done: int = 60) -> list[dict]:
    rows = conn.execute(
        "SELECT m.*, i.title, i.url, i.published_at, i.abstract,"
        " (SELECT verdict FROM feedback f WHERE f.item_id = m.item_id) AS verdict"
        " FROM mail m JOIN items i ON i.id = m.item_id ORDER BY i.published_at DESC").fetchall()
    out, n_done = [], 0
    for r in rows:
        d = dict(r)
        d["labels"] = json.loads(d.get("labels") or "[]")
        d["to_addrs"] = json.loads(d.get("to_addrs") or "[]")
        d.pop("body_html", None)
        if d["status"] == "done":
            n_done += 1
            if n_done > limit_done:
                continue
        out.append(d)
    return out
