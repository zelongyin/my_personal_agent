"""Read the lab's cryostat fleet and rebuild the Fridges page.

    python -m apps.fridges.run            # on the timer
    python -m apps.fridges.run --dry      # no network; rebuild from the last snapshot

One GET of the lab's own open JSON API per run. No model, no key, nothing stored in the record: the snapshot
is a file (`data/fridges.json`), because the fleet site is already the history.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import httpx

from core import db, runs, schedules

from . import fleet
from .build import build, snapshot

APP = "fridges"
# the house's plain client, honest about who it is; no browser spoofing (CLAUDE.md)
USER_AGENT = "pa-fridges/0.1 (personal lab dashboard; self-hosted)"


def client(timeout: float = 30.0, transport=None) -> httpx.Client:
    return httpx.Client(timeout=timeout, follow_redirects=True, transport=transport,
                        headers={"User-Agent": USER_AGENT, "Accept": "application/json"})


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def save(data: dict, error: str = "", path: Path | None = None, sparks: dict | None = None) -> Path:
    path = path or fleet.SNAPSHOT
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"taken_at": dt.datetime.now(dt.UTC).timestamp(), "fleet": data,
                               "sparks": sparks or {}, "error": error}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no network; rebuild from the last snapshot")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    if not args.dry and not schedules.enabled(APP):  # the owner revoked this piece on Dev, Furniture: nothing runs
        print("fridges is switched off; nothing fetched")
        return 0
    conn = db.connect(args.db)
    db.init(conn)
    c = fleet.cfg()
    site = Path(args.site) if args.site else None
    run_id = runs.start(conn, APP, "dry" if args.dry else "daily")
    status, error, n = "ok", "", 0
    if not args.dry:
        try:
            base = str(c.get("base_url", ""))
            with client() as http:
                raw = fleet.fetch(http, base)
                try:
                    sparks = fleet.fetch_sparks(http, base)   # the trends; the page is still fine without them
                except Exception as e:  # noqa: BLE001
                    sparks, error = {}, f"sparks: {type(e).__name__}: {e}"
            n = len(raw.get("cryostats") or [])
            save(raw, error=error, sparks=sparks)
            log(f"fridges run {run_id}: {n} cryostats")
        except Exception as e:  # noqa: BLE001 - a lab site that is down must not fail the house
            status, error = "partial", f"{type(e).__name__}: {e}"
            prev = snapshot()
            save(prev.get("fleet") or {}, error=error, sparks=prev.get("sparks") or {})  # keep the last good reading
            log(f"fridges run {run_id}: FAILED {error}")
    build(conn, site_root=site, log=log)
    runs.finish(conn, run_id, status=status, n_items=n, error=error or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
