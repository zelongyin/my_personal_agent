"""The wiki's tests build small wikis of their own; the lab sites configured in apps/wiki/app.yaml would add tabs they
do not expect, so they are left out unless a test asks for them."""
import pytest


@pytest.fixture(autouse=True)
def _no_configured_sites(tmp_path, monkeypatch):
    from apps.wiki import content

    monkeypatch.setattr(content, "APP_YAML", tmp_path / "no-sites.yaml")
