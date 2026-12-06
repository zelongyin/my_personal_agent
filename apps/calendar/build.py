"""Render the private Work pages: the overview (work.html: today's calendar, priority mail, checklists to come) and the
calendar for today and the days ahead (work-calendar.html). Mail is apps/mailbox's page (mailbox.html). Private only."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from core.config import settings
from core.web import build as web_build

from . import policy as policy_module
from . import store

PAGES_DIR = Path(__file__).with_name("pages")


def default_mark(calendar: str, google_id: str = "", owl: set | None = None) -> str:
    """An event's highlight unless the owner picked one (owner, 2026-11-18): green for what the owl added, amber
    for the agent's From the agent calendar, none for the rest (the owner's own events included)."""
    from . import signals

    if google_id and owl and google_id in owl:
        return "green"
    contained = "Google · " + str(store.load_cfg().get("contained_calendar") or signals.DEFAULT_CONTAINED)
    return "amber" if calendar == contained else ""


def owl_made(conn: sqlite3.Connection) -> set[str]:
    """Google ids of the events the owl drafted and the owner confirmed (event_writes source owl)."""
    try:
        return {r[0] for r in conn.execute("SELECT google_id FROM event_writes WHERE source = 'owl' AND action = 'add' AND google_id <> ''")}
    except sqlite3.OperationalError:
        return set()


def mark_key(r: dict) -> str:
    """One occurrence of an event, stable across syncs (the events row id is not): its calendar, uid and start."""
    return f"{r.get('calendar') or ''}|{r.get('uid') or ''}|{r.get('start_utc') or ''}"


def plain(html_or_text: str | None) -> str:
    """An event description as readable text: Google sends HTML (<br>, <p>, <a>, lists), Exchange plain text. Line
    breaks are kept and tags dropped; links stay as their URLs, so the box can make them tappable."""
    import html
    import re

    from core.items import clean_lines

    t = str(html_or_text or "")
    if "<" in t:
        t = re.sub(r'<a\s[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', lambda m: m.group(2) if m.group(1) in m.group(2) else f"{m.group(2)} ({m.group(1)})", t, flags=re.I | re.S)
        t = re.sub(r"<\s*(br|/p|/div|/h\d|/tr|/ul|/ol)\s*/?>", "\n", t, flags=re.I)
        t = re.sub(r"<\s*li[^>]*>", "\n- ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", "", t)
    return clean_lines(html.unescape(t))


def _mail_when(ts: str, tz: ZoneInfo) -> str:
    if not ts:
        return ""
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz).strftime("%a %b %-d, %H:%M")
    except ValueError:
        return ""


def days(conn: sqlite3.Connection, tz: ZoneInfo, ahead: int, now: dt.datetime | None = None, low_threshold: int | None = None) -> list[dict]:
    """[{day, label, date, events:[...]}] for today and the next `ahead` days; timed events carry `past` when over.
    With `low_threshold`, events ranked below it by the policy are left out (they go to the folded list, see `low`)."""
    now = now or dt.datetime.now(tz)
    today = now.date()
    rows = store.listing(conn, today, today + dt.timedelta(days=ahead), tz)
    try:  # the owner's highlights (event_marks), by occurrence
        marks = {r[0]: r[1] for r in conn.execute("SELECT key, color FROM event_marks")}
    except sqlite3.OperationalError:
        marks = {}
    owl = owl_made(conn)
    try:  # events the mail pipeline added: the message they came from (its text is mailbody/<item_id>.txt)
        from_mail = {r["google_id"]: {"id": r["item_id"], "from": r["sender"] or "", "subject": r["title"] or "", "at": r["published_at"] or ""}
                     for r in conn.execute("SELECT me.google_id, me.item_id, coalesce(m.from_name, m.from_addr) AS sender, i.title, i.published_at"
                                           " FROM mail_events me LEFT JOIN mail m ON m.item_id = me.item_id LEFT JOIN items i ON i.id = me.item_id"
                                           " WHERE me.google_id <> ''")}
    except sqlite3.OperationalError:
        from_mail = {}
    out = []
    for i in range(ahead + 1):
        d = today + dt.timedelta(days=i)
        evs, seen = [], {}
        for r in rows:
            if d not in r["days"]:
                continue
            # the same event twice on one calendar (two mails about one booking): shown once, with its count (owner, 2026-11-28)
            twin = (r["calendar"], (r.get("summary") or "").strip().lower(), r.get("start_utc"), r.get("end_utc"))
            if twin in seen:
                seen[twin]["copies"] = seen[twin].get("copies", 1) + 1
                continue
            if low_threshold is not None and r.get("priority") is not None and r["priority"] < low_threshold:
                continue
            e = dict(r)
            seen[twin] = e
            mail = from_mail.get(r.get("href") or "")
            e["mail_id"] = mail["id"] if mail else None
            e["mark_key"] = mark_key(r)
            own = marks.get(e["mark_key"], "")
            e["mark"] = "" if own == "none" else (own or default_mark(r["calendar"], r.get("href") or "", owl))
            e["box"] = {  # what the event's box shows (work_calendar.html), as one JSON blob
                "gid": r.get("href") or "", "mark_key": e["mark_key"], "mark": e["mark"], "title": r.get("summary") or "(untitled)", "cal": r["calendar"].split(" · ", 1)[-1],
                "where": r.get("location") or "", "desc": plain(r.get("description"))[:4000],
                "mail": {**mail, "when": _mail_when(mail["at"], tz)} if mail else None,
            }
            if r["calendar"].startswith("Google · ") and r.get("href") and r.get("id"):  # Edit in the box (routes.py)
                e["box"]["edit"] = {"ref": r["id"], "all_day": bool(r["all_day"]), "date": r["start"].isoformat()[:10],
                                    "start": "" if r["all_day"] else r["start"].strftime("%H:%M"),
                                    "end": "" if r["all_day"] else r["end"].strftime("%H:%M"), "where": r.get("location") or ""}
                last = (r["days"][-1] if r["all_day"] and r.get("days") else r["end"]).isoformat()[:10]  # the form's Last day
                e["box"]["edit"]["end_date"] = last if last > e["box"]["edit"]["date"] else ""
            if r["all_day"]:
                e["when"] = "all day" if len(r["days"]) == 1 else f"day {r['days'].index(d) + 1} of {len(r['days'])}"  # an all-day span; fits the time column
                e["past"] = d < today
            else:
                starts_today, ends_today = r["start"].date() == d, (r["end"] - dt.timedelta(seconds=1)).date() == d
                a = r["start"].strftime("%H:%M") if starts_today else "…"
                b = r["end"].strftime("%H:%M") if ends_today and r["end"] > r["start"] else ("…" if not ends_today else "")
                e["when"] = f"{a}–{b}" if b else a
                e["past"] = r["end"] <= now if r["end"] > r["start"] else r["start"] <= now
                e["now"] = r["start"] <= now < r["end"]
            evs.append(e)
        label = "Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%A")
        out.append({"day": d.isoformat(), "label": label, "date": d.strftime("%a %b %-d"), "events": evs})
    return out


def turned_down(conn: sqlite3.Connection, tz: ZoneInfo, ahead: int, now: dt.datetime | None = None) -> list[dict]:
    """Events the owner turned down with a 👎 (taken off the calendar, write.remove_contained) that are not put back
    and not yet past, for the folded list's "You said not for me" with Put back (owner, 2026-11-17)."""
    import json as _json

    now = now or dt.datetime.now(tz)
    today = now.date()
    out = []
    try:
        rows = conn.execute("SELECT w.id, w.calendar, w.before FROM event_writes w JOIN event_feedback f ON f.google_id = w.google_id AND f.verdict = -1"
                            " WHERE w.action = 'delete' AND w.before IS NOT NULL"
                            " AND NOT EXISTS (SELECT 1 FROM event_writes r WHERE r.action = 'restore' AND r.google_id = CAST(w.id AS TEXT))"
                            " ORDER BY w.id DESC").fetchall()
    except sqlite3.OperationalError:
        return []
    for r in rows:
        try:
            b = _json.loads(r["before"])
            if b.get("all_day"):
                d, when = dt.date.fromisoformat(b["start_utc"][:10]), "all day"
            else:
                start = dt.datetime.fromisoformat(b["start_utc"].replace("Z", "+00:00")).astimezone(tz)
                d, when = start.date(), start.strftime("%H:%M")
        except (TypeError, ValueError, KeyError):
            continue
        if not today - dt.timedelta(days=1) <= d <= today + dt.timedelta(days=ahead):
            continue
        out.append({"write_id": r["id"], "summary": b.get("summary") or "(untitled)", "calendar": r["calendar"], "when": when, "day": d,
                    "date": "Today" if d == today else "Tomorrow" if d == today + dt.timedelta(days=1) else d.strftime("%a %b %-d")})
    return sorted(out, key=lambda e: (e["day"], e["when"]))


def low(conn: sqlite3.Connection, tz: ZoneInfo, ahead: int, threshold: int, now: dt.datetime | None = None) -> list[dict]:
    """Events the policy set aside (priority below `threshold`), one entry per occurrence, in date order."""
    now = now or dt.datetime.now(tz)
    today = now.date()
    out = []
    for r in store.listing(conn, today, today + dt.timedelta(days=ahead), tz):
        if r.get("priority") is None or r["priority"] >= threshold:
            continue
        d = r["days"][0] if r["days"][0] >= today else today
        when = "all day" if r["all_day"] else r["start"].strftime("%H:%M")
        out.append({**r, "day": d, "date": ("Today" if d == today else "Tomorrow" if d == today + dt.timedelta(days=1) else d.strftime("%a %b %-d")), "when": when})
    return out


LONG_MIN = 8 * 60  # a timed event this long (an overnight booking, a trip) rides in the day's top strip, not the hour grid
TOUCH_MIN = 15  # back-to-back events that overlap this little share a column; the later one is drawn over the earlier one's end


def _meet(a: dict, b: dict) -> bool:
    """Whether two events overlap by more than a touch (TOUCH_MIN, or half the shorter one if that is less)."""
    tol = min(TOUCH_MIN, (a["f"] - a["s"]) / 2, (b["f"] - b["s"]) / 2)
    return max(a["s"], b["s"]) < min(a["f"], b["f"]) - tol


def lay_out(timed: list[dict]) -> None:
    """Side by side where events overlap, the way calendar apps do it: each run of overlapping events (a cluster) gets
    as many columns as it needs at its busiest, each event takes the first free column, then widens to the right over
    columns that stay free while it runs. Sets left and w, in percent of the day's width."""
    timed.sort(key=lambda e: (e["s"], -e["f"]))
    clusters: list[list[dict]] = []
    for e in timed:
        if not clusters or not any(_meet(e, o) for o in clusters[-1]):
            clusters.append([])
        clusters[-1].append(e)
    for cl in clusters:
        columns: list[list[dict]] = []
        for e in cl:
            free = next((k for k, col in enumerate(columns) if not any(_meet(e, o) for o in col)), None)
            if free is None:
                columns.append([])
                free = len(columns) - 1
            columns[free].append(e)
            e["col"] = free
        n = len(columns)
        for e in cl:
            span = 1
            while e["col"] + span < n and not any(_meet(e, o) for o in columns[e["col"] + span]):
                span += 1
            e["left"], e["w"], e["cols"] = round(e["col"] / n * 100, 2), round(span / n * 100, 2), n


def timegrid(ds: list[dict], n: int = 7) -> dict:
    """The days view (owner, 2026-12-05: a week that scrolls sideways, shorter hours, overlaps that read): for the first
    `n` days, all-day and long events in a strip and timed ones placed on an hour grid (top and height in percent of the
    shown hours). Shows 8:00–20:00, widened to fit any day's events."""
    lo, hi, cols = 8 * 60, 20 * 60, []
    for d in ds[:n]:
        day = dt.date.fromisoformat(d["day"])
        timed, strip = [], []
        for e in d["events"]:
            if e["all_day"]:
                strip.append({**e, "span": ""})
                continue
            s = max(0, int((e["start"] - dt.datetime.combine(day, dt.time.min, e["start"].tzinfo)).total_seconds() // 60))
            f = min(24 * 60, int((e["end"] - dt.datetime.combine(day, dt.time.min, e["end"].tzinfo)).total_seconds() // 60))
            if (e["end"] - e["start"]).total_seconds() >= LONG_MIN * 60:
                a, b = e["start"].date() < day, e["end"].date() > day
                span = ("all day" if a and b else "until " + e["end"].strftime("%H:%M") if a
                        else "from " + e["start"].strftime("%H:%M") if b else e["start"].strftime("%H:%M") + "–" + e["end"].strftime("%H:%M"))
                strip.append({**e, "span": span})
                continue
            f = max(f, s + 20)  # a zero-length event still gets a sliver
            timed.append({**e, "s": s, "f": f})
        lay_out(timed)
        if timed:
            lo, hi = min(lo, min(e["s"] for e in timed) // 60 * 60), max(hi, -(-max(e["f"] for e in timed) // 60) * 60)
        cols.append({"label": d["label"], "date": d["date"], "day": d["day"], "allday": strip, "timed": timed})
    span = max(60, hi - lo)
    for c in cols:
        for e in c["timed"]:
            e["top"], e["h"] = round((e["s"] - lo) / span * 100, 2), round((e["f"] - e["s"]) / span * 100, 2)
            e["mins"] = e["f"] - e["s"]
            lines = max(1, int((e["mins"] / 60 * 32 - 4) // 12.65))  # how many title lines fit (2rem an hour, 11px type at 1.15)
            e["lines"], e["timed_line"] = (lines - 1, True) if lines >= 3 and e["w"] > 50 else (lines, False)
    return {"lo": lo // 60, "hi": hi // 60, "hours": list(range(lo // 60, hi // 60)), "cols": cols}


def month(ds: list[dict], today: dt.date) -> dict:
    """The month view: this month's weeks, Monday first; each day with how many events it holds (only the fetched
    window is known, so days outside it are marked)."""
    by_day = {d["day"]: len(d["events"]) for d in ds}
    first = today.replace(day=1)
    start = first - dt.timedelta(days=first.weekday())
    nxt = (first + dt.timedelta(days=32)).replace(day=1)
    weeks, d = [], start
    while d < nxt or d.weekday() != 0:
        if d.weekday() == 0:
            weeks.append([])
        weeks[-1].append({"day": d.isoformat(), "num": d.day, "in_month": d.month == today.month, "today": d == today,
                          "known": d.isoformat() in by_day, "n": by_day.get(d.isoformat(), 0)})
        d += dt.timedelta(days=1)
    return {"title": today.strftime("%B %Y"), "weeks": weeks}


def overview(conn: sqlite3.Connection, ds: list[dict], tz: ZoneInfo) -> dict:
    """The Work overview's highlights: today's events, the next one after today, the priority mail waiting, the to-do list."""
    nxt = next(({**e, "date": d["date"]} for d in ds[1:] for e in d["events"]), None)
    mail = []
    try:  # apps/mailbox's own listing and threshold, so the overview shows what its page shows
        from apps.mailbox import build as mbuild
        from apps.mailbox import store as mstore
        thr = int(mbuild.cfg().get("priority_threshold", 7))
        for r in mstore.mark_on_calendar(conn, mstore.listing(conn)):
            if r["status"] == "open" and (r["priority"] or 0) >= thr:
                mail.append({**r, "when": mbuild._local(r["published_at"], tz)})
    except Exception:  # noqa: BLE001  (no mail set up, or a broken row: the card says nothing is waiting)
        mail = []
    todo = None
    try:  # apps/todo's list: what is up now and how much is open
        from apps.todo import todo as tmod
        todo = tmod.read()
    except Exception:  # noqa: BLE001
        todo = None
    return {"today": ds[0], "next_event": nxt, "mail_priority": mail, "todo": todo}


def build(conn: sqlite3.Connection, site_root: Path | None = None, log=print) -> list[Path]:
    s = settings()
    cfg = store.load_cfg()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    tz = ZoneInfo(s.tz)
    now = dt.datetime.now(tz)
    ahead = int(cfg.get("days_ahead", 14))
    last_run = conn.execute("SELECT * FROM runs WHERE app='calendar' ORDER BY started_at DESC LIMIT 1").fetchone()
    thr = int(cfg.get("low_threshold", 5))
    ds = days(conn, tz, ahead, now, thr)
    aside = low(conn, tz, ahead, thr, now)
    nope = turned_down(conn, tz, ahead, now)
    ctx = {
        "days": ds, "n_events": sum(len(d["events"]) for d in ds), "calendars": store.calendars_seen(conn), "ahead": ahead,
        "low": aside, "nope": nope, "threshold": thr, "policy": bool(policy_module.policy_text()),
        "public": False, "tab": "work", "root": "", "archived": False, "sections": None, "day": None,
        "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M"),
        "last_run": dict(last_run) if last_run else None, "configured": bool(s.paths) and True,
    }
    out = [web_build.write(priv / "work-calendar.html", e.get_template("work_calendar.html").render(
               **ctx, sub="calendar", grid=timegrid(ds), month=month(ds, now.date()))),
           web_build.write(priv / "work.html", e.get_template("work.html").render(**ctx, **overview(conn, ds, tz), sub="overview"))]
    log(f"  calendar: {ctx['n_events']} events over {ahead + 1} days from {len(ctx['calendars'])} calendars, {len(aside)} set aside by the policy")
    return out
