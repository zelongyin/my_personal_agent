"""arXiv fetcher. Ported from ~/ref/arxiv-digest/digest.py (b14625d).

Kept: announcement-window math, submittedDate range queries with minute-cursor paging,
3.5 s politeness, retry-with-backoff inside a wait budget, partial results with a
"complete until" watermark. Dropped: receipts as GitHub artifacts (now source_state).
"""
from __future__ import annotations

import datetime as dt
import http.client
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from core.items import Item, clean

from .base import USER_AGENT, Fetcher, FetchResult

ARXIV_API = "https://export.arxiv.org/api/query"
ARXIV_DELAY_S = 3.5          # arXiv asks for no more than one request every 3 seconds
ARXIV_PAGE_SIZE = 1000       # API allows 2,000; manual asks for ~1,000
ATOM = "{http://www.w3.org/2005/Atom}"
OPENSEARCH = "{http://a9.com/-/spec/opensearch/1.1/}"
RETRY_CODES = (429, 500, 502, 503, 504)
ANNOUNCE_MARGIN = dt.timedelta(minutes=30)
EASTERN = ZoneInfo("America/New_York")


def normalize_id(raw: str) -> str:
    """'arXiv:2610.01234v2 ' -> '2610.01234'"""
    raw = re.sub(r"^arxiv:", "", raw.strip(), flags=re.IGNORECASE)
    return re.sub(r"v\d+$", "", raw)


def latest_announced_cutoff(t: dt.datetime) -> dt.datetime:
    """Submission deadline (UTC) covered by arXiv's newest announcement before t.

    arXiv (US Eastern): submissions close 14:00 Mon-Fri; Mon-Thu deadlines are announced
    20:00 the same day, Friday's on Sunday 20:00. Nothing on Fri/Sat evenings.
    """
    t_et = t.astimezone(EASTERN)
    for days_back in range(8):
        day = t_et.date() - dt.timedelta(days=days_back)
        if day.weekday() >= 5:
            continue
        announce_day = day + dt.timedelta(days=2) if day.weekday() == 4 else day
        announced = dt.datetime.combine(announce_day, dt.time(20, 0), tzinfo=EASTERN)
        if announced + ANNOUNCE_MARGIN <= t_et:
            deadline = dt.datetime.combine(day, dt.time(14, 0), tzinfo=EASTERN)
            return deadline.astimezone(dt.UTC)
    raise RuntimeError("unreachable: arXiv announces at least once a week")


class ArxivUnavailable(RuntimeError):
    """arXiv kept refusing requests (rate limiting or outage)."""


def _parse_feed(root: ET.Element) -> tuple[list[Item], int]:
    total = int(root.findtext(f"{OPENSEARCH}totalResults") or 0)
    items: list[Item] = []
    for entry in root.findall(f"{ATOM}entry"):
        raw_id = (entry.findtext(f"{ATOM}id") or "").strip()
        if "/api/errors" in raw_id:
            raise RuntimeError("arXiv API error: " + clean(entry.findtext(f"{ATOM}summary")))
        if "/abs/" not in raw_id:
            continue
        published_raw = (entry.findtext(f"{ATOM}published") or "").strip()
        if not published_raw:
            continue
        aid = normalize_id(raw_id.split("/abs/", 1)[1])
        cats = [c.get("term") for c in entry.findall(f"{ATOM}category") if c.get("term")]
        items.append(
            Item(
                source="arxiv",
                external_id=aid,
                url=f"https://arxiv.org/abs/{aid}",
                title=entry.findtext(f"{ATOM}title"),
                abstract=entry.findtext(f"{ATOM}summary"),
                authors=[clean(a.findtext(f"{ATOM}name")) for a in entry.findall(f"{ATOM}author")],
                published_at=dt.datetime.fromisoformat(published_raw.replace("Z", "+00:00")),
                raw={"id": raw_id, "categories": cats, "published": published_raw,
                     "updated": entry.findtext(f"{ATOM}updated"), "comment": entry.findtext("{http://arxiv.org/schemas/atom}comment")},
                extra={"categories": cats, "pdf_url": f"https://arxiv.org/pdf/{aid}"},
            )
        )
    return items, total


class ArxivFetcher(Fetcher):
    name = "arxiv"

    def __init__(self, categories: list[str], max_wait_minutes: float = 40, extra_delay_days: int = 0,
                 cold_start_days: int = 3, log=print):
        self.categories = categories
        self.max_wait_minutes = max_wait_minutes
        self.extra_delay_days = extra_delay_days
        self.cold_start_days = cold_start_days
        self.log = log
        self._last_request = 0.0
        self._deadline = float("inf")

    # -- HTTP ---------------------------------------------------------------
    def _get(self, params: dict) -> ET.Element:
        url = ARXIV_API + "?" + urllib.parse.urlencode(params, safe=":")
        backoff, err = 30.0, "unknown error"
        for attempt in range(1, 500):
            wait = ARXIV_DELAY_S - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            retry_after = None
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=180) as resp:
                    return ET.fromstring(resp.read())
            except urllib.error.HTTPError as e:
                if e.code not in RETRY_CODES:
                    raise
                ra = e.headers.get("Retry-After") if e.headers else None
                try:
                    retry_after = max(ARXIV_DELAY_S, min(float(ra), 600.0)) if ra else None
                except ValueError:
                    retry_after = None
                err = f"HTTP {e.code}"
            except (OSError, http.client.HTTPException, ET.ParseError) as e:
                err = f"{type(e).__name__}: {e}"
            remaining = self._deadline - time.monotonic()
            if remaining <= 0:
                raise ArxivUnavailable(f"{err}; still refused after the full wait ({attempt} attempts)")
            pause = min(max(retry_after or 0.0, backoff), remaining)
            self.log(f"  arxiv: request failed ({err}); waiting {pause:.0f}s (attempt {attempt})")
            time.sleep(pause)
            backoff = min(backoff * 2, 300.0)
        raise ArxivUnavailable(f"{err}; gave up")

    # -- paging -------------------------------------------------------------
    def _fetch_range(self, a: dt.datetime, b: dt.datetime, found: dict[str, Item], progress: dict) -> None:
        cat_query = " OR ".join(f"cat:{c}" for c in self.categories)
        cursor = progress.setdefault("cursor", a)
        while True:
            params = {
                "search_query": f"({cat_query}) AND submittedDate:[{cursor:%Y%m%d%H%M} TO {b:%Y%m%d%H%M}]",
                "start": 0, "max_results": ARXIV_PAGE_SIZE,
                "sortBy": "submittedDate", "sortOrder": "ascending",
            }
            batch, total = _parse_feed(self._get(params))
            for attempt in range(1, 3):  # the API occasionally returns a short/empty page by mistake
                short = len(batch) < min(total, ARXIV_PAGE_SIZE)
                suspicious_empty = total == 0 and b - cursor >= dt.timedelta(hours=12)
                if not (short or suspicious_empty):
                    break
                self.log(f"  arxiv: returned {len(batch)} of {total}; retrying")
                time.sleep(10 * attempt)
                batch, total = _parse_feed(self._get(params))
            else:
                if total == 0 and b - cursor >= dt.timedelta(hours=12):
                    raise ArxivUnavailable(f"arXiv listed nothing for {cursor:%Y-%m-%d %H:%M} – {b:%Y-%m-%d %H:%M} UTC")
                if len(batch) < min(total, ARXIV_PAGE_SIZE):
                    raise ArxivUnavailable(f"arXiv kept returning {len(batch)} of {total} papers")
            for p in batch:
                if a <= p.published_at < b:
                    found.setdefault(p.external_id, p)
            if not batch or total <= len(batch):
                progress["done"] = True
                return
            nxt = max(p.published_at for p in batch).replace(second=0, microsecond=0)
            if nxt <= cursor:
                self.log("  arxiv: over 1,000 papers in one minute; some may be missing")
                progress["done"] = True
                return
            cursor = progress["cursor"] = nxt
            self.log(f"  arxiv: received {len(batch)} of {total}; continuing from {cursor:%Y-%m-%d %H:%M} UTC")

    # -- public -------------------------------------------------------------
    def window(self, since: dt.datetime | None, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
        """[start, end): from the watermark (or a cold-start window) to the newest announcement."""
        shifted = now - dt.timedelta(days=self.extra_delay_days)
        end = latest_announced_cutoff(shifted)
        start = since or latest_announced_cutoff(shifted - dt.timedelta(days=self.cold_start_days))
        return start, end

    def fetch(self, since: dt.datetime | None, until: dt.datetime) -> FetchResult:
        start, end = self.window(since, until)
        if start >= end:
            return FetchResult(source=self.name, complete_until=None,
                               error=None)  # nothing announced since the last run (weekend)
        self.log(f"  arxiv: {', '.join(self.categories)} submitted {start:%Y-%m-%d %H:%M} – {end:%Y-%m-%d %H:%M} UTC")
        self._deadline = time.monotonic() + self.max_wait_minutes * 60
        found: dict[str, Item] = {}
        progress: dict = {}
        last: ArxivUnavailable | None = None
        for attempt in (1, 2):
            try:
                self._fetch_range(start, end, found, progress)
                return FetchResult(source=self.name, items=sorted(found.values(), key=lambda p: p.published_at),
                                   complete_until=end)
            except ArxivUnavailable as e:  # noqa: PERF203
                last = e
                self.log(f"  arxiv: unavailable ({e}); have {len(found)} so far" + (", retrying" if attempt == 1 else ""))
        cursor = progress.get("cursor", start)
        partial = sorted((p for p in found.values() if p.published_at < cursor), key=lambda p: p.published_at)
        if not partial:
            # "listed nothing" is kept apart from a refusal: on an arXiv holiday the API has no papers for the window
            # until the next announcement, and the pages word it differently (core/web/build.py: source_failures)
            raise ArxivUnavailable(str(last) if last and "listed nothing" in str(last) else "arXiv refused every request")
        return FetchResult(source=self.name, items=partial, complete_until=cursor,
                           error=f"partial: complete only up to {cursor:%Y-%m-%d %H:%M} UTC")
