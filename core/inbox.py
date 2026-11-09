"""Inbox: one table of owner messages, whatever door they came through; conversation log."""
from __future__ import annotations

import json
import sqlite3


def append(conn: sqlite3.Connection, door: str, door_user_id: str, text: str, attachments: list | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO inbox(door, door_user_id, text, attachments) VALUES (?,?,?,?)",
        (door, str(door_user_id), text, json.dumps(attachments or [])),
    )
    conn.execute("INSERT INTO conversation(inbox_id, role, text) VALUES (?, 'owner', ?)", (cur.lastrowid, text))
    conn.commit()
    return cur.lastrowid


def reply(conn: sqlite3.Connection, inbox_id: int | None, text: str, role: str = "resident") -> int:
    cur = conn.execute("INSERT INTO conversation(inbox_id, role, text) VALUES (?,?,?)", (inbox_id, role, text))
    conn.commit()
    return cur.lastrowid


def unhandled(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM inbox WHERE handled_at IS NULL ORDER BY id").fetchall()


def recent(conn: sqlite3.Connection, n: int = 50) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM conversation ORDER BY id DESC LIMIT ?", (n,)).fetchall()
