"""Receipts for the owner's feedback (the frame's shared ledger, like the cost ledger in `runs`).

A piece that reads the owner's feedback into a prompt or a round says so here: `used(conn, "mail triage", "vote", ids)`.
The feedback piece (apps/feedback) reads the receipts to show the owner where each vote, note or rating went. The frame
names no piece: the reader is the caller's own words.

Kinds and their refs: vote = feedback.id, note = notes.id, done = mail.item_id (a Done mark), event = event_feedback
google_id, rating = active_ratings.id, request = inbox.id.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterable

KINDS = ("vote", "note", "done", "event", "rating", "request")


def used(conn: sqlite3.Connection | None, reader: str, kind: str, refs: Iterable, now: str | None = None) -> int:
    """Record that `reader` used these pieces of feedback now. Never fails the caller, and never commits a transaction
    the caller has open (the receipts ride along with it); otherwise writes and commits at once, so no lock is held."""
    if conn is None or kind not in KINDS:
        return 0
    refs = [str(r) for r in refs if r is not None and str(r) != ""]
    if not refs or not reader:
        return 0
    sql = ("INSERT INTO feedback_uses(reader, kind, ref" + (", first_at, last_at" if now else "") + ") VALUES (?, ?, ?"
           + (", ?, ?" if now else "") + ") ON CONFLICT(reader, kind, ref) DO UPDATE SET last_at = excluded.last_at, uses = uses + 1")
    was_open = conn.in_transaction
    try:
        conn.executemany(sql, [(reader[:80], kind, r, *((now, now) if now else ())) for r in refs])
        if not was_open:
            conn.commit()
    except sqlite3.Error:  # a database from before the ledger, or locked: a receipt is never worth a failed run
        return 0
    return len(refs)
