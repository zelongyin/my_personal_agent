"""Save files the house wrote into git, by path, so the GitHub backup holds them: the post-commit hook pushes main
after every commit (shared memory, 2026-11-25). Only the given paths go into the commit (`git commit -- <paths>`), so
another session's staged work never rides along. Only on main, and no push of its own: the hook does that. Nothing new,
or a busy index, is a False; the next call picks up whatever is still uncommitted under the same paths."""
from __future__ import annotations

import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from core.config import ROOT

ENABLED = None  # None: on, except while pytest runs (a test never commits the owner's files); tests set True on a scratch repo


def _enabled() -> bool:
    return ENABLED if ENABLED is not None else "PYTEST_CURRENT_TEST" not in os.environ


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
    if r.returncode and "index.lock" in (r.stderr or ""):  # another session is committing: one more try
        time.sleep(0.8)
        r = git("commit", "-q", "-m", message, "--", *rel)
    if r.returncode:
        log(f"  git: not saved: {(r.stderr or r.stdout).strip()[:200]}")
        return False
    return True


def unchanged(path: Path | str, root: Path | None = None) -> bool:
    """True when `path` is in git and matches HEAD, so no session has an unsaved edit in it."""
    top = (root or ROOT).resolve()
    try:
        rel = str(Path(path).resolve().relative_to(top))
        r = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=top, capture_output=True, text=True, timeout=30)
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "--", rel], cwd=top, capture_output=True, text=True, timeout=30)
    except (ValueError, OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and not r.stdout.strip() and tracked.returncode == 0


@contextmanager
def owner_change(paths: list[Path | str], message: str, log=print, root: Path | None = None):
    """Around a write the owner made in the app: right after it, commit those files, by path, as the owner's change
    (`message` says what and where, e.g. "owner: reply on Board backup-house"), so Dev, Changes shows it, Undo works and
    the backup has it (the architect, 2026-11-25). A file that did not match HEAD before the write held a session's
    unsaved edit, so it is left for that session (logged). Nothing is committed when the write raised."""
    if not _enabled():
        yield
        return
    before = {Path(p): unchanged(p, root) for p in paths}
    yield
    for p, clean in before.items():
        if not clean:
            log(f"  git: {p.name} had unsaved edits before the owner's change; left for the session that made them")
    keep = [p for p, clean in before.items() if clean]
    if keep:
        commit(keep, message, log=log, root=root)
