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


def _repo(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        git(repo, "config", k, v)
    for name in ("board.yaml", "markets.yaml"):
        (repo / name).write_text("start\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "start")
    return repo


def test_an_owner_change_is_saved_as_theirs_unless_a_session_has_the_file_open(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    monkeypatch.setattr(gitsave, "ENABLED", True)
    with gitsave.owner_change([repo / "board.yaml"], "owner: reply on Board backup-house", root=repo, log=lambda *_: None):
        (repo / "board.yaml").write_text("start\nreply\n")
    assert git(repo, "log", "-1", "--format=%s") == "owner: reply on Board backup-house\n"
    assert git(repo, "status", "--porcelain") == ""
    (repo / "markets.yaml").write_text("a session's unsaved edit\n")  # dirty before the owner's change: left alone
    said = []
    with gitsave.owner_change([repo / "markets.yaml"], "owner: watchlist order changed", root=repo, log=said.append):
        (repo / "markets.yaml").write_text("a session's unsaved edit\nowner's order\n")
    assert git(repo, "log", "-1", "--format=%s") == "owner: reply on Board backup-house\n" and "left for the session" in said[0]
    try:  # the write failed: nothing is committed
        with gitsave.owner_change([repo / "board.yaml"], "owner: broken", root=repo, log=lambda *_: None):
            (repo / "board.yaml").write_text("half\n")
            raise ValueError("bad input")
    except ValueError:
        pass
    assert git(repo, "log", "-1", "--format=%s") == "owner: reply on Board backup-house\n"


def test_nothing_is_saved_while_tests_run(tmp_path):
    repo = _repo(tmp_path)
    assert gitsave.ENABLED is not True
    with gitsave.owner_change([repo / "board.yaml"], "owner: x", root=repo, log=lambda *_: None):
        (repo / "board.yaml").write_text("changed\n")
    assert git(repo, "log", "-1", "--format=%s") == "start\n"


def test_a_schedule_change_names_both_its_files():
    from core import schedules

    files = {e["id"]: schedules.files_of(e["id"]) for e in schedules.REGISTRY}
    timed = next(e for e in schedules.REGISTRY if e.get("unit") and e.get("yaml"))
    assert [f.name for f in files[timed["id"]]] == ["app.yaml", timed["unit"]]
    assert schedules.files_of("no-such") == []
