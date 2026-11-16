"""Assemble what the house knows about today into plain text for the briefing writer."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from zoneinfo import ZoneInfo

from core.config import settings
from core.profile import profile_text  # noqa: F401  (in the frame now; the active owl imports it from here until its trial ends)


def local_day(tz: ZoneInfo) -> str:
    return dt.datetime.now(tz).date().isoformat()


def _since(hours: int) -> str:
    return (dt.datetime.now(dt.UTC) - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest_block(conn: sqlite3.Connection, hours: int) -> tuple[str, dict]:
    rows = conn.execute(
        "SELECT i.id, i.title, i.source, i.raw, i.abstract, i.authors, s.score, s.reason FROM scores s JOIN runs r ON r.id = s.run_id JOIN items i ON i.id = s.item_id"
        " WHERE r.app = 'digest' AND r.started_at >= ? AND s.score >= 4 ORDER BY s.score DESC, s.id DESC LIMIT 40", (_since(hours),)).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM scores s JOIN runs r ON r.id = s.run_id WHERE r.app='digest' AND r.started_at >= ?", (_since(hours),)).fetchone()[0]
    lines = [f"{total} new items were scored by the agent's reader (score 0-10, with its one-line reason). Abstract excerpts for the top ones:"] if total else ["No new feed items today."]
    for n, r in enumerate(rows):
        feed = ""
        try:
            feed = ((json.loads(r["raw"] or "{}") or {}).get("extra") or {}).get("feed") or ""
        except json.JSONDecodeError:
            pass
        lines.append(f"- [{r['score']}] {r['title']} ({feed or r['source']}) — {r['reason']}")
        if n < 15 and r["abstract"]:
            lines.append(f"  {(r['abstract'] or '')[:420].strip()}")
    return "\n".join(lines), {"items_scored": total, "items_listed": [r["id"] for r in rows]}


def mail_block(conn: sqlite3.Connection, hours: int) -> tuple[str, dict]:
    rows = conn.execute(
        "SELECT m.item_id, m.from_name, m.from_addr, m.priority, m.kind, m.summary, m.needs_reply, m.status, i.title, i.published_at"
        " FROM mail m JOIN items i ON i.id = m.item_id WHERE i.published_at >= ? AND m.priority IS NOT NULL ORDER BY m.priority DESC LIMIT 40", (_since(hours),)).fetchall()
    if not rows:
        return "No new email was triaged today.", {"mail": 0}
    from apps.mailbox.store import collapse

    n_all = len(rows)
    rows = collapse([dict(r) for r in rows])  # identical copies (same sender and subject) count once
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    head = f"{len(rows)} new emails" + (f" ({n_all} messages; identical copies counted once)" if n_all > len(rows) else "")
    lines = [head + ": " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items(), key=lambda x: -x[1])) + ". Those with priority 4 or more:"]
    for r in rows:
        if (r["priority"] or 0) < 4:
            continue
        flags = ((f" (×{r['copies']} identical copies)" if r["copies"] > 1 else "") + (" needs reply" if r["needs_reply"] else "")
                 + (" (already handled)" if r["status"] == "done" else ""))
        lines.append(f"- [{r['priority']}] {r['from_name'] or r['from_addr']}: {r['title']} — {r['summary']}{flags}")
    return "\n".join(lines), {"mail": len(rows), "mail_listed": [r["item_id"] for r in rows if (r["priority"] or 0) >= 4]}


def markets_block(conn: sqlite3.Connection) -> tuple[str, dict]:
    try:
        from apps.markets import store
        from apps.markets.indicators import figures, ma_read
    except ImportError:
        return "", {}
    lines, syms = [], []
    for w in store.watchlist():
        dates, closes = store.series(conn, w["symbol"])
        if len(closes) < 2:
            continue
        f = figures(dates, closes)
        syms.append(w["symbol"])
        parts = [f"{w['symbol']} {f['last']:.2f}", f"{f['chg_1d']:+.1f}% on the day" if f.get("chg_1d") is not None else ""]
        if f.get("chg_1w") is not None:
            parts.append(f"{f['chg_1w']:+.1f}% on the week")
        lines.append("- " + ", ".join(p for p in parts if p) + f" (as of {f['date']}). " + ma_read(dates, closes))
    if not lines:
        return "", {}
    return "Watchlist, daily closes:\n" + "\n".join(lines), {"markets": syms}


def calendar_block(conn: sqlite3.Connection, tz: ZoneInfo, now: dt.datetime) -> tuple[str, dict]:
    """Today's and tomorrow's events from the calendar cache (apps/calendar), or nothing when there is none."""
    try:
        from apps.calendar import build as cal_build
    except ImportError:
        return "", {}
    try:
        from apps.calendar import store as cal_store
        thr = int(cal_store.load_cfg().get("low_threshold", 5))
        days = cal_build.days(conn, tz, 1, now, thr)  # events the owner's policy set aside stay out of the briefing
    except sqlite3.OperationalError:  # the events table is created by db.init; a very old DB may lack it
        return "", {}
    lines, n = [], 0
    for d in days:
        if not d["events"]:
            continue
        evs = "; ".join(f"{e['when']} {e['summary'] or '(untitled)'}" + (f" at {e['location']}" if e["location"] else "") for e in d["events"])
        lines.append(f"- {d['label']} ({d['date']}): {evs}")
        n += len(d["events"])
    if not lines:
        return "", {}
    return "Calendar (local time):\n" + "\n".join(lines), {"calendar_events": n}


def feedback_block(conn: sqlite3.Connection, days: int = 7) -> str:
    votes = conn.execute(
        "SELECT f.id, f.verdict, f.note, i.title, i.app FROM feedback f JOIN items i ON i.id = f.item_id WHERE f.created_at >= ? ORDER BY f.created_at DESC LIMIT 20",
        (_since(days * 24),)).fetchall()
    notes = conn.execute("SELECT id, kind, text, url FROM notes WHERE deleted_at IS NULL AND created_at >= ? ORDER BY created_at DESC LIMIT 10", (_since(days * 24),)).fetchall()
    lines = []
    if votes:
        lines.append("Their votes this week (what they found useful or not):")
        lines += [f"- {'useful' if v['verdict'] > 0 else 'not useful' if v['verdict'] < 0 else 'note'}: {v['title']}" + (f" — \"{v['note']}\"" if v["note"] else "") + (" (email)" if v["app"] == "mailbox" else "") for v in votes]
    if notes:
        lines.append("Notes they dropped this week:")
        lines += [f"- {n['text'] or n['url'] or n['kind']}" for n in notes]
    from core.feedback_uses import used
    used(conn, "morning briefing", "vote", [v["id"] for v in votes])
    used(conn, "morning briefing", "note", [n["id"] for n in notes])
    return "\n".join(lines) if lines else "No votes or notes this week."


def previous_briefing(conn: sqlite3.Connection, day: str) -> str:
    r = conn.execute("SELECT day, text FROM briefings WHERE day < ? ORDER BY day DESC LIMIT 1", (day,)).fetchone()
    return f"Yesterday's briefing ({r['day']}): {r['text']}" if r else "No earlier briefing."


def assemble(conn: sqlite3.Connection, hours: int = 24) -> tuple[str, dict]:
    """(data text for the <data> block, trace dict). Profile is passed separately as part of the system prompt."""
    s = settings()
    tz = ZoneInfo(s.tz)
    day = local_day(tz)
    now = dt.datetime.now(tz)
    d_text, d_meta = digest_block(conn, hours)
    m_text, m_meta = mail_block(conn, hours)
    k_text, k_meta = markets_block(conn)
    c_text, c_meta = calendar_block(conn, tz, now)
    parts = [f"Today is {now.strftime('%A, %B %-d, %Y')}, {now.strftime('%H:%M')} local time.",
             "## Research and news", d_text, "## Email", m_text]
    if c_text:
        parts += ["## Calendar", c_text]
    if k_text:
        parts += ["## Markets", k_text]
    parts += ["## Their recent feedback", feedback_block(conn), "## Continuity", previous_briefing(conn, day)]
    return "\n\n".join(parts), {"day": day, **d_meta, **m_meta, **k_meta, **c_meta}

