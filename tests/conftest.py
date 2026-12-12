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
    # the owner's pause list is never written by a test
    from core import schedules

    monkeypatch.setattr(schedules, "FILE", tmp_path / "unused-schedules.yaml")
    monkeypatch.setattr(schedules, "HELPER", tmp_path / "no-pa-units")  # a test never hands units to systemd
    # the owner's to-do file is never read or written by a test
    from apps.todo import todo

    monkeypatch.setattr(todo, "FILE", tmp_path / "unused-todo.md")
    from apps.briefing import chat as _chat

    monkeypatch.setattr(_chat, "TODO_FILE", tmp_path / "unused-todo.md")  # the chat's light read of the same file
    # the role notifier must never write the real team inboxes or post to live Claude Code sessions from a test
    from core.notify import sessions

    monkeypatch.setattr(sessions, "TEAM", tmp_path / "team")
    monkeypatch.setattr(sessions, "LIVE", False)
    # the live site is never written by a test: a page build from a test's database blanked the owner's Calendar page
    # twice on 2026-12-12 (a signal handler that rebuilds its pages after a write)
    from core.config import settings

    paths = settings().paths
    for attr in ("site_private", "site_public"):
        if getattr(paths, attr, None):
            monkeypatch.setattr(paths, attr, str(tmp_path / "site" / attr.split("_")[1]))
    from core import gitsave
    monkeypatch.setattr(gitsave, "ENABLED", False)  # a test never commits the owner's files on main
    monkeypatch.setattr(sessions, "live_command", lambda: "")
    yield
    assert "b.example" not in (ROOT / "config" / "feeds.yaml").read_text()
    assert not (ROOT / "agent" / "team" / "backend" / "inbox.md").exists() or "Backup" not in (ROOT / "agent" / "team" / "backend" / "inbox.md").read_text()
