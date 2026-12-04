"""The Board's listener (module standard, Signals; the frame delivers through core/signals.py).

round.update: a build round was deployed or failed with a request filed from the Board: a ticket the owner raised for
the next round (the item's `inbox_id`) or a reply they queued on an item (that reply's `inbox_id`). The Board answers in
the item's thread as construction, code-written from the round's numbers only (the builder's error text never goes in,
as with core.signals.round_said), and pushes the answer to the owner's phone. A deployed ticket becomes the owner's move:
check it, then reply or let the role close it. Other statuses and other doors are skipped; an answer already given is
not given twice.
"""
from __future__ import annotations

import sqlite3

from core.signals import Outcome, Signal

from . import board


def _answer(status: str, job: int, req: str) -> str:
    if status == "deployed":
        return f"Built in round #{job} and deployed, so request #{req} is live. Check it, and reply here if it needs more."
    return f"Round #{job} failed on request #{req}; construction has it (Dev, Construction)."


def round_update(conn: sqlite3.Connection, sigs: list[Signal], log=print) -> list[Outcome]:
    from core.notify import push

    out = []
    for s in sigs:
        p, status = s.payload, str(s.payload.get("status") or "")
        if status not in ("deployed", "failed"):
            out.append(Outcome("skipped", f"a round {status or 'update'}: the Board answers once it is deployed or failed"))
            continue
        ids = {str(int(r["id"])) for r in p.get("requests") or [] if r.get("source") == "board" and str(r.get("id", "")).isdigit()}
        if not ids:
            out.append(Outcome("skipped", "no request from the Board"))
            continue
        job, said = int(p.get("job_id") or 0), []
        for it in board.load():
            reqs = [x for x in [it.get("inbox_id"), *(r.get("inbox_id") for r in it["replies"])] if str(x or "") in ids]
            if not reqs:
                continue
            text = _answer(status, job, str(reqs[0]))
            if any(r.get("by") == "construction" and r["text"] == text for r in it["replies"]):
                continue  # answered on an earlier delivery
            board.say(it["id"], "construction", text)
            if status == "deployed" and it.get("by") == "owner":
                board.mark(it["id"], who="owner")
            push.send(conn, f"🛠 {'Live' if status == 'deployed' else 'Round failed'}: {it['title']}", text, url="index.html",
                      tag=f"ticket-{it['id']}", log=log)
            said.append(it["id"])
        out.append(Outcome("acted", f"answered on {', '.join(said)}", {"items": said}) if said
                   else Outcome("skipped", "no open Board item holds these requests"))
    return out


HANDLERS = {"round.update": round_update}
