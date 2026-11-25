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


def _count(x) -> int:
    return x if isinstance(x, int) and not isinstance(x, bool) else 0


def usage_cost(u, prices: dict | None) -> float:
    """Dollars for one response's usage, with cache reads and writes priced separately. A write kept for an hour
    (cache_control ttl "1h", counted in usage.cache_creation.ephemeral_1h_input_tokens) costs twice the input price, or
    the model's `cache_write_1h`; a five-minute write costs `cache_write` (1.25 times the input price)."""
    p = prices or {}
    cached = _count(getattr(u, "cache_read_input_tokens", 0))
    written = _count(getattr(u, "cache_creation_input_tokens", 0))
    hour = min(written, _count(getattr(getattr(u, "cache_creation", None), "ephemeral_1h_input_tokens", 0)))
    base = p.get("input", 0)
    return (u.input_tokens / 1e6 * base + (written - hour) / 1e6 * p.get("cache_write", base * 1.25)
            + hour / 1e6 * p.get("cache_write_1h", base * 2)
            + cached / 1e6 * p.get("cached_input", 0) + u.output_tokens / 1e6 * p.get("output", 0))
