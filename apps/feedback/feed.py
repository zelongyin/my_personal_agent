"""Every piece of feedback the owner gave, in one timeline, each with tags saying where it went.

The feedback stays where each piece keeps it; this piece only reads (its module file lists every table):
votes and notes (the frame's `feedback`, `notes`), Done marks (`mail`), event verdicts (`event_feedback`), owl ratings
(`active_ratings`), Board replies and Idea answers (`wiki/board.yaml`, `wiki/suggestions.yaml`), build requests (`inbox`)
and mail rules (`mail_rules`). Where each went comes from the receipts readers leave in the frame's `feedback_uses`
(core/feedback_uses.py), from the owl's own record of which ratings each memory update folded in, and from the build
inbox's link from a request to its round. Nothing here writes, and no other piece's code is imported.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import ROOT, settings

OWL_LOOK_RATINGS = 10   # the owl's looks carry its newest ratings not yet folded into its memory (apps/active/think.py)
OWL_DISTILL_EVERY = 15  # waiting ratings that start a memory update (apps/active/app.yaml distill.every)
ROUND_STATE = {"queued": "queued", "running": "building", "awaiting_approval": "ready to review", "done": "deployed",
               "failed": "failed", "discarded": "discarded", "undone": "undone"}


def _q(conn: sqlite3.Connection, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    """A read that a house without that table (a fresh fork, an older database) answers with nothing."""
    try:
        return conn.execute(sql, args).fetchall()
    except sqlite3.OperationalError:
        return []


def _when(ts: str | None, tz: ZoneInfo) -> dt.datetime | None:
    if not ts:
        return None
    if len(str(ts)) == 10:  # a bare date (Board replies, Idea answers): noon local, so it stays on its own day
        try:
            return dt.datetime.fromisoformat(str(ts) + "T12:00:00").replace(tzinfo=tz)
        except ValueError:
            return None
    try:
        t = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        try:
            t = dt.datetime.fromisoformat(str(ts)[:10] + "T12:00:00")  # a bare date (Board replies): noon local
            return t.replace(tzinfo=tz)
        except ValueError:
            return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(tz)


def _md(t: dt.datetime | None) -> str:
    return f"{t.strftime('%b')} {t.day}" if t else ""


def _tag(text: str, state: str, title: str = "") -> dict:
    """state: live (in use right now), done (acted on, finished), past (was used, no longer), waiting, none (nothing
    reads it yet), off (taken back, declined, ended)."""
    return {"text": text, "state": state, "title": title}


class Receipts:
    """What each reader used, from the frame's ledger. A reader's latest read is the newest receipt it left, so a piece
    of feedback last read then is in use now; one last read earlier dropped out of that reader's window."""

    def __init__(self, conn: sqlite3.Connection, tz: ZoneInfo, rounds: dict):
        self.tz, self.rounds = tz, rounds
        self.latest = {r["reader"]: r["at"] for r in _q(conn, "SELECT reader, MAX(last_at) AS at FROM feedback_uses GROUP BY reader")}
        self.by: dict[tuple[str, str], list] = {}
        for r in _q(conn, "SELECT reader, kind, ref, first_at, last_at, uses FROM feedback_uses ORDER BY first_at"):
            self.by.setdefault((r["kind"], r["ref"]), []).append(r)

    def tags(self, kind: str, ref) -> list[dict]:
        out = []
        for r in self.by.get((kind, str(ref)), []):
            reader, first, last = r["reader"], _when(r["first_at"], self.tz), _when(r["last_at"], self.tz)
            if reader.startswith("build round #"):
                n = reader.removeprefix("build round #")
                st = self.rounds.get(n)
                out.append(_tag(f"Build round #{n}" + (f", {st}" if st else ""), "done" if st == "deployed" else "past" if st else "done",
                                f"Read by build round #{n} on {_md(first)}"))
            elif r["last_at"] == self.latest.get(reader):
                out.append(_tag(f"In the {reader} now", "live", f"Read by the {reader} since {_md(first)}, {r['uses']} time{'s' if r['uses'] != 1 else ''}"))
            else:
                out.append(_tag(f"Was in the {reader} until {_md(last)}", "past",
                                f"Read by the {reader} from {_md(first)} to {_md(last)}; newer feedback has taken its place"))
        return out


def _rounds(conn: sqlite3.Connection) -> dict[str, str]:
    out = {}
    for r in _q(conn, "SELECT id, status, payload FROM jobs WHERE kind = 'repo-change'"):
        try:
            deployed = bool((json.loads(r["payload"] or "{}")).get("deploy"))
        except json.JSONDecodeError:
            deployed = False
        st = ROUND_STATE.get(r["status"], r["status"])
        out[str(r["id"])] = "deployed" if r["status"] == "done" and deployed else ("no changes" if r["status"] == "done" else st)
    return out


def _request_tags(conn: sqlite3.Connection, inbox_id: int | None, rounds: dict) -> list[dict]:
    """Where a build request stands: waiting, in round #N (and what became of it), dismissed or withdrawn."""
    if not inbox_id:
        return []
    r = (_q(conn, "SELECT id, handled_at, job_id FROM inbox WHERE id = ?", (inbox_id,)) or [None])[0]
    if r is None:
        return []
    if r["job_id"]:
        st = rounds.get(str(r["job_id"]))
        return [_tag(f"Request #{r['id']} → build round #{r['job_id']}" + (f", {st}" if st else ""), "done" if st == "deployed" else "past")]
    if r["handled_at"]:
        why = (_q(conn, "SELECT text FROM conversation WHERE inbox_id = ? AND role = 'system' ORDER BY id DESC LIMIT 1", (r["id"],)) or [None])[0]
        return [_tag(f"Request #{r['id']}, " + ("withdrawn" if why and "withdrawn" in why["text"] else "dismissed"), "off", why["text"] if why else "")]
    return [_tag(f"Request #{r['id']}, waiting for a build round", "waiting")]


def _source_label(src: str) -> str:
    return {"briefing-chat": "the Agent chat", "active-chat": "the owl's chat", "feedback-tab": "the Feedback tab",
            "owner-chat": "a session, for you", "ideas": "a Yes on an idea", "board": "a Board reply"}.get(src, src or "a door")


def timeline(conn: sqlite3.Connection, days: int = 30, now: dt.datetime | None = None, root: Path | None = None) -> dict:
    """The owner's feedback of the last `days` days, newest first, grouped by local day, each entry with its tags."""
    tz = ZoneInfo(settings().tz)
    now = now or dt.datetime.now(tz)
    since = (now - dt.timedelta(days=days)).astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S")
    root = root or ROOT
    rounds = _rounds(conn)
    rec = Receipts(conn, tz, rounds)
    out: list[dict] = []

    def add(kind: str, ref, at, text: str = "", subject: str = "", where: str = "", verdict=None, tags=None, empty: str = ""):
        t = _when(at, tz)
        if t is None or t < now - dt.timedelta(days=days):  # the files (Board, Ideas) are not filtered by their query
            return
        tags = tags or []
        if not tags:
            tags = [_tag(empty or "Nothing reads this yet", "none")]
        out.append({"kind": kind, "id": str(ref), "at": t.isoformat(), "day": t.date().isoformat(), "text": text or "",
                    "subject": subject or "", "where": where, "verdict": verdict, "tags": tags})

    # lines of profile.md that cite votes (the taste distiller's receipts, <!-- votes: 12, 15 -->), as the owner approved them
    in_profile = _profile_votes(root / "profile.md", now.date())
    # votes on papers, news and mail
    for r in _q(conn, "SELECT f.id, f.verdict, f.note, f.created_at, i.title, i.app, i.source FROM feedback f JOIN items i ON i.id = f.item_id"
                      " WHERE f.created_at >= ? ORDER BY f.created_at DESC", (since,)):
        where = "Mail" if r["app"] == "mailbox" else "Research" if r["source"] in ("arxiv", "journal") else "News"
        ptags = [_tag("In profile.md" if not until or until >= now.date().isoformat() else f"Was in profile.md until {until}",
                      "done" if not until or until >= now.date().isoformat() else "past", line)
                 for line, until in in_profile.get(r["id"], [])]
        add("vote", r["id"], r["created_at"], r["note"], r["title"], where, r["verdict"], ptags + rec.tags("vote", r["id"]),
            "Not read yet: the readers take your newest votes at their next run")
    # notes dropped in the chat or on the old drop box
    for r in _q(conn, "SELECT id, kind, text, url, created_at FROM notes WHERE deleted_at IS NULL AND created_at >= ? ORDER BY created_at DESC", (since,)):
        add("note", r["id"], r["created_at"], r["text"] or r["url"] or "(a picture)", "", "Note", None, rec.tags("note", r["id"]))
    # Done marks on mail: the triage learns what the owner deals with
    for r in _q(conn, "SELECT m.item_id, m.done_at, m.from_name, m.from_addr, m.priority, i.title FROM mail m JOIN items i ON i.id = m.item_id"
                      " WHERE m.done_at IS NOT NULL AND m.done_at >= ? ORDER BY m.done_at DESC", (since,)):
        add("done", r["item_id"], r["done_at"], "", f"{r['from_name'] or r['from_addr'] or ''}: {r['title']}", "Mail, marked done", None,
            rec.tags("done", r["item_id"]))
    # verdicts on events the mail put on the From the agent calendar
    for r in _q(conn, "SELECT google_id, verdict, note, summary, at FROM event_feedback WHERE at >= ? ORDER BY at DESC", (since,)):
        add("event", r["google_id"], r["at"], r["note"], r["summary"], "Calendar", r["verdict"], rec.tags("event", r["google_id"]),
            "Not read yet: the mail event finder reads it at the next mail check")
    # ratings on the owl's messages
    folded = {r["rating_id"]: r for r in _q(conn, "SELECT i.rating_id, d.id AS run, d.created_at FROM active_distill_inputs i"
                                                   " JOIN active_distills d ON d.id = i.run_id WHERE d.status = 'applied'")}
    waiting = [r["rid"] for r in _q(conn, "SELECT r.id AS rid FROM active_ratings r WHERE r.id = (SELECT MAX(id) FROM active_ratings"
                                          " WHERE message_id = r.message_id) AND (r.verdict != 0 OR COALESCE(r.note, '') != '')"
                                          " AND r.id NOT IN (SELECT rating_id FROM active_distill_inputs i JOIN active_distills d ON"
                                          " d.id = i.run_id WHERE d.status = 'applied') ORDER BY r.id DESC")]
    for r in _q(conn, "SELECT r.id, r.verdict, r.note, r.created_at, m.text FROM active_ratings r JOIN active_messages m ON m.id = r.message_id"
                      " WHERE r.created_at >= ? ORDER BY r.created_at DESC", (since,)):
        tags = []
        if r["id"] in folded:
            f = folded[r["id"]]
            tags.append(_tag(f"Folded into the owl's memory, update #{f['run']}", "done", f"on {_md(_when(f['created_at'], tz))}"))
        elif r["id"] in waiting:
            if waiting.index(r["id"]) < OWL_LOOK_RATINGS:
                tags.append(_tag("In the owl's looks now", "live", f"Each look carries your {OWL_LOOK_RATINGS} newest ratings not yet in its memory"))
            tags.append(_tag(f"Waiting for the owl's memory update ({len(waiting)} of {OWL_DISTILL_EVERY})", "waiting"))
        else:
            tags.append(_tag("Replaced by a later rating of the same message", "off"))
        add("rating", r["id"], r["created_at"], r["note"], r["text"], "The owl", r["verdict"], tags)
    # Board replies, on the items still on the Board and on those an agent closed (the board keeps them, with replies)
    board_items = [(it, "") for it in _board(root / "wiki" / "board.yaml")]
    board_items += [(it, str(it.get("closed") or "closed")) for it in _board(root / "wiki" / "board-closed.yaml", "closed")]
    for it, closed in board_items:
        role = it.get("role") or "backend"
        for n, rep in enumerate(it.get("replies") or []):
            if not isinstance(rep, dict) or not str(rep.get("text") or "").strip() or rep.get("by"):
                continue
            tags = [_tag(f"Sent to the {role} role", "done")] + ([_tag(f"Item closed {closed}", "past")] if closed else [])
            if rep.get("work"):
                hit = _q(conn, "SELECT id FROM inbox WHERE json_extract(attachments, '$[0].source') = 'board'"
                               " AND json_extract(attachments, '$[0].board_item') = ? AND text LIKE ? ORDER BY id DESC LIMIT 1",
                         (it.get("id"), "%" + str(rep["text"]).strip()[-60:]))
                tags += _request_tags(conn, hit[0]["id"] if hit else None, rounds) or [_tag("Added to the agents' work", "waiting")]
            add("reply", f"{it.get('id')}:{n}", rep.get("on"), str(rep["text"]), it.get("title") or it.get("text") or "", "Board", None, tags)
    # answers on Ideas: a Yes files a build request (shown below as that request); a No or a note goes to the role
    for it in _board(root / "wiki" / "suggestions.yaml"):
        st, note, who = it.get("status"), str(it.get("reply") or "").strip(), it.get("who") or "an agent"
        if st == "yes" or not (st == "no" or note):
            continue
        tags = [_tag(f"Declined; the {who} role reads it at its next task", "off")] if st == "no" else []
        if note:
            tags.append(_tag(f"Your note goes to the {who} role", "done"))
        add("answer", it.get("id"), it.get("replied") or it.get("since"), note, it.get("title") or it.get("text") or "",
            "Idea", -1 if st == "no" else None, tags)
    # build requests, from every door (a Yes on an idea files one)
    for r in _q(conn, "SELECT id, text, created_at, attachments FROM inbox WHERE created_at >= ? ORDER BY created_at DESC", (since,)):
        try:
            a = next((x for x in json.loads(r["attachments"] or "[]") if isinstance(x, dict) and x.get("type") == "build_request"), {})
        except json.JSONDecodeError:
            a = {}
        src = a.get("source") or ""
        if src == "board":  # shown under its Board reply
            continue
        add("request", r["id"], r["created_at"], r["text"], "", "Build request, from " + _source_label(src), None,
            _request_tags(conn, r["id"], rounds))
    # mail rules the owner set
    today = now.date().isoformat()
    for r in _q(conn, "SELECT id, match, priority, push, until, note, source, created_at, removed_at FROM mail_rules WHERE created_at >= ?"
                      " ORDER BY created_at DESC", (since,)):
        if r["removed_at"]:
            tags = [_tag(f"Removed {_md(_when(r['removed_at'], tz))}", "off")]
        elif (r["until"] or "") < today:
            tags = [_tag(f"Ended {r['until']}", "off")]
        else:
            tags = [_tag(f"Mail triage follows it until {r['until']}", "live", ("pushes each match" if r["push"] else "no push"))]
        add("rule", r["id"], r["created_at"], r["note"] or "", f"mail whose sender, address, list or subject contains “{r['match']}”",
            "Mail rule, " + ("set with the owl" if r["source"] == "owl" else "set in the app"), None, tags)

    out.sort(key=lambda e: e["at"], reverse=True)
    groups: dict[str, list] = {}
    for e in out:
        groups.setdefault(e["day"], []).append(e)
    today_d, yday = now.date(), now.date() - dt.timedelta(days=1)
    day_list = []
    for d, es in groups.items():
        dd = dt.date.fromisoformat(d)
        label = ("Today, " if dd == today_d else "Yesterday, " if dd == yday else "") + f"{dd.strftime('%a %b')} {dd.day}"
        day_list.append({"day": d, "label": label, "entries": es, "counts": _counts(es)})
    return {"days": day_list, "counts": _counts(out), "readers": _readers(rec, tz), "since_days": days,
            "stats": stats(out, now, days),
            "profile": "Nothing folds your feedback into profile.md yet. The readers above take your newest feedback straight into"
                       " their prompts; turning it into lasting lines in the taste file is approved request #16 (distill-with-receipts)."}


def search(conn: sqlite3.Connection, q: str, limit: int = 60, now: dt.datetime | None = None, root: Path | None = None) -> dict:
    """Everything the owner said in the last year whose words, subject or place hold every word of `q` (case-insensitive),
    newest first: "what did I say about EBPG?" across votes, notes, events, ratings, replies, requests and rules."""
    words = [w for w in re.findall(r"[\w-]+", str(q or "").lower()) if w][:8]
    if not words:
        return {"q": q, "entries": [], "n": 0}
    hits = []
    for d in timeline(conn, 365, now=now, root=root)["days"]:
        for e in d["entries"]:
            hay = " ".join((e.get("text") or "", e.get("subject") or "", e.get("where") or "")).lower()
            if all(w in hay for w in words):
                hits.append(e)
    return {"q": q, "entries": hits[:limit], "n": len(hits)}


RANK = ("live", "done", "past", "waiting", "none", "off")  # an entry's outcome is its most active tag


def outcome(e: dict) -> str:
    states = [t.get("state") for t in e.get("tags") or []]
    return next((s for s in RANK if s in states), "none")


def stats(es: list[dict], now: dt.datetime, days: int) -> dict:
    """Plain counts for the Trends fold, from the same entries (no model): one bar per day, a row per week (Monday
    first, newest first), outcomes by an entry's most active tag, and the verdict balance."""
    first = now.date() - dt.timedelta(days=days - 1)
    per_day = {(first + dt.timedelta(days=i)).isoformat(): 0 for i in range(days)}
    weeks: dict[str, dict] = {}
    for e in es:
        if e["day"] in per_day:
            per_day[e["day"]] += 1
        d = dt.date.fromisoformat(e["day"])
        w = (d - dt.timedelta(days=d.weekday())).isoformat()
        row = weeks.setdefault(w, {"week": w, "n": 0, "up": 0, "down": 0, "words": 0})
        row["n"] += 1
        row["up"] += e.get("verdict") == 1
        row["down"] += e.get("verdict") == -1
        row["words"] += bool((e.get("text") or "").strip())
    oc: dict[str, int] = {s: 0 for s in RANK}
    for e in es:
        oc[outcome(e)] += 1
    return {"per_day": [{"day": k, "n": v} for k, v in per_day.items()],
            "weeks": sorted(weeks.values(), key=lambda r: r["week"], reverse=True),
            "outcomes": oc, "total": len(es), "used": oc["live"] + oc["done"] + oc["past"],
            "up": sum(e.get("verdict") == 1 for e in es), "down": sum(e.get("verdict") == -1 for e in es),
            "words": sum(bool((e.get("text") or "").strip()) for e in es)}


def _counts(es: list[dict]) -> dict:
    c: dict[str, int] = {}
    for e in es:
        c[e["kind"]] = c.get(e["kind"], 0) + 1
    return c


def _readers(rec: Receipts, tz: ZoneInfo) -> list[dict]:
    """Who reads feedback, and when each last did: the receipts' readers, build rounds left out."""
    return [{"reader": k, "last": _md(_when(v, tz)) + " " + (_when(v, tz).strftime("%H:%M") if _when(v, tz) else "")}
            for k, v in sorted(rec.latest.items()) if not k.startswith("build round #")]


def _profile_votes(path: Path, today: dt.date) -> dict[int, list[tuple[str, str]]]:
    """{vote id: [(the profile line, its until-date or "")]} from the receipts the taste distiller writes into profile.md
    lines the owner approved ("Prefers hardware readout papers <!-- votes: 12, 15 -->", "(until 2026-11-30) …")."""
    import re
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    out: dict[int, list[tuple[str, str]]] = {}
    for ln in text.splitlines():
        m = re.search(r"<!--\s*votes:\s*([\d,\s]+)-->", ln)
        if not m:
            continue
        until = (re.search(r"\(until (\d{4}-\d{2}-\d{2})\)", ln) or [None, ""])[1]
        line = re.sub(r"<!--.*?-->", "", ln).strip(" -*")
        for v in re.findall(r"\d+", m.group(1)):
            out.setdefault(int(v), []).append((line[:200], until))
    return out


def _board(path: Path, key: str = "items") -> list[dict]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    return [it for it in (raw.get(key) or []) if isinstance(it, dict)]
