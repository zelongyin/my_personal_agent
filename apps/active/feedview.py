"""What the Home feed shows around a post (wiki/notes/home-feed.md): where it came from, as short labels with links to
the house's own pages, and a price line for a market move. Read from the record; no model."""
from __future__ import annotations

import sqlite3

PAGES = {"mail": "mailbox.html", "px": "markets.html", "soon": "work-calendar.html", "event": "work-calendar.html",
         "todo": "work-todo.html", "brief": "index.html"}


def sources(conn: sqlite3.Connection, refs: list[str]) -> list[dict]:
    """[{label, title, url}] for a post's refs: an article links to itself, everything else to its page in the house."""
    out = []
    for k in refs[:4]:
        kind, _, rest = k.partition(":")
        if kind == "item" and rest.isdigit():
            r = conn.execute("SELECT title, url, source, app FROM items WHERE id = ?", (int(rest),)).fetchone()
            if r:
                out.append({"label": "Paper" if r["source"] == "arxiv" else "News", "title": r["title"] or "", "url": r["url"] or ""})
        elif kind == "mail" and rest.isdigit():
            r = conn.execute("SELECT i.title, m.from_name, m.from_addr FROM mail m JOIN items i ON i.id = m.item_id WHERE m.item_id = ?",
                             (int(rest),)).fetchone()
            if r:
                out.append({"label": "Mail · " + (r["from_name"] or r["from_addr"] or ""), "title": r["title"] or "",
                            "url": f"mailbox.html#m{int(rest)}"})
        elif kind == "px":
            sym = rest.split(":")[0]  # the Markets page opens the symbol named in the hash
            out.append({"label": "Markets · " + sym, "title": "", "url": PAGES["px"] + "#" + sym})
        elif kind in PAGES:
            out.append({"label": {"soon": "Calendar", "event": "Calendar", "todo": "To-do", "brief": "Briefing"}[kind], "title": "",
                        "url": PAGES[kind]})
    return out


def chart(conn: sqlite3.Connection, refs: list[str], days: int = 30) -> dict | None:
    """The closes of the first market a post rests on, oldest first, for a small price line on the card."""
    sym = next((k.split(":")[1] for k in refs if k.startswith("px:") and k.count(":") >= 1), None)
    if not sym:
        return None
    try:
        rows = conn.execute("SELECT date, close, high, low, volume FROM prices WHERE symbol = ? ORDER BY date DESC LIMIT ?",
                            (sym, days)).fetchall()
    except sqlite3.OperationalError:
        return None
    if len(rows) < 2:
        return None
    rows = list(reversed(rows))
    last, vols = rows[-1], [r["volume"] for r in rows[-21:-1] if r["volume"]]
    return {"symbol": sym, "dates": [r["date"] for r in rows], "closes": [round(float(r["close"]), 4) for r in rows],
            "high": last["high"], "low": last["low"],  # the last day's range, and its volume against the days before it
            "volume": last["volume"], "volume_avg": round(sum(vols) / len(vols)) if vols else None}


def picture(conn: sqlite3.Connection, keys: list[str]) -> str | None:
    """The preview picture of the first article a post rests on (apps/digest/images.py fills items' extra.image)."""
    for k in keys:
        if k.startswith("item:"):
            r = conn.execute("SELECT json_extract(raw, '$.extra.image') FROM items WHERE id = ?", (k[5:],)).fetchone()
            if r and r[0] and str(r[0]).startswith("https://"):
                return str(r[0])
    return None


def dress(conn: sqlite3.Connection, p: dict) -> dict:
    """A post with its sources and chart, for the feed and its thread."""
    refs = p.get("refs") or []
    return {**p, "pic": p.get("pic") or picture(conn, refs), "sources": sources(conn, refs), "chart": chart(conn, refs)}
