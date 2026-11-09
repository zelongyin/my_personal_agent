import pytest
from fastapi.testclient import TestClient

import core.auth
from core import db
from core.web import api


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','rss','x','u','T','h')")
    c.execute("INSERT INTO runs(app, status, n_new) VALUES ('digest','ok',3)")
    c.commit()
    c.close()
    real_connect = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real_connect(path))
    monkeypatch.setattr(api, "settings", lambda: _S())
    monkeypatch.setattr(core.auth, "settings", lambda: _S())
    return TestClient(api.app)


class _S:
    owner_login = "owner@example.com"

    class budgets:
        job_default_budget_tokens = 1000
        job_default_budget_seconds = 60

    class web:
        api_port = 8081


OWNER = {"Tailscale-User-Login": "owner@example.com"}


def test_health_is_open(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["last_run"]["status"] == "ok"


def test_feedback_requires_owner_header(client):
    body = {"item_id": 1, "verdict": 1, "note": "good"}
    assert client.post("/api/feedback", json=body).status_code == 403
    assert client.post("/api/feedback", json=body, headers={"Tailscale-User-Login": "intruder@example.com"}).status_code == 403
    assert client.post("/api/feedback", json=body, headers=OWNER).status_code == 200
    assert client.post("/api/feedback", json={"item_id": 99, "verdict": 1}, headers=OWNER).status_code == 404
    assert client.post("/api/feedback", json={"item_id": 1, "verdict": 5}, headers=OWNER).status_code == 422


def test_jobs_and_inbox(client):
    r = client.post("/api/jobs", json={"kind": "explain-html", "item_id": 1}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    assert client.post("/api/jobs", json={"kind": "rm-rf"}, headers=OWNER).status_code == 422
    assert client.get("/api/jobs", headers=OWNER).json()[0]["kind"] == "explain-html"
    r = client.post("/api/inbox", json={"text": "add a room for HF papers"}, headers=OWNER)
    assert r.status_code == 200
    conv = client.get("/api/conversation", headers=OWNER).json()
    assert conv[0]["role"] == "owner" and conv[0]["text"].startswith("add a room")
    assert client.post("/api/inbox", json={"text": "x"}).status_code == 403


def test_prefix_stripped_by_tailscale_serve_is_accepted(client):
    assert client.get("/health").status_code == 200
    assert client.post("/feedback", json={"item_id": 1, "verdict": -1}, headers=OWNER).status_code == 200
