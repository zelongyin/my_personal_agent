"""python -m apps.taste.run [--dry]: propose a revision of profile.md from the owner's votes (apps/taste/distill.py).

Run on the owner's tap (Dev, Feedback → Taste → Propose, POST /api/taste/propose) or from a terminal; no clock yet
(a timer is ops/ and waits for the owner's go). The proposal waits in profile_versions for Approve or Dismiss.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sqlite3
import sys
from pathlib import Path

import yaml

from core import db, runs
from core.config import secret, settings
from core.llm.reader import ClaudeReader, MockReader
from core.llm.usage import usage_cost
from core.profile import path as profile_path
from core.profile import propose

from . import distill

APP = "taste"
CFG = Path(__file__).with_name("app.yaml")


def load_cfg() -> dict:
    return yaml.safe_load(CFG.read_text(encoding="utf-8")) or {}


def _prices(model: str) -> dict:
    return dict((settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {})


def claude_distiller(model: str, max_tokens: int):
    import anthropic
    client = anthropic.Anthropic(api_key=secret("ANTHROPIC_API_KEY", required=True))

    def call(system: str, user: str) -> distill.Call:
        r = client.messages.create(model=model, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}])
        text = "".join(getattr(b, "text", "") for b in r.content)
        return distill.Call(text=text, model=model, tokens_in=r.usage.input_tokens, tokens_out=r.usage.output_tokens,
                            cost_usd=usage_cost(r.usage, _prices(model)))
    return call


def mock_distiller(system: str, user: str) -> distill.Call:
    import re
    ids = [int(x) for x in re.findall(r"- vote (\d+): useful", user)][:2]
    out = {"lines": [{"text": "More of what the useful votes share.", "votes": ids}] if ids else [],
           "for_now": [], "summary": "mock"}
    return distill.Call(text=json.dumps(out), model="mock")


def scorer_for(dry: bool):
    def score(system: str, inputs):
        if dry:
            res = MockReader([]).score(inputs)
        else:
            s = settings()
            model = s.llm.reader_model
            res = ClaudeReader(model=model, system=system, chunk_items=int(s.llm.chunk_items), prices=_prices(model) or None,
                               api_key=secret("ANTHROPIC_API_KEY", required=True)).score(inputs)
        return {sc.id: sc.score for sc in res.scores}, res.cost_usd, res.tokens_in, res.tokens_out
    return score


def propose_now(conn: sqlite3.Connection, dry: bool = False, distiller=None, scorer=None, log=print) -> dict:
    cfg = load_cfg()
    old = profile_path().read_text(encoding="utf-8") if profile_path().exists() else ""
    run_id = runs.start(conn, APP, "dry" if dry else "propose")
    try:
        d = distiller or (mock_distiller if dry else claude_distiller(str(cfg.get("model", "claude-sonnet-5-5")), int(cfg.get("max_tokens", 2000))))
        res = distill.run(conn, cfg, d, scorer or scorer_for(dry), old, today=dt.date.today(), log=log)
    except Exception as e:  # noqa: BLE001  (a run records its failure)
        runs.finish(conn, run_id, status="failed", error=f"{type(e).__name__}: {e}"[:500])
        raise
    vid = None
    if res.content and not dry:
        note = {"summary": res.proposal.summary if res.proposal else "", "lines": res.proposal.model_dump() if res.proposal else {},
                "shown": res.shown, "held": res.held, "replay": res.replay, "dropped": res.dropped, "run_id": run_id}
        vid = propose(conn, res.content, json.dumps(note, ensure_ascii=False))
    runs.finish(conn, run_id, status="ok" if not res.error else "partial", n_items=len(res.shown), error=res.error or None,
                tokens_in=res.tokens_in, tokens_out=res.tokens_out, cost_usd=res.cost_usd)
    return {"id": vid, "error": res.error, "cost_usd": round(res.cost_usd, 4), "replay": res.replay,
            "proposal": res.proposal.model_dump() if res.proposal else None}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m apps.taste.run")
    ap.add_argument("--dry", action="store_true", help="mock model and Reader, nothing saved")
    args = ap.parse_args(argv)
    conn = db.connect(Path(settings().paths.db).with_name("pa-dry.sqlite") if args.dry else None)  # a dry run never touches the record
    db.init(conn)
    out = propose_now(conn, dry=args.dry)
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0 if not out["error"] or out["id"] else 1


if __name__ == "__main__":
    sys.exit(main())
