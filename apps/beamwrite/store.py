"""The beam-write log, table `beam_writes` (this piece owns it): one row per write, its fields as JSON. The owner's
entries are origin `owner`; the 104 writes brought in from the lab's sheet are origin `sheet` (rule 8). Deleting
sets `deleted_at`, so nothing the owner typed is lost."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3

from . import fields as F


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def row(r) -> dict:
    f = json.loads(r["fields"] or "{}")
    return {"id": r["id"], "origin": r["origin"], "day": r["day"], "fields": f, "copied_from": r["copied_from"],
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


def listing(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM beam_writes WHERE deleted_at IS NULL ORDER BY day DESC, id DESC").fetchall()
    out = []
    for r in rows:
        f = json.loads(r["fields"] or "{}")
        out.append({"id": r["id"], "day": r["day"], "origin": r["origin"], "pattern": f.get("pattern", ""),
                    "people": f.get("people", ""), "ebpg": f.get("ebpg", ""), "holder": f.get("holder", ""),
                    "quadrant": f.get("quadrant", "")})
    return out


def get(conn: sqlite3.Connection, wid: int) -> dict | None:
    r = conn.execute("SELECT * FROM beam_writes WHERE id = ? AND deleted_at IS NULL", (wid,)).fetchone()
    return row(r) if r else None


def one(conn: sqlite3.Connection, wid: int) -> dict | None:
    """A write with its sums, and the mark hints from the write it was copied from."""
    w = get(conn, wid)
    if not w:
        return None
    src = get(conn, w["copied_from"]) if w["copied_from"] else None
    return {**w, "calc": F.calc(w["fields"]), "hints": F.hints(src["fields"]) if src else {},
            "copied_label": (src["fields"].get("pattern", "") + " · " + src["day"]) if src else ""}


def last_id(conn: sqlite3.Connection) -> int | None:
    r = conn.execute("SELECT id FROM beam_writes WHERE deleted_at IS NULL ORDER BY day DESC, id DESC LIMIT 1").fetchone()
    return r["id"] if r else None


def create(conn: sqlite3.Connection, today: str, copy_from: int | None = None) -> int:
    f = {"date": today}
    if copy_from is not None:
        src = get(conn, copy_from)
        if not src:
            raise LookupError("no such write to copy")
        f.update({k: v for k, v in src["fields"].items() if k not in F.NOT_COPIED and k in F.FIELDS and v})
    cur = conn.execute("INSERT INTO beam_writes(origin, day, fields, copied_from) VALUES ('owner', ?, ?, ?)",
                       (today, json.dumps(f, ensure_ascii=False), copy_from))
    conn.commit()
    return int(cur.lastrowid)


def patch(conn: sqlite3.Connection, wid: int, changes: dict) -> dict:
    w = get(conn, wid)
    if not w:
        raise LookupError("no such write")
    f = dict(w["fields"])
    for k, v in changes.items():
        v = F.clean(k, v)
        if v:
            f[k] = v
        else:
            f.pop(k, None)
    conn.execute("UPDATE beam_writes SET fields = ?, day = ?, updated_at = ? WHERE id = ?",
                 (json.dumps(f, ensure_ascii=False), f.get("date") or w["day"], _now(), wid))
    conn.commit()
    return one(conn, wid)


def delete(conn: sqlite3.Connection, wid: int, undo: bool = False) -> None:
    n = conn.execute("UPDATE beam_writes SET deleted_at = ? WHERE id = ?", (None if undo else _now(), wid)).rowcount
    conn.commit()
    if not n:
        raise LookupError("no such write")


def insert_sheet(conn: sqlite3.Connection, key: str, day: str, f: dict) -> bool:
    """One write from the sheet, once: True when it was new."""
    cur = conn.execute("INSERT OR IGNORE INTO beam_writes(source_key, origin, day, fields) VALUES (?, 'sheet', ?, ?)",
                       (key, day, json.dumps(f, ensure_ascii=False)))
    return cur.rowcount == 1
