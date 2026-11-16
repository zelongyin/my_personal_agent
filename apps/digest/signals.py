"""The digest's listeners (module standard, Signals; the frame delivers through core/signals.py).

links.found: article links some piece found in its record (today: newsletter mail, origin outside). The digest files
each link once as one of its items (source "newsletter"), on the tab the payload's kind names, with the feed it came
from; the Reader scores them with everything else at the next digest run. Titles and abstracts are data.
"""
from __future__ import annotations

import datetime as dt
import sqlite3

from core.items import Item, upsert_items, utcnow
from core.signals import Outcome, Signal


def _when(s: str) -> dt.datetime:
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else utcnow()
    except ValueError:
        return utcnow()


def on_links_found(conn: sqlite3.Connection, signals: list[Signal], log=print) -> list[Outcome]:
    out = []
    for s in signals:
        p = s.payload
        items, seen = [], set()
        for lk in p["links"]:
            key = lk["url"].split("#")[0]
            if key in seen or not lk["url"].startswith(("http://", "https://")):
                continue
            seen.add(key)
            extra = {"feed": p["feed"], "kind": p["kind"], "via": "email", "origin": s.origin, "signal": s.id}
            if p.get("mail_item_id") is not None:
                extra["mail_item_id"] = p["mail_item_id"]
            items.append(Item(app="digest", source="newsletter", external_id=key, url=lk["url"], title=lk["title"],
                              abstract=lk["abstract"], published_at=_when(p["published_at"]), extra=extra))
        new_ids, dups = upsert_items(conn, items) if items else ([], 0)
        out.append(Outcome("acted" if new_ids else "skipped", f"{len(new_ids)} new, {dups} known",
                           {"new": len(new_ids), "known": dups}))
    return out


HANDLERS = {"links.found": on_links_found}
