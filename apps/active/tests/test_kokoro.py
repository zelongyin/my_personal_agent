"""The owl's Kokoro voice (apps/active/kokoro.py): one sentence at a time from the pa-voice service on this machine,
kept in a cache; the API says 503 when the service is not running, so the phone uses its own voice."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import kokoro
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(kokoro, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(kokoro, "PORT", 1)  # nothing listens there: the service is "down" unless a test says otherwise
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    return TestClient(api.app)


def test_requests_are_checked():
    assert kokoro.check({"text": "  Hello   owl ", "voice": "bf_emma", "speed": 3}) == ("Hello owl", "bf_emma", 1.4)
    for bad in ({"text": ""}, {"text": "hi", "voice": "xx_nobody"}):
        with pytest.raises(ValueError):
            kokoro.check(bad)
    assert kokoro.cached("a", "af_heart", 1.0) != kokoro.cached("a", "af_bella", 1.0)


def test_the_api_speaks_from_the_cache_and_says_when_the_voice_is_down(client):
    assert client.post("/api/active/speak", json={"text": "Hello"}).status_code == 403
    assert client.post("/api/active/speak", json={"text": "Hello"}, headers=OWNER).status_code == 503
    path = kokoro.cached("Hello", "af_heart", 1.0)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"ID3fake")
    r = client.post("/api/active/speak", json={"text": "Hello"}, headers=OWNER)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"ID3fake"
    assert client.post("/api/active/speak", json={"text": "Hello", "voice": "nope"}, headers=OWNER).status_code == 422
    j = client.get("/api/active/kokoro", headers=OWNER).json()
    assert j["on"] is False and j["voices"][0] == {"id": "af_heart", "label": "Heart"}
