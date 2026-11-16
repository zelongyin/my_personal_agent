"""The owner's taste file (profile.md, at the root of the house): read by every piece that judges for the owner.

Two marks are the house's, both written by the taste piece's proposals and kept only after the owner approves one:
`<!-- votes: 12, 15 -->` after a line names the votes it was learned from (the receipt), and `(until 2026-11-23)` at
the start of a line makes it a short-lived state that stops being read after that day. Readers get the file without
receipts and without expired lines; the file itself keeps both until the owner or a later proposal removes them.

Proposed versions live in the frame's `profile_versions`, written only through `propose` and `approve` here.
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from pathlib import Path

from core.config import ROOT

RECEIPT = re.compile(r"\s*<!--\s*votes?:[^>]*-->")
UNTIL = re.compile(r"\(until (\d{4}-\d{2}-\d{2})\)")


def path() -> Path:
    return ROOT / "profile.md"


def readable(text: str, today: dt.date | None = None) -> str:
    """The taste file as readers see it: receipts removed, lines past their (until …) day left out."""
    today = today or dt.date.today()
    out = []
    for line in text.splitlines():
        m = UNTIL.search(line)
        if m and m[1] < today.isoformat():
            continue
        out.append(RECEIPT.sub("", line))
    return "\n".join(out).strip()


def profile_text() -> str:
    return readable(path().read_text(encoding="utf-8"))


def propose(conn: sqlite3.Connection, content: str, note: str) -> int:
    """Keep a proposed revision for the owner to approve or dismiss; nothing is read from it until approved."""
    cur = conn.execute("INSERT INTO profile_versions(content, approved, note) VALUES (?, 0, ?)", (content, note))
    conn.commit()
    return int(cur.lastrowid)


def decide(conn: sqlite3.Connection, version_id: int, approve: bool, file: Path | None = None) -> dict:
    """The owner's tap: approve writes the version to profile.md (the old text is kept as an approved=-2 row, so the
    change can be undone by hand); dismiss marks it -1. Returns the row."""
    r = conn.execute("SELECT * FROM profile_versions WHERE id = ?", (version_id,)).fetchone()
    if r is None or r["approved"] != 0:
        raise ValueError("no proposal waiting with that id")
    if approve:
        f = file or path()
        old = f.read_text(encoding="utf-8") if f.exists() else ""
        conn.execute("INSERT INTO profile_versions(content, approved, note) VALUES (?, -2, ?)",
                     (old, f"profile.md before proposal #{version_id}"))
        f.write_text(r["content"], encoding="utf-8")
    conn.execute("UPDATE profile_versions SET approved = ? WHERE id = ?", (1 if approve else -1, version_id))
    conn.commit()
    return dict(conn.execute("SELECT * FROM profile_versions WHERE id = ?", (version_id,)).fetchone())
