import datetime as dt
import json
import socket as so
import threading

from core.notify import sessions


def test_notify_role_files_in_the_role_inbox(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "TEAM", tmp_path)
    out = sessions.notify_role("wiki", "Owner replied on Board item “Check two details” (recipe-check): both verified", when=dt.datetime(2026, 11, 11, 23, 5))
    assert out == {"role": "wiki", "filed": True, "delivered": False}
    assert sessions.pending("wiki") == ["- 2026-11-11 23:05 [board] Owner replied on Board item “Check two details” (recipe-check): both verified"]
    assert (tmp_path / "wiki" / "inbox.md").read_text().startswith("# Inbox")
    sessions.notify_role("wiki", "second  line\nwith a break")
    assert len(sessions.pending("wiki")) == 2 and "second line with a break" in sessions.pending("wiki")[1]
    # an unknown role falls back to backend
    assert sessions.notify_role("nobody", "x")["role"] == "backend" and sessions.pending("backend")


def test_notify_role_runs_the_live_command_when_set(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "TEAM", tmp_path)
    log = tmp_path / "sent.txt"
    monkeypatch.setattr(sessions, "live_command", lambda: f"sh -c 'printf \"%s|%s\" \"$1\" \"$2\" > {log}' x")
    out = sessions.notify_role("frontend", "hello there")
    assert out["delivered"] and log.read_text() == "frontend|hello there"
    monkeypatch.setattr(sessions, "live_command", lambda: "false")
    assert not sessions.notify_role("frontend", "again")["delivered"]


def test_board_items_carry_a_role(tmp_path):
    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  title: T\n  text: Do it.\n  who: owner\n  role: wiki\n  since: '2026-11-11'\n- id: b\n  text: Other.\n  who: agent\n")
    items = {i["id"]: i for i in board.load(f)}
    assert items["a"]["role"] == "wiki" and items["b"]["role"] == ""
    it = board.reply("a", "done", path=f, today="2026-11-11")
    assert it["role"] == "wiki" and it["replies"][0]["text"] == "done"


def test_find_socket_by_role_name(tmp_path, monkeypatch):
    sock = tmp_path / "4242.sock"
    sock.touch()
    monkeypatch.setattr(sessions, "session_names", lambda: {"wiki": "261110 wiki manager", "frontend": ["long front end name", "pa-09"]})
    monkeypatch.setattr(sessions, "local_sessions", lambda: [{"pid": 4242, "name": "261110 wiki manager", "status": "idle"}, {"pid": 7, "name": "other"}, {"pid": 4242, "name": "pa-09"}])
    monkeypatch.setattr(sessions, "socket_dirs", lambda: [tmp_path])
    assert sessions.find_socket("wiki") == str(sock)
    assert sessions.find_socket("frontend") == str(sock)  # an alias matched
    assert sessions.find_socket("resource") == ""
    # a real socket: the line arrives as one JSON user message carrying the text
    srv = so.socket(so.AF_UNIX, so.SOCK_STREAM)
    srv.bind(str(tmp_path / "9.sock"))
    srv.listen(1)
    got: list[str] = []

    def accept():
        c, _ = srv.accept()
        got.append(c.makefile().readline())
        c.close()

    t = threading.Thread(target=accept)
    t.start()
    assert sessions.post(str(tmp_path / "9.sock"), "hello role")
    t.join(2)
    srv.close()
    msg = json.loads(got[0])
    assert msg["type"] == "user" and msg["message"]["role"] == "user" and msg["message"]["content"].endswith("hello role")


def test_the_newest_live_session_of_a_role_gets_its_messages(tmp_path, monkeypatch):
    for pid in (1, 2, 3, 4):
        (tmp_path / f"{pid}.sock").touch()
    monkeypatch.setattr(sessions, "socket_dirs", lambda: [tmp_path])
    monkeypatch.setattr(sessions, "session_names", lambda: {"backend": ["261109 back end"], "construction": "261110 feedback manager"})
    monkeypatch.setattr(sessions, "retired", lambda: set())
    live = [{"pid": 1, "name": "261109 back end", "startedAt": 100}, {"pid": 2, "name": "261114 back end 2", "startedAt": 200},
            {"pid": 3, "name": "261110 feedback manager", "startedAt": 300}, {"pid": 4, "name": "a game manager", "startedAt": 50}]
    monkeypatch.setattr(sessions, "local_sessions", lambda: live)
    assert sessions.find_socket("backend").endswith("2.sock")  # found by its name, newer than the listed one
    assert sessions.find_socket("construction").endswith("3.sock") and sessions.find_socket("resource").endswith("4.sock")
    monkeypatch.setattr(sessions, "retired", lambda: {"261114 back end 2"})
    assert sessions.find_socket("backend").endswith("1.sock")  # retired sessions are skipped
    assert sessions.role_of("261109 PA construction back end", {}) == ""  # two roles' words: not guessed
