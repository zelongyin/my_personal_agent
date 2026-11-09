"""RSS/Atom fetcher (feedparser). Also used for GitHub releases.atom."""
from __future__ import annotations

import datetime as dt
import re

import feedparser

from core.items import Item

from .base import Fetcher, FetchResult, cold_start, http_client, strip_html, struct_time_to_dt

_IMG = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)


def entry_image(e) -> str | None:
    """Lead image URL from media:content / media:thumbnail / image enclosure / first <img>, if any."""
    for m in e.get("media_content") or []:
        if m.get("url") and (m.get("medium") == "image" or str(m.get("type", "")).startswith("image") or not m.get("type")):
            return m["url"]
    for m in e.get("media_thumbnail") or []:
        if m.get("url"):
            return m["url"]
    for enc in e.get("enclosures") or []:
        if str(enc.get("type", "")).startswith("image") and enc.get("href"):
            return enc["href"]
    html_src = (e.get("content") or [{}])[0].get("value") or e.get("summary") or ""
    m = _IMG.search(html_src)
    return m.group(1) if m else None


def entries_to_items(parsed, source: str, feed_name: str, since: dt.datetime, now: dt.datetime,
                     id_prefix: str = "", extra: dict | None = None) -> list[Item]:
    items: list[Item] = []
    for e in parsed.entries:
        published = struct_time_to_dt(e.get("published_parsed") or e.get("updated_parsed"))
        if published is None or published < since:
            continue  # undated entries are skipped: they would reappear forever
        link = e.get("link") or ""
        ext = e.get("id") or link
        if not ext:
            continue
        summary = e.get("summary") or ""
        if e.get("content"):
            summary = e["content"][0].get("value") or summary
        items.append(
            Item(
                source=source,
                external_id=f"{id_prefix}{ext}",
                url=link or ext,
                title=e.get("title") or "(untitled)",
                abstract=strip_html(summary)[:3000],
                authors=[a.get("name", "") for a in e.get("authors", []) if a.get("name")] or
                        ([e["author"]] if e.get("author") else []),
                published_at=published,
                raw={k: v for k, v in e.items() if k in ("id", "link", "title", "published", "updated", "author", "tags")},
                extra={"feed": feed_name, "image": entry_image(e), **(extra or {})},
            )
        )
    return items


class RssFetcher(Fetcher):
    name = "rss"

    def __init__(self, feeds: list[dict], log=print):
        self.feeds = [f for f in feeds if f.get("enabled", True)]
        self.log = log

    def fetch(self, since: dt.datetime | None, until: dt.datetime) -> FetchResult:
        res = FetchResult(source=self.name)
        since = cold_start(since, until)
        errors = []
        with http_client(transport=self.transport) as client:
            for f in self.feeds:
                try:
                    r = client.get(f["url"])
                    r.raise_for_status()
                    parsed = feedparser.parse(r.content)
                    got = entries_to_items(parsed, self.name, f["name"], since, until,
                                           extra={"kind": f.get("kind", "news")})
                    res.items += got
                    self.log(f"  rss: {f['name']}: {len(got)} new")
                except Exception as e:  # one dead feed never fails the source
                    errors.append(f"{f['name']}: {type(e).__name__}: {e}")
        if errors:
            res.error = "; ".join(errors)
        res.complete_until = until if len(errors) < len(self.feeds) else None
        return res
