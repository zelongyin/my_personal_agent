"""Newsletters → News: export article links from newsletter mail as digest items (source 'newsletter').

The digest's next run scores them with the usual Reader and shows them on the News tab next to RSS. Only the
link, headline and a short context line leave the mailbox; bodies stay private.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from urllib.parse import urlparse

import httpx

from core.items import Item, upsert_items, utcnow

from .imap import list_display
from .text import article_links, parse_html

TRACKING = ("click.", "link.", "links.", "track.", "email.", "mail.", "e.", "go.", "url", "trk", "ct.", "t.", "clicks.", "redirect")


def resolve(url: str, client: httpx.Client | None) -> str:
    """Follow tracking redirects to the article URL. Only for hosts that look like redirectors; keeps the original on failure."""
    host = (urlparse(url).hostname or "").lower()
    if client is None or not any(host.startswith(p) for p in TRACKING) and "utm_" not in url and len(url) < 120:
        return url
    try:
        r = client.head(url, follow_redirects=True, timeout=8)
        if r.status_code >= 400:
            r = client.get(url, follow_redirects=True, timeout=8)
        final = str(r.url)
        return final.split("?utm_")[0] if final.startswith("http") else url
    except (httpx.HTTPError, ValueError):
        return url


def export(conn: sqlite3.Connection, max_links: int = 20, client: httpx.Client | None = None, log=print) -> int:
    """For each triaged newsletter not yet exported: extract article links, insert as digest items. Returns items added."""
    rows = conn.execute("SELECT m.item_id, m.body_html, m.body_text, m.from_name, m.from_addr, m.list_id, i.published_at"
                        " FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.kind = 'newsletter' AND m.news_at IS NULL ORDER BY m.item_id LIMIT 30").fetchall()
    added = 0
    for r in rows:
        feed = list_display(r["list_id"] or "") or r["from_name"] or r["from_addr"]
        links = []
        if r["body_html"]:
            _, raw_links = parse_html(r["body_html"])
            links = article_links(raw_links, (r["from_addr"] or "").split("@")[-1], max_links)
        items, seen = [], set()
        for lk in links:
            url = resolve(lk["href"], client)
            key = url.split("#")[0]
            if key in seen:
                continue
            seen.add(key)
            items.append(Item(app="digest", source="newsletter", external_id=key, url=url, title=lk["title"],
                              abstract=lk["context"] if lk["context"] and lk["context"] != lk["title"] else "",
                              published_at=dt.datetime.fromisoformat(r["published_at"].replace("Z", "+00:00")) if r["published_at"] else utcnow(),
                              extra={"feed": feed, "kind": "news", "via": "email", "mail_item_id": r["item_id"]}))
        new_ids, dups = upsert_items(conn, items) if items else ([], 0)
        added += len(new_ids)
        conn.execute("UPDATE mail SET news_at=? WHERE item_id=?", (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), r["item_id"]))
        conn.commit()
        log(f"  newsletter {feed!r}: {len(links)} links, {len(new_ids)} new News items" + (f", {dups} known" if dups else ""))
    return added
