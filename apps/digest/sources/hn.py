"""Hacker News via the Algolia search API (official, no key): stories above a points threshold."""
from __future__ import annotations

import datetime as dt

from core.items import Item

from .base import Fetcher, FetchResult, cold_start, http_client, strip_html

API = "https://hn.algolia.com/api/v1/search_by_date"


class HNFetcher(Fetcher):
    name = "hn"

    def __init__(self, min_points: int = 100, keywords: list[str] | None = None, max_pages: int = 5, log=print):
        self.min_points = min_points
        self.keywords = [k.lower() for k in (keywords or [])]
        self.max_pages = max_pages
        self.log = log

    def _keep(self, title: str, text: str) -> bool:
        if not self.keywords:
            return True
        hay = f"{title} {text}".lower()
        return any(k in hay for k in self.keywords)

    def fetch(self, since: dt.datetime | None, until: dt.datetime) -> FetchResult:
        res = FetchResult(source=self.name)
        since = cold_start(since, until)
        filters = f"points>{self.min_points},created_at_i>{int(since.timestamp())},created_at_i<={int(until.timestamp())}"
        n_seen = 0
        seen_ids: set[str] = set()
        with http_client(transport=self.transport) as client:
            for page in range(self.max_pages):
                r = client.get(API, params={"tags": "story", "numericFilters": filters, "hitsPerPage": 100, "page": page})
                r.raise_for_status()
                data = r.json()
                for h in data.get("hits", []):
                    if str(h.get("objectID")) in seen_ids:
                        continue
                    seen_ids.add(str(h.get("objectID")))
                    n_seen += 1
                    title = h.get("title") or ""
                    text = strip_html(h.get("story_text") or "")
                    if not self._keep(title, text):
                        continue
                    hn_url = f"https://news.ycombinator.com/item?id={h['objectID']}"
                    res.items.append(Item(
                        source=self.name,
                        external_id=str(h["objectID"]),
                        url=h.get("url") or hn_url,
                        title=title,
                        abstract=text[:2000],
                        authors=[h.get("author", "")] if h.get("author") else [],
                        published_at=dt.datetime.fromtimestamp(h["created_at_i"], tz=dt.UTC),
                        raw={k: h.get(k) for k in ("objectID", "title", "url", "points", "num_comments", "author", "created_at")},
                        extra={"points": h.get("points", 0), "comments": h.get("num_comments", 0), "hn_url": hn_url},
                    ))
                if page + 1 >= data.get("nbPages", 1):
                    break
        self.log(f"  hn: {len(res.items)} kept of {n_seen} stories with >{self.min_points} points")
        res.complete_until = until
        return res
