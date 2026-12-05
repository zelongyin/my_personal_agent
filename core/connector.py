"""The frame's connector read: one headless Claude Code run that may call only the named read tools of the owner's
claude.ai connectors, and hands back what those tools returned.

The house keeps no Google or Slack keys: the owner's claude.ai connectors hold the sign-in (owner, 2026-12-04). The
run happens in the connector folder (`~/life`, or `connectors: {folder: …}` in settings), whose Claude Code settings
refuse reads of the house, so the model that reaches outside never sees the owner's data. Its question is built by
code from a piece's own config. It holds ToolSearch and the tools the piece names, which code checks are reads; no
other tool exists in the run. Code takes each payload from the tool's own result, inline or from the file Claude Code
saves a large result to, never from the model's answer, which only says it is done. The run's session files are
removed afterwards. Tokens and dollars come back for the caller's row in `runs`: they are spent on the Claude login,
not the API key. Design: wiki/notes/connector-reads.md."""
from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import signal
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from core.config import settings

TOOL = re.compile(r"^mcp__claude_ai_[A-Za-z0-9_]+__([A-Za-z0-9_]+)$")
READ_VERBS = {"read", "get", "search", "list", "fetch", "find", "query", "lookup", "view", "show", "describe",
              "retrieve", "metadata"}
WRITE_VERBS = {"send", "create", "update", "delete", "remove", "draft", "post", "reply", "modify", "move", "trash",
               "share", "upload", "write", "add", "set", "copy", "rename", "comment", "edit", "insert", "append",
               "replace", "batch", "export", "import", "publish", "archive", "label", "mark", "invite", "schedule",
               "cancel", "run", "execute", "permissions", "authenticate", "download"}
SAVED = re.compile(r"saved to (/\S+?\.(?:txt|json))\b")
MIN_FREE_MB = 300  # each run holds about 200 MB; below this the run is skipped, not risked (2026-12-04 outage)
PAYLOAD_LIMIT = 20_000_000  # characters


class ConnectorError(RuntimeError):
    pass


@dataclass
class Read:
    """One run's outcome: what each reading tool returned, plus the run's cost."""
    payloads: list[dict] = field(default_factory=list)   # {tool, input, text}, in call order
    calls: list[str] = field(default_factory=list)       # every tool the model called, by short name
    answer: str = ""
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    denied: list[str] = field(default_factory=list)


def folder() -> Path:
    try:
        f = settings().connectors.folder
    except AttributeError:
        f = None
    return Path(f or Path.home() / "life").expanduser().resolve()


def project_dir(where: Path) -> Path:
    """Where Claude Code keeps a folder's sessions: its path with every / and . turned into -."""
    return Path.home() / ".claude" / "projects" / re.sub(r"[/.]", "-", str(where))


def run_env() -> dict[str, str]:
    """The run's whole environment: none of the house's secrets from `.env`, so the run signs in with the owner's
    Claude login, where the connectors live, and holds no key of the house's. PATH finds `claude` under a timer."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TZ") if k in os.environ}
    env.setdefault("HOME", str(Path.home()))
    env["PATH"] = os.pathsep.join([str(Path(env["HOME"]) / ".local" / "bin"), "/usr/local/bin", "/usr/bin", "/bin"])
    env["MCP_CONNECTION_NONBLOCKING"] = "0"  # wait for the connectors at startup
    return env


def is_read(tool: str) -> bool:
    m = TOOL.match(tool)
    if not m:
        return False
    words = {w.lower() for w in re.split(r"_+", m.group(1)) if w}
    return bool(words & READ_VERBS) and not words & WRITE_VERBS


def free_mb() -> int:
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def _die_with_parent() -> None:
    ctypes.CDLL("libc.so.6").prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG: the run never outlives its caller


def _text(block: dict) -> str:
    c = block.get("content")
    if isinstance(c, str):
        return c
    return "\n".join(b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")


def session_id(lines: list[str]) -> str:
    for line in lines:
        try:
            sid = json.loads(line).get("session_id")
        except (ValueError, AttributeError):
            continue
        if sid:
            return str(sid)
    return ""


def parse(lines: list[str], tools: list[str], sessions: Path) -> Read:
    """A run's stream-json lines as a Read. A payload saved to a file is read from that file, and only from inside
    the folder's own session directory."""
    out, calls = Read(), {}
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("type") == "result":
            u = e.get("usage") or {}
            out.answer = str(e.get("result") or "")[:2000]
            out.cost_usd = float(e.get("total_cost_usd") or 0.0)
            out.tokens_in = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                              "cache_creation_input_tokens"))
            out.tokens_out = int(u.get("output_tokens") or 0)
            out.denied = sorted({str(d.get("tool_name", "?")) for d in e.get("permission_denials") or []})
        msg = e.get("message")
        for b in (msg.get("content") or []) if isinstance(msg, dict) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                calls[b.get("id")] = (str(b.get("name", "")), b.get("input") or {})
                out.calls.append(str(b.get("name", "")).split("__")[-1])
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls and not b.get("is_error"):
                name, given = calls[b["tool_use_id"]]
                if name not in tools:
                    continue
                text = _text(b)
                m = SAVED.search(text)
                if m:
                    p = Path(m.group(1)).resolve()
                    if not p.is_relative_to(sessions.resolve()) or not p.is_file():
                        raise ConnectorError(f"{name.split('__')[-1]} saved its result outside the run's own folder")
                    text = p.read_text(encoding="utf-8", errors="replace")
                if len(text) > PAYLOAD_LIMIT:
                    raise ConnectorError(f"{name.split('__')[-1]} returned {len(text)} characters, over the limit")
                out.payloads.append({"tool": name, "input": given, "text": text})
    return out


def _forget(sessions: Path, sid: str) -> None:
    if not re.fullmatch(r"[0-9a-f-]{8,64}", sid):
        return
    for p in (sessions / f"{sid}.jsonl", sessions / sid):
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()


def read(question: str, tools: list[str], *, model: str = "haiku", budget_usd: float = 0.25, max_turns: int = 6,
         timeout: int = 400, runner=subprocess.run) -> Read:
    """Run `question` in the connector folder with only `tools`, every one of which must be a read."""
    bad = [t for t in tools if not is_read(t)]
    if bad or not tools:
        raise ConnectorError(f"not a read tool: {', '.join(bad) or 'none named'}")
    if len(question) > 2000:
        raise ConnectorError("the question is too long")
    where = folder()
    if not (where / ".claude" / "settings.json").is_file():
        raise ConnectorError(f"{where} has no Claude Code settings of its own, so it is not a connector folder")
    if free_mb() < MIN_FREE_MB:
        raise ConnectorError(f"skipped: {free_mb()} MB of memory available")
    env = run_env()
    claude = shutil.which("claude", path=env["PATH"])
    if not claude:
        raise ConnectorError("claude is not installed where the house looks")
    cmd = [claude, "-p", question, "--output-format", "stream-json", "--verbose", "--permission-mode", "default",
           "--model", model, "--max-budget-usd", f"{budget_usd:.2f}", "--max-turns", str(max_turns),
           "--tools", "ToolSearch", "--allowedTools", "ToolSearch", *tools]
    sessions = project_dir(where)
    sid = ""
    try:
        try:
            done = runner(cmd, cwd=where, env=env, capture_output=True, text=True, timeout=timeout,
                          preexec_fn=_die_with_parent)
        except subprocess.TimeoutExpired as e:
            raise ConnectorError(f"the run took over {timeout} s") from e
        lines = done.stdout.splitlines()
        sid = session_id(lines)
        out = parse(lines, tools, sessions)
        if not out.answer and not out.payloads:
            raise ConnectorError((done.stderr or "the run returned nothing").strip()[-300:])
        return out
    finally:
        _forget(sessions, sid)
