"""Guard: tests must never write the real config files."""
import pytest

from core import sources_cfg
from core.config import ROOT


@pytest.fixture(autouse=True)
def _protect_real_config(monkeypatch, tmp_path):
    for mod, attr in ((sources_cfg, "FEEDS"),):
        monkeypatch.setattr(mod, attr, tmp_path / "unused-feeds.yaml")
    try:
        from apps.markets import store

        monkeypatch.setattr(store, "CFG", tmp_path / "unused-markets.yaml")
    except ImportError:
        pass
    try:
        from apps.games import build as gbuild

        monkeypatch.setattr(gbuild, "CFG", tmp_path / "unused-games.yaml")
    except ImportError:
        pass
    yield
    assert "b.example" not in (ROOT / "config" / "feeds.yaml").read_text()
