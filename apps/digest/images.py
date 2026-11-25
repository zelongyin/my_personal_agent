"""Preview pictures for cards whose feed published none.

Many feeds carry no image at all, so their cards show as plain text. Every publisher already declares a
preview picture for link sharing, in its own page head as `og:image` — the tag that makes a link show a
picture in a chat app. Reading that needs no model and no key.

Kept deliberately small: only items the owner will actually see (`min_score`), only the head of the page and
only the first `MAX_BYTES` of it, one attempt per item ever (`extra.image_tried`), and a cap per run. A feed
that publishes its own picture is never touched, and nor is arXiv.

    python -m apps.digest.images --check     # coverage per source, writes nothing
    python -m apps.digest.images             # fill what is missing, newest first
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from urllib.parse import urljoin, urlsplit

from apps.digest.sources.base import http_client
from core import db
from core.items import set_extra

MAX_BYTES = 150_000          # og:image lives in the head; never read a whole article
MIN_SCORE = 4                # 4 and up is what shows above "The rest"
LIMIT = 80                   # per run, so one bad morning cannot balloon
DAYS = 3                     # only recent items; older cards have scrolled away
TIMEOUT = 10.0

_META = re.compile(r"<meta\b[^>]*?>", re.I | re.S)
_LINK = re.compile(r"<link\b[^>]*?>", re.I | re.S)
_ATTR = re.compile(r"""([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_HEAD_END = re.compile(r"</head\s*>", re.I)
_OG_IMAGE = re.compile(r"""<meta\b[^>]*?og:image["'][^>]*?>""", re.I | re.S)
# in order of preference; the first that resolves wins
WANT = ("og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src", "image")


def _attrs(tag: str) -> dict[str, str]:
    return {m.group(1).lower(): (m.group(2) or m.group(3) or m.group(4) or "") for m in _ATTR.finditer(tag)}


def head_image(html: str, base_url: str = "") -> str | None:
    """The page's declared preview picture, absolute. None when it declares none."""
    head = html[: m.start()] if (m := _HEAD_END.search(html)) else html
    found: dict[str, str] = {}
    for tag in _META.findall(head):
        a = _attrs(tag)
        key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
        if key in WANT and a.get("content") and key not in found:
            found[key] = a["content"].strip()
    for tag in _LINK.findall(head):
        a = _attrs(tag)
        if "image_src" in (a.get("rel") or "").lower() and a.get("href"):
            found.setdefault("image", a["href"].strip())
    for key in WANT:
        raw = found.get(key)
        if not raw:
            continue
        url = urljoin(base_url, raw) if base_url else raw
        if urlsplit(url).scheme in ("http", "https"):
            return url
    return None


def fetch_image(client, url: str) -> tuple[str | None, str]:
    """(picture, outcome) for one article. Outcome is found, none, blocked or error; never raises.

    `blocked` is a publisher refusing a plain client. The house does not pretend to be a browser, so those
    pages have no picture for us, and saying so lets the next run skip the whole domain."""
    try:
        with client.stream("GET", url, timeout=TIMEOUT) as r:
            if r.status_code in (401, 403, 429) or 500 <= r.status_code < 600:
                return None, "blocked"
            if r.status_code != 200 or "html" not in (r.headers.get("content-type") or "").lower():
                return None, "none"
            # Stop at the preview tag, the end of the head, or the cap — whichever comes first. Most pages
            # declare it in the first few KB; a few bury it behind a pile of inline script.
            # Stop at the complete preview tag, the end of the head, or the cap — whichever comes first.
            # Most pages declare it in the first few KB; a few bury it behind a pile of inline script.
            chunks, got = [], 0
            for chunk in r.iter_bytes(16_384):
                chunks.append(chunk)
                got += len(chunk)
                text = b"".join(chunks).decode("utf-8", "replace")
                if _OG_IMAGE.search(text) or got >= MAX_BYTES or _HEAD_END.search(text):
                    break
            img = head_image(b"".join(chunks).decode("utf-8", "replace"), str(r.url))
            return img, ("found" if img else "none")
    except Exception:  # noqa: BLE001 - a picture is a nicety; a bad page must never stop the run
        return None, "error"


def _missing(conn: sqlite3.Connection, min_score: int, days: int, limit: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT i.id, i.url, i.raw, MAX(s.score) AS score FROM items i JOIN scores s ON s.item_id = i.id"
        " WHERE i.app = 'digest' AND i.source != 'arxiv'"
        "   AND i.fetched_at >= datetime('now', ?)"
        "   AND (json_extract(i.raw, '$.extra.image') IS NULL OR json_extract(i.raw, '$.extra.image') = '')"
        "   AND json_extract(i.raw, '$.extra.image_tried') IS NULL"
        " GROUP BY i.id HAVING MAX(s.score) >= ?"
        " ORDER BY MAX(s.score) DESC, i.id DESC LIMIT ?",
        (f"-{int(days)} day", int(min_score), int(limit)),
    ).fetchall()


def blocked_hosts(conn: sqlite3.Connection, days: int = 14, min_hits: int = 3) -> set[str]:
    """Hosts that have refused a plain client often enough to stop asking."""
    rows = conn.execute(
        "SELECT i.url FROM items i WHERE i.app = 'digest'"
        "   AND json_extract(i.raw, '$.extra.image_tried') = 'blocked'"
        "   AND i.fetched_at >= datetime('now', ?)", (f"-{int(days)} day",)).fetchall()
    seen: dict[str, int] = {}
    for r in rows:
        host = urlsplit(r["url"] or "").netloc.lower()
        if host:
            seen[host] = seen.get(host, 0) + 1
    return {h for h, n in seen.items() if n >= min_hits}


def fill(conn: sqlite3.Connection, min_score: int = MIN_SCORE, limit: int = LIMIT, days: int = DAYS,
         client=None, log=print) -> dict:
    """Fill the preview picture on recent items that scored well and have none. Returns the counts."""
    rows = _missing(conn, min_score, days, limit)
    if not rows:
        return {"looked": 0, "found": 0, "skipped": 0}
    own = client is None
    client = client or http_client(timeout=TIMEOUT)
    skip = blocked_hosts(conn)
    counts = {"looked": 0, "found": 0, "skipped": 0}
    try:
        for r in rows:
            host = urlsplit(r["url"] or "").netloc.lower()
            if not r["url"]:
                img, outcome = None, "none"
            elif host in skip:
                img, outcome = None, "blocked"      # no request: this host has refused us before
                counts["skipped"] += 1
            else:
                img, outcome = fetch_image(client, r["url"])
                counts["looked"] += 1
            # `items` belongs to the frame, so the change goes through its own helper, not a bare UPDATE
            changes = {"image_tried": outcome}      # one attempt per item, whatever the outcome
            if img:
                changes["image"] = img
                counts["found"] += 1
            set_extra(conn, r["id"], **changes)
        conn.commit()
    finally:
        if own:
            client.close()
    log(f"  images: {counts['found']} found in {counts['looked']} articles read"
        + (f", {counts['skipped']} skipped on hosts that refuse us" if counts["skipped"] else ""))
    return counts


def coverage(conn: sqlite3.Connection, days: int = 7) -> list[dict]:
    """Per source: how many recent items have a picture. Shows a feed whose pictures have quietly stopped."""
    rows = conn.execute(
        "SELECT COALESCE(json_extract(raw, '$.extra.feed'), source) AS src, COUNT(*) AS n,"
        "       SUM(CASE WHEN COALESCE(json_extract(raw, '$.extra.image'), '') != '' THEN 1 ELSE 0 END) AS withimg"
        " FROM items WHERE app = 'digest' AND source != 'arxiv' AND fetched_at >= datetime('now', ?)"
        " GROUP BY src ORDER BY n DESC", (f"-{int(days)} day",)).fetchall()
    return [{"source": r["src"], "items": r["n"], "with_image": r["withimg"]} for r in rows]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="report coverage per source and write nothing")
    ap.add_argument("--min-score", type=int, default=MIN_SCORE)
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--days", type=int, default=DAYS)
    ap.add_argument("--db", default=None)
    a = ap.parse_args(argv)
    conn = db.connect(a.db)
    db.init(conn)
    if a.check:
        print(f"{'with picture':>13}  source")
        for row in coverage(conn, days=max(a.days, 7)):
            print(f"  {row['with_image']:4}/{row['items']:<4}     {row['source']}")
        pend = len(_missing(conn, a.min_score, a.days, 10_000))
        print(f"\n{pend} recent items scoring {a.min_score}+ have no picture and have not been looked up yet.")
        refuse = sorted(blocked_hosts(conn))
        if refuse:
            print("hosts that refuse a plain client, so never looked up again: " + ", ".join(refuse))
        return 0
    got = fill(conn, min_score=a.min_score, limit=a.limit, days=a.days)
    print(f"read {got['looked']}, found {got['found']}, skipped {got['skipped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
