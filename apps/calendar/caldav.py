"""CalDAV client for one account (iCloud by default): find the calendars, fetch the events of a window. Official
protocol (RFC 4791), basic auth with an app-specific password, httpx + ElementTree; no third-party CalDAV library."""
from __future__ import annotations

import datetime as dt
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import urljoin

import httpx

NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:caldav", "a": "http://apple.com/ns/ical/"}
ICLOUD = "https://caldav.icloud.com/"


class CalDAVError(Exception):
    pass


@dataclass
class Calendar:
    name: str
    url: str
    components: list[str] = field(default_factory=list)  # VEVENT, VTODO
    color: str = ""
    own: bool = False  # the owner's own calendar (Google's primary, “My Google Calendar”, shown as Gmail): never set aside

    @property
    def has_events(self) -> bool:
        return not self.components or "VEVENT" in self.components


def _stamp(t: dt.datetime) -> str:
    return t.astimezone(dt.UTC).strftime("%Y%m%dT%H%M%SZ")


class Client:
    def __init__(self, user: str, password: str, base: str = ICLOUD, transport: httpx.BaseTransport | None = None, timeout: float = 60):
        self.base = base
        self.http = httpx.Client(auth=(user, password), transport=transport, timeout=timeout, follow_redirects=True,
                                 headers={"Content-Type": "text/xml; charset=utf-8", "User-Agent": "pa-calendar/1 (CalDAV)"})

    def close(self) -> None:
        self.http.close()

    def _xml(self, method: str, url: str, body: str, depth: str) -> ET.Element:
        r = self.http.request(method, url, content=body, headers={"Depth": depth})
        if r.status_code == 401:
            raise CalDAVError("the calendar account rejected the login (APPLE_ID / APPLE_APP_PASSWORD)")
        if r.status_code != 207:
            raise CalDAVError(f"{method} {url.split('/', 3)[2] if '://' in url else url}: HTTP {r.status_code}")
        try:
            return ET.fromstring(r.text)
        except ET.ParseError as e:
            raise CalDAVError(f"unreadable response to {method}: {e}") from e

    def principal(self) -> str:
        root = self._xml("PROPFIND", self.base, '<d:propfind xmlns:d="DAV:"><d:prop><d:current-user-principal/></d:prop></d:propfind>', "0")
        href = root.find(".//d:current-user-principal/d:href", NS)
        if href is None or not href.text:
            raise CalDAVError("no principal in the server's answer")
        return urljoin(self.base, href.text)

    def home(self) -> str:
        root = self._xml("PROPFIND", self.principal(),
                         '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-home-set/></d:prop></d:propfind>', "0")
        href = root.find(".//c:calendar-home-set/d:href", NS)
        if href is None or not href.text:
            raise CalDAVError("no calendar home in the server's answer")
        return urljoin(self.base, href.text)

    def calendars(self) -> list[Calendar]:
        home = self.home()
        root = self._xml("PROPFIND", home,
                         '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:a="http://apple.com/ns/ical/">'
                         '<d:prop><d:displayname/><d:resourcetype/><c:supported-calendar-component-set/><a:calendar-color/></d:prop></d:propfind>', "1")
        out = []
        for resp in root.findall("d:response", NS):
            if resp.find(".//d:resourcetype/c:calendar", NS) is None:
                continue
            href = resp.findtext("d:href", default="", namespaces=NS)
            comps = [c.get("name", "") for c in resp.findall(".//c:supported-calendar-component-set/c:comp", NS)]
            out.append(Calendar(name=resp.findtext(".//d:displayname", default="", namespaces=NS).strip() or href.rstrip("/").rsplit("/", 1)[-1],
                                url=urljoin(home, href), components=comps, color=resp.findtext(".//a:calendar-color", default="", namespaces=NS).strip()))
        return out

    def events(self, cal: Calendar, start: dt.datetime, end: dt.datetime) -> list[tuple[str, str, str]]:
        """[(href, etag, ics)] for the events overlapping [start, end); recurring events come back expanded by the server."""
        s, e = _stamp(start), _stamp(end)
        body = (f'<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:getetag/>'
                f'<c:calendar-data><c:expand start="{s}" end="{e}"/></c:calendar-data></d:prop>'
                f'<c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="{s}" end="{e}"/>'
                f'</c:comp-filter></c:comp-filter></c:filter></c:calendar-query>')
        root = self._xml("REPORT", cal.url, body, "1")
        out = []
        for resp in root.findall("d:response", NS):
            data = resp.find(".//c:calendar-data", NS)
            if data is None or not (data.text or "").strip():
                continue
            out.append((resp.findtext("d:href", default="", namespaces=NS), resp.findtext(".//d:getetag", default="", namespaces=NS), data.text))
        return out
