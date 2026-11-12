"""Enough RRULE to expand a published calendar feed (Google's secret address, Outlook's published .ics) inside a window:
FREQ daily/weekly/monthly/yearly, INTERVAL, COUNT, UNTIL, BYDAY (weekly days; monthly ordinals like 2TU, -1FR), BYMONTHDAY,
BYMONTH, EXDATE, and RECURRENCE-ID overrides. Anything stranger falls back to the first occurrence only."""
from __future__ import annotations

import calendar as _cal
import datetime as dt

from .ical import Event, parse_dt

DAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
MAX_OCCURRENCES = 2000


def parse_rule(text: str) -> dict:
    out = {}
    for part in text.split(";"):
        k, _, v = part.partition("=")
        out[k.upper()] = v
    return out


def _byday(v: str) -> list[tuple[int | None, int]]:
    out = []
    for tok in v.split(","):
        tok = tok.strip()
        if not tok:
            continue
        ordn = tok[:-2]
        out.append((int(ordn) if ordn else None, DAYS[tok[-2:]]))
    return out


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date | None:
    days = [d for d in range(1, _cal.monthrange(year, month)[1] + 1) if dt.date(year, month, d).weekday() == weekday]
    if not days:
        return None
    try:
        return dt.date(year, month, days[n - 1] if n > 0 else days[n])
    except IndexError:
        return None


def occurrences(start: dt.datetime | dt.date, rule: dict, lo: dt.datetime | dt.date, hi: dt.datetime | dt.date,
                exdates: set, tz: dt.tzinfo) -> list[dt.datetime | dt.date]:
    """Occurrence starts within [lo, hi]. `start` is the first occurrence; dates stay dates, datetimes stay aware."""
    freq, interval = rule.get("FREQ", "").upper(), max(1, int(rule.get("INTERVAL", 1) or 1))
    count = int(rule["COUNT"]) if rule.get("COUNT") else None
    until = None
    if rule.get("UNTIL"):
        until, _ = parse_dt(rule["UNTIL"], {}, tz)
        if isinstance(until, dt.datetime) and not isinstance(start, dt.datetime):
            until = until.date()
        elif isinstance(start, dt.datetime) and not isinstance(until, dt.datetime):
            until = dt.datetime.combine(until, dt.time.max, start.tzinfo)
    is_dt = isinstance(start, dt.datetime)
    day0 = start.date() if is_dt else start
    bydays = _byday(rule["BYDAY"]) if rule.get("BYDAY") else []
    bymonthday = [int(x) for x in rule["BYMONTHDAY"].split(",")] if rule.get("BYMONTHDAY") else []
    bymonth = [int(x) for x in rule["BYMONTH"].split(",")] if rule.get("BYMONTH") else []

    def candidates():
        if freq == "DAILY":
            d = day0
            while True:
                yield d
                d += dt.timedelta(days=interval)
        elif freq == "WEEKLY":
            wk = day0 - dt.timedelta(days=day0.weekday())
            days = sorted({w for _, w in bydays}) or [day0.weekday()]
            while True:
                for w in days:
                    d = wk + dt.timedelta(days=w)
                    if d >= day0:
                        yield d
                wk += dt.timedelta(weeks=interval)
        elif freq in ("MONTHLY", "YEARLY"):
            y, m = day0.year, day0.month
            while True:
                months = [m] if freq == "MONTHLY" else (bymonth or [day0.month])
                for mm in months:
                    ds = []
                    if bydays:
                        for n, w in bydays:
                            if n is not None:
                                x = _nth_weekday(y, mm, w, n)
                                if x:
                                    ds.append(x)
                            else:
                                ds += [dt.date(y, mm, d) for d in range(1, _cal.monthrange(y, mm)[1] + 1) if dt.date(y, mm, d).weekday() == w]
                    elif bymonthday:
                        for md in bymonthday:
                            last = _cal.monthrange(y, mm)[1]
                            d = md if md > 0 else last + 1 + md
                            if 1 <= d <= last:
                                ds.append(dt.date(y, mm, d))
                    else:
                        last = _cal.monthrange(y, mm)[1]
                        if day0.day <= last:
                            ds.append(dt.date(y, mm, day0.day))
                    for d in sorted(ds):
                        if d >= day0:
                            yield d
                if freq == "MONTHLY":
                    m += interval
                    while m > 12:
                        m, y = m - 12, y + 1
                else:
                    y += interval
        else:
            yield day0

    lo_c = lo if is_dt == isinstance(lo, dt.datetime) else (lo.date() if isinstance(lo, dt.datetime) else dt.datetime.combine(lo, dt.time.min, start.tzinfo))
    hi_c = hi if is_dt == isinstance(hi, dt.datetime) else (hi.date() if isinstance(hi, dt.datetime) else dt.datetime.combine(hi, dt.time.max, start.tzinfo))
    out, n = [], 0
    for d in candidates():
        occ = dt.datetime.combine(d, start.timetz()) if is_dt else d
        n += 1
        if (count is not None and n > count) or (until is not None and occ > until) or n > MAX_OCCURRENCES:
            break
        if occ > hi_c:
            break
        if occ in exdates or (is_dt and occ.date() in exdates):
            continue
        if occ >= lo_c:
            out.append(occ)
        if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
            break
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
