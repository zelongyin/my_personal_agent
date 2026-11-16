"""The house's history: every change to the live tree, newest first, in plain words with the role that made it, and an
undo for one change when it reverses cleanly (Ideas `house-history`, request #17, round #5).

The record is git itself: each change is a commit on main, whether a construction round or a live session made it,
and an undo is a new commit that reverses one (history only grows; the owner's data under data/ is never in git, so
an undo never touches it). The frame keeps it, like the clocks: it names no piece and has no goal prompt.

Undo, on the owner's tap: git computes the reverse of the change against today's main as a three-way merge without
touching the working tree (`git merge-tree --write-tree`, base = the change, ours = main, theirs = its parent). If
that has conflicts, or a session holds uncommitted edits to the same files, it is not clean and nothing happens.
Otherwise the reverse is committed on top of main and the live tree is fast-forwarded to it, the site is rebuilt and
the API restarts when its own code changed, as a round's Undo does.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from core.config import ROOT

CONVENTIONAL = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?!?:\s*(?P<rest>.+)$")
TYPES = {"feat": "added", "fix": "fixed", "docs": "wrote", "team": "notes", "ops": "operations", "refactor": "reshaped",
         "test": "tests", "chore": "tidied", "style": "look", "perf": "faster", "revert": "undid"}
SEP, END = "\x1f", "\x1e"


class UndoError(Exception):
    pass


def _git(args: list[str], root: Path = ROOT, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode:
        raise UndoError((r.stderr or r.stdout).strip()[:300] or f"git {args[0]} failed")
    return r.stdout.strip()


def _roles(root: Path) -> dict[str, list[str]]:
    import yaml
    try:
        d = yaml.safe_load((root / "agent" / "team" / "roles.yaml").read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}
    return {k: list(v or []) for k, v in (d.get("roles") or {}).items()}


def role_of(files: list[str], scope: str, roles: dict[str, list[str]]) -> str:
    """The role that made a change: its scope when the scope names a role (team(backend): ...), else the role owning
    most of its files by agent/team/roles.yaml (longest prefix wins), else "house"."""
    if scope in roles:
        return scope
    counts: dict[str, int] = {}
    for f in files:
        best, n = "", -1
        for role, prefixes in roles.items():
            for pre in prefixes:
                if f.startswith(pre) and len(pre) > n:
                    best, n = role, len(pre)
        if best:
            counts[best] = counts.get(best, 0) + 1
    return max(counts, key=counts.get) if counts else "house"


def plain(subject: str) -> tuple[str, str, str]:
    """(what kind of change, its scope, the sentence) from a conventional-commit subject."""
    m = CONVENTIONAL.match(subject.strip())
    if not m:
        return "", "", subject.strip()
    rest = m["rest"].strip()
    return TYPES.get(m["type"], m["type"]), (m["scope"] or "").strip(), rest[:1].upper() + rest[1:]


def changes(n: int = 150, root: Path = ROOT) -> list[dict]:
    """The last n changes on main, newest first: {sha, short, at, kind, scope, text, role, files, round, revert_of}."""
    out = _git(["log", "--no-merges", f"-n{int(n)}", f"--format={END}%H{SEP}%h{SEP}%aI{SEP}%s{SEP}%b{SEP}", "--name-only", "main"],
               root, check=False)
    roles = _roles(root)
    rows = []
    for chunk in out.split(END):
        if not chunk.strip():
            continue
        parts = chunk.split(SEP)
        if len(parts) < 6:
            continue
        sha, short, at, subject, body, names = parts[0].strip(), parts[1], parts[2], parts[3], parts[4], parts[5]
        files = [f for f in names.split("\n") if f.strip()]
        kind, scope, text = plain(subject)
        rev = re.search(r"This reverts commit ([0-9a-f]{7,40})", body)
        rnd = re.search(r"\bround #(\d+)", subject + " " + body)
        rows.append({"sha": sha, "short": short, "at": at, "kind": kind, "scope": scope, "text": text,
                     "role": role_of(files, scope, roles), "files": files, "round": int(rnd[1]) if rnd else None,
                     "revert_of": rev[1] if rev else None})
    return rows


def _reverse_tree(sha: str, root: Path) -> str | None:
    """The tree of main with `sha` reversed, or None when that conflicts (or git cannot say)."""
    parent = _git(["rev-parse", f"{sha}^"], root, check=False)
    if not parent:
        return None  # the first commit
    r = subprocess.run(["git", "merge-tree", "--write-tree", f"--merge-base={sha}", "main", parent], cwd=root,
                       capture_output=True, text=True)
    return r.stdout.split("\n", 1)[0].strip() if r.returncode == 0 and r.stdout.strip() else None


def dirty_overlap(files: list[str], root: Path = ROOT) -> list[str]:
    st = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True).stdout  # unstripped: " M x"
    dirty = {ln[3:].strip().split(" -> ")[-1] for ln in st.splitlines() if len(ln) > 3}
    return sorted(dirty & set(files))


def check(sha: str, root: Path = ROOT) -> dict:
    """Can this change be undone cleanly now? {ok, why, files}."""
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        return {"ok": False, "why": "not a change id", "files": []}
    full = _git(["rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"], root, check=False)
    if not full or subprocess.run(["git", "merge-base", "--is-ancestor", full, "main"], cwd=root, capture_output=True).returncode:
        return {"ok": False, "why": "no such change on main", "files": []}
    if len(_git(["rev-list", "--parents", "-n1", full], root).split()) > 2:
        return {"ok": False, "why": "a merge; undo it from a terminal", "files": []}
    files = [f for f in _git(["diff-tree", "--root", "--no-commit-id", "--name-only", "-r", full], root).splitlines() if f]
    if not files:
        return {"ok": False, "why": "it changed no files", "files": []}
    if not _git(["rev-parse", "--verify", "--quiet", f"{full}^"], root, check=False):
        return {"ok": False, "why": "the house’s first change", "files": files}
    if _reverse_tree(full, root) is None:
        return {"ok": False, "why": "later changes touch the same lines", "files": files}
    held = dirty_overlap(files, root)
    if held:
        return {"ok": False, "why": f"a session has unsaved edits to {', '.join(held[:3])}", "files": files}
    return {"ok": True, "why": "", "files": files}


def undo(sha: str, login: str, root: Path = ROOT, rebuild=None, restart=None) -> dict:
    """Reverse one change on main with a new commit, on the owner's tap. Raises UndoError when it is not clean."""
    c = check(sha, root)
    if not c["ok"]:
        raise UndoError(c["why"])
    full = _git(["rev-parse", sha], root)
    main_before = _git(["rev-parse", "main"], root)
    tree = _reverse_tree(full, root)
    if tree is None:
        raise UndoError("later changes touch the same lines")
    subject = _git(["log", "-1", "--format=%s", full], root)
    msg = f'Revert "{subject}"\n\nThis reverts commit {full}.\nUndone from Dev, Changes by {login}.\n'
    new = _git(["commit-tree", tree, "-p", main_before, "-m", msg], root)
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], root, check=False)
    if branch == "main":
        r = subprocess.run(["git", "merge", "--ff-only", new], cwd=root, capture_output=True, text=True)
        if r.returncode:
            raise UndoError("main moved or a file is held: " + (r.stderr or r.stdout).strip()[:200])
    else:  # main is not checked out here: move the branch only
        _git(["update-ref", "refs/heads/main", new, main_before], root)
    out = {"undone": full, "commit": new, "before": main_before, "files": c["files"],
           "api_restart": any(f.startswith(("core/", "apps/")) and f.endswith(".py") for f in c["files"])}
    if rebuild:
        rebuild()
    if restart and out["api_restart"]:
        restart()
    return out
