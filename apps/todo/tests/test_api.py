"""The /api/todo routes against a tmp list file (never the owner's data/todo.md)."""
import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.calendar import build as cbuild
from apps.todo import build as tbuild
from apps.todo import todo
from core import db
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


class _S:
    owner_login = "owner@example.com"


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real_connect = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real_connect(path))
    monkeypatch.setattr(core.auth, "settings", lambda: _S())
    monkeypatch.setattr(todo, "FILE", tmp_path / "todo.md")
    monkeypatch.setattr(tbuild, "build", lambda *a, **k: [])
    monkeypatch.setattr(cbuild, "build", lambda *a, **k: [])
    return TestClient(api.app)


def test_todo_needs_the_owner(client):
    assert client.get("/api/todo").status_code in (401, 403)


def test_todo_roundtrip(client):
    assert client.get("/api/todo", headers=OWNER).json()["exists"] is False
    r = client.post("/api/todo", json={"action": "add", "text": "first thing @today"}, headers=OWNER).json()
    it = r["sections"][0]["items"][0]
    assert r["exists"] and it["title"] == "first thing" and it["today"] and r["now"][0]["line"] == it["line"]
    r = client.post("/api/todo", json={"action": "toggle", "line": it["line"], "expect": it["raw"], "done": True}, headers=OWNER).json()
    assert r["n_done"] == 1 and r["now"] == []
    stale = client.post("/api/todo", json={"action": "toggle", "line": it["line"], "expect": it["raw"], "done": False}, headers=OWNER)
    assert stale.status_code == 409 and stale.json()["n_done"] == 1
    assert client.post("/api/todo", json={"action": "edit", "expect": "x", "text": "y"}, headers=OWNER).status_code == 422
    assert client.post("/api/todo", json={"action": "add", "text": "bad", "due": "11/15"}, headers=OWNER).status_code == 422
    assert client.post("/api/todo", json={"action": "add", "text": "bad", "repeat": "fortnightly"}, headers=OWNER).status_code == 422
    r = client.post("/api/todo", json={"action": "add", "text": "Rent", "due": "2026-12-01", "time": "09:00", "repeat": "monthly", "flag": True}, headers=OWNER).json()
    rent = r["sections"][0]["items"][-1]
    assert (rent["title"], rent["due"], rent["time"], rent["repeat"], rent["flag"]) == ("Rent", "2026-12-01", "09:00", "monthly", True) and rent["created"]
    r = client.post("/api/todo", json={"action": "edit", "line": rent["line"], "expect": rent["raw"], "flag": False, "due": ""}, headers=OWNER).json()
    rent = r["sections"][0]["items"][-1]
    assert rent["due"] is None and not rent["flag"] and rent["repeat"] == "monthly"
    assert client.post("/api/todo", json={"action": "add", "text": "  "}, headers=OWNER).status_code == 422
    assert todo.path().read_text().startswith("- [x] first thing @2026-") and " (added " in todo.path().read_text()
