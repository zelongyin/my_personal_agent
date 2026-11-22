"""The owner edits a recipe from its Wiki page (request #33), with every version kept in git so any one can come back.

A save is checked first (YAML that reads as a recipe and renders), then the file is written and committed on its own:
`git commit --only -- wiki/recipes/<slug>.yaml`, so whatever else is changed or staged in the tree stays out of it.
Rolling back writes an earlier version's text and commits that, so the history only grows. A save made against a file
that changed meanwhile is refused, so two open pages never overwrite each other in silence."""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import yaml

from core.config import ROOT

from . import content

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
MAX_BYTES = 100_000


class EditError(Exception):
    """Something the owner should read: a recipe that does not read, a version that does not exist, a clash."""


def digest(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def _path(slug: str, wiki_dir: Path | None) -> Path:
    p = (wiki_dir or content.WIKI_DIR) / "recipes" / f"{slug}.yaml"
    if not SLUG.match(slug) or not p.is_file():
        raise EditError("no such recipe")
    return p


def _git(args: list[str], root: Path | None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root or REPO, capture_output=True, text=True, timeout=30)


REPO = ROOT  # the live tree; tests point it at a repo of their own


def source(slug: str, wiki_dir: Path | None = None) -> dict:
    """The recipe's file as it is now, and its digest, which a save sends back."""
    text = _path(slug, wiki_dir).read_text(encoding="utf-8")
    return {"slug": slug, "text": text, "digest": digest(text)}


def check(text: str) -> dict:
    """The text as a recipe, or EditError saying what is wrong with it."""
    if len(text.encode()) > MAX_BYTES:
        raise EditError("that is too long for a recipe")
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise EditError(f"the YAML does not read{f' (line {mark.line + 1})' if mark else ''}: {getattr(e, 'problem', '') or e}") from e
    if not isinstance(d, dict):
        raise EditError("a recipe is a set of fields (title, steps, …), not a single value")
    if not isinstance(d.get("steps", []), list) or not all(isinstance(s, dict) for s in d.get("steps") or []):
        raise EditError("steps must be a list, each step with a name and its settings")
    if not isinstance(d.get("parameters", []), list) or not all(isinstance(p, dict) and "key" in p and "name" in p for p in d.get("parameters") or []):
        raise EditError("parameters must be a list, each with a key and a name")
    return d


def _commit(path: Path, message: str, root: Path) -> str:
    rel = str(path.relative_to(root or REPO))
    _git(["add", "--", rel], root)
    r = _git(["commit", "--only", "-m", message, "--", rel], root)
    if r.returncode:
        if "nothing to commit" in (r.stdout + r.stderr) or "no changes added" in (r.stdout + r.stderr):
            return ""
        raise EditError("saved, but git did not keep a version: " + (r.stderr or r.stdout).strip()[:200])
    return _git(["rev-parse", "--short", "HEAD"], root).stdout.strip()


def save(slug: str, text: str, base: str, login: str = "", wiki_dir: Path | None = None, root: Path | None = None) -> dict:
    """Write the owner's edit of a recipe and keep it as a version. `base`: the digest the page loaded."""
    path = _path(slug, wiki_dir)
    text = text.replace("\r\n", "\n").rstrip() + "\n"
    now = path.read_text(encoding="utf-8")
    if base and base != digest(now):
        raise EditError("the recipe changed since you opened it; reload the page and make the edit again")
    check(text)
    path.write_text(text, encoding="utf-8")
    try:
        content.recipe(path)  # it must still draw as a page
    except Exception as e:  # noqa: BLE001
        path.write_text(now, encoding="utf-8")
        raise EditError(f"the recipe would not draw as a page ({type(e).__name__}: {str(e)[:120]}); nothing changed") from e
    title = (yaml.safe_load(text) or {}).get("title") or slug
    sha = _commit(path, f"docs(wiki): recipe “{title}” edited on its page", root) if text != now else ""
    return {"slug": slug, "digest": digest(text), "version": sha, "changed": text != now}


def versions(slug: str, wiki_dir: Path | None = None, root: Path | None = None, n: int = 30) -> list[dict]:
    """The recipe's kept versions, newest first: {sha, at, subject}."""
    rel = str(_path(slug, wiki_dir).relative_to(root or REPO))
    r = _git(["log", f"-n{int(n)}", "--format=%h\x1f%cI\x1f%s", "--follow", "--", rel], root)
    return [dict(zip(("sha", "at", "subject"), ln.split("\x1f", 2), strict=True)) for ln in r.stdout.splitlines() if ln.count("\x1f") == 2]


def restore(slug: str, sha: str, login: str = "", wiki_dir: Path | None = None, root: Path | None = None) -> dict:
    """Bring an earlier version back, as a new version (nothing is lost: the one replaced stays in the list)."""
    path = _path(slug, wiki_dir)
    if not re.match(r"^[0-9a-f]{4,40}$", sha or "") or sha not in {v["sha"] for v in versions(slug, wiki_dir, root, 200)}:
        raise EditError("no such version of this recipe")
    rel = str(path.relative_to(root or REPO))
    r = _git(["show", f"{sha}:{rel}"], root)
    if r.returncode:
        raise EditError("that version cannot be read back")
    old = r.stdout
    check(old)
    if old == path.read_text(encoding="utf-8"):
        return {"slug": slug, "digest": digest(old), "version": "", "changed": False}
    path.write_text(old, encoding="utf-8")
    at = next(v["at"][:10] for v in versions(slug, wiki_dir, root, 200) if v["sha"] == sha)
    title = (yaml.safe_load(old) or {}).get("title") or slug
    new = _commit(path, f"revert(wiki): recipe “{title}” back to its version of {at} ({sha})", root)
    return {"slug": slug, "digest": digest(old), "version": new, "changed": True}
