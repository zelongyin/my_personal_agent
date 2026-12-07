"""Thin SQLite layer: open the DB, apply schema.sql, small query helpers.

Usage: python -m core.db init | report
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from core.config import settings

SCHEMA = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open the database (default: settings.paths.db), creating it if needed."""
    db_path = Path(path or settings().paths.db)
    if str(db_path) != ":memory:":
        db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, detect_types=0, check_same_thread=False)  # one connection per request/run
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Columns added after a table first shipped: (table, column, DDL). schema.sql also lists them for fresh DBs.
MIGRATIONS = [
    ("runs", "notified_at", "TEXT"),
    ("briefings", "data", "TEXT"),
    ("briefing_chat", "archived_at", "TEXT"),
    ("briefing_chat", "image", "TEXT"),
    ("event_writes", "source", "TEXT"),
    ("events", "priority", "INTEGER"),
    ("events", "reason", "TEXT"),
    ("mail", "event", "TEXT"),  # the triage's event proposal (JSON), see apps/mailbox/triage.py MailEvent
    ("active_calls", "said", "TEXT"),  # apps/active compare trial (2026-11-14): what each model wrote
    ("active_calls", "pair_id", "INTEGER"),
    ("active_calls", "prompt", "TEXT"),
    ("active_memory", "kind", "TEXT NOT NULL DEFAULT 'rule'"),  # apps/active memory doc, versioned (2026-11-14)
    ("active_memory", "name", "TEXT"),
    ("active_memory", "run_id", "INTEGER"),
    ("active_memory", "retired_by", "INTEGER"),
    ("active_messages", "drafts", "TEXT"),  # drafts waiting for the owner's tap, redrawn until answered (2026-11-16)
    ("active_messages", "route", "TEXT"),  # why this model answered (apps/active/route.py, 2026-11-25)
    ("active_messages", "headline", "TEXT"),  # the Home feed (2026-12-04): a post's headline, picture, asks and push
    ("active_messages", "pic", "TEXT"),
    ("active_messages", "asks", "TEXT"),
    ("active_messages", "pushed_at", "TEXT"),
    ("active_messages", "parent_id", "INTEGER"),  # a comment in a post's thread
    ("active_messages", "done_at", "TEXT"),  # the owner's Done on a post: folded away, with Undo (2026-12-04)
    ("active_messages", "via", "TEXT"),  # 'public': the owner wrote it through the public entrance (2026-12-07)
    ("active_calls", "answer", "TEXT"),  # apps/active traces (2026-11-14): the whole answer and a summary of the reasoning
    ("active_calls", "thought", "TEXT"),
    ("mail", "rules", "TEXT"),  # apps/mailbox/rules.py (2026-11-15): the owner's rules this message matched (JSON ids)
    ("mail", "rule_push", "INTEGER NOT NULL DEFAULT 0"),  # 1 when one of them asks for a push
]


def init(conn: sqlite3.Connection) -> None:
    """Apply schema.sql (idempotent), add any missing columns, record the schema version."""
    conn.executescript(SCHEMA.read_text())
    for table, col, ddl in MIGRATIONS:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    row = conn.execute("SELECT MAX(version) AS v FROM schema_version").fetchone()
    if row["v"] is None or row["v"] < SCHEMA_VERSION:
        conn.execute("INSERT INTO schema_version(version) VALUES (?)", (SCHEMA_VERSION,))
    conn.commit()


def kv_get(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    r = conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return r["value"] if r else default


def kv_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO kv(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value,"
                 " updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')", (key, value))
    conn.commit()


def report(conn: sqlite3.Connection, n: int = 7) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, app, kind, started_at, status, n_items, n_new, tokens_in, tokens_out, cost_usd, error "
        "FROM runs ORDER BY started_at DESC LIMIT ?",
        (n,),
    ).fetchall()


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "init"
    conn = connect()
    if cmd == "init":
        init(conn)
        print(f"db ready: {settings().paths.db}")
    elif cmd == "report":
        rows = report(conn)
        if not rows:
            print("no runs yet")
        for r in rows:
            print(
                f"{r['started_at'][:16]}  {r['app']:<8} {r['kind']:<6} {r['status']:<8} "
                f"items={r['n_items']:<5} new={r['n_new']:<5} tok={r['tokens_in']}/{r['tokens_out']} "
                f"${r['cost_usd']:.3f} {r['error'] or ''}"
            )
    else:
        print(f"unknown command {cmd!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
