"""The Agent chat's listeners (module standard, Signals; the frame delivers through core/signals.py).

round.update: a construction round started or finished. When it carries a request filed from this chat (source
briefing-chat), a line is said in the latest day's conversation by code, no model call: started, ready to review or
failed, and what it cost (the words are core.signals.round_said; a failure's error text stays on Feedback, Construction).
"""
from __future__ import annotations

import sqlite3

from core.signals import Outcome, Signal, round_said


def round_update(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    out = []
    row = conn.execute("SELECT day FROM briefings ORDER BY day DESC LIMIT 1").fetchone()
    for s in sigs:
        if not any(r.get("source") == "briefing-chat" for r in s.payload.get("requests") or []):
            out.append(Outcome("skipped", "no request from the Agent chat"))
            continue
        if row is None:
            out.append(Outcome("skipped", "no briefing, so no chat to say it in"))
            continue
        line = round_said(s.payload)
        if not line:  # a status this chat has no words for
            out.append(Outcome("skipped", f"nothing to say for {s.payload.get('status')}"))
            continue
        conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')", (row["day"], line))
        conn.commit()
        out.append(Outcome("acted", f"said in the chat of {row['day']}"))
    return out


HANDLERS = {"round.update": round_update}
