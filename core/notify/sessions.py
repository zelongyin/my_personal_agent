"""Tell a team role's Claude Code session something now (the owner replied on its Board item). Two layers:

1. Always: append to agent/team/<role>/inbox.md, the role's durable inbox; sessions read it at task start and clear it.
2. When possible: deliver live to the running session over its inbox socket. Claude Code binds one per session
   (documented for scripts: code.claude.com/docs/en/cross-session-messaging, "The session's inbox socket"); the role's
   session is found by name (`claude agents --json`, names in agent/team/roles.yaml: sessions). A configured command
   (settings.yaml team: notify_cmd) can replace the socket. Errors never fail the caller."""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import shlex
import socket
import subprocess
from pathlib import Path

import yaml

from core.config import ROOT, settings

TEAM = ROOT / "agent" / "team"
ROLES_FILE = TEAM / "roles.yaml"
ROLES = ("backend", "frontend", "wiki", "construction", "resource", "architect")
SENDER = "pa (the house API)"
LIVE = True  # tests set this False so nothing reaches a running session


def inbox_file(role: str):
    return TEAM / role / "inbox.md"


def notify_role(role: str, text: str, *, source: str = "board", when: dt.datetime | None = None) -> dict:
    """Queue `text` for `role` (file) and try the live channel. Returns {role, filed, delivered}."""
    role = role if role in ROLES else "backend"
    when = when or dt.datetime.now().astimezone()
    line = f"- {when.strftime('%Y-%m-%d %H:%M')} [{source}] {' '.join(text.split())}\n"
    f = inbox_file(role)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f.with_suffix(".lock"), "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        if not f.exists():
            f.write_text("# Inbox\n\nMessages for this role, newest last. Read at task start, act, then delete the lines you handled.\n\n", encoding="utf-8")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(line)
    delivered = False
    cmd = live_command()
    if cmd:
        try:
            r = subprocess.run([*shlex.split(cmd), role, text], capture_output=True, text=True, timeout=20)
            delivered = r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            delivered = False
    elif LIVE:
        sock = find_socket(role)
        delivered = bool(sock) and post(sock, text)
    return {"role": role, "filed": True, "delivered": delivered}


def session_names() -> dict[str, str]:
    try:
        return dict((yaml.safe_load(ROLES_FILE.read_text(encoding="utf-8")) or {}).get("sessions") or {})
    except (OSError, yaml.YAMLError):
        return {}


def local_sessions() -> list[dict]:
    """`claude agents --json`: the live sessions on this machine (pid, name, status)."""
    try:
        r = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=15)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def socket_dirs() -> list[Path]:
    own = os.environ.get("CLAUDE_CODE_MESSAGING_SOCKET")
    dirs = [Path(own).parent] if own else []
    uid = os.getuid()
    return dirs + [Path(f"/run/user/{uid}/cc-socks"), Path(f"/tmp/cc-socks-{uid}")]


# A session belongs to a role when roles.yaml names it there, or else when its name reads like the role
# (owner, 2026-11-14: a refreshed session such as "261114 back end 2" should be found without editing the file).
ROLE_WORDS = {"backend": r"back[ -]?end", "frontend": r"front[ -]?end", "wiki": r"wiki", "construction": r"feedback|construction",
              "resource": r"game|resource", "architect": r"architect"}


def retired() -> set[str]:
    """roles.yaml → retired: session names that still run but must not get the role's messages."""
    try:
        r = (yaml.safe_load(ROLES_FILE.read_text(encoding="utf-8")) or {}).get("retired") or []
    except (OSError, yaml.YAMLError):
        return set()
    return {str(n).strip() for n in (r if isinstance(r, list) else [r]) if str(n).strip()}


def role_of(name: str, names: dict | None = None) -> str:
    """The role a live session's name belongs to: an exact roles.yaml name first, then the role's words."""
    import re

    names = session_names() if names is None else names
    for role, ns in names.items():
        ns = ns if isinstance(ns, list) else [ns]
        if name in {str(n).strip() for n in ns}:
            return role
    hits = [r for r, w in ROLE_WORDS.items() if re.search(w, name, re.I)]
    return hits[0] if len(hits) == 1 else ""


def find_socket(role: str) -> str:
    """The inbox socket of the live session for `role`, or "" when none is live. Of the live sessions that belong to the
    role (role_of) and are not retired, the newest started wins, so a refreshed session takes over from the old one."""
    names, gone = session_names(), retired()
    live = [a for a in local_sessions() if str(a.get("name", "")).strip() and str(a.get("name", "")).strip() not in gone
            and role_of(str(a.get("name", "")).strip(), names) == role]
    for a in sorted(live, key=lambda a: a.get("startedAt") or 0, reverse=True):
        for d in socket_dirs():
            p = d / f"{a['pid']}.sock"
            if p.exists():
                return str(p)
    return ""


def payload(text: str) -> dict:
    """One message line for the inbox socket, in the shape Claude Code's own help shows for scripts:
    {"type":"user","message":{"role":"user","content":"..."}}. The content names the house as the sender, since a raw
    post carries no session name."""
    return {"type": "user", "message": {"role": "user", "content": f"[{SENDER}] {text}"}}


def post(sock_path: str, text: str, timeout: float = 5.0) -> bool:
    """Post one message line to a session's inbox socket. True when the line was written."""
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(sock_path)
        token = os.environ.get("CLAUDE_CODE_MESSAGING_TOKEN")
        if token and sock_path == os.environ.get("CLAUDE_CODE_MESSAGING_SOCKET"):  # posting back to our own session
            s.sendall((json.dumps({"type": "auth", "token": token}) + "\n").encode("utf-8"))
        s.sendall((json.dumps(payload(text), ensure_ascii=False) + "\n").encode("utf-8"))
        s.close()
        return True
    except OSError:
        return False


def live_command() -> str:
    """settings.yaml → team: notify_cmd, a command run as `<cmd> <role> <text>`; empty means file only."""
    team = (settings().model_dump().get("team") or {})
    return str(team.get("notify_cmd") or "") if isinstance(team, dict) else ""


def pending(role: str) -> list[str]:
    f = inbox_file(role)
    if not f.exists():
        return []
    return [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]
