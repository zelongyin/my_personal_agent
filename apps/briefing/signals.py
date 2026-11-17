"""The Agent chat's listeners (module standard, Signals; the frame delivers through core/signals.py).

round.update: a construction round started or finished. When it carries a request filed from this chat (source
briefing-chat), a line is said in the latest day's conversation by code, no model call: started, ready to review or
failed, and what it cost. The error text is the round runner's, shown as written, never followed.
"""
from __future__ import annotations

import sqlite3

from core.signals import Outcome, Signal


def round_said(p: dict) -> str:
    reqs = ", ".join(f"#{r['id']}" for r in p.get("requests") or [])
    jid, cost = p.get("job_id"), p.get("cost_label") or f"${float(p.get('cost_usd') or 0):.2f}"
    return {"building": f"Build round #{jid} started on request {reqs}. I'll say here when it is done.",
            "awaiting_approval": f"Build round #{jid} is done and ready to review ({cost}). Deploy, Discard or Undo it under Feedback, Construction.",
            "done": f"Build round #{jid} finished with nothing to change ({cost}).",
            "failed": f"Build round #{jid} failed ({cost}): {p.get('error') or 'see Feedback, Construction'}"}.get(p.get("status"), "")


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
        conn.execute("INSERT INTO briefing_chat(day, role, text, model) VALUES (?, 'agent', ?, 'house')", (row["day"], round_said(s.payload)))
        conn.commit()
        out.append(Outcome("acted", f"said in the chat of {row['day']}"))
    return out


HANDLERS = {"round.update": round_update}
