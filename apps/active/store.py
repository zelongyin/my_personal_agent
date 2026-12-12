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



def _chat_effort() -> str:
    """The effort the answers run at (the Agent chat's, apps/briefing/app.yaml chat.effort)."""
    try:
        from apps.briefing import chat as bchat
        return str(bchat.cfg().get("effort") or "")
    except Exception:  # noqa: BLE001
        return ""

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

VOICE_KEY = "active.voice"  # the owner's pick of the owl's voice (app.yaml voices); unset = app.yaml voice


def voices(c: dict | None = None) -> dict[str, dict]:
    """app.yaml voices: name → {label, how, sample}; 'plain' (the voice as built) is always there."""
    v = dict((c if c is not None else cfg()).get("voices") or {})
    v.setdefault("plain", {"label": "As now", "how": "", "sample": ""})
    return {k: {"label": str(x.get("label") or k), "how": str(x.get("how") or ""), "sample": str(x.get("sample") or "")}
            for k, x in v.items() if isinstance(x, dict)}


def voice(conn: sqlite3.Connection | None, c: dict | None = None) -> tuple[str, str]:
    """(name, how) of the voice the owl writes in now: the owner's pick, else app.yaml's default, else plain."""
    from core.db import kv_get

    c = c if c is not None else cfg()
    vs = voices(c)
    name = (kv_get(conn, VOICE_KEY) if conn is not None else None) or str(c.get("voice") or "plain")
    name = name if name in vs else "plain"
    return name, vs[name]["how"]


UNCAP_KEY = "active.uncapped_day"  # the local date on which the owner lifted the owl's spending caps


def uncapped(conn: sqlite3.Connection, now: dt.datetime | None = None) -> bool:
    """The owner said "no cap today": the dollar caps (thinking, answering, the trial's budget) do not apply until local
    midnight. The count caps (thoughts a day, steps a batch) still do, so a loop cannot run away."""
    from core.db import kv_get
    day = (now or utcnow()).astimezone(tz()).date().isoformat()
    return kv_get(conn, UNCAP_KEY) == day


def set_uncapped(conn: sqlite3.Connection, on: bool) -> None:
    from core.db import kv_set
    kv_set(conn, UNCAP_KEY, utcnow().astimezone(tz()).date().isoformat() if on else "")


def is_on(conn: sqlite3.Connection) -> bool:
    """The owl is the default since 2026-12-04 (the owner: "make the beta version the default"): on unless the owner
    switched it off in Settings, Agent."""
    from core.db import kv_get
    try:
        return kv_get(conn, MODE_KEY) != "0"
    except sqlite3.OperationalError:  # no kv table yet: on, like a fresh house
        return True


def set_on(conn: sqlite3.Connection, on: bool) -> bool:
    from core.db import kv_set
    kv_set(conn, MODE_KEY, "1" if on else "0")
    return on


# ---- the chat -----------------------------------------------------------------------------------------------------

def add_message(conn: sqlite3.Connection, role: str, text: str, *, topic: str | None = None, refs: list[str] | None = None,
                update_id: int | None = None, image: str | None = None, model: str | None = None, tokens_in: int = 0,
                tokens_out: int = 0, cost_usd: float = 0.0, route: str | None = None, headline: str | None = None,
                pic: str | None = None, asks: list[str] | None = None, parent_id: int | None = None, via: str | None = None) -> int:
    """One line in the chat, or with `parent_id` a comment in that post's thread. An owl post also carries a headline,
    a picture and up to two asks (the Home feed)."""
    if role not in ROLES:
        raise ValueError(role)
    mid = conn.execute("INSERT INTO active_messages(role, text, topic, refs, update_id, image, model, tokens_in, tokens_out, cost_usd, route,"
                       " headline, pic, asks, parent_id, via) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (role, text, topic, json.dumps(refs) if refs else None, update_id, image, model, tokens_in, tokens_out,
                        round(cost_usd, 6), route, headline or None, pic or None, json.dumps(asks[:2]) if asks else None,
                        parent_id, "public" if via == "public" else None)).lastrowid
    conn.commit()
    return int(mid)


PREVIEW = "preview"  # model of messages placed by hand to show the chat (a test's outputs): shown, never part of the owl's memory


def _msg(r: sqlite3.Row) -> dict:
    d = {"id": r["id"], "role": r["role"], "text": r["text"], "topic": r["topic"], "reaction": r["reaction"],
         "image": r["image"], "created_at": r["created_at"], "preview": r["model"] == PREVIEW, "model": r["model"],
         "route": r["route"] if "route" in r.keys() else None}
    keys = r.keys()
    for k in ("headline", "pic", "pushed_at", "parent_id", "done_at", "via"):
        if k in keys and r[k] is not None:
            d[k] = r[k]
    if "asks" in keys and r["asks"]:
        try:
            d["asks"] = [str(a) for a in json.loads(r["asks"])][:2]
        except (ValueError, TypeError):
            pass
    if "cleared" in r.keys() and r["cleared"]:  # its topic is marked cleared (request #30)
        d["cleared"] = True
    if "fb_verdict" in r.keys() and (r["fb_verdict"] or r["fb_note"]):  # 0 with no comment = taken back
        d["feedback"] = {"verdict": r["fb_verdict"] or 0, "note": r["fb_note"] or ""}
    if "drafts" in r.keys() and r["drafts"]:
        try:
            pending = json.loads(r["drafts"])
        except json.JSONDecodeError:
            pending = {}
        if pending:
            d["drafts"] = pending
    return d


DRAFT_KINDS = ("draft", "event_draft", "mail_rule_draft", "reminder_draft",  # a build request, a calendar change, a mail rule, a reminder
               "calendar_rule_draft",  # a change to a calendar filter rule (request #38)
               "todo_draft",  # a new line for the to-do list (request #43)
               "event_draft_2", "event_draft_3", "event_draft_4", "event_draft_5")  # more calendar drafts in one answer


def set_drafts(conn: sqlite3.Connection, mid: int, drafts: dict) -> None:
    """Keep the drafts an answer offered, so the chat shows them again until the owner taps one of their buttons.
    A draft that could not be made (an {"error": …}) is said once and not kept."""
    keep = {k: v for k, v in drafts.items() if k in DRAFT_KINDS and v and not (isinstance(v, dict) and v.get("error"))}
    conn.execute("UPDATE active_messages SET drafts = ? WHERE id = ?", (json.dumps(keep) if keep else None, mid))
    conn.commit()


def pending_draft(conn: sqlite3.Connection, mid: int, kind: str) -> tuple[dict | None, int | None]:
    """(a draft still waiting with this message, the post whose thread the message is in), as the house kept them."""
    r = conn.execute("SELECT drafts, parent_id FROM active_messages WHERE id = ?", (mid,)).fetchone()
    if r is None or not r["drafts"]:
        return None, None
    d = json.loads(r["drafts"]).get(kind)
    return (d if isinstance(d, dict) else None), r["parent_id"]


def resolve_draft(conn: sqlite3.Connection, mid: int, kind: str) -> bool:
    """The owner answered a draft (saved it or said not now): it is no longer shown. False when there was none."""
    r = conn.execute("SELECT drafts FROM active_messages WHERE id = ?", (mid,)).fetchone()
    if r is None or not r["drafts"]:
        return False
    pending = json.loads(r["drafts"])
    if kind not in pending:
        return False
    pending.pop(kind)
    conn.execute("UPDATE active_messages SET drafts = ? WHERE id = ?", (json.dumps(pending) if pending else None, mid))
    conn.commit()
    return True


CURRENT_RATING = ("SELECT r.message_id, r.verdict, r.note FROM active_ratings r"
                  " WHERE r.id = (SELECT MAX(id) FROM active_ratings WHERE message_id = r.message_id)")
MSG_SQL = ("SELECT m.*, f.verdict AS fb_verdict, f.note AS fb_note, (m.role = 'agent' AND EXISTS (SELECT 1 FROM active_cleared c"
           " WHERE c.topic = m.topic AND c.lifted_at IS NULL)) AS cleared FROM active_messages m"
           f" LEFT JOIN ({CURRENT_RATING}) f ON f.message_id = m.id")


def thread(conn: sqlite3.Connection, after: int = 0, limit: int = 60) -> list[dict]:
    """The current chat (Refresh puts it away), oldest first; only messages after `after` when given."""
    skip = (OWNER_POST, *FEED_ONLY) if feed_on(conn) else (OWNER_POST,)  # with the feed on, briefings and notices live there
    rows = conn.execute(MSG_SQL + f" WHERE m.archived_at IS NULL AND m.parent_id IS NULL AND COALESCE(m.model, '') NOT IN ({','.join('?' * len(skip))})"
                        " AND m.id > ? ORDER BY m.id DESC LIMIT ?", (*skip, after, limit)).fetchall()
    return [_msg(r) for r in reversed(rows)]  # a post's comments live in its thread (post()), not in the chat; so do the owner's posts


# ---- the Home feed: the owl's posts, each with its thread (owner 2026-12-04; wiki/notes/home-feed.md) -------------------

FEED_KEY = "active.feed"  # "1": Home shows the feed (Settings, Home); the owl then also adds a topic's updates as comments
NOT_POSTS = ("preview", "push")  # a placed preview, and a copy of a push notification, are chat lines, not posts
OWNER_POST = "owner-post"  # model of a post the owner wrote on the feed (owner, 2026-12-04): the owl answers in its thread
NOTICE = "notice"  # model of a post that gathers one kind of push notification for one day; each push is a comment under it
FEED_ONLY = ("briefing", NOTICE)  # with the feed on, these are posts only, never chat lines (owner, 2026-12-07)
NOTICE_KINDS = {"mail": "Priority mail", "construction": "Construction", "build": "Construction", "round": "Construction",
                "reminder": "Reminders", "calendar": "Calendar"}
IS_POST = "(m.role = 'agent' OR (m.role = 'owner' AND m.model = 'owner-post'))"


def feed_on(conn: sqlite3.Connection) -> bool:
    from core.db import kv_get
    try:
        return kv_get(conn, FEED_KEY) == "1"
    except sqlite3.OperationalError:
        return False


LEAD = re.compile(r"^(?:(?:heads up|also worth an? (?:read|look)|worth an? (?:read|look)|fyi|btw|quick one|update|ok(?:ay)?|oof|nice|"
                  r"hmm+|whoa|wow|ooh)\s*[:,!.\u2014\u2013-]+\s*)+", re.I)
JOIN = {"and", "but", "so", "with", "which", "that", "while", "since", "because", "after"}
SMALL = {"to", "a", "an", "the", "of", "on", "in", "for", "at", "by", "and", "or"}


def headline_of(m: dict) -> str:
    """The post's headline. An older post without one gets its first sentence without a lead-in such as "heads up:",
    cut at the last comma or clause within twelve words."""
    if m.get("headline"):
        return m["headline"]
    text = LEAD.sub("", (m.get("text") or "").strip().split("\n", 1)[0])
    words = re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0].rstrip(".!").split()
    if len(words) > 12:
        punct = [i for i in range(4, 13) if re.search(r"[,;:\u2014\u2013]$", words[i - 1])]
        joins = [i for i in range(4, 12) if words[i].lower() in JOIN]
        cut = (punct or joins or [0])[-1]
        if cut:
            words = words[:cut]
        else:
            words = words[:10]
            while len(words) > 4 and words[-1].lower() in SMALL:
                words.pop()
            words[-1] += "\u2026"
    h = " ".join(words).rstrip(",;:\u2014\u2013")
    return h[:1].upper() + h[1:] if words and re.fullmatch(r"[a-z]+", words[0]) else h  # not a name like qibocal-mcp


def teaser(text: str, headline: str) -> str:
    """The card's line under the headline: the text without the headline it begins with, so the card does not say it
    twice. A headline cut mid-sentence ("…") keeps the whole text."""
    t = LEAD.sub("", (text or "").strip())
    h = (headline or "").strip()
    if h and not h.endswith("\u2026") and t.lower().startswith(h.lower()):
        rest = t[len(h):].lstrip(" ,;:.!?\n\u2014\u2013-")
        if rest:
            return rest[:1].upper() + rest[1:]
    return (text or "").strip()


def comments(conn: sqlite3.Connection, post_id: int) -> list[dict]:
    return [_msg(r) for r in conn.execute(MSG_SQL + " WHERE m.parent_id = ? ORDER BY m.id", (post_id,))]


def _post_row(conn: sqlite3.Connection, r: sqlite3.Row) -> dict:
    d = _msg(r)
    d["headline"] = headline_of(d)
    d["teaser"] = teaser(d["text"], d["headline"])
    d["refs"] = json.loads(r["refs"]) if r["refs"] else []
    n, last = conn.execute("SELECT COUNT(*), MAX(created_at) FROM active_messages WHERE parent_id = ?", (r["id"],)).fetchone()
    d["comments"], d["active_at"] = int(n), max(last or "", d["created_at"])
    d["pushed"] = bool(d.get("pushed_at"))
    d["pinned"] = r["model"] == "briefing"  # the feed labels it Morning briefing; it sorts by time like the rest
    d["mine"] = r["role"] == "owner"  # the owner's own post
    d["notice"] = r["model"] == NOTICE  # a day's notifications of one kind, gathered (the feed labels it by its kind)
    if d["notice"]:
        d["notice_label"] = NOTICE_KINDS.get((r["topic"] or "notice:house:").split(":")[1], "Notifications")
        d["last_id"] = int(conn.execute("SELECT COALESCE(MAX(id), ?) FROM active_messages WHERE parent_id = ?", (r["id"], r["id"])).fetchone()[0])
    return d


def _posts(conn: sqlite3.Connection, days: int, done: bool, limit: int) -> list[dict]:
    since = iso(utcnow() - dt.timedelta(days=days))
    rows = conn.execute(MSG_SQL + f" WHERE {IS_POST} AND m.parent_id IS NULL AND m.created_at >= ?"
                        f" AND m.done_at IS {'NOT ' if done else ''}NULL"
                        f" AND COALESCE(m.model, '') NOT IN ({','.join('?' * len(NOT_POSTS))}) ORDER BY m.id DESC LIMIT ?",
                        (since, *NOT_POSTS, limit * 2)).fetchall()
    posts, brief = [], False
    for r in rows:  # newest first; only the newest briefing, the older ones are stale
        if r["model"] == "briefing" and not done:
            if brief:
                continue
            brief = True
        posts.append(_post_row(conn, r))
    if not done:  # a gathered post rises with its newest notification, as a thread with a new reply would
        posts.sort(key=lambda p: p["active_at"] if p["notice"] else p["created_at"], reverse=True)
    return posts[:limit]


def feed(conn: sqlite3.Connection, days: int = 3, limit: int = 30) -> list[dict]:
    """The owl's posts of the last `days`, newest first (the owner, 2026-12-04), without the ones the owner marked
    done."""
    return _posts(conn, days, False, limit)


def feed_done(conn: sqlite3.Connection, days: int = 7, limit: int = 20) -> list[dict]:
    """The posts the owner marked done, folded under the feed with Undo: the latest done first."""
    return sorted(_posts(conn, days, True, limit), key=lambda p: p.get("done_at") or "", reverse=True)


def set_done(conn: sqlite3.Connection, post_id: int, done: bool = True) -> bool:
    """The owner's Done on a post (or Undo). False when it is not an owl post."""
    cur = conn.execute(f"UPDATE active_messages AS m SET done_at = ? WHERE m.id = ? AND {IS_POST} AND m.parent_id IS NULL",
                       (iso(utcnow()) if done else None, int(post_id)))
    conn.commit()
    return cur.rowcount > 0


def post(conn: sqlite3.Connection, post_id: int) -> dict | None:
    """One post with its thread. None when it is not an owl post."""
    r = conn.execute(MSG_SQL + f" WHERE m.id = ? AND {IS_POST} AND m.parent_id IS NULL", (int(post_id),)).fetchone()
    if r is None:
        return None
    d = _post_row(conn, r)
    d["thread"] = comments(conn, d["id"])
    return d


def notice_kind(tag: str) -> str:
    """The kind of a push from its tag: mail-11602 → mail, construction → construction, reminder-7 → reminder."""
    k = re.sub(r"[-_:]?\d+$", "", str(tag or "").strip()).split("-")[0].lower()
    return k or "house"


def _plain(title: str) -> str:
    """A push title without its leading emoji, for the summary lines."""
    return re.sub(r"^[^\w\[(]+", "", str(title or "")).strip()


def _gist(kind: str, title: str, body: str) -> tuple[str, str]:
    """What one push is about, as (head, detail), so a notice post's headline says the content, not who sent it
    (owner, 2026-12-09: "Priority mail: noreply" said nothing). A mail push's title is "⚡ sender: subject", so its head
    is the subject and its detail "sender: summary"; a reminder's title only says when it was booked, so its head is the
    reminder's own words. Anything else keeps its title."""
    t, b = _plain(title), str(body or "").strip()
    if kind == "mail" and ": " in t:
        sender, subject = t.split(": ", 1)
        return subject, f"{sender}: {b}" if b else sender
    if kind == "reminder" and b:
        return b, t
    return t or b[:80], b


def _old_gist(kind: str, line: str) -> tuple[str, str]:
    """A push filed before comments kept their title (2026-12-09): split back out of "title: body" as well as can be."""
    if kind == "mail":
        sender, _, rest = _plain(line).partition(": ")
        return (rest[:80].rstrip() + ("\u2026" if len(rest) > 80 else "")) if rest else sender, sender
    return _plain(line.split(": ", 1)[0]) or _plain(line)[:80], ""


def summarize_notice(conn: sqlite3.Connection, pid: int, kind: str, detail: str = "") -> None:
    """The post's headline and text from its pushes: one push says its head and detail; several say the newest head
    and how many more, over a list of heads. The card's label already names the kind. `detail`: the newest push's, when
    the caller has it; else its whole line."""
    rows = conn.execute("SELECT text, headline FROM active_messages WHERE parent_id = ? AND model = 'push' ORDER BY id DESC", (pid,)).fetchall()
    gists = [(r[1], detail if i == 0 and detail else _plain(r[0])) if r[1] else _old_gist(kind, r[0]) for i, r in enumerate(rows)]
    if not gists:
        return
    n = len(gists)
    if n == 1:
        headline, text = gists[0][0], gists[0][1] or gists[0][0]
    else:
        headline = f"{gists[0][0]}, and {n - 1} more"
        text = "\n".join("• " + h for h, _ in gists[:5]) + (f"\n…and {n - 5} more in the thread" if n > 5 else "")
    conn.execute("UPDATE active_messages SET headline = ?, text = ? WHERE id = ?", (headline[:200], text, pid))


def notice(conn: sqlite3.Connection, tag: str, title: str, body: str, delivered: bool = True, pushed: bool = True) -> tuple[int, int]:
    """File one push notification on the Home feed (owner, 2026-12-07): today's post for its kind gets it as a comment,
    and the post's headline and text become a summary of all of them (summarize_notice). A kind's post the owner marked
    done starts a new one. `pushed`: False for news the house files without a push (an event it added), which leaves the
    post out of the day's push count. Returns (post id, comment id). Every field is data, shown as written."""
    kind = notice_kind(tag)
    label = NOTICE_KINDS.get(kind, kind.replace("_", " ").capitalize())
    day = utcnow().astimezone(tz()).date().isoformat()
    key = f"notice:{kind}:{day}"
    title, body = str(title or "").strip(), str(body or "").strip()
    late = "" if delivered or not pushed else " (the push did not reach a phone)"
    line = (f"{title}: {body}" if title and body else title or body) + late
    r = conn.execute("SELECT id FROM active_messages WHERE topic = ? AND model = ? AND parent_id IS NULL AND done_at IS NULL"
                     " ORDER BY id DESC LIMIT 1", (key, NOTICE)).fetchone()
    pid = int(r[0]) if r else add_message(conn, "agent", label, topic=key, model=NOTICE, headline=label)
    head, detail = _gist(kind, title, body)
    cid = add_message(conn, "house", line, parent_id=pid, model="push", headline=head[:200] or None)
    if pushed:
        conn.execute("UPDATE active_messages SET pushed_at = COALESCE(pushed_at, ?) WHERE id = ?", (iso(utcnow()), pid))
    summarize_notice(conn, pid, kind, detail + late)
    conn.commit()
    return pid, cid


def set_pushed(conn: sqlite3.Connection, mid: int) -> None:
    conn.execute("UPDATE active_messages SET pushed_at = ? WHERE id = ?", (iso(utcnow()), mid))
    conn.commit()


def pushes_today(conn: sqlite3.Connection) -> int:
    start = dt.datetime.now(tz()).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(dt.UTC)
    return int(conn.execute("SELECT COUNT(*) FROM active_messages WHERE pushed_at >= ?", (iso(start),)).fetchone()[0])


# ---- the owner's ratings: appended, never changed ---------------------------------------------------------------------

def set_feedback(conn: sqlite3.Connection, mid: int, verdict: int, note: str = "") -> dict | None:
    """Rate one owl message (1 useful, -1 not, 0 a comment only) with an optional comment. Every rating is a new row;
    the latest per message counts, and 0 with no comment takes it back. Nothing the owner gave is ever overwritten.
    Returns the message, or None when it is not the owl's."""
    r = conn.execute("SELECT id, model FROM active_messages WHERE id = ? AND role IN ('agent', 'reply')", (mid,)).fetchone()
    if r is None:
        return None
    from core.items import clean_lines

    note = clean_lines(note)[:500]
    conn.execute("INSERT INTO active_ratings(message_id, verdict, note, model) VALUES (?,?,?,?)", (mid, verdict, note or None, r["model"]))
    conn.commit()
    return _msg(conn.execute(MSG_SQL + " WHERE m.id = ?", (mid,)).fetchone())


WAITING = ("SELECT c.rating_id, c.message_id, c.verdict, c.note, c.created_at, m.text, m.role, m.update_id, m.refs FROM"
           " (SELECT r.id AS rating_id, r.message_id, r.verdict, r.note, r.created_at FROM active_ratings r"
           "  WHERE r.id = (SELECT MAX(id) FROM active_ratings WHERE message_id = r.message_id)) c"
           " JOIN active_messages m ON m.id = c.message_id"
           " WHERE (c.verdict != 0 OR COALESCE(c.note, '') != '')"
           " AND c.rating_id NOT IN (SELECT i.rating_id FROM active_distill_inputs i JOIN active_distills d ON d.id = i.run_id"
           "                         WHERE d.status = 'applied')")


def recent_feedback(conn: sqlite3.Connection, n: int = 10) -> list[dict]:
    """The latest ratings not yet folded into the memory, newest first, with what was rated."""
    return [dict(r) for r in conn.execute(WAITING + " ORDER BY c.rating_id DESC LIMIT ?", (n,))]


def waiting_count(conn: sqlite3.Connection) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM ({WAITING})").fetchone()[0])


# ---- the owl's memory: rules, skills and a short summary, every version kept -----------------------------------------

MEMORY_MAX = 30  # rules in the prompt; past this a new one waits for the next memory update
SKILLS = ("seminars", "papers", "news", "markets", "mail", "calendar", "todo")
MEM_COLS = "id, text, source, origin, created_at, retired_at, kind, name, run_id, retired_by"


def memory(conn: sqlite3.Connection, include_retired: bool = False) -> list[dict]:
    """The rules (one standing wish each), oldest first."""
    q = f"SELECT {MEM_COLS} FROM active_memory WHERE COALESCE(kind, 'rule') = 'rule'"
    return [dict(r) for r in conn.execute(q + ("" if include_retired else " AND retired_at IS NULL") + " ORDER BY id")]


def skills(conn: sqlite3.Connection) -> dict[str, dict]:
    """{kind of news: its live playbook row}."""
    return {r["name"]: dict(r) for r in conn.execute(f"SELECT {MEM_COLS} FROM active_memory WHERE kind = 'skill' AND retired_at IS NULL ORDER BY id")}


def summary(conn: sqlite3.Connection) -> str:
    r = conn.execute("SELECT text FROM active_memory WHERE kind = 'summary' AND retired_at IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    return r["text"] if r else ""


def _mem_row(conn: sqlite3.Connection, mid: int) -> dict:
    return dict(conn.execute(f"SELECT {MEM_COLS} FROM active_memory WHERE id = ?", (mid,)).fetchone())


def remember(conn: sqlite3.Connection, text: str, source: str = "chat", origin: str = "", run_id: int | None = None) -> dict | None:
    """Add one rule; None when it is empty, already there in other words, or the rules are full."""
    text = " ".join((text or "").split()).strip(" .")[:240]
    if len(text) < 4:
        return None
    live = memory(conn)
    if len(live) >= MEMORY_MAX or any(overlap(text, m["text"]) >= 0.8 for m in live):
        return None
    mid = conn.execute("INSERT INTO active_memory(text, source, origin, kind, run_id) VALUES (?,?,?,'rule',?)",
                       (text, source, (origin or "")[:500] or None, run_id)).lastrowid
    conn.commit()
    return _mem_row(conn, mid)


def forget(conn: sqlite3.Connection, what: str | int, run_id: int | None = None) -> dict | None:
    """Retire one rule, by id or by its words (the closest live rule, if close enough). It stays on record."""
    live = memory(conn)
    if isinstance(what, int) or str(what).isdigit():
        hit = next((m for m in live if m["id"] == int(what)), None)
    else:
        scored = sorted(((overlap(str(what), m["text"]), m) for m in live), key=lambda x: -x[0])
        hit = scored[0][1] if scored and scored[0][0] >= 0.5 else None
    if hit:
        conn.execute("UPDATE active_memory SET retired_at = ?, retired_by = ? WHERE id = ?", (iso(utcnow()), run_id, hit["id"]))
        conn.commit()
    return hit


def restore(conn: sqlite3.Connection, mid: int) -> dict | None:
    """Bring a retired rule back (the record of its retirement stays in the history of the memory)."""
    r = conn.execute("SELECT id FROM active_memory WHERE id = ? AND retired_at IS NOT NULL AND COALESCE(kind, 'rule') = 'rule'", (mid,)).fetchone()
    if r is None or len(memory(conn)) >= MEMORY_MAX:
        return None
    new = conn.execute("INSERT INTO active_memory(text, source, origin, kind) SELECT text, 'owner', 'restored #' || id, 'rule'"
                       " FROM active_memory WHERE id = ?", (mid,)).lastrowid
    conn.commit()
    return _mem_row(conn, new)


def set_doc(conn: sqlite3.Connection, kind: str, name: str, text: str, run_id: int | None) -> dict | None:
    """Write a new version of a skill or the summary: the old one is retired, never changed. "" retires it."""
    now = iso(utcnow())
    conn.execute("UPDATE active_memory SET retired_at = ?, retired_by = ? WHERE kind = ? AND name = ? AND retired_at IS NULL",
                 (now, run_id, kind, name))
    row = None
    if text.strip():
        mid = conn.execute("INSERT INTO active_memory(text, source, kind, name, run_id) VALUES (?, 'distill', ?, ?, ?)",
                           (text.strip(), kind, name, run_id)).lastrowid
        row = _mem_row(conn, mid)
    conn.commit()
    return row


def memory_history(conn: sqlite3.Connection, limit: int = 60) -> list[dict]:
    """Every version of every part of the memory, newest change first, for Settings and for rolling back."""
    return [dict(r) for r in conn.execute(f"SELECT {MEM_COLS} FROM active_memory ORDER BY COALESCE(retired_at, created_at) DESC LIMIT ?", (limit,))]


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
    """Chats put away by Refresh, newest first: [{ended, turns: [{role, text, created_at}], messages: [...]}]. `turns` is the
    old chat's shape (owner | agent); `messages` are full chat messages, so a past chat can be shown as it looked."""
    rows = conn.execute(MSG_SQL + " WHERE m.archived_at IS NOT NULL ORDER BY m.archived_at DESC, m.id").fetchall()
    out: list[dict] = []
    for r in rows:
        if not out or out[-1]["ended"] != r["archived_at"]:
            if len(out) == limit:
                break
            out.append({"ended": r["archived_at"], "turns": [], "messages": []})
        out[-1]["turns"].append({"role": "owner" if r["role"] == "owner" else "agent", "text": r["text"], "created_at": r["created_at"]})
        out[-1]["messages"].append(_msg(r))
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


# ---- cleared topics (request #30): the owner says "this is cleared", and the owl stays quiet on it until it changes ----

WHEN = re.compile(r"\b(?:mon|tue|wed|thu|fri|sat|sun)\w* \d{1,2}:\d{2}\b|\s+", re.I)  # when an alert arrived is not what it says


def alert_text(line: str) -> str:
    """A source line without the time it came in: the same alert sent again reads the same."""
    return WHEN.sub(" ", str(line or "")).strip().lower()


def cleared(conn: sqlite3.Connection) -> list[dict]:
    """The topics cleared and not lifted, newest first, with the lines of the items they rested on."""
    out = []
    for r in conn.execute("SELECT * FROM active_cleared WHERE lifted_at IS NULL ORDER BY id DESC LIMIT 40"):
        d = dict(r)
        d["lines"] = json.loads(d["lines"] or "[]")
        out.append(d)
    return out


def cleared_topic(conn: sqlite3.Connection, key: str) -> dict | None:
    return next((c for c in cleared(conn) if c["topic"] == key), None)


def clear(conn: sqlite3.Connection, mid: int | None = None, *, topic: str = "", source: str = "button") -> dict | None:
    """Mark the topic of the owl's message `mid` (or the topic `topic`) cleared. Keeps the lines of the items the owl
    rested on, so the same alert arriving again is recognised. None when there is no such topic."""
    if mid:
        m = conn.execute("SELECT id, topic, text, refs FROM active_messages WHERE id = ? AND role = 'agent'", (mid,)).fetchone()
        if m is None or not m["topic"]:
            return None
        topic, gist, keys = m["topic"], m["text"], json.loads(m["refs"] or "[]")
    else:
        t = conn.execute("SELECT key, gist, refs FROM active_topics WHERE key = ?", (topic,)).fetchone()
        if t is None:
            return None
        gist, keys = t["gist"], json.loads(t["refs"] or "[]")
        m = conn.execute("SELECT id FROM active_messages WHERE role = 'agent' AND topic = ? ORDER BY id DESC LIMIT 1", (topic,)).fetchone()
        mid = m["id"] if m else None
    have = cleared_topic(conn, topic)
    if have:
        return have
    title = (conn.execute("SELECT title FROM active_topics WHERE key = ?", (topic,)).fetchone() or [topic])[0]
    lines = [r["line"] for k in keys for r in conn.execute("SELECT line FROM active_seen WHERE key = ?", (k,)) if r["line"]]
    conn.execute("INSERT INTO active_cleared(topic, title, gist, lines, message_id, source) VALUES (?,?,?,?,?,?)",
                 (topic, title, gist, json.dumps(lines, ensure_ascii=False), mid, source))
    conn.commit()
    return cleared_topic(conn, topic)


def lift(conn: sqlite3.Connection, topic: str, by: str = "owner") -> bool:
    """The topic is no longer cleared: the owner took it back, or the owl raised a real change ("change: …")."""
    n = conn.execute("UPDATE active_cleared SET lifted_at = ?, lifted_by = ? WHERE topic = ? AND lifted_at IS NULL",
                     (iso(utcnow()), by[:300], topic)).rowcount
    conn.commit()
    return n > 0


def pieces_since(conn: sqlite3.Connection, since: dt.datetime) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM active_messages WHERE role = 'agent' AND created_at >= ? AND COALESCE(model, '') NOT IN (?, ?)",
                            (iso(since), PREVIEW, NOTICE)).fetchone()[0])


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
    """End a batch. Everything in it counts as seen, shown or not: with a few messages a day, the owl picks the best of a
    batch and lets the rest go, instead of working through a long tail in batch after batch."""
    mark_seen(conn, u.get("items") or [])
    u.update(status="done", end_note=note, finished_at=iso(utcnow()), next_at=None)
    save_update(conn, u)


def last_finished(conn: sqlite3.Connection) -> dt.datetime | None:
    r = conn.execute("SELECT MAX(finished_at) FROM active_updates WHERE status = 'done' AND pieces > 0").fetchone()
    return parse(r[0]) if r and r[0] else None


# ---- cost and the lab notebook --------------------------------------------------------------------------------------

def record_call(conn: sqlite3.Connection, kind: str, outcome: str, *, update_id: int | None = None, message_id: int | None = None,
                model: str | None = None, prompt_version: str | None = None, topic: str | None = None, note: str | None = None,
                tokens_in: int = 0, tokens_cached: int = 0, tokens_out: int = 0, cost_usd: float = 0.0, said: str | None = None,
                pair_id: int | None = None, prompt: str | None = None, answer: str | None = None, thought: str | None = None) -> int:
    cid = conn.execute("INSERT INTO active_calls(kind, outcome, update_id, message_id, model, prompt_version, topic, note, tokens_in,"
                       " tokens_cached, tokens_out, cost_usd, said, pair_id, prompt, answer, thought) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (kind, outcome, update_id, message_id, model, prompt_version, topic, (note or "")[:500] or None, tokens_in,
                        tokens_cached, tokens_out, round(cost_usd, 6), said, pair_id, prompt, answer, thought or None)).lastrowid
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
    """The latest model calls with what came of them, for Settings → Agent and the trial's review."""
    rows = conn.execute("SELECT c.*, COALESCE(m.text, c.said) AS said FROM active_calls c LEFT JOIN active_messages m ON m.id = c.message_id"
                        " ORDER BY c.id DESC LIMIT ?", (limit,)).fetchall()
    return [{"id": r["id"], "at": r["created_at"], "kind": r["kind"], "outcome": r["outcome"], "topic": r["topic"], "note": r["note"],
             "said": r["said"], "model": r["model"], "tokens_in": r["tokens_in"], "tokens_cached": r["tokens_cached"],
             "tokens_out": r["tokens_out"], "cost_usd": r["cost_usd"], "pair_id": r["pair_id"],
             "trace": bool(r["prompt"] or r["answer"] or r["thought"])} for r in rows]


def call_detail(conn: sqlite3.Connection, cid: int) -> dict | None:
    """One model call in full: what it saw, its reasoning summary, its answer, and the call answered beside it."""
    r = conn.execute("SELECT * FROM active_calls WHERE id = ?", (cid,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    pair = conn.execute("SELECT id, kind, model, outcome, said, thought, answer, cost_usd FROM active_calls WHERE pair_id = ? OR id = ?",
                        (cid, r["pair_id"] or -1)).fetchall()
    d["pairs"] = [dict(x) for x in pair if x["id"] != cid]
    return d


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
    from . import route

    return {"enabled": is_on(conn), "messages": thread(conn, after), "today": today(conn), "uncapped": uncapped(conn),
            "answer_model": route.picked(conn, c),
            "answer_labels": route.labels(_chat_effort()),
            "caps": {"pieces_per_day": int(lim.get("pieces_per_day", 30)), "cost_usd_day": cap, "reply_usd_day": rcap},
            "thinking": bool(u), "next_at": u.get("next_at") if u else None,
            "model": (f"{compare.arms(c, 1)[0]} speaks, {compare.arms(c, 1)[1]} kept aside" if t.get("speaker") in t["models"]
                      else " vs ".join(t["models"])) if t else compare.model_for(c), "trial": trial}
