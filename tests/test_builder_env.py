"""The round runner starts the builder without the house's keys, and the brief's memory pack keeps the handoff fence whole."""
from __future__ import annotations

from core.jobs.kinds import repo_change as rc


def test_builder_env_drops_the_houses_keys(monkeypatch, tmp_path):
    from core import config as cfg

    ex = tmp_path / ".env.example"
    ex.write_text("ANTHROPIC_API_KEY=\nGITHUB_TOKEN=\n")
    monkeypatch.setattr(cfg, "ENV_EXAMPLE", ex)
    monkeypatch.setattr(cfg, "ENV_FILE", tmp_path / ".env")  # absent: fine
    base = {"ANTHROPIC_API_KEY": "k", "GITHUB_TOKEN": "t", "HOME": "/h", "PATH": "/bin"}
    assert rc.builder_env(base, "login") == {"HOME": "/h", "PATH": "/bin"}
    assert rc.builder_env(base, "api_key") == {"HOME": "/h", "PATH": "/bin", "ANTHROPIC_API_KEY": "k"}
    (tmp_path / ".env").write_text("TWELVEDATA_API_KEY=x\n")
    assert "TWELVEDATA_API_KEY" not in rc.builder_env({**base, "TWELVEDATA_API_KEY": "x"}, "login")


def test_memory_pack_keeps_the_whole_handoff_fence(tmp_path):
    team = tmp_path / "team"
    (team / "shared").mkdir(parents=True)
    (team / "backend").mkdir()
    (team / "shared" / "memory.md").write_text("- Owner reads on a phone.\n")
    (team / "README.md").write_text("# Team\n\n## Handoff format\n```\n## DATE · role\n**Did:**\n```\n\n## Rules\n- none\n")
    (team / "backend" / "charter.md").write_text("# Back end\n")
    pack = rc.memory_pack(["backend"], team)
    fmt = pack.split("## Handoff format", 1)[1].split("## Role:", 1)[0]
    assert "## DATE · role" in fmt and "**Did:**" in fmt and fmt.count("```") == 2
