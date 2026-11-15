"""RRULE expansion for published calendar feeds (Google's secret address, Outlook's published .ics), which unlike
CalDAV servers hand us the rule and expect us to expand it.

The rule engine is python-dateutil (held on the 2.9 line): being right about RFC 5545 over years is the hard part,
and our own hand-written one ignored BYSETPOS, so "the third Sunday of every month" the way Exchange writes it
(MS-OXCICAL 2.1.3.2.2.4) showed on every Sunday. What stays ours: reading the feed (ical.py), the window, EXDATE,
RECURRENCE-ID overrides, and the rule that an all-day event stays a date while a timed one stays an aware datetime.
A FREQ we cannot map still falls back to the first occurrence only."""
from __future__ import annotations

import datetime as dt

from dateutil import rrule as _rr

from .ical import Event, parse_dt

WEEKDAYS = {"MO": _rr.MO, "TU": _rr.TU, "WE": _rr.WE, "TH": _rr.TH, "FR": _rr.FR, "SA": _rr.SA, "SU": _rr.SU}
FREQS = {"YEARLY": _rr.YEARLY, "MONTHLY": _rr.MONTHLY, "WEEKLY": _rr.WEEKLY, "DAILY": _rr.DAILY,
         "HOURLY": _rr.HOURLY, "MINUTELY": _rr.MINUTELY, "SECONDLY": _rr.SECONDLY}
# BY* parts passed straight through, as (rule part, dateutil keyword); BYDAY and BYMONTH are handled on their own.
BYPARTS = (("BYMONTHDAY", "bymonthday"), ("BYYEARDAY", "byyearday"), ("BYWEEKNO", "byweekno"),
           ("BYHOUR", "byhour"), ("BYMINUTE", "byminute"), ("BYSECOND", "bysecond"), ("BYSETPOS", "bysetpos"))
MAX_OCCURRENCES = 2000  # a runaway rule (SECONDLY with no COUNT) must not hang a sync


def parse_rule(text: str) -> dict:
    out = {}
    for part in text.split(";"):
        k, _, v = part.partition("=")
        out[k.upper()] = v
    return out


def _byday(v: str) -> list:
    """BYDAY as dateutil weekdays, keeping an ordinal when the rule gives one (2TU, -1FR)."""
    out = []
    for tok in v.split(","):
        tok = tok.strip().upper()
        if not tok:
            continue
        ordn, day = tok[:-2], tok[-2:]
        out.append(WEEKDAYS[day](int(ordn)) if ordn else WEEKDAYS[day])
    return out


def _ints(v: str) -> list[int]:
    return [int(x) for x in v.split(",") if x.strip()]


def _as(when, like: dt.datetime, tz: dt.tzinfo, end_of_day: bool = True) -> dt.datetime:
    """`when` (a date or datetime, aware or not) as a datetime comparable with `like`. A bare date becomes the end of
    that day, which is what UNTIL and the window's far edge mean; `end_of_day=False` gives its midnight. An all-day
    series runs on naive datetimes, so an aware `when` is read in the calendar's own timezone first."""
    if not isinstance(when, dt.datetime):
        when = dt.datetime.combine(when, dt.time.max if end_of_day else dt.time.min)
    if like.tzinfo is None:
        return when if when.tzinfo is None else when.astimezone(tz).replace(tzinfo=None)
    return when if when.tzinfo is not None else when.replace(tzinfo=like.tzinfo)


def _rule(start: dt.datetime, rule: dict, tz: dt.tzinfo):
    """A dateutil rule for `rule` starting at `start`, or None when its FREQ is not one we expand."""
    freq = FREQS.get(rule.get("FREQ", "").upper())
    if freq is None:
        return None
    kw: dict = {"interval": max(1, int(rule.get("INTERVAL", 1) or 1))}
    if rule.get("COUNT"):
        kw["count"] = int(rule["COUNT"])
    if rule.get("UNTIL"):
        until, _ = parse_dt(rule["UNTIL"], {}, tz)
        kw["until"] = _as(until, start, tz)
    if rule.get("WKST"):
        kw["wkst"] = WEEKDAYS[rule["WKST"].strip().upper()]
    if rule.get("BYDAY"):
        kw["byweekday"] = _byday(rule["BYDAY"])
    if rule.get("BYMONTH"):
        kw["bymonth"] = _ints(rule["BYMONTH"])
    for part, name in BYPARTS:
        if rule.get(part):
            kw[name] = _ints(rule[part])
    return _rr.rrule(freq, dtstart=start, **kw)


def occurrences(start: dt.datetime | dt.date, rule: dict, lo: dt.datetime | dt.date, hi: dt.datetime | dt.date,
                exdates: set, tz: dt.tzinfo) -> list[dt.datetime | dt.date]:
    """Occurrence starts within [lo, hi]. `start` is the first occurrence; dates stay dates, datetimes stay aware."""
    is_dt = isinstance(start, dt.datetime)
    dtstart = start if is_dt else dt.datetime.combine(start, dt.time.min)
    lo_c, hi_c = _as(lo, dtstart, tz, end_of_day=False), _as(hi, dtstart, tz)
    try:
        rs = _rule(dtstart, rule, tz)
    except (ValueError, KeyError, TypeError):  # a rule we cannot read must not break the whole sync
        rs = None
    if rs is None:  # a FREQ we do not expand: the event itself, nothing more
        return [start] if lo_c <= dtstart <= hi_c and start not in exdates else []
    out, n = [], 0
    for moment in rs:
        n += 1
        if n > MAX_OCCURRENCES or moment > hi_c:
            break
        occ = moment if is_dt else moment.date()
        if occ in exdates or (is_dt and occ.date() in exdates):
            continue
        if moment >= lo_c:
            out.append(occ)
    return out


def expand(events: list[Event], rules: dict[str, tuple[dict, set]], lo: dt.datetime, hi: dt.datetime, tz: dt.tzinfo) -> list[Event]:
    """Turn master events (with a rule in `rules[uid]`) into occurrences inside the window; overrides (RECURRENCE-ID) replace
    the occurrence they name; plain events pass through when they touch the window."""
    overrides = {(e.uid, e.recurrence_id[:8]) for e in events if e.recurrence_id}
    out = []
    for e in events:
        if e.recurrence_id or e.uid not in rules:
            if _touches(e, lo, hi):
                out.append(e)
            continue
        rule, ex = rules[e.uid]
        dur = (e.end - e.start) if e.end is not None else dt.timedelta(0)
        for occ in occurrences(e.start, rule, lo, hi, ex, tz):
            key = occ.strftime("%Y%m%d")
            if (e.uid, key) in overrides:
                continue
            out.append(Event(uid=e.uid, summary=e.summary, start=occ, end=occ + dur, all_day=e.all_day, location=e.location,
                             description=e.description, url=e.url, status=e.status, recurrence_id=occ.strftime("%Y%m%dT%H%M%S") if isinstance(occ, dt.datetime) else key))
    return out


def _touches(e: Event, lo: dt.datetime, hi: dt.datetime) -> bool:
    s, en = e.start, e.end if e.end is not None else e.start
    if not isinstance(s, dt.datetime):
        return s <= hi.date() and en >= lo.date()
    return s <= hi and en >= lo
