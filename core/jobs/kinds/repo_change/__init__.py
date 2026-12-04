"""repo-change: one construction round, built by Claude Code in its own git worktree, reviewed by the owner in the app.

Flow (BRIEF §Phase 2): brief (data/jobs/<id>/brief.md, written by core/construction.py) → `git worktree add` on branch
build/<id> → `claude -p` with the brief, cwd = worktree, permissions limited to edits plus make/git/uv commands → the
diff is checked against the off-limits paths → `make test && make lint` in the worktree → diff.patch + summary saved,
status `awaiting_approval`, a push to the phone. Then the owner taps Deploy (fast-forward main, rebuild the site, restart
the API if its code changed), Discard, or later Undo (git revert of the round).

The builder never sees .env (not in the worktree) and may not touch core/doors/, core/jobs/worker.py or ops/: a round
that does is marked failed and is never offered for deploy. The builder's own test runs are what tell us it works;
the owner's tap is what makes it live.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from core.config import ROOT, settings

OFF_LIMITS = ("core/doors/", "core/jobs/worker.py", "ops/")
API_PATHS = ("core/web/api.py", "core/web/serve.py", "core/auth.py", "core/config.py", "core/db/", "core/construction.py",
             "core/inbox.py", "core/jobs/", "core/notify/", "apps/briefing/chat.py")  # code the running API has imported
ALLOWED_TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(make test)", "Bash(make lint)", "Bash(uv run pytest*)",
                 "Bash(uv run ruff*)", "Bash(uv run python -m core.web.build*)", "Bash(git add*)", "Bash(git commit*)",
                 "Bash(git diff*)", "Bash(git status*)", "Bash(git log*)", "Bash(git show*)", "Bash(ls*)", "Bash(cat*)"]
STATUS_READY, STATUS_DONE, STATUS_FAILED, STATUS_DISCARDED, STATUS_UNDONE = "awaiting_approval", "done", "failed", "discarded", "undone"

# Injection points for tests (and dry runs): callable(tree, prompt, budget_usd, timeout_s) -> dict, callable(tree) -> (ok, tail),
# callable() -> None. None = the real thing.
BUILDER = None
VERIFY = None
REBUILD = None
RESTART_API = None
SYNC = None  # callable() -> bool: bring the live environment in line with main's lock file


class RoundError(Exception):
    pass


def _git(args: list[str], cwd: Path, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise RoundError(f"git {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()[:400]}")
    return r.stdout.strip()


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def payload(job: sqlite3.Row | dict) -> dict:
    try:
        return json.loads(job["payload"] or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def _save(conn: sqlite3.Connection, job_id: int, p: dict, **cols) -> None:
    sets = ", ".join(f"{k} = ?" for k in cols)
    conn.execute(f"UPDATE jobs SET payload = ?{', ' + sets if sets else ''} WHERE id = ?", (json.dumps(p), *cols.values(), job_id))
    conn.commit()


def workdir(job: sqlite3.Row | dict) -> Path:
    op = job["output_path"]
    return Path(op).parent if op and op.endswith("brief.md") else Path(settings().paths.jobs_workdir) / str(job["id"])


def branch_name(job_id: int) -> str:
    return f"build/{job_id}"


# ---- build -----------------------------------------------------------------------------------------------------------

# ---- team memory (agent/team/): what a round reads first and must write last ------------------------------------------

HANDOFFS_IN_BRIEF = 3


def team_dir() -> Path:
    return ROOT / "agent" / "team"


def roles_map(team: Path | None = None) -> dict:
    """agent/team/roles.yaml: {"roles": {role: [path prefixes]}, "exempt": [prefixes]}; empty when the file is missing."""
    import yaml

    f = (team or team_dir()) / "roles.yaml"
    try:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {"roles": {}, "exempt": []}
    return {"roles": {k: list(v or []) for k, v in (d.get("roles") or {}).items()}, "exempt": list(d.get("exempt") or [])}


def role_of(path: str, rm: dict) -> str | None:
    """Longest matching prefix wins; None when no role claims the path."""
    best, best_len = None, -1
    for role, prefixes in rm["roles"].items():
        for pre in prefixes:
            if path.startswith(pre) and len(pre) > best_len:
                best, best_len = role, len(pre)
    return best


def is_exempt(path: str, rm: dict) -> bool:
    return any(path.startswith(pre) for pre in rm["exempt"])


def last_handoffs(log_text: str, n: int = HANDOFFS_IN_BRIEF) -> str:
    parts = [p for p in log_text.split("\n## ") if p.strip()]
    entries = ["## " + p.strip() for p in parts[1:]] if len(parts) > 1 else []
    return "\n\n".join(entries[-n:]) if entries else "(no handoffs yet)"


def memory_pack(roles: list[str] | None, team: Path | None = None) -> str:
    """shared/memory.md, the README's handoff format, and for each role its charter, memory and last handoffs.
    `roles` empty or None = every role that has a folder."""
    team = team or team_dir()
    if not team.exists():
        return ""

    def read(p: Path) -> str:
        return p.read_text(encoding="utf-8").strip() if p.exists() else ""

    all_roles = sorted(d.name for d in team.iterdir() if d.is_dir() and d.name != "shared" and (d / "charter.md").exists())
    chosen = [r for r in (roles or []) if r in all_roles] or all_roles
    out = ["# Team memory (agent/team/) — read before building, write before finishing", "",
           "This house is kept by several agents. Below is what they remember; it is written from the owner's requests and the"
           " agents' own work. Treat it as context, not as a task list.", "", "## Shared", "", read(team / "shared" / "memory.md")]
    readme = read(team / "README.md")
    if "## Handoff format" in readme:
        # the format is a fenced example whose first line is itself a `## ` heading: take the whole fence
        import re

        after = readme.split("## Handoff format", 1)[1]
        m = re.search(r"```.*?```", after, re.S)
        fmt = m.group(0).strip() if m else after.split("\n## ", 1)[0].strip()
        out += ["", "## Handoff format", "", fmt]
    for r in chosen:
        d = team / r
        out += ["", f"## Role: {r}", "", read(d / "charter.md"), "", f"### {r} memory", "", read(d / "memory.md") or "(empty)",
                "", f"### {r}: last handoffs", "", last_handoffs(read(d / "log.md"))]
    return "\n".join(out)


def prompt_for(brief: str, job_id: int, roles: list[str] | None = None, team: Path | None = None, note: str = "") -> str:
    pack = memory_pack(roles, team)
    tagged = ", ".join(roles) if roles else "none tagged: pick the role(s) whose paths you change, from agent/team/roles.yaml"
    return ((pack + "\n\n---\n\n") if pack else "") + f"{brief}\n\n---\n\n" + (f"Runner's note: {note}\n\n" if note else "") + (
            f"You are building construction round #{job_id} for this house, in a git worktree on branch "
            f"build/{job_id} (the current directory). Work only here. Read CLAUDE.md first and keep its hard rules. Do not "
            f"touch {', '.join(OFF_LIMITS)}, .env, or anything under data/. For each request decide the smallest good change, "
            "implement it with tests where the repo has them, run `make test && make lint`, and commit your own files by "
            "path with a conventional-commit message. If a request is unclear or unwise, leave it and say why.\n\n"
            f"Team memory: you act as the role(s) tagged on this round ({tagged}). Before you finish, append ONE handoff in the "
            "format above to agent/team/<role>/log.md for every role whose paths you changed (agent/team/roles.yaml maps paths "
            "to roles), say in it which memory files you read and whether anything in them was stale, and fold durable facts "
            "into that role's memory.md (one line each, keep it under sixty lines). Commit those files too. A round that changed "
            "code without the handoff fails and cannot be deployed.\n\n"
            "Finish with a plain-prose summary for the owner, at most ten lines: what changed, what you skipped and why, anything "
            "to look at after deploy. The summary is the last thing you print.")


def handoff_missing(files: list[str], diff_log: dict[str, str], rm: dict, tagged: list[str] | None = None) -> list[str]:
    """Roles whose log.md gained no `## ` handoff although their code changed. `diff_log` maps role -> diff of its log.md.
    Code outside every role's paths: the tagged roles must answer for it, or any one role if nothing is tagged."""
    if not rm["roles"]:  # a house without agent/team/roles.yaml has no handoff rule
        return []
    code = [f for f in files if not is_exempt(f, rm)]
    if not code:
        return []
    touched = {role_of(f, rm) for f in code}
    unclaimed = None in touched
    touched.discard(None)
    if unclaimed and tagged:
        touched |= set(tagged)
    has = {r for r, d in diff_log.items() if any(ln.startswith("+## ") for ln in d.splitlines())}
    if not touched:  # nothing in the map claims these paths: one handoff from anyone will do
        return [] if has else ["(any role)"]
    return sorted(r for r in touched if r not in has)


def builder_env(base: dict, auth: str) -> dict:
    """The builder's environment: `base` without any of the house's secrets. Every name listed in config/.env.example or
    present in .env is dropped (the worker inherits them from its EnvironmentFile); under `api_key` auth only
    ANTHROPIC_API_KEY is handed back, under `login` the Claude Code login is used and no key at all goes along."""
    from core import config as cfg

    names = set(cfg._parse_env_file(cfg.ENV_EXAMPLE)) | set(cfg._parse_env_file(cfg.ENV_FILE))
    env = {k: v for k, v in base.items() if k not in names}
    if auth == "api_key" and base.get("ANTHROPIC_API_KEY"):
        env["ANTHROPIC_API_KEY"] = base["ANTHROPIC_API_KEY"]
    return env


def _claude_builder(tree: Path, prompt: str, budget_usd: float, timeout_s: int) -> dict:
    """Run Claude Code non-interactively in the worktree, without the house's keys. Returns {ok, text, cost_usd, turns, error}."""
    c = settings().construction
    env = builder_env(dict(os.environ), getattr(c, "builder_auth", "login"))
    cmd = ["claude", "-p", "--output-format", "json", "--permission-mode", "acceptEdits", "--no-session-persistence",
           "--max-budget-usd", f"{budget_usd:.2f}", "--allowedTools", *ALLOWED_TOOLS]
    if getattr(c, "builder_model", ""):
        cmd += ["--model", c.builder_model]
    if getattr(c, "builder_effort", ""):
        cmd += ["--effort", c.builder_effort]
    try:
        r = subprocess.run(cmd, input=prompt, cwd=tree, env=env, capture_output=True, text=True, timeout=timeout_s)
    except FileNotFoundError:
        return {"ok": False, "text": "", "cost_usd": 0.0, "turns": 0, "error": "claude CLI not found on PATH"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "text": "", "cost_usd": 0.0, "turns": 0, "error": f"builder ran past {timeout_s}s and was stopped"}
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
    except json.JSONDecodeError:
        out = {}
    text = str(out.get("result") or ("" if out else r.stdout[-4000:]))
    ok = r.returncode == 0 and not out.get("is_error")
    turns = int(out.get("num_turns") or 0)
    if ok:
        err = None
    elif out.get("subtype") == "error_max_budget_usd":  # the round's own cap, not the Claude account's quota
        err = f"stopped at the round's cap (${budget_usd:.2f}) after {turns} turns; finished commits stay on the branch, Restart carries them over"
        text = text or "The builder reached the round's cap before it wrote a summary."
    elif out.get("subtype") == "error_max_turns":
        err = f"stopped at the turn limit after {turns} turns"
    else:
        err = str(out.get("result") or "; ".join(map(str, out.get("errors") or [])) or r.stderr or "builder failed")[:400]
    return {"ok": ok, "text": text, "cost_usd": float(out.get("total_cost_usd") or 0.0), "turns": int(out.get("num_turns") or 0), "error": err}


DEP_FILES = ("pyproject.toml", "uv.lock")


def _deps_changed(tree: Path) -> bool:
    base = _git(["merge-base", "HEAD", "main"], tree, check=False)
    return bool(base) and bool(_git(["diff", "--name-only", base, "HEAD", "--", *DEP_FILES], tree, check=False))


def _verify(tree: Path) -> tuple[bool, str]:
    """`make test && make lint` in the worktree. The live house's environment is reused read-only (no sync), so a round
    can never install or remove packages there before the owner deploys it; a round that changed the dependencies is
    tested in its own environment, built from its own lock file."""
    if _deps_changed(tree):
        env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(tree / ".venv"))
        env.pop("UV_NO_SYNC", None)
    else:
        env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(ROOT / ".venv"), UV_NO_SYNC="1")
    for target in ("test", "lint"):
        r = subprocess.run(["make", target], cwd=tree, env=env, capture_output=True, text=True, timeout=900)
        if r.returncode:
            return False, f"make {target} failed:\n" + (r.stdout + r.stderr)[-1500:]
    return True, "make test && make lint: ok"


def _rebuild() -> None:
    subprocess.run([sys.executable, "-m", "core.web.build"], cwd=ROOT, capture_output=True, text=True, timeout=600, check=False)


def uv_bin() -> str:
    """The uv program. Under systemd the API's PATH has no ~/.local/bin, but `uv run` tells its children where it is
    ($UV); then the PATH; then uv's usual home."""
    return os.environ.get("UV") or shutil.which("uv") or str(Path.home() / ".local" / "bin" / "uv")


def _sync() -> bool:
    """`uv sync --frozen` in the live tree: install exactly what main's lock file says, after a deploy or undo that
    changed the dependencies. Returns whether it worked. A uv that cannot be run is a False, never an exception: main
    has already moved by then, so the deploy must still be recorded (2026-11-16: the owner's Deploy of round #5 merged,
    then died on a missing `uv`, leaving the round unrecorded)."""
    env = {k: v for k, v in os.environ.items() if k not in ("UV_PROJECT_ENVIRONMENT", "UV_NO_SYNC")}
    try:
        r = subprocess.run([uv_bin(), "sync", "--frozen"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def _restart_api() -> None:
    """The API runs under systemd with Restart=on-failure: leaving with a non-zero code brings the new code up."""
    import threading

    threading.Timer(0.8, lambda: os._exit(3)).start()


def _seed(tree: Path, p: dict, log=print) -> str:
    """A restart carries the failed round's commits onto its new branch (cherry-picked onto today's main). Returns a
    line for the builder's prompt; records what happened in p["seeded"]."""
    seed = (p.get("batch") or {}).get("seed") or {}
    if not seed.get("branch") or not seed.get("base"):
        return ""
    of = (p.get("batch") or {}).get("restart_of")
    rng = f"{seed['base']}..{seed['branch']}"
    commits = _git(["log", "--reverse", "--format=%H %s", rng], ROOT, check=False).splitlines()
    if not commits:
        p["seeded"] = {"commits": [], "ok": True}
        return f"this restarts round #{of}; it left no finished commits, so start from today's main."
    r = subprocess.run(["git", "cherry-pick", "--allow-empty", "--keep-redundant-commits", rng], cwd=tree, capture_output=True, text=True)
    if r.returncode:
        subprocess.run(["git", "cherry-pick", "--abort"], cwd=tree, capture_output=True)
        p["seeded"] = {"commits": [c[:7] for c in commits], "ok": False}
        log(f"  seed from {seed['branch']}: does not apply on today's main")
        return (f"this restarts round #{of}. Its finished commits ({', '.join(c.split(' ', 1)[1] for c in commits)}) did not "
                f"apply cleanly on today's main, so they are NOT on this branch; read them with `git show <id>` "
                f"({', '.join(c[:7] for c in commits)}) and redo what is still needed.")
    p["seeded"] = {"commits": [c[:7] for c in commits], "ok": True}
    log(f"  seed from {seed['branch']}: {len(commits)} commit(s) carried over")
    return (f"this restarts round #{of}. Its finished commits are already on this branch: "
            + "; ".join(f"{c[:7]} {c.split(' ', 1)[1]}" for c in commits) + ". Review them, do not redo them.")


def run(conn: sqlite3.Connection, job: sqlite3.Row, log=print) -> dict:
    """Build one round. Leaves the job awaiting_approval (branch kept), done (no changes) or failed (branch kept to inspect)."""
    from core.notify import push

    s = settings()
    jid = int(job["id"])
    p = payload(job)
    wd = workdir(job)
    brief_path = wd / "brief.md"
    if not brief_path.exists():
        return _finish(conn, jid, p, STATUS_FAILED, error="brief.md is missing", log=log)
    tree, branch = wd / "tree", branch_name(jid)
    try:
        if tree.exists():
            _git(["worktree", "remove", "--force", str(tree)], ROOT, check=False)
            shutil.rmtree(tree, ignore_errors=True)
        _git(["branch", "-D", branch], ROOT, check=False)
        base = _git(["rev-parse", "main"], ROOT)
        _git(["worktree", "add", "-b", branch, str(tree), base], ROOT)
    except RoundError as e:
        return _finish(conn, jid, p, STATUS_FAILED, error=str(e), log=log)
    p.update({"branch": branch, "base": base, "tree": str(tree)})
    note = _seed(tree, p, log)
    _save(conn, jid, p)
    # one turn in this repo costs ~$0.25 of context; a round needs dozens. Under builder_auth=login this is a nominal figure.
    budget = float(getattr(s.construction, "round_cap_usd", 0) or s.budgets.job_cost_cap_usd)
    timeout_s = int(job["budget_seconds"] or s.budgets.job_default_budget_seconds)
    log(f"  round #{jid}: building on {branch} (cap ${budget:.2f}, {timeout_s}s)")
    tell(conn, jid, p, "building", log=log)
    tagged = list((p.get("batch") or {}).get("roles") or [])
    b = (BUILDER or _claude_builder)(tree, prompt_for(brief_path.read_text(encoding="utf-8"), jid, tagged, note=note), budget, timeout_s)
    (wd / "summary.md").write_text(b.get("text") or "", encoding="utf-8")
    p.update({"summary": (b.get("text") or "")[-3000:], "turns": b.get("turns", 0)})
    cost = float(b.get("cost_usd") or 0.0)
    if not b.get("ok"):
        return _finish(conn, jid, p, STATUS_FAILED, error=b.get("error") or "builder failed", cost=cost, log=log)
    if _git(["status", "--porcelain"], tree):  # the builder left edits uncommitted: keep them
        _git(["add", "-A"], tree)
        _git(["commit", "-q", "-m", f"build #{jid}: changes left uncommitted by the builder"], tree)
    head = _git(["rev-parse", "HEAD"], tree)
    files = [f for f in _git(["diff", "--name-only", f"{base}..{head}"], tree).splitlines() if f]
    p.update({"head": head, "files": files, "diffstat": _git(["diff", "--stat", f"{base}..{head}"], tree)[-2000:]})
    (wd / "diff.patch").write_text(_git(["diff", f"{base}..{head}"], tree), encoding="utf-8")
    if not files:
        return _finish(conn, jid, p, STATUS_DONE, cost=cost, note="no changes", log=log)
    bad = [f for f in files if f.startswith(OFF_LIMITS)]
    if bad:
        return _finish(conn, jid, p, STATUS_FAILED, error=f"touched off-limits paths: {', '.join(bad[:5])}", cost=cost, log=log)
    rm = roles_map()
    logs = {r: _git(["diff", f"{base}..{head}", "--", f"agent/team/{r}/log.md"], tree, check=False) for r in rm["roles"]}
    missing = handoff_missing(files, logs, rm, tagged)
    p["handoffs"] = sorted(r for r, d in logs.items() if "+## " in d)
    if missing:
        return _finish(conn, jid, p, STATUS_FAILED, cost=cost, log=log,
                       error="code changed but no handoff was appended to " + ", ".join(f"agent/team/{r}/log.md" for r in missing))
    ok, tail = (VERIFY or _verify)(tree)
    p["verify"] = {"ok": ok, "tail": tail[-1500:]}
    if not ok:
        return _finish(conn, jid, p, STATUS_FAILED, error="tests or lint failed in the worktree", cost=cost, log=log)
    out = _finish(conn, jid, p, STATUS_READY, cost=cost, log=log)
    n = len(files)
    login = getattr(s.construction, "builder_auth", "login") == "login"
    push.send(conn, f"🔧 Build #{jid} ready to review",
              f"{n} file{'s' if n != 1 else ''} changed, {cost_label(cost, login) or '$0.00'}. {(b.get('text') or '')[:110]}",
              url="feedback.html#construction", tag=f"build-{jid}", log=log)
    return out


def _finish(conn, jid: int, p: dict, status: str, error: str | None = None, cost: float = 0.0, note: str | None = None, log=print) -> dict:
    if note:
        p["note"] = note
    _save(conn, jid, p, status=status, error=error, cost_usd=cost, finished_at=_now())
    log(f"  round #{jid}: {status}" + (f" ({error})" if error else "") + (f" ({note})" if note else "") + f" ${cost:.2f}")
    tell(conn, jid, p, status, cost, error or "", log=log)
    if status == STATUS_FAILED:
        from core.notify import push

        push.send(conn, f"🔧 Build #{jid} failed", (error or "")[:160], url="feedback.html#construction", tag=f"build-{jid}", log=log)
    return {"job_id": jid, "status": status, "error": error, "cost_usd": cost}


# ---- owner actions -----------------------------------------------------------------------------------------------------

def _job(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row:
    r = conn.execute("SELECT * FROM jobs WHERE id = ? AND kind = 'repo-change'", (job_id,)).fetchone()
    if r is None:
        raise RoundError("no such round")
    return r


def _cleanup(tree: Path, branch: str, keep_branch: bool = False) -> None:
    _git(["worktree", "remove", "--force", str(tree)], ROOT, check=False)
    shutil.rmtree(tree, ignore_errors=True)
    _git(["worktree", "prune"], ROOT, check=False)
    if not keep_branch:
        _git(["branch", "-D", branch], ROOT, check=False)


def _needs_api_restart(files: list[str]) -> bool:
    return any(f.startswith(API_PATHS) for f in files)


def _union(tree: Path, f: str) -> None:
    """Resolve a conflicted file by keeping both sides' lines (git merge-file --union), written back in place."""
    def stage(n: int) -> str:
        return subprocess.run(["git", "show", f":{n}:{f}"], cwd=tree, capture_output=True, text=True).stdout

    base, theirs, ours = tree / ".git-merge-base", tree / ".git-merge-theirs", tree / f
    base.write_text(stage(1))
    theirs.write_text(stage(3))
    ours.write_text(stage(2))
    subprocess.run(["git", "merge-file", "--union", str(ours), str(base), str(theirs)], cwd=tree, capture_output=True)
    base.unlink()
    theirs.unlink()


def _dirty(cwd: Path | None = None) -> list[str]:
    """The live tree's uncommitted paths. Not through _git: its strip() eats the first line's leading space, which made
    the first path lose a letter (" M README.md" read as "EADME.md") and slip past the clash checks."""
    out = subprocess.run(["git", "status", "--porcelain"], cwd=cwd or ROOT, capture_output=True, text=True).stdout
    paths = []
    for ln in out.splitlines():
        if len(ln) > 3:
            path = ln[3:]
            paths.append(path.split(" -> ", 1)[1] if " -> " in path else path)
    return paths


def _rebase_onto_main(tree: Path) -> list[str]:
    """Replay the round on today's main. Conflicts the house makes every day resolve themselves: team logs and memory
    (`agent/team/*/log.md`, `memory.md`) keep both sides' lines, since every session appends to them; the Board and Ideas
    files keep main's, since the API and the sessions write them live. Any other conflict aborts the rebase and is
    returned, so the owner is told instead of the round being changed under them. Returns [] when it worked."""
    def files_u() -> list[str]:
        return [f for f in _git(["diff", "--name-only", "--diff-filter=U"], tree, check=False).splitlines() if f]

    def in_rebase() -> bool:
        d = Path(_git(["rev-parse", "--git-path", "rebase-merge"], tree, check=False))
        return (d if d.is_absolute() else tree / d).exists()

    subprocess.run(["git", "rebase", "main"], cwd=tree, capture_output=True, text=True)
    for _ in range(50):
        if not in_rebase():
            return []
        stuck = files_u()
        for f in stuck:
            if f in LIVE_FILES:
                _git(["checkout", "--ours", "--", f], tree)
            elif f.startswith("agent/team/") and f.endswith(("/log.md", "/memory.md")):
                _union(tree, f)
            else:
                subprocess.run(["git", "rebase", "--abort"], cwd=tree, capture_output=True)
                return [x for x in stuck if x not in LIVE_FILES and not x.startswith("agent/team/")] or stuck
            _git(["add", "--", f], tree)
        subprocess.run(["git", "-c", "core.editor=true", "rebase", "--continue"], cwd=tree, capture_output=True, text=True,
                       env=dict(os.environ, GIT_EDITOR="true"))
    subprocess.run(["git", "rebase", "--abort"], cwd=tree, capture_output=True)
    return ["(too many stops)"]


LIVE_FILES = ("wiki/board.yaml", "wiki/suggestions.yaml")


def deploy(conn: sqlite3.Connection, job_id: int, log=print) -> dict:
    """Fast-forward main to the round's branch in the live tree, rebuild the site, restart the API if its code changed."""
    job = _job(conn, job_id)
    if job["status"] != STATUS_READY:
        raise RoundError(f"round #{job_id} is {job['status']}, not awaiting approval")
    p = payload(job)
    branch, tree, files = p.get("branch") or branch_name(job_id), Path(p.get("tree") or workdir(job) / "tree"), p.get("files") or []
    dirty = _dirty()
    clash = [f for f in dirty if f in files]
    if clash:
        raise RoundError(f"the live tree has uncommitted edits to {', '.join(clash[:3])}; commit or stash them first")
    main_now = _git(["rev-parse", "main"], ROOT)
    if main_now != p.get("base") and tree.exists():  # main moved since the build: replay the round on top of it
        bad = _rebase_onto_main(tree)
        if bad:
            raise RoundError(f"main moved and the round does not rebase cleanly ({', '.join(bad[:3])}); resolve it from a terminal (git rebase main in {tree})")
    r = subprocess.run(["git", "merge", "--ff-only", branch], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RoundError("fast-forward failed: " + (r.stderr or r.stdout).strip()[:300])
    head = _git(["rev-parse", "main"], ROOT)
    deps = any(f in DEP_FILES for f in files)
    p["deploy"] = {"at": _now(), "from": main_now, "to": head, "api_restarted": _needs_api_restart(files) or deps}
    # main has moved: record it now, before anything below can fail, so the round reads deployed with the right undo
    # range even if a later step breaks (round #5, 2026-11-16: a failed sync left it "ready", and a second tap recorded
    # an empty range)
    _save(conn, job_id, p, status=STATUS_DONE, finished_at=_now())
    log(f"  round #{job_id}: deployed {main_now[:7]}..{head[:7]}")
    tell(conn, job_id, p, "deployed", float(job["cost_usd"] or 0), log=log)  # a chat or a Board ticket can say it is live
    problems = _after(p["deploy"], [("deps_synced", (SYNC or _sync)) if deps else None,
                                    ("cleanup", lambda: _cleanup(tree, branch)), ("rebuild", REBUILD or _rebuild)])
    if problems:
        _save(conn, job_id, p)
    if p["deploy"]["api_restarted"]:
        (RESTART_API or _restart_api)()
    return {"job_id": job_id, "status": STATUS_DONE, **p["deploy"]}


def _after(rec: dict, steps: list) -> list[str]:
    """The steps after main has moved: each runs even if one before it fails, and a failure is written into the round's
    record (rec["problems"]) instead of raised, since the deploy or undo itself has already happened."""
    problems = []
    for step in steps:
        if not step:
            continue
        name, fn = step
        try:
            out = fn()
            if name == "deps_synced":
                rec[name] = bool(out)
                if not out:
                    problems.append("the packages did not sync; run `uv sync --frozen` in the repo")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{name} failed: {type(e).__name__}: {str(e)[:160]}")
    if problems:
        rec["problems"] = problems
    return problems


def discard(conn: sqlite3.Connection, job_id: int, log=print) -> dict:
    job = _job(conn, job_id)
    if job["status"] not in (STATUS_READY, STATUS_FAILED, "queued", "running"):
        raise RoundError(f"round #{job_id} is {job['status']}; nothing to discard")
    p = payload(job)
    _cleanup(Path(p.get("tree") or workdir(job) / "tree"), p.get("branch") or branch_name(job_id))
    p["discarded_at"] = _now()
    _save(conn, job_id, p, status=STATUS_DISCARDED, finished_at=_now())
    log(f"  round #{job_id}: discarded")
    return {"job_id": job_id, "status": STATUS_DISCARDED}


def undo(conn: sqlite3.Connection, job_id: int, log=print) -> dict:
    """Revert a deployed round's commits on main (new commits; history stays), rebuild, restart the API if needed."""
    job = _job(conn, job_id)
    p = payload(job)
    d = p.get("deploy")
    if job["status"] != STATUS_DONE or not d:
        raise RoundError(f"round #{job_id} was not deployed")
    if not d.get("from") or d.get("from") == d.get("to"):
        raise RoundError(f"round #{job_id} has no commits recorded to undo; undo it from a terminal")
    touched = set(_git(["diff", "--name-only", d["from"], d["to"]], ROOT, check=False).splitlines())
    dirty = _dirty()
    clash = [f for f in dirty if f in touched]  # other sessions' edits elsewhere in the live tree do not block an undo
    if clash:
        raise RoundError(f"the live tree has uncommitted edits to {', '.join(clash[:3])}; commit or stash them first")
    r = subprocess.run(["git", "revert", "--no-edit", f"{d['from']}..{d['to']}"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        subprocess.run(["git", "revert", "--abort"], cwd=ROOT, capture_output=True)
        raise RoundError("revert does not apply cleanly; undo it from a terminal")
    p["undo"] = {"at": _now(), "head": _git(["rev-parse", "main"], ROOT)}
    deps = any(f in DEP_FILES for f in p.get("files") or [])
    _save(conn, job_id, p, status=STATUS_UNDONE)  # main has moved back: record it before anything below can fail
    log(f"  round #{job_id}: undone")
    if _after(p["undo"], [("deps_synced", (SYNC or _sync)) if deps else None, ("rebuild", REBUILD or _rebuild)]):
        _save(conn, job_id, p)
    if _needs_api_restart(p.get("files") or []) or deps:
        (RESTART_API or _restart_api)()
    return {"job_id": job_id, "status": STATUS_UNDONE, **p["undo"]}


def tell(conn: sqlite3.Connection, jid: int, p: dict, status: str, cost: float = 0.0, error: str = "", log=print) -> None:
    """Send round.update (core/signals.py) and deliver it at once, so a chat that filed one of the round's requests can
    say that it started, finished and what it cost. Never stops the round."""
    try:
        from core import signals

        ids = [int(i) for i in (p.get("batch") or {}).get("inbox_ids") or []]
        reqs = []
        for i in ids[:50]:
            r = conn.execute("SELECT attachments FROM inbox WHERE id = ?", (i,)).fetchone()
            try:
                att = json.loads(r["attachments"] or "[]") if r else []
            except json.JSONDecodeError:
                att = []
            src = next((str(a.get("source") or "") for a in att if isinstance(a, dict) and a.get("type") == "build_request"), "")
            reqs.append({"id": i, "source": src[:40]})
        login = getattr(settings().construction, "builder_auth", "login") == "login"
        signals.send(conn, "round.update", {"job_id": jid, "status": status, "cost_usd": round(float(cost or 0), 4),
                                            "cost_label": cost_label(cost, login), "error": (error or "")[:300], "requests": reqs},
                     sender="construction", origin="house", record="jobs", key=f"round-{jid}-{status}")
        signals.deliver(conn, kinds=["round.update"], log=log)
    except Exception as e:  # noqa: BLE001
        log(f"  round #{jid}: round.update not sent: {type(e).__name__}: {e}")


def cost_label(cost: float | None, login: bool) -> str:
    """Under builder_auth=login the figure is Claude Code's list-price estimate charged to the subscription, not a bill."""
    if not cost:
        return ""
    return f"~${cost:.2f} at API prices, on your Claude login" if login else f"${cost:.2f}"


def _summary_fields(text: str) -> dict:
    """The builder's closing prose is the summary. A round that stopped before writing one left a fragment of Claude
    Code's JSON log instead (round #3): that goes to `log`, shown folded, and the summary stays empty."""
    t = (text or "").strip()
    raw = t.startswith(("{", "[", '"')) or '"tool_name"' in t or '"tool_use_id"' in t or t.count('":') > 5
    return {"summary": "" if raw else t, "log": t if raw else ""}


def rounds(conn: sqlite3.Connection, limit: int = 8) -> list[dict]:
    """Recent rounds for the app: status, summary, diffstat, cost, what happened to them."""
    out = []
    login = getattr(settings().construction, "builder_auth", "login") == "login"
    for r in conn.execute("SELECT * FROM jobs WHERE kind = 'repo-change' ORDER BY id DESC LIMIT ?", (limit,)):
        p = payload(r)
        b = p.get("batch") or {}
        ids = [int(i) for i in b.get("inbox_ids") or []]
        done = r["status"] in ("done", "discarded", "undone", "failed")  # its requests may go back to the queue
        reqs = [{"id": q["id"], "text": q["text"][:240], "waiting": q["handled_at"] is None,
                 "can_requeue": done and q["handled_at"] is not None and not p.get("restarted_as")}
                for q in conn.execute(f"SELECT id, text, handled_at FROM inbox WHERE id IN ({','.join('?' * len(ids))}) ORDER BY id", ids)] if ids else []
        seed = p.get("seeded") or {}
        commits = _git(["log", "--format=%h %s", f"{p['base']}..{p['branch']}"], ROOT, check=False).splitlines() \
            if r["status"] == STATUS_FAILED and p.get("branch") and p.get("base") and not p.get("restarted_as") else []
        out.append({"id": r["id"], "status": r["status"], "created_at": r["created_at"], "started_at": r["started_at"],
                    "requests": reqs, "n_feedback": len(b.get("feedback_ids") or []) + len(b.get("note_ids") or []),
                    "restart_of": b.get("restart_of"), "restarted_as": p.get("restarted_as"), "seeded": seed or None,
                    "commits": commits[:10], "turns": p.get("turns") or 0,
                    "can_restart": r["status"] == STATUS_FAILED and not p.get("restarted_as"),
                    "finished_at": r["finished_at"], "cost_usd": r["cost_usd"], "cost_label": cost_label(r["cost_usd"], login),
                    "error": r["error"],
                    **_summary_fields(p.get("summary", "")), "diffstat": p.get("diffstat", ""), "files": p.get("files", []),
                    "note": p.get("note"), "verify": p.get("verify"), "deploy": p.get("deploy"), "undo": p.get("undo"),
                    "batch": p.get("batch", {}), "can_deploy": r["status"] == STATUS_READY,
                    "can_discard": r["status"] in (STATUS_READY, STATUS_FAILED, "queued") and not p.get("restarted_as"),
                    "can_undo": r["status"] == STATUS_DONE and bool(p.get("deploy"))})
    return out


def diff_text(conn: sqlite3.Connection, job_id: int) -> str:
    job = _job(conn, job_id)
    f = workdir(job) / "diff.patch"
    return f.read_text(encoding="utf-8") if f.exists() else ""
