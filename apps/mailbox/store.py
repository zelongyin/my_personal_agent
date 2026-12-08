"""Store fetched mail: an items row (app='mailbox', searchable) plus the mail row with body and triage."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3

from core.items import Item, insert_item, iso, save_scores, utcnow

from .imap import Mail
from .text import snippet

APP = "mailbox"
_PREFIX = re.compile(r"^((re|fwd?|aw|wg)\s*:\s*)+", re.I)


def dupe_key(from_addr: str | None, title: str | None) -> tuple[str, str]:
    """Messages from the same address with the same subject (ignoring Re:/Fwd: and spacing) are copies of one another,
    e.g. Google's four identical "Security alert" mails for one sign-in."""
    subject = _PREFIX.sub("", " ".join((title or "").split())).strip().lower()
    return ((from_addr or "").lower(), subject)


COPY_WINDOW_HOURS = 48  # a weekly newsletter with a constant subject must not fold across weeks


def _ts(s: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None
    except ValueError:
        return None


def _near(a: str | None, b: str | None) -> bool:
    ta, tb = _ts(a), _ts(b)
    return ta is None or tb is None or abs(ta - tb) <= dt.timedelta(hours=COPY_WINDOW_HOURS)


def collapse(rows: list[dict]) -> list[dict]:
    """Fold copies (same `dupe_key`, same status, sent within `COPY_WINDOW_HOURS` of each other) into the first row seen,
    which gains `copies` (total count) and `copy_ids` (the item ids folded in). Rows are expected newest first."""
    first: dict[tuple, dict] = {}
    out: list[dict] = []
    for r in rows:
        k = (*dupe_key(r.get("from_addr"), r.get("title")), r.get("status"))
        if k[1] and k in first and _near(first[k].get("published_at"), r.get("published_at")):
            first[k]["copies"] += 1
            first[k]["copy_ids"].append(r["item_id"])
            continue
        r.setdefault("copies", 1)
        r.setdefault("copy_ids", [])
        first[k] = r
        out.append(r)
    return out


def last_uid(conn: sqlite3.Connection, account: str, folder: str, uidvalidity: int | None = None) -> int | None:
    if uidvalidity is None:
        r = conn.execute("SELECT MAX(uid) AS u FROM mail WHERE account=? AND folder=?", (account, folder)).fetchone()
    else:
        r = conn.execute("SELECT MAX(uid) AS u FROM mail WHERE account=? AND folder=? AND uidvalidity=?", (account, folder, uidvalidity)).fetchone()
    return r["u"] if r and r["u"] is not None else None


def save(conn: sqlite3.Connection, account: str, folder: str, mails: list[Mail]) -> list[int]:
    """Insert new messages; returns the new item ids. Duplicates (same Message-ID or uid) are skipped."""
    new_ids: list[int] = []
    for m in mails:
        if conn.execute("SELECT 1 FROM mail WHERE account=? AND folder=? AND uidvalidity=? AND uid=?",
                        (account, folder, m.uidvalidity, m.uid)).fetchone():
            continue
        it = Item(app=APP, source="gmail", external_id=m.external_id, url=m.gmail_url, title=m.subject,
                  abstract=snippet(m.text, 1500), authors=[m.from_name or m.from_addr], published_at=m.date,
                  raw=None, extra={"from": m.from_addr, "from_name": m.from_name, "list": m.list_name, "labels": m.labels,
                                   "thread": m.thread_id, "account": account})
        row = conn.execute("SELECT id FROM items WHERE app=? AND source=? AND external_id=?", (APP, "gmail", it.external_id)).fetchone()
        if row:
            continue
        item_id = insert_item(conn, it, f"mail:{m.uidvalidity}:{m.uid}")  # the frame's item store; mail's own key, no content-hash folding
        conn.execute(
            "INSERT INTO mail(item_id, account, folder, uidvalidity, uid, thread_id, message_id, from_addr, from_name, to_addrs,"
            " list_id, labels, body_text, body_html) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (item_id, account, folder, m.uidvalidity, m.uid, m.thread_id, m.message_id, m.from_addr, m.from_name,
             json.dumps(m.to), m.list_id, json.dumps(m.labels, ensure_ascii=False), m.text[:60000], m.html[:400000] if m.html else None))
        new_ids.append(item_id)
    conn.commit()
    return new_ids


def untriaged_ids(conn: sqlite3.Connection, limit: int = 300) -> list[int]:
    return [r["item_id"] for r in conn.execute("SELECT item_id FROM mail WHERE priority IS NULL ORDER BY item_id LIMIT ?", (limit,))]


def apply_triage(conn: sqlite3.Connection, run_id: int, rows, model: str, prompt_version: str) -> None:
    for t in rows:
        conn.execute("UPDATE mail SET priority=?, kind=?, summary=?, needs_reply=?, event=? WHERE item_id=?",
                     (t.priority, t.kind, t.summary, 1 if t.needs_reply else 0,
                      json.dumps(t.event.model_dump(), ensure_ascii=False) if getattr(t, "event", None) else None, int(t.id)))
        save_scores(conn, [(int(t.id), run_id, t.priority, t.summary, json.dumps([t.kind]), 0, model, prompt_version)], commit=False)
    conn.commit()


def copies_of(conn: sqlite3.Connection, item_id: int) -> list[int]:
    """Item ids of the other messages shown folded into this one (same sender, subject and status)."""
    me = conn.execute("SELECT m.account, m.from_addr, m.status, i.title, i.published_at FROM mail m JOIN items i ON i.id=m.item_id"
                      " WHERE m.item_id=?", (item_id,)).fetchone()
    if not me:
        return []
    key = dupe_key(me["from_addr"], me["title"])
    if not key[1]:
        return []
    rows = conn.execute("SELECT m.item_id, i.title, i.published_at FROM mail m JOIN items i ON i.id=m.item_id"
                        " WHERE m.account=? AND lower(m.from_addr)=? AND m.status=? AND m.item_id<>?",
                        (me["account"], key[0], me["status"], item_id)).fetchall()
    return [r["item_id"] for r in rows if dupe_key(key[0], r["title"]) == key and _near(me["published_at"], r["published_at"])]


def set_status(conn: sqlite3.Connection, item_id: int, done: bool, with_copies: bool = True) -> dict:
    """Mark a message done (or reopen it). Copies shown folded into it on the page move with it."""
    ids = [item_id, *(copies_of(conn, item_id) if with_copies else [])]
    conn.execute(f"UPDATE mail SET status=?, done_at=? WHERE item_id IN ({','.join('?' * len(ids))})",
                 ("done" if done else "open", iso(utcnow()) if done else None, *ids))
    conn.commit()
    r = conn.execute("SELECT status, done_at FROM mail WHERE item_id=?", (item_id,)).fetchone()
    return dict(r) if r else {}


def on_calendar(conn: sqlite3.Connection) -> set[int]:
    """Messages whose event is on a calendar: written to it by the house, or found there already."""
    return {r[0] for r in conn.execute("SELECT item_id FROM mail_events WHERE google_id <> '' OR note LIKE 'already%'")}


def mark_on_calendar(conn: sqlite3.Connection, rows: list[dict]) -> list[dict]:
    """Set `on_cal` on each listed row (a folded copy counts for the row it was folded into)."""
    ids = on_calendar(conn)
    for r in rows:
        r["on_cal"] = r["item_id"] in ids or any(i in ids for i in r.get("copy_ids") or [])
    return rows


def listing(conn: sqlite3.Connection, limit_done: int = 60, since: str | None = None) -> list[dict]:
    """Newest first; copies of one message (see `dupe_key`) folded into one row with `copies`.

    `since` is a local date (YYYY-MM-DD): only messages sent on or after it, so the page does not carry the
    whole mailbox. The rows left out stay in the archive; this is what is listed, not what is kept."""
    rows = conn.execute(
        "SELECT m.*, i.title, i.url, i.published_at, i.abstract,"
        " (SELECT verdict FROM feedback f WHERE f.item_id = m.item_id) AS verdict"
        " FROM mail m JOIN items i ON i.id = m.item_id"
        " WHERE ? IS NULL OR substr(i.published_at, 1, 10) >= ?"
        " ORDER BY i.published_at DESC, m.item_id DESC", (since, since)).fetchall()
    out, n_done = [], 0
    for r in collapse([dict(r) for r in rows]):
        r["labels"] = json.loads(r.get("labels") or "[]")
        r["to_addrs"] = json.loads(r.get("to_addrs") or "[]")
        r.pop("body_html", None)
        if r["status"] == "done":
            n_done += 1
            if n_done > limit_done:
                continue
        out.append(r)
    return out


# ---- bundles: similar mail as one card with a short summary (owner, 2026-12-07) ----------------------------------------

BUNDLE_MIN_RULE = 2   # mail matched by the same rule of the owner's, from this many messages on
BUNDLE_MIN_LIST = 3   # mail from one mailing list, from this many on (one person's mails are never bundled)
_TAGS = re.compile(r"^\s*(?:(?:re|fwd?|aw|wg)\s*:\s*|\[[^\]]{1,40}\]\s*)+", re.I)


def short_subject(title: str | None) -> str:
    """A subject without its reply marks and bracket tags: "[NEMO] [EBL: EBPG 2] EBPG 2 UP" → "EBPG 2 UP"."""
    t = _TAGS.sub("", title or "").strip()
    return t or (title or "").strip()


def bundle_key(r: dict, rule_names: dict[int, str]) -> tuple[str, str] | None:
    """(key, label) of the bundle a message belongs to: the first of the owner's rules that matched it, else its list."""
    try:
        ids = [int(i) for i in json.loads(r.get("rules") or "[]")]
    except (ValueError, TypeError):
        ids = []
    for i in ids:
        if i in rule_names:  # keyed on the rule's words: an "EBPG" rule set again later is the same bundle
            label = rule_names[i]
            return "rule-" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:60], label
    if r.get("list_id"):
        from .imap import list_display
        return "list-" + re.sub(r"[^a-z0-9]+", "-", (r["list_id"] or "").lower()).strip("-")[:60], list_display(r["list_id"])
    return None


def _day(ts: str) -> str:
    """A stored UTC time as the owner's local date, "Dec 7", for a bundle's span (sortable within a year)."""
    from zoneinfo import ZoneInfo

    from core.config import settings
    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    t = (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(ZoneInfo(settings().tz))
    return t.strftime("%m-%d|") + f"{t.strftime('%b')} {t.day}"


def bundles(rows: list[dict], rule_names: dict[int, str]) -> list[dict]:
    """The rows as they are listed, with similar ones folded into a bundle at the place of its first member:
    {"bundle": True, key, label, n, rows, top (highest priority), first, last (local times), summary}. The summary is
    code-made from the newest subjects, so it costs nothing. Rows are kept in order inside a bundle."""
    keys = [bundle_key(r, rule_names) for r in rows]
    count: dict[str, int] = {}
    for k in keys:
        if k:
            count[k[0]] = count.get(k[0], 0) + 1

    def bundled(k) -> bool:
        return bool(k) and count[k[0]] >= (BUNDLE_MIN_RULE if k[0].startswith("rule-") else BUNDLE_MIN_LIST)

    out: list[dict] = []
    at: dict[str, dict] = {}
    for r, k in zip(rows, keys, strict=True):
        if not bundled(k):
            out.append(r)
            continue
        b = at.get(k[0])
        if b is None:
            b = at[k[0]] = {"bundle": True, "key": k[0], "label": k[1], "rows": []}
            out.append(b)
        b["rows"].append(r)
    for b in at.values():
        rs = b["rows"]
        b["n"] = len(rs)
        b["top"] = max((x.get("priority") or 0) for x in rs)
        days = sorted(_day(x.get("published_at")) for x in rs if x.get("published_at"))
        b["first"], b["last"] = (days[0].split("|")[1], days[-1].split("|")[1]) if days else ("", "")
        newest = sorted(rs, key=lambda x: x.get("published_at") or "", reverse=True)
        seen, subs = set(), []
        for x in newest:
            s = short_subject(x.get("title"))
            if s.lower() not in seen:
                seen.add(s.lower())
                subs.append(s)
            if len(subs) == 3:
                break
        b["summary"] = " · ".join(subs) + (" …" if len({short_subject(x.get('title')).lower() for x in rs}) > 3 else "")
    return out
