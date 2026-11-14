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
ROLES = ("backend", "frontend", "wiki", "construction", "games", "architect")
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


def find_socket(role: str) -> str:
    """The inbox socket of the session named for `role`, or "" when none is live.

    The role's `sessions:` names are tried in the order roles.yaml writes them, so the first live
    name there wins even when an older session of the same role is still running."""
    names = session_names().get(role, "")
    names = [str(n).strip() for n in (names if isinstance(names, list) else [names]) if str(n).strip()]
    if not names:
        return ""
    live = local_sessions()
    for name in names:
        for a in live:
            if str(a.get("name", "")).strip() != name:
                continue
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
