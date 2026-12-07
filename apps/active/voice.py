"""The second pass on a spoken message (the owner, 2026-12-07, option A; wiki/notes/owl-voice.md).

The phone's own recognizer writes the words live into the box. When the owner stops, this fixes what it misheard, with
Haiku and the house's own words: names from recent mail and the calendar, the tickers they watch, and their taste
file's terms. The model has no tools but the one that returns the text, reads the outside words only as data, and must
give back the same message: code keeps the words as heard when its answer adds or drops too much. Nothing is sent from
here; the owner taps Send."""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from pathlib import Path

from core.config import ROOT, secret, settings
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE
from core.llm.usage import usage_cost

from . import store

HAIKU = "claude-haiku-5-5"
PROMPT_FILE = Path(__file__).with_name("prompts") / "voice.v1.md"
TOOL = {"name": "cleaned", "description": "The fixed message.",
        "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}
MAX_CHARS = 2000
CLIENT = None  # tests set a stand-in: (system, user) -> (text, meter dict)


def words(conn: sqlite3.Connection, now: dt.datetime | None = None) -> dict[str, list[str]]:
    """The owner's own words, from the record: people who wrote to them lately, what is on their calendar, the tickers
    they watch. Code only, no model."""
    now = now or dt.datetime.now(dt.UTC)
    since = (now - dt.timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%S")
    people = [r[0] for r in conn.execute(
        "SELECT m.from_name, COUNT(*) n FROM mail m JOIN items i ON i.id = m.item_id WHERE m.from_name IS NOT NULL"
        " AND m.kind IN ('personal', 'work', 'action') AND i.fetched_at >= ? GROUP BY m.from_name ORDER BY n DESC LIMIT 80", (since,))]
    lo, hi = (now - dt.timedelta(days=14)).strftime("%Y-%m-%d"), (now + dt.timedelta(days=45)).strftime("%Y-%m-%d")
    cal = set()
    for (s,) in conn.execute("SELECT summary FROM events WHERE substr(start_utc, 1, 10) BETWEEN ? AND ? AND summary IS NOT NULL", (lo, hi)):
        cal.update(w for w in re.findall(r"[A-Za-z][\w.+-]{2,}", s) if not w.islower())  # names and tools, not plain words
    tickers = []
    try:
        import yaml
        for row in yaml.safe_load((ROOT / "config" / "markets.yaml").read_text()) or []:
            if isinstance(row, dict) and row.get("symbol"):
                tickers.append(" ".join(str(x) for x in (row.get("symbol"), row.get("name")) if x))
    except (OSError, ValueError):
        pass
    return {"people": [p.strip()[:60] for p in people if p and p.strip()], "calendar": sorted(cal)[:150], "tickers": tickers[:60]}


def _system(conn: sqlite3.Connection) -> str:
    from core.profile import profile_text

    from .think import compact_profile

    w = words(conn)
    return (load_prompt(PROMPT_FILE).body + "\n\n<taste>\n" + compact_profile(profile_text())[:4000] + "\n</taste>\n\n"
            + DATA_PREAMBLE + "\n<data>\nPeople who wrote lately: " + "; ".join(w["people"]) + "\nOn the calendar: "
            + ", ".join(w["calendar"]) + "\nTickers: " + "; ".join(w["tickers"]) + "\n</data>")


def sane(raw: str, fixed: str) -> bool:
    """The fixed text is the same message: about as long, about as many words, nothing much added or dropped."""
    a, b = raw.split(), fixed.split()
    if not b:
        return False
    return len(fixed) <= 1.5 * len(raw) + 40 and len(b) <= 1.4 * len(a) + 3 and len(b) >= 0.6 * len(a) - 2


def _haiku(system: str, user: str) -> tuple[str, dict]:
    import anthropic

    client = anthropic.Anthropic(api_key=secret("ANTHROPIC_API_KEY"), max_retries=1, timeout=15)
    resp = client.messages.create(model=HAIKU, max_tokens=1200, system=system, tools=[TOOL],
                                  tool_choice={"type": "tool", "name": TOOL["name"]}, messages=[{"role": "user", "content": user}])
    text = next((str((b.input or {}).get("text") or "") for b in resp.content if getattr(b, "type", "") == "tool_use"), "")
    prices = dict(settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(HAIKU) or {}
    return text, {"model": resp.model, "tokens_in": resp.usage.input_tokens, "tokens_out": resp.usage.output_tokens,
                  "cost_usd": usage_cost(resp.usage, prices)}


def clean(conn: sqlite3.Connection, raw: str) -> dict:
    """{"text", "raw", "changed", "cost_usd"}: the heard words fixed, or as heard when the pass failed or drifted."""
    raw = re.sub(r"\s+", " ", raw or "").strip()[:MAX_CHARS]
    out = {"text": raw, "raw": raw, "changed": False, "cost_usd": 0.0}
    if len(raw.split()) < 2:  # a word or two: nothing to gain
        return out
    user = "The heard words (the owner's own message, to fix and return):\n" + raw
    try:
        fixed, meter = (CLIENT or _haiku)(_system(conn), user)
    except Exception as e:  # noqa: BLE001  (no pass is better than no message: the heard words stay)
        store.record_call(conn, "voice", "error", model=HAIKU, prompt_version="voice.v1", note=f"{type(e).__name__}"[:200])
        return out
    fixed = re.sub(r"[ \t]+", " ", fixed or "").strip()[:MAX_CHARS]
    ok = sane(raw, fixed)
    store.record_call(conn, "voice", "cleaned" if ok else "kept", prompt_version="voice.v1",
                      note=None if ok else "the fix drifted from the heard words, so they were kept", **meter)
    if ok:
        out.update(text=fixed, changed=fixed != raw)
    out["cost_usd"] = round(float(meter.get("cost_usd") or 0), 6)
    return out
