import base64
import json
from email.message import EmailMessage

import httpx

from core.notify import gmail_api


def test_send_refreshes_token_then_posts_raw(monkeypatch):
    monkeypatch.setattr(gmail_api, "secret", lambda k, required=False: {"GMAIL_CLIENT_ID": "id", "GMAIL_CLIENT_SECRET": "s",
                                                                          "GMAIL_REFRESH_TOKEN": "r"}[k])
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if req.url.host == "oauth2.googleapis.com":
            assert b"grant_type=refresh_token" in req.content
            return httpx.Response(200, json={"access_token": "AT"})
        assert req.headers["Authorization"] == "Bearer AT"
        raw = json.loads(req.content)["raw"]
        assert b"Subject: hi" in base64.urlsafe_b64decode(raw)
        return httpx.Response(200, json={"id": "m1"})

    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "hi", "a@b.c", "d@e.f"
    msg.set_content("body")
    assert gmail_api.send(msg, transport=httpx.MockTransport(handler)) == "m1"
    assert [c.url.host for c in calls] == ["oauth2.googleapis.com", "gmail.googleapis.com"]
    assert gmail_api.configured()
