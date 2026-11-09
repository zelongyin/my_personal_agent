"""Rank: build the Reader prompt from profile.md + tags, score items, write per-run scores."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from core.config import ROOT, secret, settings
from core.llm.prompts import Prompt, load_prompt
from core.llm.reader import ClaudeReader, MockReader, Reader, ReaderResult, ScoreInput

PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "score.v1.md"


def system_prompt(prompt: Prompt, profile_path: Path, tags: list[str]) -> str:
    return prompt.render(profile=profile_path.read_text(encoding="utf-8").strip(), tags="; ".join(tags))


def make_reader(dry: bool, tags: list[str], system: str) -> Reader:
    if dry:
        return MockReader(tags)
    s = settings()
    model = s.llm.reader_model
    prices = (getattr(s.llm, "prices_usd_per_mtok", None) or {}).get(model) if hasattr(s.llm, "prices_usd_per_mtok") else None
    prices = dict(prices) if prices else None
    return ClaudeReader(model=model, system=system, chunk_items=int(s.llm.chunk_items), prices=prices,
                        api_key=secret("ANTHROPIC_API_KEY", required=True))


def to_inputs(rows: list[sqlite3.Row]) -> list[ScoreInput]:
    out = []
    for r in rows:
        extra = {}
        try:
            extra = (json.loads(r["raw"] or "{}") or {}).get("extra") or {}
        except json.JSONDecodeError:
            pass
        meta_bits = []
        if extra.get("categories"):
            meta_bits.append("arXiv " + ", ".join(extra["categories"]))
        if extra.get("stars") is not None:
            meta_bits.append(f"{extra['stars']} stars")
        if extra.get("points") is not None:
            meta_bits.append(f"{extra['points']} HN points")
        if extra.get("feed"):
            meta_bits.append(f"feed: {extra['feed']}")
        out.append(ScoreInput(id=str(r["id"]), title=r["title"], abstract=r["abstract"] or "",
                              authors=json.loads(r["authors"] or "[]"), source=r["source"], meta="; ".join(meta_bits)))
    return out


def score_items(conn: sqlite3.Connection, run_id: int, rows: list[sqlite3.Row], forced_ids: set[int],
                tags: list[str], dry: bool, log=print) -> ReaderResult:
    prompt = load_prompt(PROMPT_FILE)
    system = system_prompt(prompt, ROOT / "profile.md", tags)
    reader = make_reader(dry, tags, system)
    inputs = to_inputs(rows)
    log(f"  scoring {len(inputs)} items with {reader.model} (prompt v{prompt.version})")
    res = reader.score(inputs) if inputs else ReaderResult(model=reader.model)
    conn.executemany(
        "INSERT OR IGNORE INTO scores(item_id, run_id, score, reason, tags, forced, model, prompt_version)"
        " VALUES (?,?,?,?,?,?,?,?)",
        [(int(s.id), run_id, s.score, s.reason, json.dumps(s.tags, ensure_ascii=False),
          1 if int(s.id) in forced_ids else 0, res.model, prompt.version) for s in res.scores],
    )
    conn.commit()
    if res.n_invalid or res.n_missing:
        log(f"  reader: {res.n_invalid} invalid, {res.n_missing} missing scores")
    for e in res.errors:
        log(f"  reader error: {e}")
    return res
