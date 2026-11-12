"""The briefing writer: a stronger model reads the day's context (as data) and returns a validated headline + paragraph."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from core.config import secret
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

PROMPT_FILE = Path(__file__).with_name("prompts") / "brief.v3.md"
MAX_WORDS = 220


def numbered_lines(text: str, max_words: int = MAX_WORDS) -> str:
    """Normalise the briefing body: one numbered item per line ("1. …"), whitespace collapsed inside a line, bold and
    headings dropped, at most `max_words` words in total. A single paragraph passes through unchanged (one line)."""
    out, used = [], 0
    for ln in str(text or "").replace("**", "").replace("#", "").splitlines():
        words = clean(ln).split()
        if not words:
            continue
        if words[0].rstrip(".):").isdigit() and len(words) > 1:  # "1." "2)" "3:" → "1."
            words[0] = words[0].rstrip(".):") + "."
        keep = words[: max(0, max_words - used)]
        used += len(keep)
        if keep:
            out.append(" ".join(keep))
        if used >= max_words:
            break
    return "\n".join(out)


class Briefing(BaseModel):
    headline: str = Field(description="At most eight words, no trailing period.")
    text: str = Field(description="A numbered list, one item per line ('1. …'), plain prose inside each item, no markdown or URLs.")

    @field_validator("headline", mode="before")
    @classmethod
    def _h(cls, v: Any) -> str:
        return " ".join(clean(str(v or "")).split()[:10]).rstrip(".")

    @field_validator("text", mode="before")
    @classmethod
    def _t(cls, v: Any) -> str:
        return numbered_lines(v)


@dataclass
class WriteResult:
    briefing: Briefing | None
    model: str
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    error: str | None = None


def usage_cost(u, prices: dict | None) -> float:
    """Dollars for one response's usage, with cache reads and writes priced separately."""
    p = prices or {}
    cached = getattr(u, "cache_read_input_tokens", 0) or 0
    written = getattr(u, "cache_creation_input_tokens", 0) or 0
    return (u.input_tokens / 1e6 * p.get("input", 0) + written / 1e6 * p.get("cache_write", p.get("input", 0) * 1.25)
            + cached / 1e6 * p.get("cached_input", 0) + u.output_tokens / 1e6 * p.get("output", 0))


def system_prompt(profile: str, max_words: int) -> tuple[str, str]:
    p = load_prompt(PROMPT_FILE)
    return p.render(profile=profile, max_words=str(max_words)), p.version


def user_message(data: str) -> str:
    return (DATA_PREAMBLE.replace("to be scored", "to be summarized") + "\n\n<data>\n" + data + "\n</data>\n\n"
            "Write today's briefing: a headline and a numbered list, one item per line.")


class ClaudeWriter:
    def __init__(self, model: str, effort: str, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.effort, self.prices = model, effort, prices or {}
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=3, timeout=300)

    def _cost(self, u) -> float:
        return usage_cost(u, self.prices)

    def write(self, system: str, data: str) -> WriteResult:
        try:
            resp = self.client.messages.parse(
                model=self.model, max_tokens=4000,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": self.effort},
                messages=[{"role": "user", "content": user_message(data)}],
                output_format=Briefing,
            )
        except Exception as e:  # noqa: BLE001
            return WriteResult(None, self.model, error=f"{type(e).__name__}: {e}")
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            return WriteResult(None, self.model, cost_usd=self._cost(resp.usage), error=f"no briefing (stop_reason {resp.stop_reason})")
        return WriteResult(resp.parsed_output, self.model, cost_usd=self._cost(resp.usage),
                           tokens_in=resp.usage.input_tokens, tokens_out=resp.usage.output_tokens)


class MockWriter:
    model = "mock"

    def write(self, system: str, data: str) -> WriteResult:
        n_lines = sum(1 for ln in data.splitlines() if ln.startswith("- "))
        return WriteResult(Briefing(headline="A quiet start to the day",
                                    text=f"1. Mock briefing built from {n_lines} listed items.\n2. Nothing here needs you right now."), self.model)


def make_writer(dry: bool, model: str, effort: str, prices: dict | None):
    return MockWriter() if dry else ClaudeWriter(model, effort, prices, secret("ANTHROPIC_API_KEY", required=True))
