"""Team memory in construction rounds: the brief's memory pack, path → role, and the handoff rule."""
from __future__ import annotations

import pytest

from core.jobs.kinds import repo_change as rc

ROLES_YAML = """roles:
  backend: [apps/, core/, tests/]
  frontend: [core/web/shell/]
  construction: [core/jobs/, core/construction.py]
exempt: [agent/team/, CHANGELOG.md]
"""


@pytest.fixture
def team(tmp_path):
    t = tmp_path / "team"
    (t / "shared").mkdir(parents=True)
    (t / "shared" / "memory.md").write_text("# Shared\n\n- Owner reads on a phone.\n")
    (t / "README.md").write_text("# Team\n\n## Handoff format\n```\n## DATE · role\n**Did:**\n```\n\n## Rules\n- none\n")
    for r, log in (("backend", "# Back end log\n\n## 2026-11-09 · b\n**Did:** one\n\n## 2026-11-10 · b\n**Did:** two\n\n## 2026-11-11 · b\n**Did:** three\n\n## 2026-11-12 · b\n**Did:** four\n"),
                   ("construction", "# Construction log\n")):
        (t / r).mkdir()
        (t / r / "charter.md").write_text(f"# {r}\n\n**Owns:** things.\n")
        (t / r / "memory.md").write_text(f"- {r} fact\n" if r == "backend" else "")
        (t / r / "log.md").write_text(log)
    (t / "roles.yaml").write_text(ROLES_YAML)
    return t


def test_roles_map_and_role_of(team):
    rm = rc.roles_map(team)
    assert rm["roles"]["frontend"] == ["core/web/shell/"] and rm["exempt"] == ["agent/team/", "CHANGELOG.md"]
    assert rc.role_of("core/web/shell/app.css", rm) == "frontend"      # longest prefix beats core/
    assert rc.role_of("core/web/api.py", rm) == "backend"
    assert rc.role_of("core/jobs/worker.py", rm) == "construction"
    assert rc.role_of("README.md", rm) is None
    assert rc.is_exempt("agent/team/backend/log.md", rm) and not rc.is_exempt("core/x.py", rm)
    assert rc.roles_map(team / "nowhere") == {"roles": {}, "exempt": []}


def test_memory_pack_and_prompt(team):
    pack = rc.memory_pack(["backend"], team)
    assert "## Shared" in pack and "Owner reads on a phone" in pack and "## Handoff format" in pack and "**Did:**" in pack
    assert "## Role: backend" in pack and "- backend fact" in pack and "## Role: construction" not in pack
    # last three handoffs only, in order
    assert "**Did:** one" not in pack and pack.index("**Did:** two") < pack.index("**Did:** three") < pack.index("**Did:** four")
    everyone = rc.memory_pack([], team)
    assert "## Role: backend" in everyone and "## Role: construction" in everyone and "(no handoffs yet)" in everyone and "(empty)" in everyone
    assert rc.memory_pack(["nosuchrole"], team).count("## Role:") == 2  # unknown tag falls back to everyone
    prompt = rc.prompt_for("# brief", 9, ["backend"], team)
    assert prompt.startswith("# Team memory") and "# brief" in prompt and "build/9" in prompt
    assert "act as the role(s) tagged on this round (backend)" in prompt and "cannot be deployed" in prompt
    assert "none tagged" in rc.prompt_for("# brief", 9, [], team)
    assert rc.prompt_for("# brief", 9, None, team / "nowhere").startswith("# brief")  # no team folder: plain brief
    assert rc.last_handoffs("# only a header\n") == "(no handoffs yet)"


def test_handoff_rule(team):
    rm = rc.roles_map(team)
    no_logs = {"backend": "", "construction": "", "frontend": ""}
    with_backend = {**no_logs, "backend": "+## 2026-11-12 · backend\n+**Did:** x\n"}
    # code in backend's paths needs backend's handoff
    assert rc.handoff_missing(["core/web/api.py"], no_logs, rm) == ["backend"]
    assert rc.handoff_missing(["core/web/api.py"], with_backend, rm) == []
    # two roles touched, one handoff
    assert rc.handoff_missing(["core/web/api.py", "core/jobs/x.py"], with_backend, rm) == ["construction"]
    # only exempt files changed: nothing required
    assert rc.handoff_missing(["agent/team/backend/memory.md", "CHANGELOG.md"], no_logs, rm) == []
    # a path nobody claims: tagged roles answer for it, else anyone
    assert rc.handoff_missing(["README.md"], no_logs, rm, tagged=["construction"]) == ["construction"]
    assert rc.handoff_missing(["README.md"], no_logs, rm) == ["(any role)"]
    assert rc.handoff_missing(["README.md"], with_backend, rm) == []
    # an edited (not appended) log does not count
    edited = {**no_logs, "backend": "-**Did:** old\n+**Did:** new\n"}
    assert rc.handoff_missing(["core/web/api.py"], edited, rm) == ["backend"]
    # no roles map at all (a fork without agent/team): nothing is ever required
    assert rc.handoff_missing(["core/web/api.py"], {}, {"roles": {}, "exempt": []}) == []
