"""The owner's taste file (profile.md, at the root of the house): read by every piece that judges for the owner."""
from __future__ import annotations

from core.config import ROOT


def profile_text() -> str:
    return (ROOT / "profile.md").read_text(encoding="utf-8").strip()
