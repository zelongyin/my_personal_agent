"""Facts about one local day, from the database and the git log, as text for the writer and as a short footer."""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import ROOT, settings


def bounds(day: str, tz: ZoneInfo) -> tuple[str, str]:
    """UTC ISO bounds of a local day."""
    start = dt.datetime.fromisoformat(day).replace(tzinfo=tz)
    f = "%Y-%m-%dT%H:%M:%SZ"
    return start.astimezone(dt.UTC).strftime(f), (start + dt.timedelta(days=1)).astimezone(dt.UTC).strftime(f)


def runs(conn: sqlite3.Connection, lo: str, hi: str) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT app, COUNT(*) AS n, SUM(status = 'ok') AS ok, SUM(status = 'failed') AS failed, SUM(n_new) AS n_new, SUM(cost_usd) AS cost,"
        " MAX(error) AS error FROM runs WHERE kind != 'dry' AND app != 'diary' AND started_at >= ? AND started_at < ? GROUP BY app ORDER BY app", (lo, hi))]


def commits(day: str) -> list[str]:
    try:
        out = subprocess.run(["git", "log", f"--since={day} 00:00", f"--until={day} 23:59:59", "--format=%s"],
                             cwd=ROOT, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def handoffs(day: str, team: Path | None = None) -> list[tuple[str, str]]:
    """(role, 'Did … Why …') for every team handoff dated `day` in agent/team/<role>/log.md (CLAUDE.md, team memory)."""
    team = team or ROOT / "agent" / "team"
    out = []
    for log in sorted(team.glob("*/log.md")):
        text = log.read_text(encoding="utf-8")
        for m in re.finditer(r"^## (\d{4}-\d{2}-\d{2})[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S):
            if m.group(1) != day:
                continue
            bits = []
            for key in ("Did", "Why"):
                k = re.search(rf"\*\*{key}:\*\*\s*(.+)", m.group(2))
                if k:
                    bits.append((f"{key}: " if key != "Did" else "") + " ".join(k.group(1).split())[:400])
            if bits:
                out.append((log.parent.name, " ".join(bits)))
    return out


def week_days(day: str) -> list[str]:
    """The seven local days ending on `day` (Monday to Sunday when `day` is a Sunday)."""
    d = dt.date.fromisoformat(day)
    return [(d - dt.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]


def week(conn: sqlite3.Connection, day: str, team: Path | None = None) -> tuple[str, dict]:
    """The week ending on `day`, as text for the writer: runs and spend per app, commits, briefing headlines, every
    role's handoffs. Used for the Sunday entry (Ideas item diary-weekly, 2026-11-11)."""
    tz = ZoneInfo(settings().tz)
    days = week_days(day)
    lo, _ = bounds(days[0], tz)
    _, hi = bounds(days[-1], tz)
    rs = runs(conn, lo, hi)
    cost = sum(r["cost"] or 0 for r in rs)
    parts = [f"The week {dt.date.fromisoformat(days[0]):%B %-d} to {dt.date.fromisoformat(days[-1]):%B %-d}:"]
    if rs:
        parts.append("Runs this week: " + "; ".join(
            f"{r['app']} {r['n']}x ({r['failed']} failed), ${r['cost'] or 0:.2f}" for r in rs) + f". Spent ${cost:.2f} in total.")
    else:
        parts.append("Nothing ran this week.")
    heads = conn.execute("SELECT day, headline FROM briefings WHERE day >= ? AND day <= ? ORDER BY day", (days[0], days[-1])).fetchall()
    if heads:
        parts.append("Briefing headlines: " + "; ".join(f"{h['day'][5:]} {h['headline']}" for h in heads) + ".")
    votes = conn.execute("SELECT SUM(verdict > 0) AS up, SUM(verdict < 0) AS down FROM feedback WHERE created_at >= ? AND created_at < ?", (lo, hi)).fetchone()
    if votes and (votes["up"] or votes["down"]):
        parts.append(f"The owner voted {votes['up'] or 0} items useful and {votes['down'] or 0} not useful this week.")
    cs = [c for d in days for c in commits(d)]
    if cs:
        parts.append(f"Built this week ({len(cs)} commits), oldest first: " + " | ".join(c[:90] for c in cs[-80:][::-1]))
    hs = [(d, role, h) for d in days for role, h in handoffs(d, team)]
    if hs:
        parts.append("What the agents reported this week: " + " | ".join(f"{d[5:]} {role}: {h[:300]}" for d, role, h in hs))
    return "\n\n".join(parts), {"days": days, "runs": sum(r["n"] for r in rs), "commits": len(cs), "handoffs": len(hs), "cost_usd": round(cost, 4)}


def collect(conn: sqlite3.Connection, day: str, team: Path | None = None, weekly: bool = False) -> tuple[str, str, dict]:
    """(data text for the writer, facts footer in Markdown, trace). `weekly` appends the week's section (Sundays)."""
    s = settings()
    tz = ZoneInfo(s.tz)
    lo, hi = bounds(day, tz)
    parts = [f"Day: {dt.date.fromisoformat(day):%A, %B %-d, %Y}."]
    rs = runs(conn, lo, hi)
    if rs:
        parts.append("Runs today: " + "; ".join(
            f"{r['app']} ran {r['n']}x ({r['ok']} ok, {r['failed']} failed), {r['n_new'] or 0} new, ${r['cost'] or 0:.3f}"
            + (f", last error: {str(r['error'])[:80]}" if r["error"] else "") for r in rs) + ".")
    else:
        parts.append("Nothing ran today.")
    b = conn.execute("SELECT headline, text FROM briefings WHERE day = ?", (day,)).fetchone()
    parts.append(f"Morning briefing headline: {b['headline']}. It said: {b['text'][:400]}" if b else "No briefing today.")
    chat = conn.execute("SELECT COUNT(*) FROM briefing_chat WHERE day = ? AND role = 'owner'", (day,)).fetchone()[0]
    if chat:
        parts.append(f"The owner asked {chat} follow-up question(s) under the briefing.")
    m = conn.execute("SELECT COUNT(*) AS n, SUM(priority >= 7) AS key, SUM(status = 'done') AS done FROM mail m JOIN items i ON i.id = m.item_id"
                     " WHERE i.published_at >= ? AND i.published_at < ?", (lo, hi)).fetchone()
    if m and m["n"]:
        parts.append(f"Email: {m['n']} messages triaged, {m['key'] or 0} marked priority 7 or more, {m['done'] or 0} marked done.")
    votes = conn.execute("SELECT f.verdict, i.title FROM feedback f JOIN items i ON i.id = f.item_id WHERE f.created_at >= ? AND f.created_at < ? ORDER BY f.id DESC LIMIT 12", (lo, hi)).fetchall()
    if votes:
        parts.append("Owner votes: " + "; ".join(f"{'up' if v['verdict'] > 0 else 'down' if v['verdict'] < 0 else 'note'}: {v['title'][:70]}" for v in votes) + ".")
    notes = conn.execute("SELECT COUNT(*) FROM notes WHERE created_at >= ? AND created_at < ?", (lo, hi)).fetchone()[0]
    if notes:
        parts.append(f"The owner dropped {notes} note(s).")
    top = conn.execute("SELECT i.title, s.score FROM scores s JOIN runs r ON r.id = s.run_id JOIN items i ON i.id = s.item_id"
                       " WHERE r.app = 'digest' AND r.started_at >= ? AND r.started_at < ? ORDER BY s.score DESC, s.id LIMIT 3", (lo, hi)).fetchall()
    if top:
        parts.append("Top scored items: " + "; ".join(f"[{t['score']}] {t['title'][:80]}" for t in top) + ".")
    cs = commits(day)
    if cs:
        parts.append(f"Built today ({len(cs)} commits): " + " | ".join(c[:110] for c in cs[:60]))
    else:
        parts.append("No code changes today.")
    hs = handoffs(day, team)
    if hs:
        parts.append("What the agents reported at the end of their tasks today: " + " | ".join(f"{role}: {h}" for role, h in hs))
    cost = sum(r["cost"] or 0 for r in rs)
    footer = [f"Runs: {', '.join(f'{r['app']} {r['n']}×' + (f' ({r['failed']} failed)' if r['failed'] else '') for r in rs) or 'none'}. Spent ${cost:.3f}."]
    footer.append(f"Built: {len(cs)} commit{'s' if len(cs) != 1 else ''}." if cs else "Built: nothing.")
    trace = {"day": day, "runs": len(rs), "commits": len(cs), "handoffs": len(hs), "cost_usd": round(cost, 4), "weekly": weekly}
    if weekly:
        w_text, w = week(conn, day, team)
        parts += ["## The week", w_text]
        footer.append(f"Week: {w['runs']} runs, ${w['cost_usd']:.2f}, {w['commits']} commit{'s' if w['commits'] != 1 else ''}.")
        trace["week"] = w
    return "\n\n".join(parts), "\n".join(footer), trace
