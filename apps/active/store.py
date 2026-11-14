"""The active agent's own records: the on/off flag, its chat, what it has seen, the topics it raised, its updates and
every model call. Nothing here touches the Agent chat's tables, so the mode can be switched off without a trace there."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import settings

APP_YAML = Path(__file__).with_name("app.yaml")
MODE_KEY = "active.enabled"
ROLES = ("agent", "owner", "reply", "house")


def cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text(encoding="utf-8")) or {}


def sub(c: dict, key: str) -> dict:
    return c.get(key) or {}


def tz() -> ZoneInfo:
    return ZoneInfo(settings().tz)


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.UTC)


def day_start(now: dt.datetime | None = None) -> str:
    """UTC ISO time of the start of the owner's local day."""
    local = (now or utcnow()).astimezone(tz())
    return iso(dt.datetime.combine(local.date(), dt.time.min, tz()))


# ---- the switch ---------------------------------------------------------------------------------------------------

def is_on(conn: sqlite3.Connection) -> bool:
    from core.db import kv_get
    try:
        return kv_get(conn, MODE_KEY) == "1"
    except sqlite3.OperationalError:  # no kv table yet: a fresh database is off
        return False


def set_on(conn: sqlite3.Connection, on: bool) -> bool:
    from core.db import kv_set
    kv_set(conn, MODE_KEY, "1" if on else "0")
    return on


# ---- the chat -----------------------------------------------------------------------------------------------------

def add_message(conn: sqlite3.Connection, role: str, text: str, *, topic: str | None = None, refs: list[str] | None = None,
                update_id: int | None = None, image: str | None = None, model: str | None = None, tokens_in: int = 0,
                tokens_out: int = 0, cost_usd: float = 0.0) -> int:
    if role not in ROLES:
        raise ValueError(role)
    mid = conn.execute("INSERT INTO active_messages(role, text, topic, refs, update_id, image, model, tokens_in, tokens_out, cost_usd)"
                       " VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (role, text, topic, json.dumps(refs) if refs else None, update_id, image, model, tokens_in, tokens_out,
                        round(cost_usd, 6))).lastrowid
    conn.commit()
    return int(mid)


PREVIEW = "preview"  # model of messages placed by hand to show the chat (a test's outputs): shown, never part of the owl's memory


def _msg(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "role": r["role"], "text": r["text"], "topic": r["topic"], "reaction": r["reaction"],
            "image": r["image"], "created_at": r["created_at"], "preview": r["model"] == PREVIEW}


def thread(conn: sqlite3.Connection, after: int = 0, limit: int = 60) -> list[dict]:
    """The current chat (Refresh puts it away), oldest first; only messages after `after` when given."""
    rows = conn.execute("SELECT * FROM active_messages WHERE archived_at IS NULL AND id > ? ORDER BY id DESC LIMIT ?",
                        (after, limit)).fetchall()
    return [_msg(r) for r in reversed(rows)]


def set_reaction(conn: sqlite3.Connection, mid: int, emoji: str) -> None:
    conn.execute("UPDATE active_messages SET reaction = ? WHERE id = ?", (emoji, mid))
    conn.commit()


def refresh(conn: sqlite3.Connection) -> int:
    """Blank the chat: every current message is kept, with archived_at set. Topics and what was seen stay, so the
    owl does not start repeating itself after a refresh. Returns how many messages were put away."""
    n = conn.execute("UPDATE active_messages SET archived_at = ? WHERE archived_at IS NULL", (iso(utcnow()),)).rowcount
    conn.commit()
    return n


def history(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    """Chats put away by Refresh, newest first: [{ended, turns: [{role, text, created_at}]}] (the old chat's shape)."""
    rows = conn.execute("SELECT archived_at, role, text, created_at, reaction FROM active_messages WHERE archived_at IS NOT NULL"
                        " ORDER BY archived_at DESC, id").fetchall()
    out: list[dict] = []
    for r in rows:
        if not out or out[-1]["ended"] != r["archived_at"]:
            if len(out) == limit:
                break
            out.append({"ended": r["archived_at"], "turns": []})
        out[-1]["turns"].append({"role": "owner" if r["role"] == "owner" else "agent", "text": r["text"], "created_at": r["created_at"]})
    return out


def last_owner_at(conn: sqlite3.Connection) -> dt.datetime | None:
    r = conn.execute("SELECT MAX(created_at) FROM active_messages WHERE role = 'owner'").fetchone()
    return parse(r[0]) if r and r[0] else None


# ---- what it has seen and said --------------------------------------------------------------------------------------

def seen(conn: sqlite3.Connection, keys: list[str]) -> dict[str, tuple[str, str]]:
    """{key: (fingerprint, line)} for the keys already shown to the owl."""
    out: dict[str, tuple[str, str]] = {}
    for i in range(0, len(keys), 400):
        chunk = keys[i:i + 400]
        q = ",".join("?" * len(chunk))
        for r in conn.execute(f"SELECT key, fp, line FROM active_seen WHERE key IN ({q})", chunk):
            out[r["key"]] = (r["fp"], r["line"] or "")
    return out


def mark_seen(conn: sqlite3.Connection, items: list[dict]) -> None:
    now = iso(utcnow())
    conn.executemany("INSERT INTO active_seen(key, fp, line, seen_at) VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE SET"
                     " fp = excluded.fp, line = excluded.line, seen_at = excluded.seen_at",
                     [(it["key"], it["fp"], it.get("line", ""), now) for it in items])
    conn.commit()


def covered(conn: sqlite3.Connection, days: int, limit: int) -> list[dict]:
    since = iso(utcnow() - dt.timedelta(days=days))
    return [dict(r) for r in conn.execute("SELECT key, title, gist, n, last_at FROM active_topics WHERE last_at >= ?"
                                          " ORDER BY last_at DESC LIMIT ?", (since, limit))]


def topic(conn: sqlite3.Connection, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM active_topics WHERE key = ?", (key,)).fetchone()
    return dict(r) if r else None


def remember_topic(conn: sqlite3.Connection, key: str, title: str, gist: str, refs: list[str]) -> None:
    now = iso(utcnow())
    conn.execute("INSERT INTO active_topics(key, title, gist, refs, n, first_at, last_at) VALUES (?,?,?,?,1,?,?)"
                 " ON CONFLICT(key) DO UPDATE SET title = excluded.title, gist = excluded.gist, refs = excluded.refs,"
                 " n = active_topics.n + 1, last_at = excluded.last_at", (key, title, gist, json.dumps(refs), now, now))
    conn.commit()


def recent_pieces(conn: sqlite3.Connection, n: int = 30) -> list[str]:
    return [r[0] for r in conn.execute("SELECT text FROM active_messages WHERE role = 'agent' AND COALESCE(model, '') != ?"
                                       " ORDER BY id DESC LIMIT ?", (PREVIEW, n))]


# ---- updates: one burst of new information --------------------------------------------------------------------------

def _upd(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k, empty in (("items", []), ("left", []), ("look", [])):
        try:
            d[k] = json.loads(d[k]) if d[k] else empty
        except json.JSONDecodeError:
            d[k] = empty
    return d


def open_update(conn: sqlite3.Connection) -> dict | None:
    return _upd(conn.execute("SELECT * FROM active_updates WHERE status = 'open' ORDER BY id DESC LIMIT 1").fetchone())


def get_update(conn: sqlite3.Connection, uid: int) -> dict | None:
    return _upd(conn.execute("SELECT * FROM active_updates WHERE id = ?", (uid,)).fetchone())


def new_update(conn: sqlite3.Connection, trigger: str, items: list[dict], next_at: dt.datetime) -> dict:
    uid = conn.execute("INSERT INTO active_updates(trigger, items, next_at) VALUES (?,?,?)",
                       (trigger, json.dumps(items, ensure_ascii=False), iso(next_at))).lastrowid
    conn.commit()
    return get_update(conn, int(uid))


def save_update(conn: sqlite3.Connection, u: dict) -> None:
    conn.execute("UPDATE active_updates SET trigger = ?, items = ?, left = ?, look = ?, pieces = ?, steps = ?, status = ?, next_at = ?,"
                 " end_note = ?, finished_at = ? WHERE id = ?",
                 (u.get("trigger"), json.dumps(u.get("items") or [], ensure_ascii=False), json.dumps(u.get("left") or [], ensure_ascii=False),
                  json.dumps(u.get("look") or []), u.get("pieces", 0), u.get("steps", 0), u.get("status", "open"), u.get("next_at"),
                  u.get("end_note"), u.get("finished_at"), u["id"]))
    conn.commit()


def close_update(conn: sqlite3.Connection, u: dict, note: str) -> None:
    u.update(status="done", end_note=note, finished_at=iso(utcnow()), next_at=None)
    save_update(conn, u)


# ---- cost and the lab notebook --------------------------------------------------------------------------------------

def record_call(conn: sqlite3.Connection, kind: str, outcome: str, *, update_id: int | None = None, message_id: int | None = None,
                model: str | None = None, prompt_version: str | None = None, topic: str | None = None, note: str | None = None,
                tokens_in: int = 0, tokens_cached: int = 0, tokens_out: int = 0, cost_usd: float = 0.0, said: str | None = None,
                pair_id: int | None = None, prompt: str | None = None) -> int:
    cid = conn.execute("INSERT INTO active_calls(kind, outcome, update_id, message_id, model, prompt_version, topic, note, tokens_in,"
                       " tokens_cached, tokens_out, cost_usd, said, pair_id, prompt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (kind, outcome, update_id, message_id, model, prompt_version, topic, (note or "")[:500] or None, tokens_in,
                        tokens_cached, tokens_out, round(cost_usd, 6), said, pair_id, prompt)).lastrowid
    conn.commit()
    return int(cid)


def today(conn: sqlite3.Connection, now: dt.datetime | None = None) -> dict:
    """The local day so far: pieces said, dollars spent thinking and answering."""
    since = day_start(now)
    pieces = conn.execute("SELECT COUNT(*) FROM active_messages WHERE role = 'agent' AND created_at >= ? AND COALESCE(model, '') != ?",
                          (since, PREVIEW)).fetchone()[0]
    rows = conn.execute("SELECT kind, COALESCE(SUM(cost_usd), 0) AS usd, COUNT(*) AS n FROM active_calls WHERE created_at >= ?"
                        " GROUP BY kind", (since,)).fetchall()
    by = {r["kind"]: (float(r["usd"]), int(r["n"])) for r in rows}
    think, shadow = by.get("think", (0.0, 0))[0], by.get("shadow", (0.0, 0))[0]
    rep, rep_shadow = by.get("reply", (0.0, 0))[0], by.get("reply_shadow", (0.0, 0))[0]
    return {"pieces": int(pieces), "think_usd": round(think + shadow, 4), "shadow_usd": round(shadow, 4),  # a trial's shadow counts too
            "reply_usd": round(rep + rep_shadow, 4), "reply_shadow_usd": round(rep_shadow, 4), "calls": sum(n for _, n in by.values())}


def notebook(conn: sqlite3.Connection, limit: int = 40) -> list[dict]:
    """The latest model calls with what came of them, for Settings → Agent (beta) and the experiment's review."""
    rows = conn.execute("SELECT c.*, COALESCE(m.text, c.said) AS said FROM active_calls c LEFT JOIN active_messages m ON m.id = c.message_id"
                        " ORDER BY c.id DESC LIMIT ?", (limit,)).fetchall()
    return [{"id": r["id"], "at": r["created_at"], "kind": r["kind"], "outcome": r["outcome"], "topic": r["topic"], "note": r["note"],
             "said": r["said"], "model": r["model"], "tokens_in": r["tokens_in"], "tokens_cached": r["tokens_cached"],
             "tokens_out": r["tokens_out"], "cost_usd": r["cost_usd"]} for r in rows]


WORD = re.compile(r"[\w']+", re.UNICODE)


def words(s: str) -> set[str]:
    return {w.lower() for w in WORD.findall(s or "") if len(w) > 2}


def overlap(a: str, b: str) -> float:
    """Share of the smaller message's words found in the other one (0..1)."""
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / min(len(wa), len(wb))


def state(conn: sqlite3.Connection, after: int = 0) -> dict:
    """What the Home chat needs: whether the mode is on, the current chat, today's counts and the next step."""
    from . import compare

    c = cfg()
    lim = sub(c, "limits")
    u = open_update(conn)
    t = compare.trial(c)
    trial = {"models": t["models"], "until": iso(t["until"]), "spent_usd": round(compare.spent(conn, t), 4),
             "budget_usd": float(t.get("budget_usd") or 0)} if t else None
    cap = float((t or {}).get("cost_cap_usd_day") or lim.get("cost_cap_usd_day", 0.3))
    rcap = float((t or {}).get("reply_cost_cap_usd_day") or lim.get("reply_cost_cap_usd_day", 0.3))
    return {"enabled": is_on(conn), "messages": thread(conn, after), "today": today(conn),
            "caps": {"pieces_per_day": int(lim.get("pieces_per_day", 30)), "cost_usd_day": cap, "reply_usd_day": rcap},
            "thinking": bool(u), "next_at": u.get("next_at") if u else None,
            "model": (f"{compare.arms(c, 1)[0]} speaks, {compare.arms(c, 1)[1]} kept aside" if t.get("speaker") in t["models"]
                      else " vs ".join(t["models"])) if t else compare.model_for(c), "trial": trial}
