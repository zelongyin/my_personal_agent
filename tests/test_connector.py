"""The frame's connector read (core/connector.py), with a fake headless run: no model, no connector, no network."""
from __future__ import annotations

import json
import subprocess

import pytest

import core.connector as c

READ_DOC = "mcp__claude_ai_Google_Docs__read_doc"
SEARCH = "mcp__claude_ai_Google_Drive__search_files"
SID = "0b7c6a52-1d2e-4f00-9a1b-3c4d5e6f7a8b"


@pytest.fixture
def where(tmp_path, monkeypatch):
    life = tmp_path / "life"
    (life / ".claude").mkdir(parents=True)
    (life / ".claude" / "settings.json").write_text("{}")
    sessions = tmp_path / "projects" / "-life"
    (sessions / SID / "tool-results").mkdir(parents=True)
    (sessions / f"{SID}.jsonl").write_text("{}\n")
    monkeypatch.setattr(c, "folder", lambda: life)
    monkeypatch.setattr(c, "project_dir", lambda w: sessions)
    monkeypatch.setattr(c, "free_mb", lambda: 2000)
    monkeypatch.setattr(c.shutil, "which", lambda name, path=None: "/usr/bin/claude")  # no real claude needed
    return life, sessions


def stream(*events: dict) -> str:
    return "\n".join(json.dumps({"session_id": SID, **e}) for e in events) + "\n"


def use(i: str, name: str, **given) -> dict:
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": i, "name": name, "input": given}]}}


def result(i: str, text: str, error: bool = False) -> dict:
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i, "is_error": error,
                                                     "content": [{"type": "text", "text": text}]}]}}


DONE = {"type": "result", "result": "done", "total_cost_usd": 0.004,
        "usage": {"input_tokens": 10, "cache_read_input_tokens": 50_000, "output_tokens": 20}}


def runner(out: str, seen: list | None = None):
    def run(cmd, **kw):
        if seen is not None:
            seen.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
    return run


def test_only_read_tools_may_be_named(where):
    for bad in (["mcp__claude_ai_Google_Docs__update_doc"], ["mcp__claude_ai_Google_Drive__share_file"],
                ["mcp__claude_ai_Google_Drive__download_file_content"], ["Bash"], []):
        with pytest.raises(c.ConnectorError):
            c.read("q", bad, runner=runner(stream(DONE)))


def test_the_run_holds_only_toolsearch_and_the_named_tools(where, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-house-key")
    monkeypatch.setattr(c.shutil, "which", lambda name, path=None: "/home/u/.local/bin/claude")
    seen = []
    c.read("q", [READ_DOC], runner=runner(stream(DONE), seen))
    cmd, kw = seen[0]
    assert cmd[0] == "/home/u/.local/bin/claude"
    assert "ANTHROPIC_API_KEY" not in kw["env"] and ".local/bin" in kw["env"]["PATH"]
    assert cmd[cmd.index("--tools") + 1] == "ToolSearch"
    assert cmd[cmd.index("--allowedTools") + 1:] == ["ToolSearch", READ_DOC]
    assert kw["cwd"] == where[0] and kw["env"]["MCP_CONNECTION_NONBLOCKING"] == "0"


def test_an_inline_payload_comes_from_the_tool_result_not_the_answer(where):
    out = c.read("q", [SEARCH, READ_DOC], runner=runner(stream(
        use("a", SEARCH, query="x"), result("a", '{"files": []}'),
        use("b", READ_DOC, documentId="d1"), result("b", '{"title": "T"}'),
        use("c", READ_DOC, documentId="d2"), result("c", "boom", error=True), DONE)))
    assert [p["text"] for p in out.payloads] == ['{"files": []}', '{"title": "T"}']
    assert out.payloads[1]["input"] == {"documentId": "d1"}
    assert out.calls == ["search_files", "read_doc", "read_doc"]
    assert (out.cost_usd, out.tokens_in, out.tokens_out) == (0.004, 50_010, 20)


def test_a_saved_payload_is_read_from_the_runs_own_folder_then_removed(where):
    life, sessions = where
    saved = sessions / SID / "tool-results" / "r1.txt"
    saved.write_text('{"title": "Big"}')
    note = f"Error: result (502,978 characters) exceeds maximum allowed tokens. Output has been saved to {saved}.\nFormat: JSON"
    out = c.read("q", [READ_DOC], runner=runner(stream(use("b", READ_DOC, documentId="d1"), result("b", note), DONE)))
    assert out.payloads[0]["text"] == '{"title": "Big"}'
    assert not (sessions / SID).exists() and not (sessions / f"{SID}.jsonl").exists()


def test_a_payload_saved_elsewhere_is_refused(where, tmp_path):
    stray = tmp_path / "elsewhere.txt"
    stray.write_text("secret")
    note = f"Output has been saved to {stray}."
    with pytest.raises(c.ConnectorError):
        c.read("q", [READ_DOC], runner=runner(stream(use("b", READ_DOC), result("b", note), DONE)))
    assert not (where[1] / SID).exists()   # the session files go even when the run is refused


def test_a_tool_the_piece_did_not_name_gives_no_payload(where):
    out = c.read("q", [READ_DOC], runner=runner(stream(use("a", SEARCH), result("a", "files"), DONE)))
    assert out.payloads == []


def test_low_memory_and_a_folder_without_its_own_settings_are_refused(where, monkeypatch):
    monkeypatch.setattr(c, "free_mb", lambda: 100)
    with pytest.raises(c.ConnectorError, match="memory"):
        c.read("q", [READ_DOC], runner=runner(stream(DONE)))
    monkeypatch.setattr(c, "free_mb", lambda: 2000)
    (where[0] / ".claude" / "settings.json").unlink()
    with pytest.raises(c.ConnectorError, match="settings"):
        c.read("q", [READ_DOC], runner=runner(stream(DONE)))


def test_a_timeout_is_an_error(where):
    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    with pytest.raises(c.ConnectorError, match="took over"):
        c.read("q", [READ_DOC], runner=slow)
