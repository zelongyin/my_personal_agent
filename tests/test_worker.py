"""Worker and repo-change rounds: build in a worktree, guard the off-limits paths, deploy / discard / undo on main."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from core import construction as con
from core import db
from core.jobs import worker
from core.jobs.kinds import repo_change as rc
from core.notify import push


def git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def house(tmp_path, monkeypatch):
    """A tiny git repo standing in for the live tree, a DB with one queued round, pushes captured, no real claude/make."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(["init", "-q", "-b", "main"], repo)
    git(["config", "user.email", "t@example.com"], repo)
    git(["config", "user.name", "Test"], repo)
    (repo / "CLAUDE.md").write_text("rules\n")
    (repo / "core").mkdir()
    (repo / "core" / "web").mkdir()
    (repo / "core" / "web" / "api.py").write_text("v1\n")
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "init"], repo)
    monkeypatch.setattr(rc, "ROOT", repo)
    monkeypatch.setattr(worker, "ROOT", repo)
    sent, rebuilt, restarted = [], [], []
    monkeypatch.setattr(push, "SENDER", lambda sub, payload: sent.append(json.loads(payload)))
    monkeypatch.setattr(rc, "VERIFY", lambda tree: (True, "ok"))
    monkeypatch.setattr(rc, "REBUILD", lambda: rebuilt.append(1))
    monkeypatch.setattr(rc, "RESTART_API", lambda: restarted.append(1))
    c = db.connect(tmp_path / "w.sqlite")
    db.init(c)
    c.execute("INSERT INTO push_subscriptions(endpoint, sub) VALUES ('https://p/1', '{\"endpoint\": \"https://p/1\"}')")
    c.commit()
    con.file_request(c, "owner", "Add a README line")
    j = con.queue(c, login="owner", workdir=tmp_path / "jobs")
    return {"repo": repo, "conn": c, "job_id": j["job_id"], "sent": sent, "rebuilt": rebuilt, "restarted": restarted, "jobs": tmp_path / "jobs"}


def builder_that_edits(files: dict[str, str], text="Added the line you asked for.", commit=True, ok=True):
    def build(tree: Path, prompt: str, budget: float, timeout: int) -> dict:
        assert "Add a README line" in prompt and "build/" in prompt
        for name, body in files.items():
            p = tree / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        if commit and files:
            git(["add", "-A"], tree)
            git(["commit", "-q", "-m", "docs: readme line"], tree)
        return {"ok": ok, "text": text, "cost_usd": 0.42, "turns": 3, "error": None if ok else "boom"}
    return build


def test_round_builds_in_a_worktree_and_waits_for_approval(house, monkeypatch):
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"README.md": "hello\n"}))
    job = worker.claim_next(c)
    assert job["id"] == jid and job["status"] == "running" and job["attempts"] == 1
    out = worker.run_one(c, job)
    assert out["status"] == "awaiting_approval" and out["cost_usd"] == pytest.approx(0.42)
    row = c.execute("SELECT * FROM jobs WHERE id = ?", (jid,)).fetchone()
    p = json.loads(row["payload"])
    assert p["files"] == ["README.md"] and p["branch"] == f"build/{jid}" and p["verify"]["ok"] and "README.md" in p["diffstat"]
    assert p["summary"] == "Added the line you asked for." and row["cost_usd"] == pytest.approx(0.42)
    wd = house["jobs"] / str(jid)
    assert (wd / "diff.patch").read_text().count("+hello") == 1 and (wd / "summary.md").exists()
    assert git(["rev-parse", "main"], repo) == p["base"]  # main untouched until the owner says so
    assert not (repo / "README.md").exists()
    assert house["sent"][-1]["title"] == f"🔧 Build #{jid} ready to review" and house["sent"][-1]["url"] == "feedback.html#construction"
    assert "1 file changed, ~$0.42 at API prices, on your Claude login." in house["sent"][-1]["body"]
    r = rc.rounds(c)[0]
    assert r["can_deploy"] and r["can_discard"] and not r["can_undo"] and rc.diff_text(c, jid).startswith("diff --git")
    assert rc.cost_label(0.42, login=True) == "~$0.42 at API prices, on your Claude login" and rc.cost_label(0.42, login=False) == "$0.42"
    assert rc.cost_label(0, login=True) == "" and r["cost_label"].endswith("on your Claude login")  # settings.yaml: builder_auth login
    assert worker.claim_next(c) is None


def test_deploy_fast_forwards_main_rebuilds_and_restarts_api_when_needed(house, monkeypatch):
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"README.md": "hello\n", "core/web/api.py": "v2\n"}))
    worker.run_one(c, worker.claim_next(c))
    with pytest.raises(rc.RoundError):
        rc.undo(c, jid)  # not deployed yet
    out = rc.deploy(c, jid)
    assert out["status"] == "done" and out["api_restarted"] is True
    assert (repo / "README.md").read_text() == "hello\n" and (repo / "core" / "web" / "api.py").read_text() == "v2\n"
    assert git(["rev-parse", "main"], repo) == out["to"] and house["rebuilt"] == [1] and house["restarted"] == [1]
    assert git(["branch", "--list", f"build/{jid}"], repo) == "" and not (house["jobs"] / str(jid) / "tree").exists()
    r = rc.rounds(c)[0]
    assert r["status"] == "done" and r["deploy"]["to"] == out["to"] and r["can_undo"] and not r["can_deploy"]
    with pytest.raises(rc.RoundError):
        rc.deploy(c, jid)  # twice is refused
    # undo: revert commits land on main, files go back, API restarts again
    u = rc.undo(c, jid)
    assert u["status"] == "undone" and not (repo / "README.md").exists() and (repo / "core" / "web" / "api.py").read_text() == "v1\n"
    assert git(["log", "--oneline", "main"], repo).count("\n") >= 2 and house["restarted"] == [1, 1] and house["rebuilt"] == [1, 1]
    assert rc.rounds(c)[0]["status"] == "undone"


def test_deploy_rebases_when_main_moved_and_refuses_on_clash(house, monkeypatch):
    c, repo, jid = house["conn"], house["repo"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"README.md": "hello\n"}))
    worker.run_one(c, worker.claim_next(c))
    (repo / "OTHER.md").write_text("another session\n")
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "other work"], repo)
    (repo / "README.md").write_text("uncommitted\n")  # a clash with the round's file
    with pytest.raises(rc.RoundError, match="uncommitted edits"):
        rc.deploy(c, jid)
    (repo / "README.md").unlink()
    out = rc.deploy(c, jid)
    assert out["api_restarted"] is False and house["restarted"] == []
    assert (repo / "README.md").read_text() == "hello\n" and (repo / "OTHER.md").exists()
    assert git(["log", "--oneline", "main"], repo).count("\n") == 2  # init, other work, readme line


def test_off_limits_no_changes_and_failures(house, monkeypatch):
    c, jid = house["conn"], house["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"ops/systemd/x.service": "evil\n", "README.md": "x\n"}))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "failed" and "off-limits" in out["error"] and "ops/systemd/x.service" in out["error"]
    assert house["sent"][-1]["title"].endswith("failed") and rc.rounds(c)[0]["can_discard"] and not rc.rounds(c)[0]["can_deploy"]
    with pytest.raises(rc.RoundError):
        rc.deploy(c, jid)
    assert rc.discard(c, jid)["status"] == "discarded" and not (house["jobs"] / str(jid) / "tree").exists()
    # a second round: the builder changes nothing → done, no push
    con.file_request(c, "owner", "Add a README line")
    j2 = con.queue(c, workdir=house["jobs"])["job_id"]
    n_sent = len(house["sent"])
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({}, text="Nothing to do."))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "done" and len(house["sent"]) == n_sent and rc.rounds(c)[0]["note"] == "no changes" and rc.rounds(c)[0]["id"] == j2
    # a third: builder fails; uncommitted edits are kept on the branch for inspection
    con.file_request(c, "owner", "Add a README line")
    j3 = con.queue(c, workdir=house["jobs"])["job_id"]
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"README.md": "half\n"}, ok=False, commit=False))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "failed" and out["error"] == "boom" and rc.rounds(c)[0]["id"] == j3
    # a fourth: tests fail in the worktree
    con.file_request(c, "owner", "Add a README line")
    con.queue(c, workdir=house["jobs"])
    monkeypatch.setattr(rc, "BUILDER", builder_that_edits({"README.md": "x\n"}))
    monkeypatch.setattr(rc, "VERIFY", lambda tree: (False, "make test failed:\n1 failed"))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "failed" and "tests or lint" in out["error"] and rc.rounds(c)[0]["verify"]["tail"].startswith("make test failed")


def test_worker_recovers_interrupted_jobs_and_declines_unknown_kinds(house):
    c = house["conn"]
    c.execute("UPDATE jobs SET status = 'running' WHERE id = ?", (house["job_id"],))
    c.execute("INSERT INTO jobs(kind, status) VALUES ('explain-video', 'queued')")
    c.commit()
    assert worker.recover(c) == 1
    assert c.execute("SELECT status, error FROM jobs WHERE id = ?", (house["job_id"],)).fetchone()["status"] == "failed"
    job = worker.claim_next(c)
    assert job["kind"] == "explain-video" and worker.run_one(c, job)["status"] == "failed"
    assert "no runner" in c.execute("SELECT error FROM jobs WHERE id = ?", (job["id"],)).fetchone()["error"]


def test_prompt_and_builder_shape():
    txt = rc.prompt_for("# brief", 7, team=Path("/nonexistent"))
    assert txt.startswith("# brief") and "build/7" in txt and "core/doors/" in txt and "make test && make lint" in txt
    assert rc._needs_api_restart(["apps/digest/pages/home.html"]) is False and rc._needs_api_restart(["core/web/api.py"]) is True


def test_round_must_leave_a_handoff_when_the_house_has_a_team(house, monkeypatch):
    """With agent/team/roles.yaml in the repo, code changes need a `## ` handoff in each touched role's log.md."""
    c, repo = house["conn"], house["repo"]
    team = repo / "agent" / "team"
    (team / "shared").mkdir(parents=True)
    (team / "shared" / "memory.md").write_text("- shared fact\n")
    (team / "README.md").write_text("## Handoff format\n```\n## DATE · role\n```\n")
    (team / "backend").mkdir()
    (team / "backend" / "charter.md").write_text("# Back end\n")
    (team / "backend" / "memory.md").write_text("- api fact\n")
    (team / "backend" / "log.md").write_text("# log\n\n## 2026-11-10 · backend\n**Did:** earlier\n")
    (team / "roles.yaml").write_text("roles:\n  backend: [core/]\nexempt: [agent/team/, README.md]\n")
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "team"], repo)
    seen = {}

    def builder(files):
        inner = builder_that_edits(files)

        def build(tree, prompt, budget, timeout):
            seen["prompt"] = prompt
            return inner(tree, prompt, budget, timeout)
        return build

    # 1. code changed, no handoff → failed, not deployable, push says so
    monkeypatch.setattr(rc, "BUILDER", builder({"core/web/api.py": "v2\n"}))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "failed" and "agent/team/backend/log.md" in out["error"]
    assert seen["prompt"].startswith("# Team memory") and "- api fact" in seen["prompt"] and "- shared fact" in seen["prompt"]
    assert "**Did:** earlier" in seen["prompt"] and "none tagged" in seen["prompt"]
    assert house["sent"][-1]["title"].endswith("failed") and not rc.rounds(c)[0]["can_deploy"]
    # 2. same change plus an appended handoff → ready; the round records which logs gained one
    con.file_request(c, "owner", "Add a README line", role="backend")
    con.queue(c, workdir=house["jobs"])
    log = (team / "backend" / "log.md").read_text() + "\n## 2026-11-11 · backend (round)\n**Did:** api v2\n"
    monkeypatch.setattr(rc, "BUILDER", builder({"core/web/api.py": "v2\n", "agent/team/backend/log.md": log}))
    out = worker.run_one(c, worker.claim_next(c))
    assert out["status"] == "awaiting_approval" and rc.rounds(c)[0]["can_deploy"]
    assert "act as the role(s) tagged on this round (backend)" in seen["prompt"]
    assert json.loads(c.execute("SELECT payload FROM jobs WHERE id = ?", (out["job_id"],)).fetchone()["payload"])["handoffs"] == ["backend"]
    # 3. only exempt files changed → no handoff needed
    con.file_request(c, "owner", "Add a README line")
    con.queue(c, workdir=house["jobs"])
    monkeypatch.setattr(rc, "BUILDER", builder({"README.md": "docs only\n"}))
    assert worker.run_one(c, worker.claim_next(c))["status"] == "awaiting_approval"
