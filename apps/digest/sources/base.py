"""Fetcher contract: fetch(since, until) -> FetchResult. One fetcher per source type."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

import httpx

from core.items import Item

USER_AGENT = "pa-digest/0.1 (personal research digest; https://github.com/zelongyin)"
COLD_START_DAYS = 3  # feed sources with no watermark yet look back this far


def cold_start(since: dt.datetime | None, until: dt.datetime, days: int = COLD_START_DAYS) -> dt.datetime:
    return since or until - dt.timedelta(days=days)


@dataclass
class FetchResult:
    items: list[Item] = field(default_factory=list)
    complete_until: dt.datetime | None = None  # new watermark; None = leave unchanged
    error: str | None = None                   # non-fatal problem worth recording
    source: str = ""


class Fetcher:
    """Subclasses set `name` and implement fetch()."""

    name: str = "base"
    transport: httpx.BaseTransport | None = None  # tests inject httpx.MockTransport

    def fetch(self, since: dt.datetime, until: dt.datetime) -> FetchResult:  # pragma: no cover
        raise NotImplementedError


def http_client(timeout: float = 60.0, headers: dict[str, str] | None = None,
                transport: httpx.BaseTransport | None = None) -> httpx.Client:
    h = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    h.update(headers or {})
    return httpx.Client(timeout=timeout, headers=h, follow_redirects=True, transport=transport)


def struct_time_to_dt(t) -> dt.datetime | None:
    """feedparser's *_parsed (time.struct_time, UTC) -> aware datetime."""
    if not t:
        return None
    import calendar

    return dt.datetime.fromtimestamp(calendar.timegm(t), tz=dt.UTC)


def strip_html(s: str | None) -> str:
    import html
    import re

    text = re.sub(r"<[^>]+>", " ", s or "")
    return " ".join(html.unescape(text).split())
