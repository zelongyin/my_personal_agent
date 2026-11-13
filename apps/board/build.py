"""Publish the bulletin board for Home: wiki/board.yaml → data/site/private/board.json + board.js, and the agents'
suggestions (wiki/suggestions.yaml → suggestions.json, the Ideas card; live answers go through the API). Private only."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from core.config import settings
from core.web import build as web_build

from . import board, suggestions

BOARD_FILE = board.FILE
STATIC_DIR = Path(__file__).with_name("static")


def items(path: Path = BOARD_FILE) -> list[dict]:
    """The board's items (id, title, text, who, since, note, replies); see board.py."""
    return board.load(path)


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print, board_file: Path = BOARD_FILE,
          suggestions_file: Path | None = None) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    its = items(board_file)
    ideas = suggestions.load(suggestions_file)
    out = [web_build.write(priv / "board.json", json.dumps({"items": its}, ensure_ascii=False)),
           web_build.write(priv / "suggestions.json", json.dumps({"items": ideas}, ensure_ascii=False)),
           web_build.write(priv / "board.js", (STATIC_DIR / "board.js").read_text(encoding="utf-8"))]
    dupes = board.repeated_keys(board_file)
    if dupes:
        log(f"  board: WARNING repeated keys in wiki/board.yaml ({', '.join(sorted(set(dupes)))}); one copy was lost")
    log(f"  board: {len(its)} open items, {sum(i['status'] == 'open' for i in ideas)} ideas awaiting the owner")
    return out
