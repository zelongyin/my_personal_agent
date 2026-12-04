"""Google Calendar through the Calendar API with the house's Google OAuth client (GMAIL_CLIENT_ID / _SECRET /
GMAIL_REFRESH_TOKEN in .env; the refresh token must carry a calendar scope, see google_oauth.py). Sync reads here; write.py adds or changes events the owner confirmed."""
from __future__ import annotations

import datetime as dt
import urllib.parse
from zoneinfo import ZoneInfo

import httpx

from .caldav import CalDAVError, Calendar
from .ical import UTC, Event

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/calendar/v3"
SCOPES = ("https://www.googleapis.com/auth/calendar.readonly", "https://www.googleapis.com/auth/calendar.events")


class Client:
    label = "Google"

    def __init__(self, client_id: str, client_secret: str, refresh_token: str, transport: httpx.BaseTransport | None = None, timeout: float = 60):
        self.creds = (client_id, client_secret, refresh_token)
        self.http = httpx.Client(transport=transport, timeout=timeout, headers={"User-Agent": "pa-calendar/1"})
        self._token: str | None = None

    def close(self) -> None:
        self.http.close()

    def token(self) -> str:
        if self._token:
            return self._token
        cid, sec, rt = self.creds
        r = self.http.post(TOKEN_URL, data={"client_id": cid, "client_secret": sec, "refresh_token": rt, "grant_type": "refresh_token"})
        if r.status_code != 200:
            raise CalDAVError(f"Google token refresh failed: HTTP {r.status_code}")
        self._token = r.json()["access_token"]
        return self._token

    def _get(self, path: str, **params) -> dict:
        r = self.http.get(API + path, params=params, headers={"Authorization": "Bearer " + self.token()})
        if r.status_code == 403:
            try:
                msg = r.json()["error"]["message"]
            except (ValueError, KeyError):
                msg = ""
            if "has not been used in project" in msg or "is disabled" in msg:
                raise CalDAVError("Google Calendar API is not enabled for the house's Google project: open console.developers.google.com, APIs, enable Google Calendar API")
            raise CalDAVError("Google refused: the refresh token lacks a calendar scope (run python -m apps.calendar.google_oauth)")
        if r.status_code != 200:
            raise CalDAVError(f"Google Calendar API {path}: HTTP {r.status_code}")
        return r.json()

    def write(self, method: str, path: str, body: dict | None) -> dict:
        """POST, PATCH or DELETE an event (apps/calendar/write.py, after the owner confirmed it). Returns Google's event
        ({} for a delete; an event already gone counts as deleted)."""
        r = self.http.request(method, API + path, json=body, headers={"Authorization": "Bearer " + self.token()})
        if method == "DELETE" and r.status_code in (200, 204, 410):
            return {}
        if r.status_code == 403:
            raise CalDAVError("Google refused the change: the calendar is read-only, or the sign-in lacks calendar.events")
        if r.status_code not in (200, 201):
            raise CalDAVError(f"Google Calendar API {method} {path.split('/events')[0]}: HTTP {r.status_code}" + _why(r))
        return r.json()

    def calendars(self) -> list[Calendar]:
        out = []
        for c in self._get("/users/me/calendarList").get("items", []):
            if c.get("hidden") or c.get("deleted"):
                continue
            name = "Gmail" if c.get("primary") else (c.get("summaryOverride") or c.get("summary") or c["id"])  # the main calendar is named after the address
            out.append(Calendar(name=name, url=c["id"], components=["VEVENT"], color=c.get("backgroundColor", ""), own=bool(c.get("primary"))))
        return out

    def events_parsed(self, cal: Calendar, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> list[Event]:
        """Expanded occurrences in [start, end), straight from the API (singleEvents expands recurrences)."""
        out, token = [], None
        while True:
            params = {"singleEvents": "true", "orderBy": "startTime", "maxResults": 250, "timeMin": start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "timeMax": end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
            if token:
                params["pageToken"] = token
            j = self._get(f"/calendars/{_quote(cal.url)}/events", **params)
            for it in j.get("items", []):
                if it.get("status") == "cancelled":
                    continue
                s, e = it.get("start", {}), it.get("end", {})
                if "date" in s:
                    st, en, all_day = dt.date.fromisoformat(s["date"]), dt.date.fromisoformat(e.get("date", s["date"])), True
                else:
                    st, en, all_day = _parse(s.get("dateTime"), tz), _parse(e.get("dateTime") or s.get("dateTime"), tz), False
                out.append(Event(uid=it.get("iCalUID") or it["id"], summary=it.get("summary", ""), start=st, end=en, all_day=all_day,
                                 location=it.get("location", ""), description=it.get("description", ""), url=it.get("htmlLink", ""),
                                 status=it.get("status", ""), recurrence_id=it.get("originalStartTime", {}).get("dateTime") or it.get("originalStartTime", {}).get("date") or "",
                                 extra={"href": it["id"], "etag": it.get("etag", "")}))
            token = j.get("nextPageToken")
            if not token:
                return out


def _quote(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")


def _parse(v: str | None, tz: ZoneInfo) -> dt.datetime:
    if not v:
        raise ValueError("event without a start")
    t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=tz)


def quote(s: str) -> str:
    """A calendar or event id for a Calendar API path."""
    return urllib.parse.quote(s, safe="")


def _why(r) -> str:
    """Google's own reason for a refused write, short ("" when it gave none), so the card can say what to fix."""
    try:
        msg = str(((r.json() or {}).get("error") or {}).get("message") or "")
    except ValueError:
        return ""
    return f" ({msg[:120]})" if msg else ""
