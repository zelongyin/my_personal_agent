"""What the owl can notice: one compact line per item of the owner's data that is new or changed since it last looked.

Every item has a stable key and a fingerprint of the fields that matter. An item is new when its key was never shown to
the owl, and new again when its fingerprint changes (an event moved, a stock fell further). Lines are short on purpose:
a step sees a page of them, never whole mailboxes; the owl asks to open the few it wants to read in full.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass

from core.items import clean

from . import store

PREFIX = {"soon": "s", "mail": "m", "event": "e", "todo": "t", "pick": "p", "market": "k", "brief": "b"}
NAMES = {"soon": "starting soon", "mail": "mail", "event": "calendar", "todo": "to-do", "pick": "papers and posts",
         "market": "markets", "brief": "briefing"}


@dataclass
class Item:
    key: str
    kind: str
    fp: str
    line: str
    rank: float
    minor: bool = False      # only counted in the step's "not shown" line
    excerpt: str = ""        # shown under the line when the item ranks high
    detail: str = ""         # what "look" opens

    def as_dict(self) -> dict:
        return asdict(self)


def _short(s: str | None, n: int) -> str:
    s = clean(s or "")
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


QUOTE = re.compile(r"_{8,}|-{3,}\s*Original Message\s*-{3,}|\bFrom:\s.{1,160}?\bSent:|\bFrom:\s[^\n]{1,120}$|\bOn [^\n]{6,90} wrote:", re.I | re.S | re.M)
NOISE = re.compile(r"\[(?:cid:[^\]]*|image[^\]]*)\]|<https?://[^>]+>|\bhttps?://\S+", re.I)


def mail_text(body: str | None) -> str:
    """A mail body without the quoted thread below it, inline-image markers and long links: what the sender wrote."""
    body = body or ""
    m = QUOTE.search(body)
    if m and m.start() > 0:
        body = body[: m.start()]
    return clean(NOISE.sub(" ", body))


def _local(iso_utc: str | None, tz) -> dt.datetime | None:
    t = store.parse(iso_utc)
    return t.astimezone(tz) if t else None


def _hm(t: dt.datetime) -> str:
    return t.strftime("%H:%M")


def _day_label(d: dt.date, today: dt.date) -> str:
    if d == today:
        return "today"
    if d == today + dt.timedelta(days=1):
        return "tomorrow"
    return d.strftime("%a %b %-d")


# ---- the sources ----------------------------------------------------------------------------------------------------

def mail(conn: sqlite3.Connection, pk: dict, now: dt.datetime, tz) -> list[Item]:
    since = store.iso(now - dt.timedelta(hours=int(pk.get("mail_hours", 24))))
    try:
        rows = conn.execute(
            "SELECT m.item_id, m.from_name, m.from_addr, m.priority, m.kind, m.summary, m.needs_reply, m.status, m.event, i.title,"
            " i.published_at, m.body_text FROM mail m JOIN items i ON i.id = m.item_id WHERE i.published_at >= ? AND m.priority IS NOT NULL"
            " ORDER BY i.published_at DESC LIMIT 80", (since,)).fetchall()
    except sqlite3.OperationalError:
        return []
    from apps.mailbox.store import collapse

    out, floor = [], int(pk.get("mail_min_priority", 5))
    for r in collapse([dict(r) for r in rows]):
        if r["status"] == "done":  # the owner handled it already
            continue
        p = int(r["priority"] or 0)
        at = _local(r["published_at"], tz)
        who = r["from_name"] or r["from_addr"] or "someone"
        flags = (", needs reply" if r["needs_reply"] else "") + (f", {r['copies']} copies" if r.get("copies", 1) > 1 else "")
        ev = ""
        if r.get("event"):
            try:
                e = json.loads(r["event"]) or {}
                ev = f" · event {e.get('date', '')} {e.get('start', '')}".rstrip() + (f" at {e['location']}" if e.get("location") else "")
            except (json.JSONDecodeError, TypeError, AttributeError):
                ev = ""
        line = (f"mail {at.strftime('%a %H:%M') if at else ''} · priority {p}{flags} · {_short(who, 32)}: {_short(r['title'], 70)}"
                f" — {_short(r['summary'], 120)}{ev}")
        body = mail_text(r["body_text"])  # the triage's one-line summary is in the line; the body is only for "look"
        out.append(Item(key=f"mail:{r['item_id']}", kind="mail", fp="1", line=line, rank=p * 10 + (5 if r["needs_reply"] else 0),
                        minor=p < floor, detail=_short(body, int(pk.get("detail_chars", 1200)))))
    return out


def _event_key(e: dict) -> str:
    return f"event:{e['calendar']}|{e['uid']}|{e.get('recurrence_id') or ''}"


def events(conn: sqlite3.Connection, pk: dict, now: dt.datetime, tz) -> list[Item]:
    try:
        from apps.calendar import store as cstore
        thr = int(cstore.load_cfg().get("low_threshold", 5))
        today = now.astimezone(tz).date()
        rows = cstore.listing(conn, today, today + dt.timedelta(days=int(pk.get("events_days", 3))), tz)
    except (ImportError, sqlite3.OperationalError):
        return []
    out = []
    soon_min = int(pk.get("soon_minutes", 75))
    for e in rows:
        if e["all_day"]:
            if e["end"] <= today:
                continue
            when = f"{_day_label(e['start'], today)}, all day" + (f" through {e['days'][-1].strftime('%a %b %-d')}" if len(e["days"]) > 1 else "")
        else:
            if e["end"] <= now:
                continue
            when = f"{_day_label(e['start'].date(), today)} {_hm(e['start'])}–{_hm(e['end'])}"
        low = e.get("priority") is not None and int(e["priority"]) < thr
        cal = e["calendar"].split(" · ")[-1]
        line = (f"calendar {when} · {_short(e['summary'] or '(untitled)', 80)}" + (f" · {_short(e['location'], 50)}" if e.get("location") else "")
                + f" · {cal}" + (f" · priority {e['priority']}" if e.get("priority") is not None else ""))
        fp = hashlib.sha1(f"{e['start_utc']}|{e.get('end_utc') or ''}|{e.get('location') or ''}|{e.get('summary') or ''}".encode()).hexdigest()[:12]
        first = e["start"] if e["all_day"] else e["start"].date()
        rank = (int(e["priority"]) if e.get("priority") is not None else 5) * 8 + (20 if first <= today else 10 if first == today + dt.timedelta(days=1) else 0)
        desc = clean(e.get("description") or "")
        out.append(Item(key=_event_key(e), kind="event", fp=fp, line=line, rank=rank, minor=low,
                        detail=_short(desc, int(pk.get("detail_chars", 1200)))))
        if not e["all_day"] and not low and now < e["start"] <= now + dt.timedelta(minutes=soon_min):
            mins = int((e["start"] - now).total_seconds() // 60)
            out.append(Item(key=f"soon:{_event_key(e)}:{e['start_utc']}", kind="soon", fp="1", rank=95,
                            line=f"starts in {mins} min · {_hm(e['start'])} {_short(e['summary'] or '(untitled)', 80)}"
                                 + (f" · {_short(e['location'], 50)}" if e.get("location") else "")))
    return out


def todos(pk: dict, now: dt.datetime, tz) -> list[Item]:
    try:
        from apps.todo import todo
        lst = todo.read(today=now.astimezone(tz).date())
    except Exception:  # noqa: BLE001  (a missing or odd to-do file is not the owl's problem)
        return []
    out = []
    for it in lst.get("now", []):
        if not (it["today"] or it["overdue"]):
            continue  # flagged-only items stay on the list every day; they are not news
        due = "overdue since " + it["due"] if it["overdue"] else "due today" + (f" {it['time']}" if it.get("time") else "")
        h = hashlib.sha1(it["title"].encode()).hexdigest()[:10]
        out.append(Item(key=f"todo:{h}:{it['due']}", kind="todo", fp="1", rank=55 + (10 if it.get("time") else 0),
                        line=f"to-do {due} · {_short(it['title'], 100)} ({it['section']})"))
    return out


def picks(conn: sqlite3.Connection, pk: dict, now: dt.datetime) -> list[Item]:
    since = store.iso(now - dt.timedelta(hours=int(pk.get("picks_hours", 30))))
    try:
        rows = conn.execute(
            "SELECT i.id, i.title, i.source, i.raw, i.abstract, MAX(s.score) AS score, s.reason FROM scores s JOIN runs r ON r.id = s.run_id"
            " JOIN items i ON i.id = s.item_id WHERE r.app = 'digest' AND r.started_at >= ? GROUP BY i.id ORDER BY score DESC LIMIT 80",
            (since,)).fetchall()
    except sqlite3.OperationalError:
        return []
    from core import sources_cfg
    from core.web.build import tab_of

    kinds = sources_cfg.feed_kinds()
    floor = int(pk.get("picks_min_score", 6))
    out = []
    for r in rows:
        try:
            raw = json.loads(r["raw"] or "{}") or {}
        except json.JSONDecodeError:
            raw = {}
        extra = raw.get("extra") or {}
        tab = tab_of({"source": r["source"], "extra": extra}, kinds)
        label = {"research": "paper", "markets": "market news"}.get(tab, "news")
        feed = extra.get("feed") or r["source"]
        s = int(r["score"])
        out.append(Item(key=f"item:{r['id']}", kind="pick", fp="1", rank=s * 7, minor=s < floor,
                        line=f"{label} · score {s} · {_short(r['title'], 100)} ({_short(feed, 24)}) — {_short(r['reason'], 90)}",
                        excerpt=_short(r["abstract"], int(pk.get("excerpt_chars", 220))) if s >= 8 else "",
                        detail=_short(r["abstract"], int(pk.get("detail_chars", 1200)))))
    return out


def markets(conn: sqlite3.Connection, pk: dict) -> list[Item]:
    try:
        from apps.markets import store as mstore
        from apps.markets.indicators import figures
    except ImportError:
        return []
    move = float(pk.get("market_move_pct", 2.5))
    out = []
    for w in mstore.watchlist():
        try:
            dates, closes = mstore.series(conn, w["symbol"])
        except sqlite3.OperationalError:
            return []
        if len(closes) < 2:
            continue
        f = figures(dates, closes)
        c1 = f.get("chg_1d")
        if c1 is None or abs(c1) < move:
            continue
        wk = f", {f['chg_1w']:+.1f}% on the week" if f.get("chg_1w") is not None else ""
        name = f" ({w['name']})" if w.get("name") else ""
        out.append(Item(key=f"px:{w['symbol']}:{f['date']}", kind="market", fp=str(int(abs(c1) // move)), rank=30 + abs(c1) * 3,
                        line=f"markets · {w['symbol']}{name} {c1:+.1f}% on {f['date']}{wk}, last {f['last']:.2f}"))
    return out


def briefing(conn: sqlite3.Connection, now: dt.datetime, tz) -> list[Item]:
    day = now.astimezone(tz).date().isoformat()
    try:
        r = conn.execute("SELECT day, headline, text FROM briefings WHERE day = ?", (day,)).fetchone()
    except sqlite3.OperationalError:
        return []
    if not r:
        return []
    return [Item(key=f"brief:{r['day']}", kind="brief", fp="1", rank=50,
                 line=f"briefing for today, already on their Home in full: {_short(r['headline'], 120)}", detail=_short(r["text"], 1500))]


def collect(conn: sqlite3.Connection, now: dt.datetime | None = None) -> list[Item]:
    """Everything the owl could look at right now, most important first."""
    now = now or store.utcnow()
    tz = store.tz()
    pk = store.sub(store.cfg(), "packet")
    items = (mail(conn, pk, now, tz) + events(conn, pk, now, tz) + todos(pk, now, tz) + picks(conn, pk, now)
             + markets(conn, pk) + briefing(conn, now, tz))
    return sorted(items, key=lambda i: -i.rank)


def fresh(conn: sqlite3.Connection, items: list[Item]) -> list[dict]:
    """The items that are new or changed since the owl last saw them, as dicts; a changed one carries `was`."""
    prev = store.seen(conn, [i.key for i in items])
    out = []
    for i in items:
        if i.key in prev and prev[i.key][0] == i.fp:
            continue
        d = i.as_dict()
        if i.key in prev and prev[i.key][1] and i.kind != "market":
            d["was"] = prev[i.key][1]
        out.append(d)
    return out
