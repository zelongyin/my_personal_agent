"""The house's history (core/history.py): changes in plain words with their role, and a clean undo or none."""
from __future__ import annotations

import subprocess

import pytest

from core import history


def git(root, *a):
    return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "house"
    (r / "agent" / "team").mkdir(parents=True)
    git(r.parent, "init", "-q", "-b", "main", str(r))
    git(r, "config", "user.email", "t@example.com")
    git(r, "config", "user.name", "T")
    (r / "agent" / "team" / "roles.yaml").write_text("roles:\n  backend: [apps/, core/]\n  wiki: [apps/wiki/]\n")
    (r / "apps" / "wiki").mkdir(parents=True)
    (r / "apps" / "a.txt").write_text("one\ntwo\n")
    git(r, "add", "-A")
    git(r, "commit", "-qm", "feat(mail): first piece")
    (r / "apps" / "wiki" / "w.txt").write_text("w\n")
    git(r, "add", "-A")
    git(r, "commit", "-qm", "fix: the wiki page opens")
    (r / "apps" / "a.txt").write_text("one\nTWO\n")
    git(r, "commit", "-qam", "team(backend): two is louder")
    return r


def test_changes_read_in_plain_words_with_their_role(repo):
    rows = history.changes(root=repo)
    assert [r["text"] for r in rows] == ["Two is louder", "The wiki page opens", "First piece"]
    assert [r["role"] for r in rows] == ["backend", "wiki", "backend"]
    assert rows[1]["kind"] == "fixed" and rows[1]["files"] == ["apps/wiki/w.txt"]


def test_a_clean_change_is_undone_by_a_new_one(repo):
    sha = history.changes(root=repo)[1]["sha"]
    assert history.check(sha, repo)["ok"]
    out = history.undo(sha, "owner@example.com", root=repo)
    assert not (repo / "apps" / "wiki" / "w.txt").exists()
    top = history.changes(root=repo)[0]
    assert top["kind"] == "" and top["revert_of"] == sha and out["before"] != out["commit"]
    assert git(repo, "rev-list", "--count", "main") == "4"  # history only grows


def test_a_change_later_lines_build_on_is_not_offered(repo):
    (repo / "apps" / "a.txt").write_text("one\nTWO!\n")
    git(repo, "commit", "-qam", "feat: two is louder still")
    louder = history.changes(root=repo)[1]["sha"]  # the line it wrote was edited again by the newest change
    c = history.check(louder, repo)
    assert not c["ok"] and "later changes" in c["why"]
    with pytest.raises(history.UndoError):
        history.undo(louder, "owner@example.com", root=repo)
    assert "first change" in history.check(history.changes(root=repo)[-1]["sha"], repo)["why"]


def test_a_session_holding_the_file_blocks_the_undo(repo):
    newest = history.changes(root=repo)[0]["sha"]
    (repo / "apps" / "a.txt").write_text("someone is typing\n")
    c = history.check(newest, repo)
    assert not c["ok"] and "unsaved edits to apps/a.txt" in c["why"]
    assert not history.check("not-a-sha", repo)["ok"]
