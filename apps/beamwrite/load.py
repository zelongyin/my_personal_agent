"""Bring the lab sheet's writes into the log, once: `python -m apps.beamwrite.load [data/sheets/<slug>.json]`.

Reads the copy the Docs piece keeps (apps/gdocs/sheet.py wrote it; a file, not that piece's code). The sheet has one
column per write and one row per field; rows are matched by their label, the first row with a label wins. A column
with no date takes the date of the column before it (several chips written in one session). The sheet's own sums are
not copied: the log works them out. Running it again adds nothing already brought in."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from core import db
from core.config import ROOT

from . import fields as F
from . import store

SHEET = ROOT / "data" / "sheets" / "ats-ebpg-beamwrites-2024-2025.json"


def columns(data: dict) -> list[tuple[str, dict]]:
    """[(column letter, {field: value})] for every write in the first tab, in the sheet's order (newest first)."""
    tab = data["sheets"][0]
    grid = [r.get("values", []) for g in tab.get("data", []) for r in g.get("rowData", [])]
    by_label: dict[str, int] = {}
    for i, r in enumerate(grid):
        label = str((r[1].get("formattedValue") if len(r) > 1 else "") or "").strip()
        if label and label not in by_label:
            by_label[label] = i
    keys = {f["key"]: by_label[f["sheet"]] for f in F.FIELDS.values() if f["sheet"] in by_label}
    width = max((len(r) for r in grid), default=0)
    out, last_day = [], ""
    for j in range(2, width):
        f = {}
        for k, i in keys.items():
            v = grid[i][j].get("formattedValue") if j < len(grid[i]) else None
            v = str(v or "").strip()
            if v:
                try:
                    v = F.clean(k, v)
                except ValueError:
                    v = "" if F.FIELDS[k]["kind"] in ("choice", "yesno", "date") else v
                if v:
                    f[k] = v
        if not f.get("pattern"):
            continue
        f["date"] = f.get("date") or last_day
        last_day = f["date"] or last_day
        out.append((_letter(j), f))
    return out


def _letter(j: int) -> str:
    s = ""
    j += 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s


def load(conn, path: Path = SHEET) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    title = str((data.get("properties") or {}).get("title") or path.stem)
    n = sum(store.insert_sheet(conn, f"sheet:{title}:{col}", f.get("date", ""), f) for col, f in columns(data))
    conn.commit()
    return n


if __name__ == "__main__":
    c = db.connect()
    db.init(c)
    print(f"brought in {load(c, Path(sys.argv[1]) if len(sys.argv) > 1 else SHEET)} writes")
