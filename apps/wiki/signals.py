"""The wiki's listeners (module standard, Signals; the frame delivers through core/signals.py).

page.written: a piece wrote a page of the owner's writing under wiki/ (today: the diary's nightly entry, origin
house). The wiki rebuilds its pages once for the batch, so the entry shows under Dev, Diary. The payload's path is
only checked to lie under wiki/; the page itself is read by the build like every other wiki page.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from core.signals import Outcome, Signal


def on_page_written(conn: sqlite3.Connection, signals: list[Signal], log=print) -> list[Outcome]:
    from .build import build
    out: list[Outcome | None] = [None] * len(signals)
    sites: dict[str, list[int]] = {}
    for i, s in enumerate(signals):
        parts = Path(s.payload["path"]).parts
        if "wiki" not in parts or ".." in parts:
            out[i] = Outcome("refused", "refused: not a page under wiki/")
            continue
        sites.setdefault(s.payload.get("site") or "", []).append(i)
    for site, idx in sites.items():
        build(conn, site_root=Path(site) if site else None, log=log)
        for i in idx:
            out[i] = Outcome("acted", "wiki rebuilt")
    return out  # type: ignore[return-value]


HANDLERS = {"page.written": on_page_written}
