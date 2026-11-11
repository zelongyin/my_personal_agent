"""Worker: runs queued jobs one at a time (worker.service). Event-driven in spirit: it polls the jobs table every few
seconds, runs one job to completion, and sleeps otherwise. When main moves (a deploy), it re-executes itself so the
next job runs on the new code.

Usage: python -m core.jobs.worker [--once]     # --once: run at most one job and exit (dev, tests)
Off-limits to repo-change rounds (BRIEF §5): this file, core/doors/, ops/.
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
import subprocess
import sys
import time

from core import db
from core.config import ROOT, settings

POLL_SECONDS = 15
RUNNERS = {"repo-change": "core.jobs.kinds.repo_change"}


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    print(f"{dt.datetime.now().strftime('%H:%M:%S')} {msg}", flush=True)


def head() -> str:
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip()


def recover(conn: sqlite3.Connection) -> int:
    """A job left `running` by a crashed worker is marked failed, never re-run silently (BRIEF §10)."""
    n = conn.execute("UPDATE jobs SET status = 'failed', error = 'worker stopped while this job was running', finished_at = ?"
                     " WHERE status = 'running'", (_now(),)).rowcount
    conn.commit()
    return n


def claim_next(conn: sqlite3.Connection) -> sqlite3.Row | None:
    r = conn.execute("SELECT id FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1").fetchone()
    if r is None:
        return None
    n = conn.execute("UPDATE jobs SET status = 'running', started_at = ?, attempts = attempts + 1 WHERE id = ? AND status = 'queued'",
                     (_now(), r["id"])).rowcount
    conn.commit()
    return conn.execute("SELECT * FROM jobs WHERE id = ?", (r["id"],)).fetchone() if n else None


def run_one(conn: sqlite3.Connection, job: sqlite3.Row) -> dict:
    import importlib

    mod = RUNNERS.get(job["kind"])
    if not mod:
        conn.execute("UPDATE jobs SET status = 'failed', error = ?, finished_at = ? WHERE id = ?",
                     (f"no runner for kind {job['kind']!r} yet", _now(), job["id"]))
        conn.commit()
        log(f"  job #{job['id']} ({job['kind']}): no runner yet")
        return {"job_id": job["id"], "status": "failed"}
    try:
        return importlib.import_module(mod).run(conn, job, log=log)
    except Exception as e:  # noqa: BLE001  (a crashing runner must not take the worker down)
        conn.execute("UPDATE jobs SET status = 'failed', error = ?, finished_at = ? WHERE id = ?",
                     (f"{type(e).__name__}: {str(e)[:300]}", _now(), job["id"]))
        conn.commit()
        log(f"  job #{job['id']} crashed: {type(e).__name__}: {e}")
        return {"job_id": job["id"], "status": "failed", "error": str(e)}


def main(argv: list[str]) -> int:
    once = "--once" in argv
    conn = db.connect()
    db.init(conn)
    started_on = head()
    n = recover(conn)
    if n:
        log(f"marked {n} interrupted job(s) failed")
    log(f"worker up on {started_on[:7]} ({settings().paths.db}); polling every {POLL_SECONDS}s")
    while True:
        job = claim_next(conn)
        if job is not None:
            log(f"job #{job['id']} ({job['kind']}) starting")
            run_one(conn, job)
            if once:
                return 0
        elif once:
            log("nothing queued")
            return 0
        if head() != started_on:
            log("main moved; restarting on the new code")
            conn.close()
            os.execv(sys.executable, [sys.executable, "-m", "core.jobs.worker", *argv[1:]])
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
