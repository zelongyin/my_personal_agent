"""Save files the house wrote into git, by path, so the GitHub backup holds them: the post-commit hook pushes main
after every commit (shared memory, 2026-11-25). Only the given paths go into the commit (`git commit -- <paths>`), so
another session's staged work never rides along. Only on main, and no push of its own: the hook does that. Nothing new,
or a busy index, is a False; the next call picks up whatever is still uncommitted under the same paths."""
from __future__ import annotations

import subprocess
from pathlib import Path

from core.config import ROOT


def commit(paths: list[Path | str], message: str, log=print, root: Path | None = None) -> bool:
    """Commit the current contents of `paths` (files or folders inside the repo, new ones included). True when a commit
    was made."""
    top = (root or ROOT).resolve()
    rel = []
    for p in paths:
        try:
            rel.append(str(Path(p).resolve().relative_to(top)))
        except ValueError:
            log(f"  git: {p} is outside the repo; not saved")
            return False

    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *a], cwd=top, capture_output=True, text=True, timeout=60)

    try:
        if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
            log("  git: the tree is not on main; not saved")
            return False
        git("add", "--", *rel)
        if not git("status", "--porcelain", "--", *rel).stdout.strip():
            return False  # nothing new to save
        r = git("commit", "-q", "-m", message, "--", *rel)
    except (OSError, subprocess.SubprocessError) as e:
        log(f"  git: {type(e).__name__}: {e}")
        return False
    if r.returncode:
        log(f"  git: not saved: {(r.stderr or r.stdout).strip()[:200]}")
        return False
    return True
