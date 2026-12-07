"""Copy the owner's Google Docs through their claude.ai connector and rebuild the SOP pages.

    python -m apps.gdocs.run                 # on the timer, every document in config/gdocs.yaml
    python -m apps.gdocs.run --only sop      # one document
    python -m apps.gdocs.run --dry           # no connector run; rebuild the pages from the copy on disk

One connector read per document per run (`core.connector`), which spends on the owner's Claude login, not on
the API key, and is recorded in `runs` as app "gdocs". A refused or failed copy keeps the last one and writes
why onto the page, because yesterday's SOP beats half of today's.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from core import db, runs, schedules

from . import copy as gcopy
from . import gdoc
from .build import build, cfg

APP = "gdocs"
SCHEDULE = "gdocs"


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def note_parts(slug: str, root: Path | None = None) -> dict:
    """After a copy, record each part's hash and the date its text last moved, so "changed" means the text
    changed and not that the copy ran. Read back by the next copy and by the page build."""
    meta = gcopy.last(slug, root)
    raw = gcopy.raw_doc(slug, root)
    if not meta or not raw:
        return {}
    was = meta.get("parts") if isinstance(meta.get("parts"), dict) else {}
    out = gdoc.convert(raw, images=meta.get("images") or {}, was=was)
    meta["parts"] = {p["slug"]: {"sha": p["sha"], "changed_on": p["changed_on"], "title": p["title"]}
                     for s in out["sections"] for p in s["parts"]}
    meta["n_parts"] = out["n_parts"]
    f = gcopy.folder(slug, root) / "copy.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)
    return meta


def rename_images(slug: str, renamed: dict[str, str], root: Path | None = None) -> None:
    """Follow a picture that changed format. Its object id is what the page and the hash key on, so renaming
    the file moves the picture without marking its tool as changed."""
    if not renamed:
        return
    meta = gcopy.last(slug, root)
    images = meta.get("images") or {}
    changed = {oid: renamed[name] for oid, name in images.items() if name in renamed}
    if not changed:
        return
    meta["images"] = {**images, **changed}
    f = gcopy.folder(slug, root) / "copy.json"
    f.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def note_failure(slug: str, why: str, root: Path | None = None, now: dt.datetime | None = None) -> None:
    """Write onto the last copy why the newest one failed, so the page can say so. The copy itself is untouched."""
    meta = gcopy.last(slug, root)
    if not meta:
        return
    meta["failed"] = why[:300]
    meta["failed_at"] = (now or dt.datetime.now().astimezone()).isoformat(timespec="seconds")
    f = gcopy.folder(slug, root) / "copy.json"
    f.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def one(doc_cfg: dict, limits: dict, root: Path | None = None, reader=None) -> dict:
    """Copy one document. Returns what the run should record; never raises for a failure outside the house."""
    slug = str(doc_cfg.get("slug") or "?")
    kw = {"reader": reader} if reader is not None else {}
    try:
        meta = gcopy.once(doc_cfg, limits, root=root, **kw)
    except gcopy.CopyError as e:
        why = str(e)
    except Exception as e:  # noqa: BLE001 - an outside failure must not fail the house
        why = f"{type(e).__name__}: {e}"
    else:
        full = note_parts(slug, root) or meta
        skipped = len(meta.get("skipped") or [])
        log(f"  {slug}: {int(full.get('n_parts') or 0)} parts, {len(meta.get('images') or {})} pictures"
            + (f", {skipped} skipped" if skipped else "") + f", ${float(meta.get('cost_usd') or 0):.4f}")
        return {"status": "ok", "error": "", "n": int(full.get("n_parts") or 0),
                "cost_usd": float(meta.get("cost_usd") or 0.0), "tokens_in": int(meta.get("tokens_in") or 0),
                "tokens_out": int(meta.get("tokens_out") or 0)}
    note_failure(slug, why, root)
    log(f"  {slug}: FAILED {why}")
    return {"status": "partial", "error": f"{slug}: {why}", "n": 0, "cost_usd": 0.0, "tokens_in": 0, "tokens_out": 0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no connector run; rebuild from the copy on disk")
    ap.add_argument("--shrink", action="store_true", help="only resize the pictures already copied, then rebuild")
    ap.add_argument("--only", default=None, help="one document, by slug")
    ap.add_argument("--force", action="store_true", help="run even when the schedule is paused")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    if not args.dry and not args.shrink and not args.force and not schedules.enabled(SCHEDULE):
        print("gdocs: paused in Settings")
        return 0
    conn = db.connect(args.db)
    db.init(conn)
    c = cfg()
    limits = c.get("limits") or {}
    docs = [d for d in (c.get("docs") or []) if not args.only or d.get("slug") == args.only]
    if args.only and not docs:
        print(f"gdocs: no document with slug {args.only!r} in config/gdocs.yaml", file=sys.stderr)
        return 2
    run_id = runs.start(conn, APP, "shrink" if args.shrink else "dry" if args.dry else "hourly")
    status, errors, spent = "ok", [], {"n": 0, "cost_usd": 0.0, "tokens_in": 0, "tokens_out": 0}
    for d in docs:                                   # local, free and idempotent: no network, no connector read
        slug = str(d.get("slug") or "")
        n, was, now, renamed = gcopy.shrink_on_disk(gcopy.folder(slug, None) / "img", limits)
        if n:
            rename_images(slug, renamed)
            log(f"  {slug}: resized {n} pictures, {was / 1e6:.1f} MB to {now / 1e6:.1f} MB")
    if not args.dry and not args.shrink:
        for d in docs:
            got = one(d, limits)
            for k in spent:
                spent[k] += got[k]
            if got["status"] != "ok":
                status = "partial"
                errors.append(got["error"])
    build(conn, site_root=Path(args.site) if args.site else None, log=log)
    # the cost ledger is the frame's table and is written through the frame's own function (rule 5)
    runs.finish(conn, run_id, status=status, n_items=spent["n"], tokens_in=spent["tokens_in"],
                tokens_out=spent["tokens_out"], cost_usd=round(spent["cost_usd"], 6),
                error="; ".join(errors)[:500] or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
