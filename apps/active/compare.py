"""A side-by-side trial of two models for the owl's thinking step (app.yaml `compare:`).

While a trial runs, every step goes to both models with the same prompt. One speaks in the chat; the other's answer is
judged by the same guards and kept beside it in active_calls (kind `shadow`, `pair_id` = the speaking call), so each pair
saw exactly the same page. The speaking model alternates by batch of news, so the owner reads both voices without knowing
which is which. A trial has its own budget, counting everything the active agent spends from its start (both models and
the answers): one push to the phone at `warn_at` of it, and at the budget the owl stops until the owner raises it.
"""
from __future__ import annotations

import datetime as dt
import sqlite3

from . import store

WARNED_KEY = "active.compare.warned"


def trial(c: dict, now: dt.datetime | None = None) -> dict | None:
    """The trial's settings while one runs (between start and until), else None."""
    t = c.get("compare") or {}
    models = [m for m in (t.get("models") or []) if m]
    start, until = store.parse(t.get("start")), store.parse(t.get("until"))
    now = now or store.utcnow()
    if len(models) != 2 or not start or not until or not (start <= now < until):
        return None
    return {**t, "models": models, "start": start, "until": until}


def model_for(c: dict, now: dt.datetime | None = None) -> str:
    """The model that speaks outside a trial: `compare.after` once a trial ended, else `model`."""
    t = c.get("compare") or {}
    until = store.parse(t.get("until"))
    if t.get("after") and until and (now or store.utcnow()) >= until:
        return str(t["after"])
    return str(c.get("model", "claude-opus-5-5"))


def arms(c: dict, update_id: int, now: dt.datetime | None = None) -> tuple[str, str | None]:
    """(speaking model, shadow model or None) for one batch of news: during a trial they alternate by batch."""
    t = trial(c, now)
    if not t:
        return model_for(c, now), None
    a, b = t["models"]
    return (a, b) if update_id % 2 else (b, a)


def spent(conn: sqlite3.Connection, t: dict) -> float:
    r = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM active_calls WHERE created_at >= ?", (store.iso(t["start"]),)).fetchone()
    return float(r[0])


def budget(conn: sqlite3.Connection, c: dict, now: dt.datetime | None = None, log=print) -> str:
    """'ok', or 'over' when the running trial's budget is spent. Pushes once to the phone when it nears the budget."""
    t = trial(c, now)
    if not t or not t.get("budget_usd"):
        return "ok"
    cap, used = float(t["budget_usd"]), spent(conn, t)
    if used >= cap:
        return "over"
    from core.db import kv_get, kv_set
    if used >= cap * float(t.get("warn_at", 0.8)) and kv_get(conn, WARNED_KEY) != f"{cap:.2f}":
        kv_set(conn, WARNED_KEY, f"{cap:.2f}")  # once per budget: raising it re-arms the warning
        try:
            from core.notify import push
            push.send(conn, "Owl trial nearing its budget", f"${used:.2f} of ${cap:.2f} spent on the Opus vs Sonnet trial. "
                      "Raise compare.budget_usd in apps/active/app.yaml, or tell the back end, to keep it going.",
                      url="settings.html#agent-mode", tag="active-budget", log=log)
        except Exception as e:  # noqa: BLE001  (no push device: the Settings card shows it too)
            log(f"active: budget push failed: {type(e).__name__}: {e}")
    return "ok"


def summary(conn: sqlite3.Connection, c: dict, pairs: int = 40) -> dict:
    """The trial so far: spend against budget, each model's numbers, and the latest pairs side by side."""
    t = c.get("compare") or {}
    start = store.parse(t.get("start"))
    if not start:
        return {"running": False}
    since = store.iso(start)
    stats = {}
    for r in conn.execute(
            "SELECT model, kind, outcome, COUNT(*) AS n, SUM(cost_usd) AS usd, SUM(tokens_in) AS tin, SUM(tokens_cached) AS tc,"
            " SUM(tokens_out) AS tout FROM active_calls WHERE kind IN ('think', 'shadow') AND created_at >= ? GROUP BY model, kind, outcome",
            (since,)):
        m = stats.setdefault(r["model"] or "?", {"calls": 0, "spoke": 0, "as_shadow": 0, "said": 0, "quiet": 0, "refused": 0,
                                                 "errors": 0, "usd": 0.0, "tokens_in": 0, "tokens_cached": 0, "tokens_out": 0, "words": 0})
        m["calls"] += r["n"]
        m["spoke" if r["kind"] == "think" else "as_shadow"] += r["n"]
        key = {"said": "said", "quiet": "quiet", "error": "errors"}.get(r["outcome"], "refused")
        m[key] += r["n"]
        m["usd"] += r["usd"] or 0
        m["tokens_in"] += r["tin"] or 0
        m["tokens_cached"] += r["tc"] or 0
        m["tokens_out"] += r["tout"] or 0
    for r in conn.execute("SELECT model, said FROM active_calls WHERE kind IN ('think', 'shadow') AND outcome = 'said' AND created_at >= ?", (since,)):
        if r["model"] in stats:
            stats[r["model"]]["words"] += len((r["said"] or "").split())
    for m in stats.values():
        m["usd"] = round(m["usd"], 4)
        m["usd_per_call"] = round(m["usd"] / m["calls"], 4) if m["calls"] else 0
        m["avg_words"] = round(m["words"] / m["said"], 1) if m["said"] else 0
    rows = conn.execute(
        "SELECT s.created_at AS at, s.update_id, l.model AS live_model, l.outcome AS live_outcome, l.said AS live_said, l.topic AS live_topic,"
        " l.cost_usd AS live_usd, s.model AS shadow_model, s.outcome AS shadow_outcome, s.said AS shadow_said, s.topic AS shadow_topic,"
        " s.cost_usd AS shadow_usd, s.note AS shadow_note FROM active_calls s JOIN active_calls l ON l.id = s.pair_id"
        " WHERE s.kind = 'shadow' AND s.created_at >= ? ORDER BY s.id DESC LIMIT ?", (since, pairs)).fetchall()
    tr = trial(c)
    used = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM active_calls WHERE created_at >= ?", (since,)).fetchone()[0]
    return {"running": bool(tr), "models": t.get("models") or [], "start": t.get("start"), "until": t.get("until"), "after": t.get("after"),
            "budget_usd": float(t.get("budget_usd") or 0), "spent_usd": round(float(used), 4), "stats": stats,
            "pairs": [dict(r) for r in rows]}
