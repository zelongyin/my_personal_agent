"""RSS/Atom fetcher (feedparser). Also used for GitHub releases.atom.

A feed URL may also be a WordPress.com public API posts endpoint
(https://public-api.wordpress.com/rest/v1.1/sites/<site>/posts/?...): some blogs hosted there put a browser check
in front of their RSS, while the official API is open to plain clients. The JSON is mapped to the same Items."""
from __future__ import annotations

import datetime as dt
import re
from urllib.parse import urlsplit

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


def is_json(response) -> bool:
    return "json" in (response.headers.get("content-type") or "")


def wpcom_posts_to_items(data: dict, source: str, feed_name: str, since: dt.datetime,
                         extra: dict | None = None) -> list[Item]:
    """WordPress.com REST v1.1 `posts` payload -> Items. External id is the post guid, the same as the RSS guid."""
    items: list[Item] = []
    for p in data.get("posts") or []:
        try:
            published = dt.datetime.fromisoformat(p["date"])
        except (KeyError, ValueError):
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=dt.UTC)
        if published < since or not (p.get("URL") or p.get("guid")):
            continue
        author = (p.get("author") or {}).get("name")
        items.append(
            Item(
                source=source,
                external_id=p.get("guid") or p["URL"],
                url=p.get("URL") or p["guid"],
                title=strip_html(p.get("title")) or "(untitled)",
                abstract=strip_html(p.get("content") or p.get("excerpt"))[:3000],
                authors=[author] if author else [],
                published_at=published,
                raw={k: p.get(k) for k in ("ID", "guid", "URL", "date", "title") if k in p},
                extra={"feed": feed_name, "image": p.get("featured_image") or None, **(extra or {})},
            )
        )
    return items


def wp_body_images(client, feed_url: str, per_page: int = 20) -> dict[str, str]:
    """post link -> the first image in its body, from the site's own WordPress REST API.

    Some WordPress sites set no featured image and put the lead picture in the post body, so nothing reaches
    the RSS entry and the card has no thumbnail. `/wp-json/wp/v2/posts` is the site's own published interface,
    read with the same plain client and no spoofing. Opt in per feed with `image_api: wordpress`."""
    u = urlsplit(feed_url)
    r = client.get(f"{u.scheme}://{u.netloc}/wp-json/wp/v2/posts", params={"per_page": per_page})
    r.raise_for_status()
    out: dict[str, str] = {}
    for post in r.json():
        link = (post.get("link") or "").rstrip("/")
        m = _IMG.search(((post.get("content") or {}).get("rendered")) or "")
        if link and m:
            out[link] = m.group(1)
    return out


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
                    extra = {"kind": f.get("kind", "news")}
                    if is_json(r):
                        got = wpcom_posts_to_items(r.json(), self.name, f["name"], since, extra=extra)
                    else:
                        got = entries_to_items(feedparser.parse(r.content), self.name, f["name"], since, until, extra=extra)
                    if f.get("image_api") == "wordpress" and any(not i.extra.get("image") for i in got):
                        try:
                            by_link = wp_body_images(client, f["url"])
                            filled = 0
                            for i in got:
                                if not i.extra.get("image"):
                                    img = by_link.get((i.url or "").rstrip("/"))
                                    if img:
                                        i.extra["image"] = img
                                        filled += 1
                            if filled:
                                self.log(f"  rss: {f['name']}: {filled} images from the site's WordPress API")
                        except Exception as e:  # the pictures are a nicety; never lose the items over them
                            errors.append(f"{f['name']} images: {type(e).__name__}: {e}")
                    res.items += got
                    self.log(f"  rss: {f['name']}: {len(got)} new")
                except Exception as e:  # one dead feed never fails the source
                    errors.append(f"{f['name']}: {type(e).__name__}: {e}")
        if errors:
            res.error = "; ".join(errors)
        res.complete_until = until if len(errors) < len(self.feeds) else None
        return res
