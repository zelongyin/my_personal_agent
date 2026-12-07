"""Read the lab's chip database (cdb) and rebuild the Chips pages.

    python -m apps.cdb.run            # on the timer
    python -m apps.cdb.run --dry      # no network; rebuild from the last snapshot

About thirty GETs and read-only ops per run (the project's nodes, then each one's history). No model and nothing
in the record: the snapshot is a file (`data/cdb/snapshot.json`), because cdb is already the history.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from core import db, runs, schedules
from core.config import secret

from . import api
from .build import build, snapshot

APP = "cdb"


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def save(data: dict, error: str = "", path: Path | None = None) -> Path:
    path = path or api.SNAPSHOT
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"taken_at": dt.datetime.now(dt.UTC).timestamp(), **data, "error": error}, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(path)
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no network; rebuild from the last snapshot")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    if not args.dry and not schedules.enabled(APP):  # the owner paused it on Settings: nothing runs
        print("cdb is switched off; nothing fetched")
        return 0
    conn = db.connect(args.db)
    db.init(conn)
    c = api.cfg()
    site = Path(args.site) if args.site else None
    run_id = runs.start(conn, APP, "dry" if args.dry else "hourly")
    status, error, n = "ok", "", 0
    if not args.dry:
        token, base = secret("CDB_TOKEN"), str(secret("CDB_URL") or c.get("base_url") or "").rstrip("/")
        projects = [str(p) for p in c.get("projects") or []]
        prev = snapshot()
        try:
            if not token:
                raise PermissionError("no CDB_TOKEN in .env yet")
            with api.client(token) as http:
                got = api.fetch(http, base, projects)
            n = len(got["nodes"])
            save({**got, "projects": projects, "base_url": base})
            log(f"cdb run {run_id}: {n} nodes in {', '.join(projects)}")
        except Exception as e:  # noqa: BLE001 - a lab mate's server that is down must not fail the house
            status, error = "partial", f"{type(e).__name__}: {e}"
            save({k: prev.get(k) for k in ("nodes", "history", "projects", "base_url", "all_projects")} if prev else {"projects": projects, "base_url": base},
                 error=error)  # keep the last good reading, and say why it is old
            log(f"cdb run {run_id}: FAILED {error}")
    build(conn, site_root=site, log=log)
    runs.finish(conn, run_id, status=status, n_items=n, error=error or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
