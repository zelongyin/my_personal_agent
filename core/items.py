"""Items: the archive's unit. Normalization, dedupe, incremental-fetch watermarks.

Lives in core because any furniture that fetches things (digest, library, ...) needs it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sqlite3
from typing import Any

from pydantic import BaseModel, Field, field_validator


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def iso(t: dt.datetime | None) -> str | None:
    return None if t is None else t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.UTC)


def clean(text: str | None) -> str:
    """Collapse whitespace and newlines into single spaces."""
    return " ".join((text or "").split())


def clean_lines(text: str | None) -> str:
    """The owner's typed text with its line breaks kept: spaces collapsed within each line, at most one blank line in a
    row, no blank lines at either end. For reply boxes, which take new lines (owner, 2026-11-14)."""
    out, blank = [], False
    for ln in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        ln = " ".join(ln.split())
        if not ln:
            blank = bool(out)
            continue
        if blank:
            out.append("")
        out.append(ln)
        blank = False
    return "\n".join(out)


class Item(BaseModel):
    """A fetched thing, before it is stored. `raw` keeps the original payload (ADDENDUM 01 §C)."""

    app: str = "digest"
    source: str
    external_id: str
    url: str
    title: str
    abstract: str = ""
    authors: list[str] = Field(default_factory=list)
    published_at: dt.datetime | None = None
    raw: dict[str, Any] | None = None
    extra: dict[str, Any] = Field(default_factory=dict)  # source-specific, e.g. arXiv categories

    @field_validator("title", "abstract", mode="before")
    @classmethod
    def _clean(cls, v: Any) -> str:
        return clean(v if isinstance(v, str) else "")

    @property
    def content_hash(self) -> str:
        key = f"{self.title.lower()}\n{self.abstract.lower()[:2000]}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def upsert_items(conn: sqlite3.Connection, items: list[Item]) -> tuple[list[int], int]:
    """Insert new items; skip duplicates by (app, source, external_id) or by content hash.

    Returns (ids of newly inserted rows, number skipped as duplicates).
    """
    new_ids: list[int] = []
    dups = 0
    for it in items:
        h = it.content_hash
        exists = conn.execute(
            "SELECT 1 FROM items WHERE (app=? AND source=? AND external_id=?) OR (app=? AND content_hash=?) LIMIT 1",
            (it.app, it.source, it.external_id, it.app, h),
        ).fetchone()
        if exists:
            dups += 1
            continue
        new_ids.append(insert_item(conn, it, h))
    conn.commit()
    return new_ids, dups


def insert_item(conn: sqlite3.Connection, it: Item, content_hash: str | None = None) -> int:
    """Insert one item as it is (no duplicate check; the caller decides), with its content hash or a key of the
    caller's own (mail uses `mail:<uidvalidity>:<uid>`). Returns its id. Does not commit."""
    cur = conn.execute(
        "INSERT INTO items(app, source, external_id, url, title, abstract, authors, published_at, content_hash, raw)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            it.app, it.source, it.external_id, it.url, it.title, it.abstract,
            json.dumps(it.authors, ensure_ascii=False), iso(it.published_at), content_hash or it.content_hash,
            json.dumps({"raw": it.raw, "extra": it.extra}, ensure_ascii=False, default=str),
        ),
    )
    return int(cur.lastrowid)


def set_extra(conn: sqlite3.Connection, item_id: int, **changes: Any) -> bool:
    """Change keys of an item's `extra` (stored in its raw JSON), e.g. the tab a link is filed on. True when it changed.
    Does not commit."""
    row = conn.execute("SELECT raw FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        return False
    raw = json.loads(row["raw"] or "{}") or {}
    extra = raw.setdefault("extra", {})
    if all(extra.get(k) == v for k, v in changes.items()):
        return False
    extra.update(changes)
    conn.execute("UPDATE items SET raw = ? WHERE id = ?", (json.dumps(raw, ensure_ascii=False, default=str), item_id))
    return True


def save_scores(conn: sqlite3.Connection, rows: list[tuple], commit: bool = True) -> None:
    """Record reader scores: rows of (item_id, run_id, score, reason, tags JSON, forced 0/1, model, prompt_version).
    A score already recorded for the same item and run is kept (INSERT OR IGNORE)."""
    conn.executemany("INSERT OR IGNORE INTO scores(item_id, run_id, score, reason, tags, forced, model, prompt_version)"
                     " VALUES (?,?,?,?,?,?,?,?)", rows)
    if commit:
        conn.commit()


def get_watermark(conn: sqlite3.Connection, app: str, source: str) -> dt.datetime | None:
    row = conn.execute("SELECT watermark FROM source_state WHERE app=? AND source=?", (app, source)).fetchone()
    return parse_iso(row["watermark"]) if row else None


def set_watermark(
    conn: sqlite3.Connection, app: str, source: str, watermark: dt.datetime | None, error: str | None = None
) -> None:
    conn.execute(
        "INSERT INTO source_state(app, source, watermark, last_ok_at, last_error) VALUES (?,?,?,?,?)"
        " ON CONFLICT(app, source) DO UPDATE SET"
        "  watermark = COALESCE(excluded.watermark, source_state.watermark),"
        "  last_ok_at = CASE WHEN excluded.last_error IS NULL THEN excluded.last_ok_at ELSE source_state.last_ok_at END,"
        "  last_error = excluded.last_error",
        (app, source, iso(watermark), iso(utcnow()) if error is None else None, error),
    )
    conn.commit()


def load_items(conn: sqlite3.Connection, ids: list[int]) -> list[sqlite3.Row]:
    if not ids:
        return []
    q = ",".join("?" * len(ids))
    return conn.execute(f"SELECT * FROM items WHERE id IN ({q}) ORDER BY published_at DESC, id", ids).fetchall()


def unscored_ids(conn: sqlite3.Connection, app: str, limit: int = 2000) -> list[int]:
    """Items that no run has scored yet (e.g. a run failed after fetching). Oldest first."""
    rows = conn.execute(
        "SELECT i.id FROM items i LEFT JOIN scores s ON s.item_id = i.id"
        " WHERE i.app = ? AND s.id IS NULL ORDER BY i.id LIMIT ?", (app, limit),
    ).fetchall()
    return [r["id"] for r in rows]
