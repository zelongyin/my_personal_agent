"""A published calendar feed (.ics over https): Google Calendar's "secret address in iCal format", Outlook's "publish
calendar" link, any webcal. Read-only by nature. Recurrences are expanded here (rrule.py), since feeds are not."""
from __future__ import annotations

import datetime as dt
import re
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

    def _text(self) -> str:
        if getattr(self, "_cached", None) is None:
            r = self.http.get(self.url)
            if r.status_code != 200:
                raise CalDAVError(f"feed {self.label}: HTTP {r.status_code}")
            if "BEGIN:VCALENDAR" not in r.text[:2000]:
                raise CalDAVError(f"feed {self.label}: not an iCalendar file")
            self._cached = r.text
        return self._cached

    def calendars(self) -> list[Calendar]:
        """One calendar, named as the feed names itself (X-WR-CALNAME) or after the account label."""
        m = re.search(r"^X-WR-CALNAME[^:]*:(.*)$", self._text(), re.M)
        name = ical.unescape(m.group(1)) if m else self.label
        return [Calendar(name=name or self.label, url=self.url, components=["VEVENT"])]

    def events_parsed(self, cal: Calendar, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> list[Event]:
        evs = ical.events(self._text(), tz)
        rules = {e.uid: (rrule.parse_rule(e.extra["rrule"]), set(e.extra.get("exdates", set()))) for e in evs if e.extra.get("rrule") and not e.recurrence_id}
        return rrule.expand(evs, rules, start, end, tz)
