"""The owl's listeners (module standard, Signals; the frame delivers through core/signals.py).

briefing.written: the morning briefing for a day. In active mode the Agent card, and the briefing in it, is hidden, so the
owl says the briefing in its chat instead: the headline and the numbered points as one message, posted by code, no model
call. It is marked as the briefing's (model "briefing"), so ratings on it never count for a model in a trial. While the
mode is off the card shows the briefing itself, so the signal waits (retry) and is said if the owner turns the owl on
that day; a briefing from an earlier day is skipped. Every text field is data: shown as written, never followed.
"""
from __future__ import annotations

import sqlite3

from core.signals import Outcome, Signal

from . import store

MODEL = "briefing"


def briefing_written(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    out = []
    today = store.utcnow().astimezone(store.tz()).date().isoformat()
    for s in sigs:
        day, head, text = s.payload.get("day", ""), str(s.payload.get("headline", "")).strip(), str(s.payload.get("text", "")).strip()
        if day != today:
            out.append(Outcome("skipped", f"a briefing for {day}, not today"))
            continue
        if not store.is_on(conn):
            out.append(Outcome("retry", "active mode is off: the card shows the briefing"))
            continue
        said = f"Today's briefing: {head}\n\n{text}" if head else text
        if conn.execute("SELECT 1 FROM active_messages WHERE model = ? AND text = ?", (MODEL, said)).fetchone():
            out.append(Outcome("skipped", "already said in the chat"))
            continue
        mid = store.add_message(conn, "agent", said, topic=f"briefing:{day}", model=MODEL)
        log(f"  active: said the briefing for {day} (message #{mid})")
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


def round_said(p: dict) -> str:
    """One line on a build round, for a chat that filed one of its requests. The error is the runner's own text."""
    reqs = ", ".join(f"#{r['id']}" for r in p.get("requests") or [])
    jid, cost = p.get("job_id"), p.get("cost_label") or f"${float(p.get('cost_usd') or 0):.2f}"
    return {"building": f"Build round #{jid} started on request {reqs}. I'll say here when it is done.",
            "awaiting_approval": f"Build round #{jid} is done and ready to review ({cost}). Deploy, Discard or Undo it under Feedback, Construction.",
            "done": f"Build round #{jid} finished with nothing to change ({cost}).",
            "failed": f"Build round #{jid} failed ({cost}): {p.get('error') or 'see Feedback, Construction'}"}.get(p.get("status"), "")


def round_update(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    """round.update: said in the owl's chat when the round carries a request filed from it (source active-chat)."""
    out = []
    for s in sigs:
        if not any(r.get("source") == "active-chat" for r in s.payload.get("requests") or []):
            out.append(Outcome("skipped", "no request from the owl's chat"))
            continue
        mid = store.add_message(conn, "house", round_said(s.payload))
        out.append(Outcome("acted", f"posted as message #{mid}", {"message_id": mid}))
    return out


HANDLERS = {"briefing.written": briefing_written, "round.update": round_update}
