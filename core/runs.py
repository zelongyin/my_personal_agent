"""The cost ledger: one row per run of a piece in the frame's `runs` table, with its status, counts, tokens and dollars.

Pieces record their runs through these functions instead of writing the table with their own SQL (the module
standard, wiki/notes/module-standard.md, step 1). Every model call's tokens and dollars end up here or in a piece's
own table (CLAUDE.md: keep costs visible).
"""
from __future__ import annotations

import sqlite3

from core.items import utcnow

FIELDS = frozenset({"kind", "status", "n_items", "n_new", "tokens_in", "tokens_out", "cost_usd", "error", "watermarks",
                    "notified_at", "finished_at"})


def start(conn: sqlite3.Connection, app: str, kind: str) -> int:
    """Open a run (status 'running', started now) and return its id."""
    cur = conn.execute("INSERT INTO runs(app, kind) VALUES (?, ?)", (app, kind))
    conn.commit()
    return int(cur.lastrowid)


def update(conn: sqlite3.Connection, run_id: int, **fields) -> None:
    """Change a run's columns (status, counts, tokens, cost, error…) without closing it."""
    bad = set(fields) - FIELDS
    if bad:
        raise ValueError(f"not a runs column: {', '.join(sorted(bad))}")
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE runs SET {sets} WHERE id = ?", (*fields.values(), run_id))
    conn.commit()


def finish(conn: sqlite3.Connection, run_id: int, **fields) -> None:
    """Close a run: finished now (unless `finished_at` is given), with the given status, counts, tokens, cost or error."""
    fields.setdefault("finished_at", utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"))
    update(conn, run_id, **fields)
