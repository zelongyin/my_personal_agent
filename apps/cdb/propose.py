"""Send a batch of fab steps, read out of a document, to cdb's review queue.

    python -m apps.cdb.propose steps.json --dry     # check and print, send nothing
    python -m apps.cdb.propose steps.json           # send one proposal

The other direction from the "+" form: that is one step the owner typed and tapped Save on, this is a
reading of a document the owner keeps in Google Docs, which a session composes and cdb's reviewer approves
step by step. Nothing lands in cdb until a person approves it there (our token never skips review), the
whole document text travels with the proposal so the reviewer can check each step against its own words,
and every step is written into `cdb_writes` here, so the house can say later what it sent.

The file is JSON:

    {"summary": "...", "source": "kats02 fab doc, copied 2026-12-13",
     "transcript": "<the document's text>",
     "steps": [{"op": "create_edge", "excerpt": "19:15 UV ozone 90C",
                "args": {"type": "dry_clean_etch", "inputs": ["n-..."], "outputs": ["n-..."],
                         "date": "2026-12-06T19:15", "fields": {...}, "notes": "..."}}]}
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

from core import db
from core.config import secret

from . import api

APP = "cdb"
MAX_STEPS = 200           # cdb's own ceiling for one proposal


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def check(body: dict) -> list[str]:
    """What is wrong with the file, in words, before anything is sent."""
    bad = []
    if not str(body.get("summary") or "").strip():
        bad.append("no summary: the reviewer sees it first")
    if not str(body.get("transcript") or "").strip():
        bad.append("no transcript: the reviewer has nothing to check the steps against")
    steps = body.get("steps")
    if not isinstance(steps, list) or not steps:
        bad.append("no steps")
        return bad
    if len(steps) > MAX_STEPS:
        bad.append(f"{len(steps)} steps, and cdb takes {MAX_STEPS}")
    for i, s in enumerate(steps):
        where = f"step {i}"
        if str(s.get("op") or "") not in api.WRITE_OPS:
            bad.append(f"{where}: op is {s.get('op')!r}, not one of {', '.join(api.WRITE_OPS)}")
        args = s.get("args")
        if not isinstance(args, dict) or not args.get("type"):
            bad.append(f"{where}: no type")
            continue
        if s.get("op") == "create_edge" and not (args.get("inputs") and args.get("outputs")):
            bad.append(f"{where}: an edge needs inputs and outputs")
        if s.get("op") == "create_char" and not args.get("node"):
            bad.append(f"{where}: a measurement needs a node")
        if not str(s.get("excerpt") or "").strip():
            bad.append(f"{where}: no excerpt, so the reviewer cannot see where it came from")
    return bad


def nodes_of(step: dict) -> list[str]:
    args = step.get("args") or {}
    out = list(args.get("inputs") or []) + list(args.get("outputs") or [])
    if args.get("node"):
        out.append(args["node"])
    seen, keep = set(), []
    for n in out:
        if n not in seen:
            seen.add(n)
            keep.append(str(n))
    return keep


def ledger(conn, body: dict, got: dict, names: dict[str, str]) -> int:
    """One row per step, so the ledger reads the same whether a step came from the form or from here."""
    pid = str((got.get("id") or (got.get("proposal") or {}).get("id") or "") or "")
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%S")
    wrote = 0
    for i, s in enumerate(body["steps"]):
        here = nodes_of(s)
        key = hashlib.sha256(f"{pid}|{stamp}|{i}|{json.dumps(s, sort_keys=True)}".encode()).hexdigest()[:32]
        conn.execute(
            "INSERT OR IGNORE INTO cdb_writes(key, op, node, node_name, step_type, template, sent, "
            "status, entry_id, in_review, answer) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (key, s["op"], here[0] if here else "", names.get(here[0] if here else "", "")[:120],
             str((s.get("args") or {}).get("type") or ""), "",
             json.dumps(s.get("args") or {}, ensure_ascii=False), "sent", pid, 1,
             json.dumps({"proposal": pid, "excerpt": s.get("excerpt", "")}, ensure_ascii=False)[:4000]))
        wrote += 1
    conn.commit()
    return wrote


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="send fab steps read out of a document to cdb's review queue")
    ap.add_argument("file", help="the JSON described in this module's docstring")
    ap.add_argument("--dry", action="store_true", help="check and print; send nothing")
    a = ap.parse_args(argv)

    body = json.loads(Path(a.file).read_text(encoding="utf-8"))
    wrong = check(body)
    if wrong:
        for w in wrong:
            log(f"  {w}")
        log(f"{len(wrong)} things to fix; nothing sent")
        return 1

    from .build import snapshot
    names = {str(n.get("id")): str(n.get("name") or "") for n in (snapshot().get("nodes") or [])}
    counts: dict[str, int] = {}
    for s in body["steps"]:
        for n in nodes_of(s):
            counts[names.get(n, n)] = counts.get(names.get(n, n), 0) + 1
    log(f"{len(body['steps'])} steps: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if a.dry:
        for s in body["steps"]:
            args = s.get("args") or {}
            log(f"  {str(args.get('date') or '(no date)'):<17} {s['op'][7:]:<5} {args.get('type')}")
        log("dry run: nothing sent")
        return 0

    token, base = secret("CDB_TOKEN"), str(secret("CDB_URL") or api.cfg().get("base_url") or "").rstrip("/")
    if not token or not base:
        log("no CDB_TOKEN in .env yet")
        return 1
    with api.client(token) as http:
        who = api._call(http, "GET", f"{base}/api/v1")
        if who.get("skips_review"):          # this token is meant to be the kind a person reviews
            log("this token skips cdb's review queue; a batch read out of a document must not go in unseen")
            return 1
        got = api.propose(http, base, body)
    pid = str(got.get("id") or (got.get("proposal") or {}).get("id") or "")
    with db.connect() as conn:
        rows = ledger(conn, body, got, names)
    log(f"proposal {pid}: {len(body['steps'])} steps waiting for review in cdb, {rows} in the ledger")
    return 0


if __name__ == "__main__":
    sys.exit(main())
