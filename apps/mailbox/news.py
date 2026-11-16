"""Newsletters → News: article links from newsletter mail go to the digest as the signal links.found (origin outside,
keyed by the message), filed on News unless app.yaml `newsletter_kinds` names another tab for the sender (markets,
research) or 'off'. The digest files them as its items (apps/digest/signals.py, source 'newsletter').

The digest's next run scores them with the usual Reader and shows them on the News tab next to RSS. Only the
link, headline and a short context line leave the mailbox; bodies stay private.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from urllib.parse import urlparse

import httpx

from core import signals
from core.items import set_extra, utcnow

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


KINDS = ("news", "markets", "research", "off")


def kind_for(from_addr: str | None, list_id: str | None, from_name: str | None, kinds: dict | None) -> str:
    """Which tab a newsletter's links go to (app.yaml `newsletter_kinds`): a key matches the sender's address, its
    domain (or a parent domain), the list, or the sender's name, case-insensitively. 'off' exports nothing."""
    if not kinds:
        return "news"
    addr = (from_addr or "").lower()
    domain = addr.split("@")[-1]
    names = {(list_display(list_id or "") or "").lower(), (from_name or "").lower()} - {""}
    for key, kind in kinds.items():
        k = str(key).strip().lower()
        # YAML reads a bare `off` (and `no`, `false`) as the boolean, so accept that as "off" rather than
        # silently ignoring the line the owner wrote.
        want = "off" if kind is False else str(kind).strip().lower()
        if k and (k == addr or domain == k or domain.endswith("." + k) or k in names) and want in KINDS:
            return want
    return "news"


def restamp(conn: sqlite3.Connection, kinds: dict | None, days: int = 14) -> int:
    """Re-file links already exported when their sender's kind changed in app.yaml (the tabs read the stamped kind).
    Returns how many items moved."""

    if not kinds:
        return 0
    since = (utcnow() - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute("SELECT i.id, i.raw, m.from_addr, m.list_id, m.from_name FROM items i"
                        " JOIN mail m ON m.item_id = json_extract(i.raw, '$.extra.mail_item_id')"
                        " WHERE i.app = 'digest' AND i.source = 'newsletter' AND i.fetched_at >= ?", (since,)).fetchall()
    moved = 0
    for r in rows:
        kind = kind_for(r["from_addr"], r["list_id"], r["from_name"], kinds)
        if kind != "off" and set_extra(conn, r["id"], kind=kind):  # the frame's item store
            moved += 1
    conn.commit()
    return moved


def export(conn: sqlite3.Connection, max_links: int = 20, client: httpx.Client | None = None, log=print, kinds: dict | None = None) -> int:
    """For each triaged newsletter not yet exported: extract article links, insert as digest items, filed on the tab
    its sender's kind names (news unless app.yaml says otherwise). Returns items added."""
    rows = conn.execute("SELECT m.item_id, m.body_html, m.body_text, m.from_name, m.from_addr, m.list_id, i.published_at"
                        " FROM mail m JOIN items i ON i.id = m.item_id"
                        " WHERE m.kind = 'newsletter' AND m.news_at IS NULL ORDER BY m.item_id LIMIT 30").fetchall()
    added, sent = 0, []
    for r in rows:
        feed = list_display(r["list_id"] or "") or r["from_name"] or r["from_addr"]
        kind = kind_for(r["from_addr"], r["list_id"], r["from_name"], kinds)
        if kind == "off":  # the owner keeps this sender in the mailbox only
            conn.execute("UPDATE mail SET news_at=? WHERE item_id=?", (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), r["item_id"]))
            conn.commit()
            log(f"  newsletter {feed!r}: off, nothing exported")
            continue
        links = []
        if r["body_html"]:
            _, raw_links = parse_html(r["body_html"])
            links = article_links(raw_links, (r["from_addr"] or "").split("@")[-1], max_links)
        found, seen = [], set()
        for lk in links:
            url = resolve(lk["href"], client)
            key = url.split("#")[0]
            if key in seen:
                continue
            seen.add(key)
            found.append({"url": url[:2000], "title": (lk["title"] or "")[:500],
                          "abstract": (lk["context"] if lk["context"] and lk["context"] != lk["title"] else "")[:2000]})
        conn.execute("UPDATE mail SET news_at=? WHERE item_id=?", (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), r["item_id"]))
        conn.commit()
        if found:  # the digest files them (apps/digest/signals.py), delivered at once below
            signals.send(conn, "links.found", {"feed": (feed or "")[:200], "kind": kind if kind in ("news", "markets", "research") else "news",
                                               "published_at": r["published_at"] or "", "mail_item_id": r["item_id"], "links": found[:100]},
                         sender="mailbox", origin="outside", record=f"mail:{r['item_id']}", key=str(r["item_id"]))
            sent.append((r["item_id"], feed, kind, len(links)))
    if sent:
        signals.deliver(conn, kinds=["links.found"], log=log)
    for item_id, feed, kind, n_links in sent:
        outs = signals.outcome(conn, "links.found", "mailbox", str(item_id))
        data = json.loads(outs[0]["data"]) if outs and outs[0]["data"] else {}
        added += int(data.get("new", 0))
        dups = int(data.get("known", 0))
        log(f"  newsletter {feed!r}: {n_links} links, {data.get('new', 0)} new {kind} items" + (f", {dups} known" if dups else "")
            + ("" if outs else " (waiting for the digest)"))
    return added
