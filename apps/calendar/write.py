"""Add or change an event on the owner's own Google calendars, after the owner confirms a draft (the Agent chat's owl
proposes one; nothing is written until the owner taps Add to calendar or Save change).

Only Google calendars the owner owns or may write are writable (accessRole owner/writer: Gmail, Plassys, …); shared or
subscribed ones (holidays, LINQS) and the Stanford (Exchange) calendars, which arrive as published .ics feeds, stay read-only. After a write the event is put
into the local `events` table at once, so the Work pages show it before the next sync replaces it with Google's copy.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from zoneinfo import ZoneInfo

from core.config import secret, settings

from . import google

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
PREFIX = "Google · "  # how the sync names Google calendars in `events`
CLIENT = None  # tests set a fake google.Client


class WriteError(Exception):
    """Something the owner should read: a bad draft, a read-only calendar, or Google refusing."""


def _client():
    return CLIENT or google.Client(secret("GMAIL_CLIENT_ID", required=True), secret("GMAIL_CLIENT_SECRET", required=True),
                                   secret("GMAIL_REFRESH_TOKEN", required=True))


def writable(client) -> dict[str, str]:
    """{display name: Google calendar id} for the calendars the owner may write, named as the Work page names them."""
    out = {}
    for c in client._get("/users/me/calendarList").get("items", []):
        if c.get("hidden") or c.get("deleted") or c.get("accessRole") not in ("owner", "writer"):
            continue
        out["Gmail" if c.get("primary") else (c.get("summaryOverride") or c.get("summary") or c["id"])] = c["id"]
    return out


def check(draft: dict, tz: ZoneInfo, today: dt.date | None = None) -> dict:
    """A clean draft or WriteError. Fields: action add|edit|delete, ref (events.id for edit and delete), calendar, title,
    date YYYY-MM-DD, start/end HH:MM (empty for all day), all_day, location. A delete needs only its ref. The Calendar
    page also sends `notes`, the Notes box's whole new text (only when changed), and on an edit `exact`: its Place is
    written as given, so an emptied box clears it (owner, 2026-12-07)."""
    d = {k: str(draft.get(k) or "").strip() for k in ("action", "calendar", "title", "date", "end_date", "start", "end", "location", "description")}
    d["all_day"], d["ref"] = bool(draft.get("all_day")), int(draft.get("ref") or 0)
    if d["action"] not in ("add", "edit", "delete"):
        raise WriteError("the draft must add, edit or delete an event")
    if d["action"] in ("edit", "delete") and not d["ref"]:
        raise WriteError("which event? the draft has no event to change")
    if d["action"] == "delete":
        return d | {"date": "", "end_date": "", "start": "", "end": ""}
    if not d["title"] and d["action"] == "add":
        raise WriteError("the event needs a title")
    if not DATE.match(d["date"]):
        raise WriteError("the date must be YYYY-MM-DD")
    day = dt.date.fromisoformat(d["date"])
    today = today or dt.datetime.now(tz).date()
    if not (today - dt.timedelta(days=1) <= day <= today + dt.timedelta(days=400)):
        raise WriteError("that date is out of range")
    if d["end_date"] in ("", d["date"]):
        d["end_date"] = ""
    elif not DATE.match(d["end_date"]) or not (day < dt.date.fromisoformat(d["end_date"]) <= day + dt.timedelta(days=60)):
        raise WriteError("the last day must be after the first, within 60 days")
    multi = bool(d["end_date"])
    if not d["all_day"]:
        if not TIME.match(d["start"]):
            raise WriteError("a timed event needs a start time HH:MM (or make it all day)")
        if not d["end"]:
            d["end"] = (dt.datetime.combine(day, dt.time.fromisoformat(d["start"])) + dt.timedelta(hours=1)).strftime("%H:%M")
        if not TIME.match(d["end"]) or (d["end"] <= d["start"] and not multi):
            raise WriteError("the end time must be after the start, on the same day")
    else:
        d["start"] = d["end"] = ""
    d["title"], d["location"] = d["title"][:200], d["location"][:200]
    if draft.get("exact") and d["action"] == "edit":  # set only when used, so the owl's drafts keep their shape
        d["exact"] = True
    if draft.get("notes") is not None:  # the page's Notes box, even emptied
        d["description"], d["set_notes"] = str(draft["notes"]).strip()[:8000], True
    elif d["description"]:  # only mail-sourced adds carry one; the owl's drafts stay as they were
        d["description"] = d["description"][:2000]
    else:
        d.pop("description")
    return d


def _last(d: dict) -> str:
    """The event's last day: end_date for an event over several days, else its date."""
    return d.get("end_date") or d["date"]


def _body(d: dict, tz: ZoneInfo, patch: bool = False) -> dict:
    """The event's fields for Google. `patch`: an edit, which Google merges into the stored event, so the other kind of
    time is cleared; else an all-day event given a time keeps its date beside it, which Google refuses (HTTP 400)."""
    last = dt.date.fromisoformat(_last(d))
    if d["all_day"]:  # Google's all-day end date is exclusive
        when = {"start": {"date": d["date"]}, "end": {"date": (last + dt.timedelta(days=1)).isoformat()}}
    else:
        when = {"start": {"dateTime": f"{d['date']}T{d['start']}:00", "timeZone": str(tz)},
                "end": {"dateTime": f"{_last(d)}T{d['end']}:00", "timeZone": str(tz)}}
    if patch:
        for side in when.values():
            side.update({"dateTime": None} if d["all_day"] else {"date": None})
    body = {**when}
    if d["title"]:
        body["summary"] = d["title"]
    if d["location"] or (patch and d.get("exact")):
        body["location"] = d["location"]
    if d.get("description") or (patch and d.get("set_notes")):
        body["description"] = d.get("description", "")
    return body


def find(conn: sqlite3.Connection, ref: int, draft: dict | None = None) -> sqlite3.Row | None:
    """The event a card changes: its row by number, else by the Google id the card kept (`gid`, on its calendar), else,
    for a card made before cards kept one, the only event with the title it showed (`was`) on its day. Numbers stay put
    across syncs now (store.replace); the rest is for an event re-added or an older card."""
    row = conn.execute("SELECT * FROM events WHERE id = ?", (int(ref or 0),)).fetchone()
    draft = draft or {}
    if row is None and draft.get("gid"):
        row = conn.execute("SELECT * FROM events WHERE href = ? AND calendar = ? ORDER BY id DESC LIMIT 1",
                           (str(draft["gid"]), PREFIX + str(draft.get("on") or "Gmail"))).fetchone()
    if row is None and draft.get("was") and DATE.match(str(draft.get("date") or "")):
        hits = conn.execute("SELECT * FROM events WHERE summary = ? AND substr(start_utc, 1, 10) = ? AND calendar LIKE ?",
                            (str(draft["was"]), str(draft["date"]), PREFIX + "%")).fetchall()
        row = hits[0] if len(hits) == 1 else None
    return row


def apply(conn: sqlite3.Connection, draft: dict, login: str = "", source: str = "") -> dict:
    """Write a confirmed draft to Google and to the local table, and record it in event_writes.
    Returns {action, calendar, title, date, start, end, all_day, id}."""
    tz = ZoneInfo(settings().tz)
    d = check(draft, tz)
    client = _client()
    before = None
    try:
        cals = writable(client)
        if d["action"] in ("edit", "delete"):
            row = find(conn, d["ref"], draft)
            before = dict(row) if row is not None else None
            if row is None:
                raise WriteError("that event is no longer on the calendar")
            d["ref"] = row["id"]  # found by its Google id or its title and day: the local row is updated under its own number
            name = row["calendar"].removeprefix(PREFIX)
            if not row["calendar"].startswith(PREFIX) or name not in cals or not row["href"]:
                raise WriteError(f"“{row['calendar']}” is read-only here")
            d["calendar"] = name
            path = f"/calendars/{google.quote(cals[name])}/events/{google.quote(row['href'])}"
            if d["action"] == "delete":
                client.write("DELETE", path, None)
                res = {"id": row["href"]}
                d["title"] = row["summary"] or ""
                d["date"] = str(draft.get("date") or "") if DATE.match(str(draft.get("date") or "")) else str(row["start_utc"])[:10]  # the card's local date
            else:
                res = client.write("PATCH", path, _body(d, tz, patch=True))
        else:
            name = d["calendar"] or "Gmail"
            if name not in cals:
                raise WriteError(f"“{name}” is not one of your writable calendars ({', '.join(cals) or 'none'})")
            d["calendar"] = name
            res = client.write("POST", f"/calendars/{google.quote(cals[name])}/events", _body(d, tz))
    except google.CalDAVError as e:
        raise WriteError(str(e)) from e
    finally:
        if client is not CLIENT:
            client.close()
    _local(conn, d, res, tz)
    out = {k: d.get(k, "") for k in ("action", "calendar", "title", "date", "end_date", "start", "end", "all_day")} | {"id": res.get("id", "")}
    conn.execute("INSERT INTO event_writes(action, calendar, google_id, before, after, by_login, source) VALUES (?,?,?,?,?,?,?)",
                 (d["action"], PREFIX + d["calendar"], res.get("id", ""),
                  json.dumps({k: before.get(k) for k in ("summary", "location", "description", "all_day", "start_utc", "end_utc")}, ensure_ascii=False) if before else None,
                  json.dumps(out, ensure_ascii=False), login or None, source or ("mailbox" if login == "mailbox" else None)))
    conn.commit()
    return out


def _local(conn: sqlite3.Connection, d: dict, res: dict, tz: ZoneInfo) -> None:
    """Show the written event on the Work pages now; the next sync replaces the row with Google's own copy."""
    if d["action"] == "delete":
        conn.execute("DELETE FROM events WHERE id = ?", (d["ref"],))
        conn.commit()
        return
    if d["all_day"]:
        start, end = d["date"], (dt.date.fromisoformat(_last(d)) + dt.timedelta(days=1)).isoformat()
    else:
        def utc(day: str, t: str) -> str:
            return dt.datetime.fromisoformat(f"{day}T{t}:00").replace(tzinfo=tz).astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        start, end = utc(d["date"], d["start"]), utc(_last(d), d["end"])
    cal = PREFIX + d["calendar"]
    if d["action"] == "edit":
        sets = {"start_utc": start, "end_utc": end, "all_day": int(d["all_day"])}
        if d["title"]:
            sets["summary"] = d["title"]
        if d["location"] or d.get("exact"):
            sets["location"] = d["location"] or None
        if d.get("set_notes"):
            sets["description"] = d["description"] or None
        conn.execute(f"UPDATE events SET {', '.join(k + ' = ?' for k in sets)} WHERE id = ?", (*sets.values(), d["ref"]))
    else:
        conn.execute("INSERT OR REPLACE INTO events(calendar, uid, recurrence_id, summary, location, description, all_day, start_utc, end_utc, href, etag)"
                     " VALUES (?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?)",
                     (cal, res.get("iCalUID") or res.get("id") or f"pa-{start}", d["title"], d["location"] or None, d.get("description") or None,
                      int(d["all_day"]), start, end, res.get("id", ""), res.get("etag", "")))
    conn.commit()


def remove_contained(conn: sqlite3.Connection, google_id: str, contained: str, login: str = "") -> dict:
    """Take an event off the contained calendar (From the agent) at the owner's 👎: deleted at Google, kept with its
    before in event_writes so restore() can put it back. Only the contained calendar; the owner's own are never touched."""
    row = conn.execute("SELECT id, calendar FROM events WHERE href = ? ORDER BY id DESC LIMIT 1", (google_id,)).fetchone()
    if row is None:
        raise WriteError("that event is no longer on the calendar")
    if row["calendar"] != PREFIX + contained:
        raise WriteError(f"only events on “{contained}” are removed this way")
    out = apply(conn, {"action": "delete", "ref": row["id"]}, login=login)
    wid = conn.execute("SELECT max(id) FROM event_writes WHERE action = 'delete' AND google_id = ?", (google_id,)).fetchone()[0]
    return out | {"write_id": wid}


def restore(conn: sqlite3.Connection, write_id: int, login: str = "") -> dict:
    """Undo a removal: write the deleted event back from its before (it gets a new Google id) and move the owner's
    verdict onto it with the 👎 lifted (a note stays). Recorded in event_writes as action 'restore'."""
    w = conn.execute("SELECT * FROM event_writes WHERE id = ? AND action = 'delete'", (int(write_id),)).fetchone()
    if w is None or not w["before"]:
        raise WriteError("nothing to undo")
    if conn.execute("SELECT 1 FROM event_writes WHERE action = 'restore' AND google_id = ?", (str(write_id),)).fetchone():
        raise WriteError("already put back")
    b = json.loads(w["before"])
    tz = ZoneInfo(settings().tz)
    draft = {"action": "add", "calendar": w["calendar"].removeprefix(PREFIX), "title": b.get("summary") or "(untitled)",
             "location": b.get("location") or "", "description": b.get("description") or "", "all_day": bool(b.get("all_day"))}
    if draft["all_day"]:
        first = dt.date.fromisoformat(b["start_utc"][:10])
        last = dt.date.fromisoformat(b["end_utc"][:10]) - dt.timedelta(days=1) if b.get("end_utc") else first
        draft |= {"date": first.isoformat(), "end_date": last.isoformat() if last > first else ""}
    else:
        def local(ts: str) -> dt.datetime:
            return dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC).astimezone(tz)
        s = local(b["start_utc"])
        e = local(b["end_utc"]) if b.get("end_utc") else s + dt.timedelta(hours=1)
        draft |= {"date": s.date().isoformat(), "start": s.strftime("%H:%M"), "end": e.strftime("%H:%M"),
                  "end_date": e.date().isoformat() if e.date() > s.date() else ""}
    out = apply(conn, draft, login=login)
    old, new = w["google_id"], out.get("id", "")
    conn.execute("INSERT INTO event_writes(action, calendar, google_id, before, after, by_login) VALUES ('restore', ?, ?, NULL, ?, ?)",
                 (w["calendar"], str(write_id), json.dumps({"from": old, "to": new}), login or None))
    fb = conn.execute("SELECT note FROM event_feedback WHERE google_id = ?", (old,)).fetchone()
    if fb is not None:
        if fb["note"]:
            conn.execute("UPDATE event_feedback SET google_id = ?, verdict = 0 WHERE google_id = ?", (new, old))
        else:
            conn.execute("DELETE FROM event_feedback WHERE google_id = ?", (old,))
    conn.commit()
    return out
