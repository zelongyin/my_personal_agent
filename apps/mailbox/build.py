"""Render the private Mailbox page: Top, then a group per triage kind, then Completed. Never public.

The owner reads the top few and leaves the rest, so the page shows a window (`show_days`) and caps each group
(`group_cap`): a message older than the window is still in the archive and still in the record, it is simply
not listed. Only the Top group draws full cards; the groups below are one-line rows, which is what keeps the
page from carrying the whole mailbox (it was 1.06 MB with 662 cards before).
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import settings
from core.web import build as web_build

from . import rules, store

PAGES_DIR = Path(__file__).with_name("pages")
APP_YAML = Path(__file__).with_name("app.yaml")
# The groups, in the order the owner reads them. `kind` comes from the triage (apps/mailbox/triage.KINDS).
KIND_GROUPS = (("action", "Needs an action"), ("personal", "Personal"), ("work", "Work"),
               ("notification", "Notifications"), ("newsletter", "Newsletters"),
               ("promotion", "Promotions"), ("other", "Other"))


def cfg() -> dict:
    return yaml.safe_load(APP_YAML.read_text()) or {}


def _local(ts: str | None, tz: ZoneInfo) -> str:
    if not ts:
        return ""
    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz)
    today = dt.datetime.now(tz).date()
    if t.date() == today:
        return t.strftime("%H:%M")
    if (today - t.date()).days < 7:
        return t.strftime("%a %H:%M")
    return t.strftime("%b %-d")


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> Path:
    s = settings()
    c = cfg()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    tz = ZoneInfo(s.tz)
    thr = int(c.get("priority_threshold", 7))
    days = int(c.get("show_days", 14))
    cap = int(c.get("group_cap", 120))
    cutoff = (dt.datetime.now(tz).date() - dt.timedelta(days=days)).isoformat()
    rows = store.mark_on_calendar(conn, store.listing(conn, since=cutoff))
    aged = conn.execute("SELECT COUNT(*) FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.status = 'open' AND substr(i.published_at, 1, 10) < ?", (cutoff,)).fetchone()[0]
    for r in rows:
        r["when"] = _local(r["published_at"], tz)
        r["done_when"] = _local(r["done_at"], tz)
        r["body"] = (r.get("body_text") or "")[:20000]
    open_rows = [r for r in rows if r["status"] == "open"]
    # messages the triage found a dated event in (today or later), with what became of it (apps/mailbox/events.py)
    outcome = {r["item_id"]: dict(r) for r in conn.execute("SELECT item_id, google_id, note FROM mail_events")}
    cal_name = str(c.get("events_calendar") or "From the agent")
    today = dt.datetime.now(tz).date().isoformat()
    events = []
    for r in rows:
        if not r.get("event"):
            continue
        try:
            ev = json.loads(r["event"])
        except (TypeError, json.JSONDecodeError):
            continue
        if ev.get("date", "") < today:
            continue
        o = outcome.get(r["item_id"])
        state = (f"waiting for the “{cal_name}” calendar" if o is None else f"on your “{cal_name}” calendar" if o["google_id"]
                 else "already on a calendar" if (o.get("note") or "").startswith("already") else "not written: " + (o.get("note") or ""))
        day = dt.date.fromisoformat(ev["date"])
        when = ("Today" if ev["date"] == today else day.strftime("%a %b %-d")) + (f" {ev['start']}" + (f"–{ev['end']}" if ev.get("end") else "") if ev.get("start") else ", all day")
        events.append({**r, "ev": ev, "ev_when": when, "ev_state": state, "ev_ok": bool(o and o["google_id"]),
                       "ev_day": "Today" if ev["date"] == today else day.strftime("%a %b %-d"), "ev_time": ev.get("start") or "all day",
                       "ev_on": bool(o and (o["google_id"] or (o.get("note") or "").startswith("already")))})
    events.sort(key=lambda m: (m["ev"]["date"], m["ev"].get("start") or ""))  # soonest first
    # Top: what to read first — high priority or waiting on a reply. These also appear in their own group, which
    # the owner asked for: the groups only manage the volume, they do not decide what matters.
    def order(rs):
        return sorted(rs, key=lambda r: (-(r["priority"] or 0), r["published_at"] or ""), reverse=False)

    # Top is meant to be a screenful, so it runs tighter than the groups: a shorter window and a higher bar.
    # At 7+ over 14 days it held 79 cards, which is a second inbox (owner, 2026-11-25).
    top_days = int(c.get("top_days", days))
    top_cut = (dt.datetime.now(tz).date() - dt.timedelta(days=top_days)).isoformat()
    # a rule in force today that the owner set high ("EBPG mail is high priority this week") keeps its mail in Top: high
    # is 8 on the triage's scale, under Top's bar of 9, and the rule is the owner's own word that this mail matters now
    try:
        held = {x["id"] for x in rules.active(conn) if x["priority"] >= rules.LEVELS["high"]}
    except sqlite3.OperationalError:  # a database from before mail rules
        held = set()

    def ruled(r) -> bool:
        try:
            return bool(held & set(json.loads(r.get("rules") or "[]")))
        except (ValueError, TypeError):
            return False
    top = [r for r in open_rows
           if ((r["priority"] or 0) >= thr or r["needs_reply"] or ruled(r)) and (r["published_at"] or "")[:10] >= top_cut]
    top.sort(key=lambda r: (r["published_at"] or ""), reverse=True)   # newest first
    top.sort(key=lambda r: -(r["priority"] or 0))                     # then priority, highest first
    # similar mail as one bundle with a short summary (owner, 2026-12-07: "emails like EBPG come in a lot"): what the
    # owner's own rules matched, or one mailing list's mail; each opens to its messages
    try:
        rule_names = {int(r["id"]): str(r["match"]).split(",")[0].strip() for r in conn.execute("SELECT id, match FROM mail_rules")}
    except sqlite3.OperationalError:
        rule_names = {}
    top_items = store.bundles(top, rule_names)
    groups = []
    for kind, label in KIND_GROUPS:
        rs = [r for r in open_rows if (r["kind"] or "other") == kind]
        rs.sort(key=lambda r: (r["published_at"] or ""), reverse=True)     # newest first
        rs.sort(key=lambda r: -(r["priority"] or 0))                      # then priority, highest first
        if rs:
            groups.append({"kind": kind, "label": label, "rows": rs[:cap], "entries": store.bundles(rs[:cap], rule_names), "n": len(rs),
                           "hidden": max(0, len(rs) - cap), "n_top": sum(1 for r in rs if r in top)})
    del order

    # the last triage that called the model: votes and notes older than it were in its examples (triage.examples)
    learned = conn.execute("SELECT started_at FROM runs WHERE app='mailbox' AND status='ok' AND cost_usd > 0 ORDER BY started_at DESC LIMIT 1").fetchone()
    ctx = {
        "learned_at": learned[0] if learned else "",
        "events": events,
        "top": top, "top_items": top_items, "groups": groups, "aged": aged, "days": days, "cap": cap, "top_days": top_days,
        "done": [r for r in rows if r["status"] == "done"],
        "untriaged": sum(1 for r in open_rows if r["priority"] is None),
        "n_open": len(open_rows), "threshold": thr, "public": False, "tab": "work", "sub": "mail", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"), "built_at": dt.datetime.now(tz).strftime("%H:%M"),
        "last_run": (lambda r: dict(r) if r else None)(conn.execute("SELECT * FROM runs WHERE app='mailbox' ORDER BY started_at DESC LIMIT 1").fetchone()),
        "account": s.notify.model_dump().get("email_to", ""),
    }
    listed = {r["item_id"] for r in top} | {r["item_id"] for g in groups for r in g["rows"]} \
        | {r["item_id"] for r in ctx["done"]} | {r["item_id"] for r in events}
    bodies(priv / "mailbody", [r for r in rows if r["item_id"] in listed])
    return web_build.write(priv / "mailbox.html", e.get_template("mailbox.html").render(**ctx))


def bodies(folder: Path, rows: list[dict]) -> int:
    """Each message's text in its own small file (mailbody/<item_id>.txt, private site), fetched when the owner opens
    it. The page used to carry all of them inline, about 1.4 of its 1.9 MB. Files of messages no longer listed are removed.
    Returns how many were written or changed."""
    folder.mkdir(parents=True, exist_ok=True)
    keep, n = set(), 0
    for r in rows:
        f = folder / f"{int(r['item_id'])}.txt"
        keep.add(f.name)
        text = r.get("body") or "(no text in this message)"
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
            n += 1
    for f in folder.glob("*.txt"):
        if f.name not in keep:
            f.unlink()
    return n
