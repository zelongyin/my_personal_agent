"""One Google Sheet's layout and formulas, read once on the owner's own command (2026-12-12), so a Lab page can do
what the sheet does. Through the frame's connector read, with read tools only; the owner starts it, since agent
sessions do not read the owner's accounts themselves (CLAUDE.md): over SSH, or with the Read button on sheet.html
(routes.py), a tap on the tailnet.

    python -m apps.gdocs.sheet "ATS EBPG Beamwrites 2024-2025"                # the owner over SSH
    python -m apps.gdocs.sheet --asked-by chat "ATS EBPG Beamwrites 2024-2025"  # a session, for a sheet the owner named in chat

Who asked is the runs row's kind (sheet-ssh, sheet-tap, sheet-chat): a session may run it only for a sheet the owner
named in chat (CLAUDE.md, owner's yes 2026-12-12).

Saves data/sheets/<slug>.json: the spreadsheet's tabs, each cell's formula (userEnteredValue) and shown value. The
title goes into the question only after a check, and the payload is taken from the tool's own result."""
from __future__ import annotations

import json
import re
import sys

from core import connector, db, runs
from core.config import ROOT

SEARCH = "mcp__claude_ai_Google_Drive__search_files"
GET = "mcp__claude_ai_Google_Sheets__get_spreadsheet"
FIELDS = ["properties.title", "sheets.properties.title", "sheets.data.rowData.values.userEnteredValue",
          "sheets.data.rowData.values.formattedValue"]


def unwrap(body):
    """The spreadsheet inside the tool's reply: the connector wraps it as {"content": {...}}, like Docs' read_doc."""
    for _ in range(3):
        if isinstance(body, dict) and "sheets" not in body:
            inner = body.get("content") or body.get("spreadsheet") or body.get("result")
            if isinstance(inner, str):
                try:
                    inner = json.loads(inner)
                except ValueError:
                    return body
            if inner is None:
                return body
            body = inner
    return body


def kept() -> list[dict]:
    """The sheets read so far, newest first: title, file and when, for the page."""
    d = ROOT / "data" / "sheets"
    out = []
    for f in sorted(d.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True) if d.is_dir() else []:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        out.append({"title": str((data.get("properties") or {}).get("title") or f.stem), "file": f.name,
                    "tabs": [s.get("properties", {}).get("title") for s in data.get("sheets") or []]})
    return out


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "sheet"


def question(title: str) -> str:
    title = title.strip()
    if not title or len(title) > 200 or "\n" in title:
        raise SystemExit("give the sheet's exact title")
    return (f"Find the Google Sheets spreadsheet titled exactly {title!r} with search_files, then call get_spreadsheet once "
            f"on it with includeGridData true and fields {json.dumps(FIELDS)}, with no other work, and reply with the single word done.")


ASKERS = ("ssh", "tap", "chat")


def read(title: str, reader=connector.read, conn=None, asked_by: str = "ssh") -> dict:
    if asked_by not in ASKERS:
        raise SystemExit(f"--asked-by is one of {', '.join(ASKERS)}")
    q = question(title)
    conn = conn or db.connect()
    run_id = runs.start(conn, "gdocs", f"sheet-{asked_by}")  # the cost ledger, through the frame's own functions
    try:
        got = reader(q, [SEARCH, GET], budget_usd=0.25)
    except Exception as e:
        runs.finish(conn, run_id, status="error", error=f"{type(e).__name__}: {e}"[:500])
        raise
    runs.finish(conn, run_id, status="ok", n_items=1, tokens_in=got.tokens_in, tokens_out=got.tokens_out,
                cost_usd=round(got.cost_usd, 6))
    body = next((p["text"] for p in reversed(got.payloads) if p["tool"] == GET), "")
    try:
        data = unwrap(json.loads(body))
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("sheets"), list):
        # kept, so the next fix reads the reply's real shape instead of guessing (the owner's first tap, 2026-12-12)
        raw = ROOT / "data" / "sheets" / "last-refused.txt"
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_text(body or f"(no get_spreadsheet result; the run called {', '.join(got.calls) or 'nothing'})", encoding="utf-8")
        raise SystemExit("that was not a spreadsheet; the reply is kept in data/sheets/last-refused.txt")
    if str((data.get("properties") or {}).get("title") or "").strip() != title.strip():
        raise SystemExit(f"found {data.get('properties', {}).get('title')!r}, not {title!r}")
    out = ROOT / "data" / "sheets" / f"{slug(title)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tabs = [s.get("properties", {}).get("title") for s in data["sheets"]]
    return {"file": str(out.relative_to(ROOT)), "tabs": tabs, "cost_usd": round(got.cost_usd, 4)}


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m apps.gdocs.sheet")
    ap.add_argument("--asked-by", default="ssh", choices=ASKERS)
    ap.add_argument("title", nargs="+")
    a = ap.parse_args(argv)
    print(read(" ".join(a.title), asked_by=a.asked_by))


if __name__ == "__main__":
    main(sys.argv[1:])
