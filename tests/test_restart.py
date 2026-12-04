"""A failed round runs again: Restart takes the requests the owner keeps, hands the rest back to the queue, and carries
the round's finished commits onto the new branch. Queue a build takes only the requests the owner ticked."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from core import construction as con
from core.jobs import worker
from core.jobs.kinds import repo_change as rc

from .test_worker import git, house  # noqa: F401  (the fixture)


def builder(files: dict[str, str], ok=True, error="stopped at the round's cap", seen=None, msg="feat: change"):
    def build(tree: Path, prompt: str, budget: float, timeout: int) -> dict:
        if seen is not None:
            seen.append(prompt)
        for name, body in files.items():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text(body)
        if files:
            git(["add", "-A"], tree)
            git(["commit", "-q", "-m", msg], tree)
        return {"ok": ok, "text": "" if not ok else "Done.", "cost_usd": 0.5, "turns": 7, "error": None if ok else error}
    return build


def test_restart_carries_commits_and_hands_back_what_is_left_out(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, jobs = house["conn"], house["jobs"]
    c.execute("UPDATE jobs SET status = 'done' WHERE id = ?", (house["job_id"],))  # the fixture's round is out of the way
    c.commit()
    a = con.file_request(c, "owner", "Recurrence through dateutil")
    b = con.file_request(c, "owner", "Furniture manifest")
    j2 = con.queue(c, workdir=jobs)["job_id"]
    # the round commits one piece of work, leaves another uncommitted, then stops at its cap
    def half(tree, prompt, budget, timeout):
        builder({"cal.py": "dateutil\n"}, msg="feat(calendar): dateutil")(tree, prompt, budget, timeout)
        (tree / "manifest.py").write_text("half\n")
        return {"ok": False, "text": "", "cost_usd": 10.0, "turns": 108, "error": "stopped at the round's cap ($10.00) after 108 turns"}
    monkeypatch.setattr(rc, "BUILDER", half)
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "failed" and "108 turns" in out["error"]
    r = rc.rounds(c)[0]
    assert r["id"] == j2 and r["can_restart"] and r["can_discard"] and [q["id"] for q in r["requests"]] == [a, b]
    assert len(r["commits"]) == 1 and r["commits"][0].endswith("feat(calendar): dateutil")
    with pytest.raises(con.ConstructionError, match="not in round"):
        con.restart(c, j2, inbox_ids=[999], workdir=jobs)
    with pytest.raises(con.ConstructionError, match="only a failed round"):
        con.restart(c, house["job_id"], workdir=jobs)

    # restart with the first request only: the second goes back to the queue
    rs = con.restart(c, j2, inbox_ids=[a], include_feedback=False, login="owner", workdir=jobs)
    j3 = rs["job_id"]
    assert rs["restart_of"] == j2 and rs["handed_back"] == [b]
    assert [q["id"] for q in con.pending(c)["requests"]] == [b]
    text = (jobs / str(j3) / "brief.md").read_text()
    assert f"## Restart of round #{j2}" in text and "after 108 turns" in text and f"#{b}" in text and "> Recurrence through dateutil" in text
    assert "> Furniture manifest" not in text
    r2 = {x["id"]: x for x in rc.rounds(c)}
    assert r2[j2]["restarted_as"] == j3 and not r2[j2]["can_restart"] and not r2[j2]["can_discard"] and r2[j3]["restart_of"] == j2
    assert r2[j2]["requests"][1]["waiting"] is True
    with pytest.raises(con.ConstructionError, match="already restarted"):
        con.restart(c, j2, workdir=jobs)

    # the new round starts with the old commit on its branch, without the uncommitted half
    seen = []
    def finish(tree, prompt, budget, timeout):
        assert (tree / "cal.py").read_text() == "dateutil\n" and not (tree / "manifest.py").exists()
        return builder({"agent/team/x.md": "handoff\n", "cal_test.py": "ok\n"}, seen=seen, msg="test: BYSETPOS")(tree, prompt, budget, timeout)
    monkeypatch.setattr(rc, "BUILDER", finish)
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "awaiting_approval"
    assert "Runner's note: this restarts round #" in seen[0] and "already on this branch" in seen[0] and "feat(calendar): dateutil" in seen[0]
    p = json.loads(c.execute("SELECT payload FROM jobs WHERE id = ?", (j3,)).fetchone()["payload"])
    assert p["seeded"]["ok"] and len(p["seeded"]["commits"]) == 1 and "cal.py" in p["files"] and "cal_test.py" in p["files"]


def test_seed_that_no_longer_applies_is_left_off_and_said_so(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, repo, jobs = house["conn"], house["repo"], house["jobs"]
    monkeypatch.setattr(rc, "BUILDER", builder({"core/web/api.py": "v2 from the round\n"}, ok=False))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "failed"
    (repo / "core" / "web" / "api.py").write_text("v2 from another session\n")  # main moved on the same lines
    git(["commit", "-qam", "other work"], repo)
    j = con.restart(c, house["job_id"], workdir=jobs)["job_id"]
    seen = []
    monkeypatch.setattr(rc, "BUILDER", builder({}, seen=seen))
    out = worker.run_one(c, worker.claim_next(c))
    assert "did not apply cleanly" in seen[0] and "NOT on this branch" in seen[0]
    p = json.loads(c.execute("SELECT payload FROM jobs WHERE id = ?", (j,)).fetchone()["payload"])
    assert p["seeded"]["ok"] is False and out["status"] == "done"  # nothing changed this time
    assert subprocess.run(["git", "status", "--porcelain"], cwd=p["tree"], capture_output=True, text=True).stdout == ""


def test_queue_takes_only_what_is_ticked_and_keeps_the_votes_waiting(house):  # noqa: F811  (the house fixture, imported)
    c, jobs = house["conn"], house["jobs"]
    c.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','arxiv','x','u','Paper','h')")
    c.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (1, 1, 'more like this')")
    c.commit()
    a = con.file_request(c, "owner", "Owl reactions")
    b = con.file_request(c, "owner", "House history")
    assert len(con.pending(c)["votes"]) == 1
    with pytest.raises(con.ConstructionError, match="not waiting"):
        con.queue(c, inbox_ids=[a, 999], workdir=jobs)
    with pytest.raises(con.ConstructionError, match="nothing picked"):
        con.queue(c, inbox_ids=[], include_feedback=False, workdir=jobs)
    j = con.queue(c, inbox_ids=[a], include_feedback=False, workdir=jobs)
    assert j["n_requests"] == 1 and j["n_votes"] == 0
    p = con.pending(c)
    assert [q["id"] for q in p["requests"]] == [b] and len(p["votes"]) == 1  # the vote still waits for a round that takes it
    con.queue(c, workdir=jobs)
    assert con.pending(c)["count"] == 0


def test_cap_stop_is_named_plainly(monkeypatch, tmp_path):
    real = subprocess.run

    class R:
        returncode = 1
        stderr = ""
        stdout = json.dumps({"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "num_turns": 108,
                             "total_cost_usd": 10.13, "errors": ["Reached maximum budget ($10)"]})

    monkeypatch.setattr(rc.subprocess, "run", lambda cmd, *a, **k: R() if cmd[0] == "claude" else real(cmd, *a, **k))
    out = rc._claude_builder(tmp_path, "prompt", 10.0, 60)
    assert not out["ok"] and out["turns"] == 108 and out["cost_usd"] == pytest.approx(10.13)
    assert out["error"].startswith("stopped at the round's cap ($10.00) after 108 turns") and "{" not in out["text"]


def test_verify_never_touches_the_live_environment(house, monkeypatch, tmp_path):  # noqa: F811  (the house fixture, imported)
    repo = house["repo"]
    tree = tmp_path / "t"
    git(["worktree", "add", "-q", "-b", "build/x", str(tree), "main"], repo)
    calls = []
    real = subprocess.run

    def fake(cmd, *a, **k):
        if cmd[0] == "make":
            calls.append(k["env"])
            class R:
                returncode, stdout, stderr = 0, "", ""
            return R()
        return real(cmd, *a, **k)
    monkeypatch.setattr(rc.subprocess, "run", fake)
    assert rc._verify(tree)[0]
    assert calls[-1]["UV_PROJECT_ENVIRONMENT"] == str(repo / ".venv") and calls[-1]["UV_NO_SYNC"] == "1"  # read-only reuse
    (tree / "pyproject.toml").write_text("[project]\nname='x'\ndependencies=['python-dateutil>=2.9,<3']\n")
    git(["add", "-A"], tree)
    git(["commit", "-qm", "deps"], tree)
    assert rc._deps_changed(tree)
    assert rc._verify(tree)[0]
    assert calls[-1]["UV_PROJECT_ENVIRONMENT"] == str(tree / ".venv") and "UV_NO_SYNC" not in calls[-1]  # its own environment


def test_deploy_and_undo_install_changed_dependencies(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, jid = house["conn"], house["job_id"]
    synced = []
    monkeypatch.setattr(rc, "SYNC", lambda: synced.append(1) or True)
    monkeypatch.setattr(rc, "BUILDER", builder({"pyproject.toml": "[project]\nname='x'\n", "agent/team/x.md": "h\n"}))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "awaiting_approval"
    out = rc.deploy(c, jid)
    assert out["deps_synced"] is True and out["api_restarted"] is True and synced == [1] and house["restarted"] == [1]
    u = rc.undo(c, jid)
    assert u["deps_synced"] is True and synced == [1, 1] and house["restarted"] == [1, 1]


def test_a_raw_log_left_as_summary_is_folded_away():
    assert rc._summary_fields("Added the archive button.\nTests pass.") == {"summary": "Added the archive button.\nTests pass.", "log": ""}
    frag = 'DRCjQaV57Z7o","tool_input":{"command":"uv add"}},{"tool_name":"Bash","tool_use_id":"toolu_01"}'
    assert rc._summary_fields(frag) == {"summary": "", "log": frag}
    assert rc._summary_fields("") == {"summary": "", "log": ""}


def test_deploy_rebase_resolves_the_daily_conflicts_and_stops_on_real_ones(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    for f, body in (("agent/team/backend/log.md", "# log\n\n## one\n"), ("wiki/suggestions.yaml", "items: []\n")):
        (repo / f).parent.mkdir(parents=True, exist_ok=True)
        (repo / f).write_text(body)
    git(["add", "-A"], repo)
    git(["commit", "-qm", "team files"], repo)
    # the round appends a handoff, edits the Ideas file and changes code
    monkeypatch.setattr(rc, "BUILDER", builder({"agent/team/backend/log.md": "# log\n\n## one\n\n## round\n",
                                                "wiki/suggestions.yaml": "items: []\n# round's tidy\n", "core/web/api.py": "v2\n"}))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "awaiting_approval"
    # meanwhile other sessions append to the same log and the API writes the Ideas file
    (repo / "agent/team/backend/log.md").write_text("# log\n\n## one\n\n## session\n")
    (repo / "wiki/suggestions.yaml").write_text("items:\n- id: new-idea\n")
    git(["commit", "-qam", "sessions"], repo)
    out = rc.deploy(c, jid)
    assert out["status"] == "done"
    log = (repo / "agent/team/backend/log.md").read_text()
    assert "## session" in log and "## round" in log and "<<<<" not in log
    assert (repo / "wiki/suggestions.yaml").read_text() == "items:\n- id: new-idea\n"  # main's, the live file
    assert (repo / "core/web/api.py").read_text() == "v2\n"


def test_deploy_rebase_stops_on_a_code_conflict(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder({"core/web/api.py": "round\n", "agent/team/x.md": "h\n"}))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "awaiting_approval"
    (repo / "core/web/api.py").write_text("session\n")
    git(["commit", "-qam", "other"], repo)
    with pytest.raises(rc.RoundError, match="core/web/api.py"):
        rc.deploy(c, jid)
    tree = Path(json.loads(c.execute("SELECT payload FROM jobs WHERE id = ?", (jid,)).fetchone()["payload"])["tree"])
    assert (tree / "core/web/api.py").read_text() == "round\n"  # the round is left as it was built
    assert c.execute("SELECT status FROM jobs WHERE id = ?", (jid,)).fetchone()["status"] == "awaiting_approval"


def test_a_step_that_breaks_after_main_moves_never_leaves_the_round_ready(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    """Round #5, 2026-11-16: the sync raised after the fast-forward, the round stayed 'ready', a second tap recorded an
    empty undo range. Now the record is saved as soon as main moves, and later failures are written into it."""
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder({"pyproject.toml": "[project]\nname='x'\n", "agent/team/x.md": "h\n"}))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "awaiting_approval"

    def broken():
        raise FileNotFoundError("uv")
    monkeypatch.setattr(rc, "SYNC", broken)
    out = rc.deploy(c, jid)
    assert out["status"] == "done" and out["from"] != out["to"] and "deps_synced failed: FileNotFoundError" in out["problems"][0]
    assert rc.rounds(c)[0]["status"] == "done" and rc.rounds(c)[0]["deploy"]["problems"]
    with pytest.raises(rc.RoundError, match="not awaiting approval"):
        rc.deploy(c, jid)  # a second tap is refused, so the undo range stays right
    # an unrelated uncommitted file (the app writes the Ideas file all day) does not block the undo
    (repo / "notes.txt").write_text("another session\n")
    monkeypatch.setattr(rc, "SYNC", lambda: True)
    u = rc.undo(c, jid)
    assert u["status"] == "undone" and (repo / "notes.txt").exists() and not (repo / "pyproject.toml").exists()


def test_undo_refuses_an_empty_range_and_a_clash(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder({"README.md": "x\n", "agent/team/x.md": "h\n"}))
    worker.run_one(c, worker.claim_next(c))
    rc.deploy(c, jid)
    (repo / "README.md").write_text("edited live\n")
    with pytest.raises(rc.RoundError, match="uncommitted edits to README.md"):
        rc.undo(c, jid)
    (repo / "README.md").write_text("x\n")
    p = json.loads(c.execute("SELECT payload FROM jobs WHERE id = ?", (jid,)).fetchone()["payload"])
    p["deploy"]["from"] = p["deploy"]["to"]
    c.execute("UPDATE jobs SET payload = ? WHERE id = ?", (json.dumps(p), jid))
    c.commit()
    with pytest.raises(rc.RoundError, match="no commits recorded"):
        rc.undo(c, jid)


def test_deploy_announces_the_round_as_deployed(house, monkeypatch):  # noqa: F811  (the house fixture, imported)
    """So a chat, or the Board for an owner's ticket, can say the request is live."""
    c, jid = house["conn"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder({"README.md": "x\n", "agent/team/x.md": "h\n"}))
    worker.run_one(c, worker.claim_next(c))
    rc.deploy(c, jid)
    rows = [json.loads(r["payload"]) for r in c.execute("SELECT payload FROM signals WHERE kind = 'round.update' ORDER BY id")]
    assert [r["status"] for r in rows] == ["building", "awaiting_approval", "deployed"] and rows[-1]["job_id"] == jid
