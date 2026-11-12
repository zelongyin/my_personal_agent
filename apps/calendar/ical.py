"""A small iCalendar reader for VEVENTs the CalDAV server has already expanded (no RRULE evaluation here). Stdlib only."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = dt.UTC
_DUR = re.compile(r"^(-)?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


@dataclass
class Event:
    uid: str
    summary: str = ""
    start: dt.datetime | dt.date = dt.date(1970, 1, 1)
    end: dt.datetime | dt.date | None = None
    all_day: bool = False
    location: str = ""
    description: str = ""
    url: str = ""
    status: str = ""
    recurrence_id: str = ""
    extra: dict = field(default_factory=dict)


def unfold(text: str) -> list[str]:
    return [ln for ln in re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n")).split("\n") if ln.strip()]


def unescape(v: str) -> str:
    return v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def parse_line(line: str) -> tuple[str, dict, str]:
    """NAME;PARAM=VALUE;...:value → (name, params, value); a ':' inside a quoted parameter value is respected."""
    i, quoted = 0, False
    while i < len(line):
        c = line[i]
        if c == '"':
            quoted = not quoted
        elif c == ":" and not quoted:
            break
        i += 1
    head, value = line[:i], line[i + 1:]
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, value


def parse_dt(value: str, params: dict, default_tz: dt.tzinfo) -> tuple[dt.datetime | dt.date, bool]:
    """(moment, all_day). DATE values stay dates; floating times get `default_tz`; TZID is honoured when known."""
    v = value.strip()
    if params.get("VALUE") == "DATE" or (len(v) == 8 and v.isdigit()):
        return dt.date(int(v[:4]), int(v[4:6]), int(v[6:8])), True
    utc = v.endswith("Z")
    v = v.rstrip("Z")
    t = dt.datetime.strptime(v, "%Y%m%dT%H%M%S")
    if utc:
        return t.replace(tzinfo=UTC), False
    tz = default_tz
    if params.get("TZID"):
        try:
            tz = ZoneInfo(params["TZID"])
        except (ZoneInfoNotFoundError, ValueError):
            tz = default_tz  # Apple writes names like GMT-0800 for some imports
    return t.replace(tzinfo=tz), False


def parse_duration(v: str) -> dt.timedelta | None:
    m = _DUR.match(v.strip())
    if not m:
        return None
    sign, w, d, h, mi, s = m.groups()
    td = dt.timedelta(weeks=int(w or 0), days=int(d or 0), hours=int(h or 0), minutes=int(mi or 0), seconds=int(s or 0))
    return -td if sign else td


def events(text: str, default_tz: dt.tzinfo = UTC) -> list[Event]:
    """Every VEVENT in an iCalendar text. VTIMEZONE and anything else is skipped."""
    out, cur, depth = [], None, []
    for line in unfold(text):
        name, params, value = parse_line(line)
        if name == "BEGIN":
            depth.append(value.upper())
            if value.upper() == "VEVENT":
                cur = {"props": []}
            continue
        if name == "END":
            if value.upper() == "VEVENT" and cur is not None:
                ev = _build(cur["props"], default_tz)
                if ev:
                    out.append(ev)
                cur = None
            if depth:
                depth.pop()
            continue
        if cur is not None and depth and depth[-1] == "VEVENT":
            cur["props"].append((name, params, value))
    return out


def _build(props: list[tuple[str, dict, str]], default_tz: dt.tzinfo) -> Event | None:
    d: dict = {}
    extra: dict = {}
    start = end = None
    all_day = False
    duration = None
    for name, params, value in props:
        if name == "DTSTART":
            start, all_day = parse_dt(value, params, default_tz)
        elif name == "DTEND":
            end, _ = parse_dt(value, params, default_tz)
        elif name == "DURATION":
            duration = parse_duration(value)
        elif name == "RECURRENCE-ID":
            d["recurrence_id"] = value.strip()
        elif name in ("UID", "SUMMARY", "LOCATION", "DESCRIPTION", "URL", "STATUS"):
            d[name.lower()] = unescape(value)
        elif name == "RRULE":
            extra["rrule"] = value.strip()
        elif name == "EXDATE":
            extra.setdefault("exdates", set()).update(parse_dt(v, params, default_tz)[0] for v in value.split(",") if v.strip())
    if start is None or not d.get("uid"):
        return None
    if end is None and duration is not None:
        end = start + duration
    if end is None or (all_day and end <= start):  # a missing or zero-length all-day end means one day
        end = start + dt.timedelta(days=1) if all_day else start
    if isinstance(end, dt.datetime) and not isinstance(start, dt.datetime):
        end = end.date()
    return Event(uid=d["uid"], summary=d.get("summary", ""), start=start, end=end, all_day=all_day, location=d.get("location", ""),
                 description=d.get("description", ""), url=d.get("url", ""), status=d.get("status", ""), recurrence_id=d.get("recurrence_id", ""), extra=extra)
