"""Signals: how one piece starts another without calling its code (wiki/notes/module-standard.md, Signals).

A signal is a row in the frame's `signals` table: a kind, a payload, the sender, where its content came from (origin),
the record it came from, a key and a hop count. The kinds and their payload shapes live here, in the frame, so both
sides agree on the shape without importing each other.

Delivery: the sender calls `deliver(conn)` once its run has committed, and every receiver calls `deliver(conn, to=...)`
when its own run starts, so a missed delivery waits for the receiver's next run and nothing is lost. A piece listens by
declaring the kind under `listens:` in its module file and handling it in `apps/<piece>/signals.py`, a dict `HANDLERS`
from kind to a function that takes `(conn, [Signal], log=)` and returns one `Outcome` per signal. The frame finds listeners
by their folders and names none of them.

The receiver decides: it checks the payload again (the frame validates it against the kind's shape first), treats
every text field as data, applies its own rules and the frame writes the outcome on the signal, in `signal_outcomes`.
A handler that cannot act now (the calendar is missing, the network is down) returns `Outcome("retry")`: nothing is
written and the signal waits for the next delivery.

Limits per arrow (kind -> listener): a signal sent while handling another is one hop more and the frame drops anything
past MAX_HOPS; a daily cap (`daily_cap` in the listener's `listens:` spec, DEFAULT_DAILY_CAP otherwise; signals over it
wait for tomorrow); a key, so the same signal sent twice is one row and a retry never acts twice; and an off switch
(kv `signals.off.<kind>.<piece>`, Settings, Signals), under which the arrow's signals wait unhandled until it is on.
"""
from __future__ import annotations

import datetime as dt
import importlib
import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from core.config import ROOT

MAX_HOPS = 3
DEFAULT_DAILY_CAP = 50
ORIGINS = ("owner", "house", "outside")  # most trusted first: a signal takes the least trusted of what went into it
DONE = ("acted", "skipped", "refused", "dropped", "invalid")  # final outcomes; "retry" is not stored


# ---- the shared dictionary of kinds --------------------------------------------------------------------------------

class EventFound(BaseModel):
    """A dated event found in the sender's record (mail: one per message), for the calendar to weigh."""
    title: str = Field(min_length=1, max_length=200)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    end: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    location: str = Field(default="", max_length=300)
    description: str = Field(default="", max_length=1000)
    calendar: str = Field(default="", max_length=100)  # the sender's wish; the calendar keeps to its own contained one


class EventWritten(BaseModel):
    """The calendar put an event on its contained calendar by itself (added, or moved by a newer mail), so a piece that
    talks to the owner can tell them (owner, 2026-12-12). Title and place may quote outside text (a mail's)."""
    action: str = Field(pattern=r"^(added|moved)$")
    title: str = Field(min_length=1, max_length=200)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    end: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    location: str = Field(default="", max_length=300)
    calendar: str = Field(default="", max_length=100)
    google_id: str = Field(default="", max_length=200)


class Link(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(default="", max_length=500)
    abstract: str = Field(default="", max_length=2000)


class LinksFound(BaseModel):
    """Article links found in the sender's record (a newsletter), for the reading tabs."""
    feed: str = Field(default="", max_length=200)
    kind: str = Field(default="news", pattern=r"^(news|markets|research)$")
    published_at: str = Field(default="", max_length=40)
    mail_item_id: int | None = None
    links: list[Link] = Field(default_factory=list, max_length=100)


class PageWritten(BaseModel):
    """A page of owner-facing writing was written (the diary's entry) and the pages that show it should be rebuilt."""
    path: str = Field(min_length=1, max_length=300)
    day: str = Field(default="", max_length=10)
    site: str = Field(default="", max_length=500)  # a test or dry run builds into this folder instead of the live site


class BriefingWritten(BaseModel):
    """The morning briefing for a day was written. A piece that holds a chat may say it there (the owl, in active mode,
    where the briefing card is hidden). The text was written by a model from the day's material, outside content included."""
    day: str = Field(min_length=10, max_length=10)
    headline: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=4000)


class RoundRequest(BaseModel):
    id: int
    source: str = Field(default="", max_length=40)  # the door it came through (briefing-chat, active-chat, feedback-tab, …)


class RoundUpdate(BaseModel):
    """A construction round started building or finished. A piece that holds a chat may say so to the owner where the
    request was filed. Written by the round runner; the error text may quote the builder's output."""
    job_id: int
    status: str = Field(pattern=r"^(building|awaiting_approval|done|failed|deployed)$")  # deployed: the owner tapped Deploy
    cost_usd: float = 0.0
    cost_label: str = Field(default="", max_length=120)
    error: str = Field(default="", max_length=300)
    requests: list[RoundRequest] = Field(default_factory=list, max_length=50)


class PushSent(BaseModel):
    """A push notification went to the owner's phone (core/notify/push.py). A piece that holds a chat may keep a copy
    there, so the chat is a full record of what was pushed. Title and body may quote outside text (a mail's sender and
    subject), so the origin is outside and a chat shows them as data."""
    log_id: int = 0
    title: str = Field(default="", max_length=300)
    body: str = Field(default="", max_length=1000)
    url: str = Field(default="", max_length=300)
    tag: str = Field(default="", max_length=120)
    delivered: int = 0
    failed: int = 0


KINDS: dict[str, type[BaseModel]] = {
    "event.found": EventFound,
    "event.written": EventWritten,
    "links.found": LinksFound,
    "page.written": PageWritten,
    "briefing.written": BriefingWritten,
    "round.update": RoundUpdate,
    "push.sent": PushSent,
}
def round_said(p: dict) -> str:
    """The one line a chat says about a round (both chats use it). Code-written, from the runner's numbers only: a
    failed round's error text may quote the builder's output, so it stays on Feedback, Construction and never enters a
    chat, whose lines reach a model that holds tools (architect's review of round #6, 2026-11-17)."""
    reqs = ", ".join(f"#{int(r['id'])}" for r in p.get("requests") or [] if str(r.get("id", "")).isdigit())
    jid, cost = int(p.get("job_id") or 0), p.get("cost_label") or f"${float(p.get('cost_usd') or 0):.2f}"
    return {"building": f"Build round #{jid} started on request {reqs}. I'll say here when it is done.",
            "awaiting_approval": f"Build round #{jid} is done and ready to review ({cost}). Deploy, Discard or Undo it under Feedback, Construction.",
            "done": f"Build round #{jid} finished with nothing to change ({cost}).",
            "failed": f"Build round #{jid} failed; see Feedback, Construction.",
            "deployed": f"Build round #{jid} is deployed, so request {reqs} is live."}.get(p.get("status"), "")


# Kinds the frame itself sends, not a piece: the construction round runner (core/jobs/kinds/repo_change) says when a
# round starts and ends. core/furniture.py counts these as sent. Added in round #6 (2026-11-17), for the architect to review.
# push.sent: the frame's push sender (core/notify/push.py) says each push it sent; round #9 (2026-11-25, request #35).
FRAME_SENDS = ("round.update", "push.sent")


# ---- the row and its outcome ----------------------------------------------------------------------------------------

@dataclass
class Signal:
    id: int
    kind: str
    payload: dict
    sender: str
    origin: str
    record: str
    key: str
    hop: int
    created_at: str


@dataclass
class Outcome:
    status: str  # acted | skipped | refused | retry
    note: str = ""
    data: dict = field(default_factory=dict)  # what the receiver wants the sender to know (an id it wrote)


@dataclass
class Delivered:
    counts: dict[str, int] = field(default_factory=dict)
    waiting: list[str] = field(default_factory=list)  # why signals were left waiting, once each


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def least_trusted(*origins: str) -> str:
    return max(origins, key=ORIGINS.index) if origins else "house"


def send(conn: sqlite3.Connection, kind: str, payload: dict, *, sender: str, origin: str, record: str = "",
         key: str = "", cause: Signal | None = None) -> int | None:
    """Write one signal and return its id; None when the key was sent before (a retry) or it is past the hop cap.
    Sending while handling another signal: pass it as `cause`, which adds a hop and keeps the least trusted origin."""
    if kind not in KINDS:
        raise ValueError(f"unknown signal kind {kind!r}; the kinds live in core/signals.py")
    if origin not in ORIGINS:
        raise ValueError(f"origin must be one of {ORIGINS}")
    body = KINDS[kind].model_validate(payload).model_dump()
    hop = 0
    if cause is not None:
        hop, origin = cause.hop + 1, least_trusted(origin, cause.origin)
    if hop > MAX_HOPS:
        conn.execute("INSERT INTO signals(kind, payload, sender, origin, record, key, hop, created_at, dropped)"
                     " VALUES (?,?,?,?,?,?,?,?,1)", (kind, json.dumps(body, ensure_ascii=False), sender, origin, record,
                                                     f"{key}#dropped{hop}", hop, _now()))
        conn.commit()
        return None
    cur = conn.execute("INSERT OR IGNORE INTO signals(kind, payload, sender, origin, record, key, hop, created_at)"
                       " VALUES (?,?,?,?,?,?,?,?)",
                       (kind, json.dumps(body, ensure_ascii=False), sender, origin, record, key or f"{_now()}", hop, _now()))
    conn.commit()
    return cur.lastrowid if cur.rowcount else None


def _row(r: sqlite3.Row) -> Signal:
    return Signal(id=r["id"], kind=r["kind"], payload=json.loads(r["payload"]), sender=r["sender"], origin=r["origin"],
                  record=r["record"] or "", key=r["key"], hop=r["hop"], created_at=r["created_at"])


def outcome(conn: sqlite3.Connection, kind: str, sender: str, key: str) -> list[sqlite3.Row]:
    """The outcomes written on one signal, one row per listener that handled it."""
    return conn.execute("SELECT o.* FROM signal_outcomes o JOIN signals s ON s.id = o.signal_id"
                        " WHERE s.kind = ? AND s.sender = ? AND s.key = ?", (kind, sender, key)).fetchall()


# ---- listeners ------------------------------------------------------------------------------------------------------

def _module_listens(d: Path) -> dict:
    """{kind: spec} from a piece's module file (`listens:`), read without importing the piece."""
    from core.furniture import _kinds, _listen_spec, read_module
    head, _, _ = read_module(d / "module.md")
    if not head:
        return {}
    ls = head.get("listens")
    return {k: _listen_spec(ls, k) for k in _kinds(ls)}


def listeners(apps: Path | None = None) -> list[tuple[str, str, dict]]:
    """(piece, kind, spec) for every kind a piece declares under `listens:` and handles in its signals.py."""
    apps = apps or ROOT / "apps"
    out = []
    for d in sorted(apps.iterdir()):
        if d.is_dir() and (d / "signals.py").is_file():
            for kind, spec in _module_listens(d).items():
                out.append((d.name, kind, spec))
    return out


def arrow_on(conn: sqlite3.Connection, kind: str, piece: str) -> bool:
    r = conn.execute("SELECT value FROM kv WHERE key = ?", (f"signals.off.{kind}.{piece}",)).fetchone()
    return not (r and str(r[0]).strip().lower() in ("1", "true", "off", "yes"))


def set_arrow(conn: sqlite3.Connection, kind: str, piece: str, on: bool) -> None:
    if on:
        conn.execute("DELETE FROM kv WHERE key = ?", (f"signals.off.{kind}.{piece}",))
    else:
        conn.execute("INSERT OR REPLACE INTO kv(key, value) VALUES (?, '1')", (f"signals.off.{kind}.{piece}",))
    conn.commit()


def _today_start() -> str:
    from zoneinfo import ZoneInfo

    from core.config import settings
    tz = ZoneInfo(settings().tz)
    start = dt.datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def deliver(conn: sqlite3.Connection, *, to: str | None = None, kinds: list[str] | None = None, log=print,
            handlers: dict[tuple[str, str], object] | None = None, apps: Path | None = None) -> Delivered:
    """Hand every waiting signal to each piece that listens for its kind. Returns counts by outcome status and the
    notes of signals left waiting (a retry, a broken receiver), for the sender's run to report.
    `to` limits delivery to one listener (a receiver at the start of its run); `handlers` replaces the discovery in
    tests: {(piece, kind): fn}."""
    res = Delivered()
    counts = res.counts
    if handlers is not None:
        arrows = [(piece, kind, {}) for piece, kind in handlers]
    else:
        arrows = listeners(apps)
    for piece, kind, spec in arrows:
        if (to and piece != to) or (kinds and kind not in kinds):
            continue
        rows = conn.execute("SELECT * FROM signals WHERE kind = ? AND dropped = 0 AND id NOT IN"
                            " (SELECT signal_id FROM signal_outcomes WHERE piece = ?) ORDER BY id", (kind, piece)).fetchall()
        if not rows:
            continue
        if not arrow_on(conn, kind, piece):
            log(f"  signals: {kind} → {piece} is off in Settings; {len(rows)} waiting")
            counts["off"] = counts.get("off", 0) + len(rows)
            continue
        cap = int(spec.get("daily_cap") or DEFAULT_DAILY_CAP)
        used = conn.execute("SELECT COUNT(*) FROM signal_outcomes o JOIN signals s ON s.id = o.signal_id"
                            " WHERE s.kind = ? AND o.piece = ? AND o.at >= ?", (kind, piece, _today_start())).fetchone()[0]
        room = max(0, cap - used)
        if room < len(rows):
            log(f"  signals: {kind} → {piece} reached its daily cap of {cap}; {len(rows) - room} wait for tomorrow")
            counts["capped"] = counts.get("capped", 0) + len(rows) - room
        rows = rows[:room]
        if not rows:
            continue
        fn = handlers[(piece, kind)] if handlers is not None else \
            importlib.import_module(f"{(apps or ROOT / 'apps').name}.{piece}.signals").HANDLERS.get(kind)
        if fn is None:
            log(f"  signals: {piece} declares {kind} but its signals.py has no handler")
            continue
        good, bad = [], []
        for r in rows:
            s = _row(r)
            try:
                s.payload = KINDS[kind].model_validate(s.payload).model_dump()
                good.append(s)
            except (ValidationError, KeyError) as e:
                bad.append((s, f"payload does not fit {kind}: {str(e).splitlines()[0]}"))
        for s, why in bad:
            _settle(conn, s, piece, Outcome("invalid", why))
        if not good:
            continue
        try:
            results = list(fn(conn, good, log=log))
        except Exception as e:  # noqa: BLE001  (a broken receiver must not stop the sender's run; the signals wait)
            log(f"  signals: {piece} failed on {kind}: {type(e).__name__}: {e}")
            res.waiting.append(f"{piece} failed on {kind}: {type(e).__name__}: {e}")
            counts["error"] = counts.get("error", 0) + len(good)
            continue
        for s, o in zip(good, results, strict=False):
            if o.status == "retry":
                counts["retry"] = counts.get("retry", 0) + 1
                if o.note and o.note not in res.waiting:
                    res.waiting.append(o.note)
                continue
            _settle(conn, s, piece, o)
            counts[o.status] = counts.get(o.status, 0) + 1
    return res


def _settle(conn: sqlite3.Connection, s: Signal, piece: str, o: Outcome) -> None:
    conn.execute("INSERT OR REPLACE INTO signal_outcomes(signal_id, piece, status, note, data, at) VALUES (?,?,?,?,?,?)",
                 (s.id, piece, o.status if o.status in DONE else "acted", o.note[:500],
                  json.dumps(o.data, ensure_ascii=False) if o.data else None, _now()))
    conn.commit()


def arrows(conn: sqlite3.Connection, days: int = 30, apps: Path | None = None) -> list[dict]:
    """Each arrow's record for Settings and Dev, Furniture: its signals in the last `days` days by outcome, and its
    switch."""
    since = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for piece, kind, spec in listeners(apps):
        senders = [r[0] for r in conn.execute("SELECT DISTINCT sender FROM signals WHERE kind = ?", (kind,))]
        sent = conn.execute("SELECT COUNT(*) FROM signals WHERE kind = ? AND created_at >= ? AND dropped = 0",
                            (kind, since)).fetchone()[0]
        by = dict(conn.execute("SELECT o.status, COUNT(*) FROM signal_outcomes o JOIN signals s ON s.id = o.signal_id"
                               " WHERE s.kind = ? AND o.piece = ? AND s.created_at >= ? GROUP BY o.status",
                               (kind, piece, since)).fetchall())
        out.append({"kind": kind, "to": piece, "from": senders, "mode": spec.get("mode", "draft"),
                    "daily_cap": int(spec.get("daily_cap") or DEFAULT_DAILY_CAP), "on": arrow_on(conn, kind, piece),
                    "sent": sent, "outcomes": by, "waiting": max(0, sent - sum(by.values()))})
    return out
