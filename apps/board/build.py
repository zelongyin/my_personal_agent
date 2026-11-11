"""Publish the bulletin board for Home: wiki/board.yaml → data/site/private/board.json + board.js, and the agents'
suggestions (wiki/suggestions.yaml → suggestions.json, the Ideas card; live answers go through the API). Private only."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import yaml

from core.config import ROOT, settings
from core.web import build as web_build

from . import suggestions

BOARD_FILE = ROOT / "wiki" / "board.yaml"
STATIC_DIR = Path(__file__).with_name("static")
FIELDS = ("id", "text", "who", "since", "note")


def items(path: Path = BOARD_FILE) -> list[dict]:
    if not path.exists():
        return []
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("items") or []
    out = []
    for n, it in enumerate(raw):
        if not isinstance(it, dict) or not str(it.get("text") or "").strip():
            continue
        d = {k: str(it.get(k) or "").strip() for k in FIELDS}
        d["id"] = d["id"] or f"item-{n + 1}"
        d["who"] = d["who"] if d["who"] in ("owner", "agent") else "agent"
        out.append(d)
    return out


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print, board_file: Path = BOARD_FILE,
          suggestions_file: Path | None = None) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    its = items(board_file)
    ideas = suggestions.load(suggestions_file)
    out = [web_build.write(priv / "board.json", json.dumps({"items": its}, ensure_ascii=False)),
           web_build.write(priv / "suggestions.json", json.dumps({"items": ideas}, ensure_ascii=False)),
           web_build.write(priv / "board.js", (STATIC_DIR / "board.js").read_text(encoding="utf-8"))]
    log(f"  board: {len(its)} open items, {sum(i['status'] == 'open' for i in ideas)} ideas awaiting the owner")
    return out
