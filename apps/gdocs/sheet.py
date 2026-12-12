"""One Google Sheet's layout and formulas, read once on the owner's own command (2026-12-12), so a Lab page can do
what the sheet does. Through the frame's connector read, with read tools only; the owner starts it, since agent
sessions do not read the owner's accounts themselves (CLAUDE.md).

    python -m apps.gdocs.sheet "ATS EBPG Beamwrites 2024-2025"

Saves data/sheets/<slug>.json: the spreadsheet's tabs, each cell's formula (userEnteredValue) and shown value. The
title goes into the question only after a check, and the payload is taken from the tool's own result."""
from __future__ import annotations

import json
import re
import sys

from core import connector
from core.config import ROOT

SEARCH = "mcp__claude_ai_Google_Drive__search_files"
GET = "mcp__claude_ai_Google_Sheets__get_spreadsheet"
FIELDS = ["properties.title", "sheets.properties.title", "sheets.data.rowData.values.userEnteredValue",
          "sheets.data.rowData.values.formattedValue"]


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "sheet"


def question(title: str) -> str:
    title = title.strip()
    if not title or len(title) > 200 or "\n" in title:
        raise SystemExit("give the sheet's exact title")
    return (f"Find the Google Sheets spreadsheet titled exactly {title!r} with search_files, then call get_spreadsheet once "
            f"on it with includeGridData true and fields {json.dumps(FIELDS)}, with no other work, and reply with the single word done.")


def read(title: str, reader=connector.read) -> dict:
    got = reader(question(title), [SEARCH, GET], budget_usd=0.25)
    body = next((p["text"] for p in got.payloads if p["tool"] == GET), "")
    try:
        data = json.loads(body)
    except ValueError as e:
        raise SystemExit("get_spreadsheet returned no JSON: " + (got.answer or "nothing")[:200]) from e
    if not isinstance(data, dict) or not isinstance(data.get("sheets"), list):
        raise SystemExit("that was not a spreadsheet")
    if str((data.get("properties") or {}).get("title") or "").strip() != title.strip():
        raise SystemExit(f"found {data.get('properties', {}).get('title')!r}, not {title!r}")
    out = ROOT / "data" / "sheets" / f"{slug(title)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tabs = [s.get("properties", {}).get("title") for s in data["sheets"]]
    return {"file": str(out.relative_to(ROOT)), "tabs": tabs, "cost_usd": round(got.cost_usd, 4)}


if __name__ == "__main__":
    print(read(" ".join(sys.argv[1:])))
