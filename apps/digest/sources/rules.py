"""Always-include / exclude rules (ported from arxiv-digest apply_rules)."""
from __future__ import annotations

import re

from core.items import Item


def _norm(text: str) -> str:
    return " ".join(text.lower().replace("-", " ").split())


class Rules:
    def __init__(self, cfg: dict | None):
        cfg = cfg or {}
        self.include_kw = [_norm(k) for k in cfg.get("always_include_keywords", []) if k.strip()]
        self.exclude_kw = [_norm(k) for k in cfg.get("exclude_keywords", []) if k.strip()]
        self.include_auth = [re.compile(rf"\b{re.escape(_norm(a))}\b")
                             for a in cfg.get("always_include_authors", []) if a.strip()]

    def forced(self, it: Item) -> bool:
        text = _norm(f"{it.title} {it.abstract}")
        names = [_norm(a) for a in it.authors]
        return any(k in text for k in self.include_kw) or any(r.search(n) for r in self.include_auth for n in names)

    def excluded(self, it: Item) -> bool:
        if self.forced(it):
            return False
        text = _norm(f"{it.title} {it.abstract}")
        return any(k in text for k in self.exclude_kw)
