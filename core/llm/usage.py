"""What a model call cost, and what a writing step produced: shared by every piece that writes with a model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class WriteResult:
    output: Any | None  # the parsed answer (a briefing, a diary entry …); None when the step failed
    model: str
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    error: str | None = None

    @property
    def briefing(self) -> Any | None:  # the name the briefing's (and the diary's) code reads it by
        return self.output


def usage_cost(u, prices: dict | None) -> float:
    """Dollars for one response's usage, with cache reads and writes priced separately."""
    p = prices or {}
    cached = getattr(u, "cache_read_input_tokens", 0) or 0
    written = getattr(u, "cache_creation_input_tokens", 0) or 0
    return (u.input_tokens / 1e6 * p.get("input", 0) + written / 1e6 * p.get("cache_write", p.get("input", 0) * 1.25)
            + cached / 1e6 * p.get("cached_input", 0) + u.output_tokens / 1e6 * p.get("output", 0))
