"""What the house spends on the API, by local day and by furniture, from `runs` (every model call records tokens and
dollars there) plus the Agent chat's and the active agent's own tables. Shown on Settings and returned by GET /api/costs."""
from __future__ import annotations

import datetime as dt
import sqlite3
from zoneinfo import ZoneInfo

from core.config import settings

LABELS = {"digest": "Digest", "briefing": "Briefing", "mailbox": "Mail", "calendar": "Calendar", "diary": "Diary", "markets": "Markets",
          "chat": "Agent chat", "builds": "Build rounds", "active": "Active agent",
          "gdocs": "Google Docs"}


NOT_API = ("builds", "gdocs")  # spend on the owner's Claude login (build rounds, connector reads), not the API key


def _day(iso: str, tz: ZoneInfo) -> str:
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(tz).date().isoformat()


def summary(conn: sqlite3.Connection, days: int = 14, today: dt.date | None = None) -> dict:
    tz = ZoneInfo(settings().tz)
    today = today or dt.datetime.now(tz).date()
    since = (dt.datetime.combine(today - dt.timedelta(days=days - 1), dt.time.min, tz)).astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    month_start = today.replace(day=1).isoformat()
    cells: dict[tuple[str, str], dict] = {}

    def add(day: str, app: str, usd: float, tin: int, tout: int, n: int = 1) -> None:
        c = cells.setdefault((day, app), {"usd": 0.0, "tokens_in": 0, "tokens_out": 0, "runs": 0})
        c["usd"] += usd or 0
        c["tokens_in"] += tin or 0
        c["tokens_out"] += tout or 0
        c["runs"] += n

    for r in conn.execute("SELECT app, started_at, cost_usd, tokens_in, tokens_out FROM runs WHERE started_at >= ?", (since,)):
        add(_day(r["started_at"], tz), r["app"], r["cost_usd"], r["tokens_in"], r["tokens_out"])
    for r in conn.execute("SELECT created_at, cost_usd, tokens_in, tokens_out FROM briefing_chat WHERE created_at >= ? AND cost_usd > 0", (since,)):
        add(_day(r["created_at"], tz), "chat", r["cost_usd"], r["tokens_in"], r["tokens_out"])
    try:  # the active agent (beta): its thinking steps and its answers, every call in active_calls
        for r in conn.execute("SELECT created_at, cost_usd, tokens_in, tokens_out FROM active_calls WHERE created_at >= ? AND cost_usd > 0", (since,)):
            add(_day(r["created_at"], tz), "active", r["cost_usd"], r["tokens_in"], r["tokens_out"])
    except sqlite3.OperationalError:
        pass
    try:
        for r in conn.execute("SELECT created_at, cost_usd FROM jobs WHERE created_at >= ? AND cost_usd > 0", (since,)):
            add(_day(r["created_at"], tz), "builds", r["cost_usd"], 0, 0)
    except sqlite3.OperationalError:
        pass
    apps = sorted({a for _, a in cells}, key=lambda a: -sum(c["usd"] for (d, x), c in cells.items() if x == a))
    out_days = []
    for i in range(days):
        d = (today - dt.timedelta(days=i)).isoformat()
        row = {a: round(cells.get((d, a), {"usd": 0.0})["usd"], 4) for a in apps}
        out_days.append({"day": d, "apps": row, "total": round(sum(row.values()), 4)})
    by_app = {a: round(sum(c["usd"] for (d, x), c in cells.items() if x == a), 4) for a in apps}
    tokens = {a: {"in": sum(c["tokens_in"] for (d, x), c in cells.items() if x == a), "out": sum(c["tokens_out"] for (d, x), c in cells.items() if x == a),
                  "runs": sum(c["runs"] for (d, x), c in cells.items() if x == a)} for a in apps}
    total = lambda pred, skip=(): round(sum(c["usd"] for (d, a), c in cells.items() if pred(d) and a not in skip), 4)  # noqa: E731
    week_start = (today - dt.timedelta(days=6)).isoformat()
    # build rounds run on the owner's Claude login, not the API key, so the headline totals leave them out
    # (owner, 2026-11-16); they stay in the breakdown by day and by piece
    not_api = tuple(a for a in NOT_API if a in apps)
    return {"today": today.isoformat(), "days": out_days, "apps": apps, "labels": {a: LABELS.get(a, a.title()) for a in apps}, "by_app": by_app,
            "tokens": tokens, "spent": {"today": total(lambda d: d == today.isoformat()), "week": total(lambda d: d >= week_start),
                                        "month": total(lambda d: d >= month_start), "days": total(lambda d: True)},
            "spent_api": {"today": total(lambda d: d == today.isoformat(), not_api), "week": total(lambda d: d >= week_start, not_api),
                          "month": total(lambda d: d >= month_start, not_api), "days": total(lambda d: True, not_api)},
            "not_api": list(not_api),
            "caps": {"daily": settings().budgets.daily_cost_cap_usd, "job": settings().budgets.job_cost_cap_usd}, "window_days": days}
