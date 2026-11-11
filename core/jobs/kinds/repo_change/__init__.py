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

def prompt_for(brief: str, job_id: int) -> str:
    return (f"{brief}\n\n---\n\nYou are building construction round #{job_id} for this house, in a git worktree on branch "
            f"build/{job_id} (the current directory). Work only here. Read CLAUDE.md first and keep its hard rules. Do not "
            f"touch {', '.join(OFF_LIMITS)}, .env, or anything under data/. For each request decide the smallest good change, "
            "implement it with tests where the repo has them, run `make test && make lint`, and commit your own files by "
            "path with a conventional-commit message. If a request is unclear or unwise, leave it and say why. Finish with "
            "a plain-prose summary for the owner, at most ten lines: what changed, what you skipped and why, anything to look "
            "at after deploy. The summary is the last thing you print.")


def _claude_builder(tree: Path, prompt: str, budget_usd: float, timeout_s: int) -> dict:
    """Run Claude Code non-interactively in the worktree. Returns {ok, text, cost_usd, turns, error}."""
    c = settings().construction
    env = dict(os.environ)
    if getattr(c, "builder_auth", "login") == "login":
        env.pop("ANTHROPIC_API_KEY", None)  # the Claude Code login, as for Remote Control; the Console key stays with the pipeline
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
    text = str(out.get("result") or r.stdout[-4000:])
    ok = r.returncode == 0 and not out.get("is_error")
    err = None if ok else (str(out.get("result") or r.stderr or "builder failed")[:400])
    return {"ok": ok, "text": text, "cost_usd": float(out.get("total_cost_usd") or 0.0), "turns": int(out.get("num_turns") or 0), "error": err}


def _verify(tree: Path) -> tuple[bool, str]:
    """`make test && make lint` in the worktree, reusing the main environment so the first run is not a 5-minute sync."""
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(ROOT / ".venv"))
    for target in ("test", "lint"):
        r = subprocess.run(["make", target], cwd=tree, env=env, capture_output=True, text=True, timeout=900)
        if r.returncode:
            return False, f"make {target} failed:\n" + (r.stdout + r.stderr)[-1500:]
    return True, "make test && make lint: ok"


def _rebuild() -> None:
    subprocess.run([sys.executable, "-m", "core.web.build"], cwd=ROOT, capture_output=True, text=True, timeout=600, check=False)


def _restart_api() -> None:
    """The API runs under systemd with Restart=on-failure: leaving with a non-zero code brings the new code up."""
    import threading

    threading.Timer(0.8, lambda: os._exit(3)).start()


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
    _save(conn, jid, p)
    # one turn in this repo costs ~$0.25 of context; a round needs dozens. Under builder_auth=login this is a nominal figure.
    budget = float(getattr(s.construction, "round_cap_usd", 0) or s.budgets.job_cost_cap_usd)
    timeout_s = int(job["budget_seconds"] or s.budgets.job_default_budget_seconds)
    log(f"  round #{jid}: building on {branch} (cap ${budget:.2f}, {timeout_s}s)")
    b = (BUILDER or _claude_builder)(tree, prompt_for(brief_path.read_text(encoding="utf-8"), jid), budget, timeout_s)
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


def deploy(conn: sqlite3.Connection, job_id: int, log=print) -> dict:
    """Fast-forward main to the round's branch in the live tree, rebuild the site, restart the API if its code changed."""
    job = _job(conn, job_id)
    if job["status"] != STATUS_READY:
        raise RoundError(f"round #{job_id} is {job['status']}, not awaiting approval")
    p = payload(job)
    branch, tree, files = p.get("branch") or branch_name(job_id), Path(p.get("tree") or workdir(job) / "tree"), p.get("files") or []
    dirty = [ln[3:] for ln in _git(["status", "--porcelain"], ROOT).splitlines()]
    clash = [f for f in dirty if f in files]
    if clash:
        raise RoundError(f"the live tree has uncommitted edits to {', '.join(clash[:3])}; commit or stash them first")
    main_now = _git(["rev-parse", "main"], ROOT)
    if main_now != p.get("base") and tree.exists():  # main moved since the build: replay the round on top of it
        r = subprocess.run(["git", "rebase", "main"], cwd=tree, capture_output=True, text=True)
        if r.returncode:
            subprocess.run(["git", "rebase", "--abort"], cwd=tree, capture_output=True)
            raise RoundError("main moved and the round does not rebase cleanly; resolve it from a terminal (git rebase main in " + str(tree) + ")")
    r = subprocess.run(["git", "merge", "--ff-only", branch], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RoundError("fast-forward failed: " + (r.stderr or r.stdout).strip()[:300])
    head = _git(["rev-parse", "main"], ROOT)
    p["deploy"] = {"at": _now(), "from": main_now, "to": head, "api_restarted": _needs_api_restart(files)}
    _save(conn, job_id, p, status=STATUS_DONE, finished_at=_now())
    _cleanup(tree, branch)
    log(f"  round #{job_id}: deployed {main_now[:7]}..{head[:7]}")
    (REBUILD or _rebuild)()
    if p["deploy"]["api_restarted"]:
        (RESTART_API or _restart_api)()
    return {"job_id": job_id, "status": STATUS_DONE, **p["deploy"]}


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
    if _git(["status", "--porcelain"], ROOT):
        raise RoundError("the live tree has uncommitted changes; commit or stash them first")
    r = subprocess.run(["git", "revert", "--no-edit", f"{d['from']}..{d['to']}"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        subprocess.run(["git", "revert", "--abort"], cwd=ROOT, capture_output=True)
        raise RoundError("revert does not apply cleanly; undo it from a terminal")
    p["undo"] = {"at": _now(), "head": _git(["rev-parse", "main"], ROOT)}
    _save(conn, job_id, p, status=STATUS_UNDONE)
    log(f"  round #{job_id}: undone")
    (REBUILD or _rebuild)()
    if _needs_api_restart(p.get("files") or []):
        (RESTART_API or _restart_api)()
    return {"job_id": job_id, "status": STATUS_UNDONE, **p["undo"]}


def cost_label(cost: float | None, login: bool) -> str:
    """Under builder_auth=login the figure is Claude Code's list-price estimate charged to the subscription, not a bill."""
    if not cost:
        return ""
    return f"~${cost:.2f} at API prices, on your Claude login" if login else f"${cost:.2f}"


def rounds(conn: sqlite3.Connection, limit: int = 8) -> list[dict]:
    """Recent rounds for the app: status, summary, diffstat, cost, what happened to them."""
    out = []
    login = getattr(settings().construction, "builder_auth", "login") == "login"
    for r in conn.execute("SELECT * FROM jobs WHERE kind = 'repo-change' ORDER BY id DESC LIMIT ?", (limit,)):
        p = payload(r)
        out.append({"id": r["id"], "status": r["status"], "created_at": r["created_at"], "started_at": r["started_at"],
                    "finished_at": r["finished_at"], "cost_usd": r["cost_usd"], "cost_label": cost_label(r["cost_usd"], login),
                    "error": r["error"],
                    "summary": p.get("summary", ""), "diffstat": p.get("diffstat", ""), "files": p.get("files", []),
                    "note": p.get("note"), "verify": p.get("verify"), "deploy": p.get("deploy"), "undo": p.get("undo"),
                    "batch": p.get("batch", {}), "can_deploy": r["status"] == STATUS_READY,
                    "can_discard": r["status"] in (STATUS_READY, STATUS_FAILED, "queued"),
                    "can_undo": r["status"] == STATUS_DONE and bool(p.get("deploy"))})
    return out


def diff_text(conn: sqlite3.Connection, job_id: int) -> str:
    job = _job(conn, job_id)
    f = workdir(job) / "diff.patch"
    return f.read_text(encoding="utf-8") if f.exists() else ""
