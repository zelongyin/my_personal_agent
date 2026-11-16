"""Rank: build the Reader prompt from profile.md + tags, score items, write per-run scores."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from core.config import ROOT, secret, settings
from core.items import clean, save_scores
from core.llm.prompts import Prompt, load_prompt
from core.llm.reader import ClaudeReader, MockReader, Reader, ReaderResult, ScoreInput

PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "score.v2.md"
VOTE_EXAMPLES = 30  # the owner's most recent votes shown to the Reader as examples of their taste


def vote_examples(conn: sqlite3.Connection | None, limit: int = VOTE_EXAMPLES) -> str:
    """The owner's last `limit` votes on digest items (useful / not useful, with their note), newest first, one per line.
    Titles are fetched text, so the prompt fences them as data. Skips (verdict 0) count only when they carry a note."""
    if conn is None:
        return "(no votes yet)"
    rows = conn.execute(
        "SELECT f.id, f.verdict, f.note, i.title, i.source FROM feedback f JOIN items i ON i.id = f.item_id"
        " WHERE i.app != 'mailbox' AND (f.verdict != 0 OR (f.note IS NOT NULL AND f.note != ''))"
        " ORDER BY f.created_at DESC, f.id DESC LIMIT ?", (int(limit),)).fetchall()
    if not rows:
        return "(no votes yet)"
    from core.feedback_uses import used
    used(conn, "paper scorer", "vote", [r["id"] for r in rows])
    return "\n".join(f"- {'useful' if r['verdict'] > 0 else 'not useful' if r['verdict'] < 0 else 'note'}: {clean(r['title'])[:160]}"
                     f" ({r['source']})" + (f" — they wrote: \"{clean(r['note'])[:200]}\"" if r["note"] else "") for r in rows)


def system_prompt(prompt: Prompt, profile_path: Path, tags: list[str], conn: sqlite3.Connection | None = None) -> str:
    from core.profile import readable  # without vote receipts and expired (until …) lines
    return prompt.render(profile=readable(profile_path.read_text(encoding="utf-8")), tags="; ".join(tags), votes=vote_examples(conn))


def make_reader(dry: bool, tags: list[str], system: str) -> Reader:
    if dry:
        return MockReader(tags)
    s = settings()
    model = s.llm.reader_model
    table = (s.llm.model_dump().get("prices_usd_per_mtok") or {})
    prices = dict(table.get(model) or {}) or None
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
    system = system_prompt(prompt, ROOT / "profile.md", tags, conn)
    reader = make_reader(dry, tags, system)
    inputs = to_inputs(rows)
    log(f"  scoring {len(inputs)} items with {reader.model} (prompt v{prompt.version})")
    res = reader.score(inputs) if inputs else ReaderResult(model=reader.model)
    save_scores(conn, [(int(s.id), run_id, s.score, s.reason, json.dumps(s.tags, ensure_ascii=False),
                        1 if int(s.id) in forced_ids else 0, res.model, prompt.version) for s in res.scores])
    if res.n_invalid or res.n_missing:
        log(f"  reader: {res.n_invalid} invalid, {res.n_missing} missing scores")
    for e in res.errors:
        log(f"  reader error: {e}")
    return res
