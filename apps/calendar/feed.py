"""A published calendar feed (.ics over https): Google Calendar's "secret address in iCal format", Outlook's "publish
calendar" link, any webcal. Read-only by nature. Recurrences are expanded here (rrule.py), since feeds are not."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import httpx

from . import ical, rrule
from .caldav import CalDAVError, Calendar
from .ical import Event


class Client:
    def __init__(self, name: str, url: str, transport: httpx.BaseTransport | None = None, timeout: float = 60):
        self.label = name
        self.url = url.replace("webcal://", "https://", 1)
        self.http = httpx.Client(transport=transport, timeout=timeout, follow_redirects=True, headers={"User-Agent": "pa-calendar/1"})

    def close(self) -> None:
        self.http.close()

    def calendars(self) -> list[Calendar]:
        return [Calendar(name=self.label, url=self.url, components=["VEVENT"])]

    def events_parsed(self, cal: Calendar, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> list[Event]:
        r = self.http.get(cal.url)
        if r.status_code != 200:
            raise CalDAVError(f"feed {self.label}: HTTP {r.status_code}")
        if "BEGIN:VCALENDAR" not in r.text[:2000]:
            raise CalDAVError(f"feed {self.label}: not an iCalendar file")
        evs = ical.events(r.text, tz)
        rules = {e.uid: (rrule.parse_rule(e.extra["rrule"]), set(e.extra.get("exdates", set()))) for e in evs if e.extra.get("rrule") and not e.recurrence_id}
        return rrule.expand(evs, rules, start, end, tz)
