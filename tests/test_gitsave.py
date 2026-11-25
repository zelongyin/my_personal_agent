"""core/gitsave.py: a written file goes into git by its path alone, so the GitHub backup has it."""
import subprocess

from core import gitsave


def git(repo, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *a],
                          cwd=repo, capture_output=True, text=True, check=True).stdout


def test_only_the_given_paths_are_committed(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "wiki" / "diary").mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    (repo / "README").write_text("x\n")
    git(repo, "add", "README")
    git(repo, "commit", "-qm", "start")
    for k in ("user.name", "user.email"):
        git(repo, "config", k, "t@example.com" if k == "user.email" else "t")
    git(repo, "config", "commit.gpgsign", "false")
    (repo / "wiki" / "diary" / "2026-11-24.md").write_text("A day.\n")
    (repo / "other.txt").write_text("someone else's work\n")
    git(repo, "add", "other.txt")  # staged by another session: it must not ride along
    assert gitsave.commit([repo / "wiki" / "diary"], "diary: 2026-11-24", root=repo, log=lambda *_: None)
    assert git(repo, "show", "--name-only", "--format=", "HEAD").split() == ["wiki/diary/2026-11-24.md"]
    assert "A  other.txt" in git(repo, "status", "--porcelain")  # still staged, still theirs
    assert not gitsave.commit([repo / "wiki" / "diary"], "again", root=repo, log=lambda *_: None)  # nothing new
    said = []
    assert not gitsave.commit([tmp_path / "elsewhere.md"], "x", root=repo, log=said.append) and "outside the repo" in said[0]
    git(repo, "checkout", "-qb", "side")
    (repo / "wiki" / "diary" / "2026-11-25.md").write_text("Another.\n")
    assert not gitsave.commit([repo / "wiki" / "diary"], "x", root=repo, log=said.append) and "not on main" in said[-1]
