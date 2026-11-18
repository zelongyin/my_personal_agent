"""Agents' suggestions for the owner: wiki/suggestions.yaml ↔ the Ideas card on Home (apps/board).

Agents append items; the owner answers in the app (yes / no / a line of feedback) and the answer is written back to the
same file, so the agents read it where they wrote. Items needing action today belong on the Board, not here."""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import ROOT, settings
from core.items import clean_lines

from .board import title_of

FILE = ROOT / "wiki" / "suggestions.yaml"
FIELDS = ("id", "title", "text", "who", "since", "note", "status", "reply", "replied")
STATUSES = ("open", "yes", "no")


def load(path: Path | None = None) -> list[dict]:
    path = path or FILE
    if not path.exists():
        return []
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("items") or []
    out = []
    for n, it in enumerate(raw):
        if not isinstance(it, dict) or not str(it.get("text") or "").strip():
            continue
        d = {k: str(it.get(k) or "").strip() for k in FIELDS}
        if isinstance(it.get("status"), bool):  # an unquoted `status: yes` is a YAML boolean
            d["status"] = "yes" if it["status"] else "no"
        d["id"] = d["id"] or f"idea-{n + 1}"
        d["who"] = d["who"] or "agent"
        d["status"] = d["status"] if d["status"] in STATUSES else "open"
        d["title"] = d["title"] or title_of(d["text"])  # Home shows the title; the text opens under it
        out.append(d)
    return out


def _header(path: Path) -> str:
    """Keep the file's own comment header (the lines before `items:`) across writes."""
    if not path.exists():
        return ""
    head = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("items:"):
            break
        head.append(ln)
    return "\n".join(head) + ("\n" if head else "")


def save(items: list[dict], path: Path | None = None) -> None:
    path = path or FILE
    rows = [{k: v for k, v in it.items() if k in FIELDS and (v or k in ("text", "status", "reply"))} for it in items]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(_header(path) + yaml.safe_dump({"items": rows}, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    tmp.replace(path)


def review(sid: str, status: str, reply: str = "", path: Path | None = None, today: str | None = None) -> dict:
    """The owner's answer. status: yes | no | open (reopen). Raises KeyError for an unknown id."""
    path = path or FILE
    if status not in STATUSES:
        raise ValueError(status)
    lock = path.with_suffix(".lock")
    with open(lock, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        items = load(path)
        for it in items:
            if it["id"] == sid:
                it["status"] = status
                it["reply"] = clean_lines(reply)[:2000]
                it["replied"] = (today or dt.date.today().isoformat()) if status != "open" else ""
                save(items, path)
                return it
    raise KeyError(sid)


# ---- what became of each yes (read from the record: the construction inbox and the rounds) ---------------------------

def progress(conn: sqlite3.Connection | None, items: list[dict]) -> list[dict]:
    """Each approved idea with what became of it: its build request in the construction inbox, and the round that took
    it. The card says it by itself ("Built in round #6, deployed on Nov 17"), so it is right after every round without an
    agent editing the file (owner, 2026-11-18: the Ideas card was not updated after round #6). `build.done` marks the
    ones that are finished, which the card folds away."""
    yes = {it["id"] for it in items if it["status"] == "yes"}
    if conn is None or not yes:
        return items
    try:
        rows = conn.execute("SELECT id, attachments, handled_at, job_id FROM inbox WHERE attachments LIKE '%ideas%' ORDER BY id").fetchall()
    except sqlite3.OperationalError:  # a database from before the construction inbox
        return items
    reqs: dict[str, sqlite3.Row] = {}
    for r in rows:
        try:
            att = json.loads(r["attachments"] or "[]")
        except ValueError:
            continue
        for a in att if isinstance(att, list) else []:
            if isinstance(a, dict) and a.get("source") == "ideas" and a.get("idea") in yes:
                reqs[a["idea"]] = r  # the latest request for an idea wins
    return [{**it, "build": _stage(conn, reqs[it["id"]])} if it["id"] in reqs and it["status"] == "yes" else it for it in items]


ROUND_STAGES = {  # a round's status → (stage, words, finished)
    "queued": ("building", "Queued in build round #{n}.", False),
    "running": ("building", "Being built in round #{n}.", False),
    "awaiting_approval": ("ready", "Built in round #{n}; it waits for your Deploy.", False),
    "done": ("nothing", "Round #{n} found nothing to change.", True),  # done with no deploy
    "failed": ("failed", "Round #{n} failed; see Feedback, Construction.", False),
    "discarded": ("discarded", "Round #{n} was discarded.", False),
}


def _stage(conn: sqlite3.Connection, r: sqlite3.Row) -> dict:
    base = {"request": r["id"]}
    if r["job_id"] is None:
        if r["handled_at"]:
            return {**base, "stage": "closed", "done": True, "label": "Closed without a build round: already built, or folded into another request."}
        return {**base, "stage": "waiting", "done": False, "label": f"Request #{r['id']} waits for the next build round."}
    n = int(r["job_id"])
    j = conn.execute("SELECT status, payload FROM jobs WHERE id = ?", (n,)).fetchone()
    if j is None:
        return {**base, "round": n, "stage": "waiting", "done": False, "label": f"Taken by build round #{n}."}
    try:
        p = json.loads(j["payload"] or "{}")
    except ValueError:
        p = {}
    deploy, undo = p.get("deploy") or {}, p.get("undo") or {}
    if j["status"] == "undone":
        return {**base, "round": n, "stage": "undone", "done": False, "label": f"Built in round #{n}, then undone{_on(undo.get('at'))}."}
    if j["status"] == "done" and deploy:
        return {**base, "round": n, "stage": "deployed", "done": True, "at": deploy.get("at"),
                "label": f"Built in round #{n}, deployed{_on(deploy.get('at'))}."}
    stage, words, done = ROUND_STAGES.get(j["status"], (j["status"], "Round #{n}: " + str(j["status"]) + ".", False))
    return {**base, "round": n, "stage": stage, "done": done, "label": words.format(n=n)}


def _on(ts: str | None) -> str:
    """' on Nov 17', the local day of a stored UTC time."""
    try:
        t = dt.datetime.fromisoformat(str(ts or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    return " on " + t.astimezone(ZoneInfo(settings().tz)).strftime("%b %-d")
