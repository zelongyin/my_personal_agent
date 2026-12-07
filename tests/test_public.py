"""The public entrance (core/web/public.py, wiki/notes/public-portal.md): Cloudflare Access's signed pass on every
request, pages and reviewed reads, three kinds of writes from the portal's own origin, each stamped `via: public` and
kept on the Board. Keys are made here and the certs fetch is faked: no test calls Cloudflare."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient

from core import auth
from core.web import public

TEAM, AUD, EMAIL, ORIGIN = "pa-test", "aud-123", "owner@example.com", "https://agent.example.com"
OWNER_LOGIN = "owner@tailnet.example"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def jwks(key=KEY, kid="k1") -> dict:
    n = key.public_key().public_numbers()
    return {"keys": [{"kid": kid, "kty": "RSA", "alg": "RS256", "use": "sig",
                      "n": b64(n.n.to_bytes((n.n.bit_length() + 7) // 8, "big")), "e": b64(n.e.to_bytes(3, "big"))}]}


def claims(**kw) -> dict:
    now = int(time.time())
    return {"aud": [AUD], "email": EMAIL, "exp": now + 600, "iat": now, "nbf": now, "iss": f"https://{TEAM}.cloudflareaccess.com",
            "type": "app", "sub": "u1", **kw}


def token(body: dict | None = None, key=KEY, header: dict | None = None) -> str:
    h = b64(json.dumps(header or {"alg": "RS256", "kid": "k1", "typ": "JWT"}).encode())
    p = b64(json.dumps(claims() if body is None else body).encode())
    sig = key.sign(f"{h}.{p}".encode(), padding.PKCS1v15(), hashes.SHA256()) if key is not None else b""
    return f"{h}.{p}.{b64(sig)}"


@pytest.fixture
def house(tmp_path, monkeypatch):
    """The public entrance over the house's own API, with a database, a Board and a site of its own."""
    from apps.board import board
    from apps.briefing import chat as bchat
    from core import db
    from core.notify import sessions
    from core.web import api

    path = tmp_path / "p.sqlite"
    db.init(db.connect(path))
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    cfg = SimpleNamespace(team=TEAM, aud=AUD, owner_email=EMAIL, origin=ORIGIN, port=8090)
    fake = SimpleNamespace(owner_login=OWNER_LOGIN, public=cfg, doors=SimpleNamespace())
    monkeypatch.setattr(auth, "settings", lambda: fake)
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: backup-house\n  title: Backup\n  text: Pick where the backup goes.\n  who: owner\n  role: backend\n")
    monkeypatch.setattr(board, "FILE", f)
    told = []
    monkeypatch.setattr(sessions, "notify_role", lambda role, text, **k: told.append((role, text)) or {"inbox": True})
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<!doctype html><title>Home</title>")
    fetched = []
    keys = auth.AccessKeys(fetch=lambda team: fetched.append(team) or jwks())
    app = public.PublicEntrance(api_app=api.app, site_dir=site, keys=keys)
    return SimpleNamespace(client=TestClient(app), cfg=cfg, board=f, told=told, db=lambda: real(path), fetched=fetched, api=api)


def get(h, path, tok=None, **headers):
    return h.client.get(path, headers={**({"Cf-Access-Jwt-Assertion": tok} if tok else {}), **headers})


def post(h, path, body, tok=None, origin=ORIGIN, **headers):
    hd = {**({"Cf-Access-Jwt-Assertion": tok} if tok else {}), **({"Origin": origin} if origin else {}), **headers}
    return h.client.post(path, json=body, headers=hd)


def test_the_owners_pass_opens_pages_and_reads(house):
    r = get(house, "/", token())
    assert r.status_code == 200 and "<title>Home</title>" in r.text
    assert r.headers["x-pa-entrance"] == "public" and r.headers["cache-control"].startswith("private")
    assert r.headers["x-frame-options"] == "DENY"
    assert get(house, "/api/board", token()).json()["items"][0]["id"] == "backup-house"
    assert get(house, "/api/entrance", token()).json()["entrance"] == "public"
    assert get(house, "/api/me", token()).json() == {"login": OWNER_LOGIN}
    assert get(house, "/api/active", token(claims(email="Owner@Example.com"))).status_code == 200  # the address in any case


@pytest.mark.parametrize("why, tok", [
    ("no pass", None),
    ("not a token", "abc.def"),
    ("another key's signature", token(key=OTHER)),
    ("alg none", token(key=None, header={"alg": "none", "kid": "k1"})),
    ("wrong audience", token(claims(aud=["someone-else"]))),
    ("wrong issuer", token(claims(iss="https://evil.cloudflareaccess.com"))),
    ("expired", token(claims(exp=int(time.time()) - 3600))),
    ("not valid yet", token(claims(nbf=int(time.time()) + 3600))),
    ("someone else", token(claims(email="thief@example.com"))),
    ("no email", token({k: v for k, v in claims().items() if k != "email"})),
    ("a header it cannot honour", token(header={"alg": "RS256", "kid": "k1", "crit": ["exp"]})),
])
def test_anything_but_the_owners_pass_is_refused(house, why, tok):
    for path in ("/", "/api/board", "/api/me"):
        assert get(house, path, tok).status_code == 403, (why, path)


def test_hs256_with_the_public_key_as_its_secret_is_refused(house):
    """The classic swap: a pass signed with HMAC, using Cloudflare's public key as the secret."""
    pem = KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    h = b64(json.dumps({"alg": "HS256", "kid": "k1"}).encode())
    p = b64(json.dumps(claims()).encode())
    forged = f"{h}.{p}.{b64(hmac.new(pem, f'{h}.{p}'.encode(), hashlib.sha256).digest())}"
    assert get(house, "/api/me", forged).status_code == 403


def test_a_tailnet_name_means_nothing_here(house):
    assert get(house, "/api/me", **{"Tailscale-User-Login": OWNER_LOGIN}).status_code == 403  # forged, alone
    r = get(house, "/api/me", token(), **{"Tailscale-User-Login": "intruder@example.com"})
    assert r.json() == {"login": OWNER_LOGIN}  # with the pass, the header is dropped, never read


def test_the_entrance_stays_shut_until_set_up_or_when_keys_fail(house, monkeypatch):
    house.cfg.aud = ""
    assert get(house, "/", token()).status_code == 503
    house.cfg.aud = AUD
    house.client.app.keys = auth.AccessKeys(fetch=lambda team: (_ for _ in ()).throw(OSError("down")))
    assert get(house, "/api/board", token()).status_code == 503


def test_an_unknown_key_refetches_at_most_once_a_minute():
    clock = [1000.0]
    calls = []
    keys = auth.AccessKeys(fetch=lambda team: calls.append(team) or jwks(), clock=lambda: clock[0])
    cfg = {"team": TEAM, "aud": AUD, "email": EMAIL, "origin": ORIGIN, "iss": f"https://{TEAM}.cloudflareaccess.com"}
    assert auth.check_pass(token(), cfg, keys) == EMAIL and len(calls) == 1
    stray = token(header={"alg": "RS256", "kid": "k9"})
    with pytest.raises(auth.PassRefused):
        auth.check_pass(stray, cfg, keys)
    assert len(calls) == 1  # fetched a moment ago: not again
    clock[0] += auth.KEYS_FLOOR
    with pytest.raises(auth.PassRefused):
        auth.check_pass(stray, cfg, keys)
    assert len(calls) == 2


@pytest.mark.parametrize("method, path, body", [
    ("POST", "/api/calendar/event", {"action": "add"}),         # an action in the world
    ("POST", "/api/active/feed", {"on": False}),                # a setting
    ("POST", "/api/active/mode", {"on": False}),
    ("POST", "/api/construction/requests", {"text": "x"}),     # a build request
    ("POST", "/api/push/subscribe", {}),                        # a push subscription
    ("POST", "/api/active/posts/1/act", {"action": "less"}),
    ("DELETE", "/api/board/backup-house/replies/0", None),
    ("POST", "/index.html", {}),                                # a write to a page
    ("GET", "/api/not-reviewed-yet", None),                     # a read route nobody reviewed
])
def test_everything_else_is_refused_with_where_to_go(house, method, path, body):
    r = house.client.request(method, path, json=body, headers={"Cf-Access-Jwt-Assertion": token(), "Origin": ORIGIN})
    assert r.status_code == 403 and "tailnet" in r.json()["detail"]


def test_a_write_must_come_from_the_portals_own_page(house):
    body = {"text": "Look at the backup", "role": "backend"}
    assert post(house, "/api/tickets", body, token(), origin=None).status_code == 403
    assert post(house, "/api/tickets", body, token(), origin="https://evil.example.com").status_code == 403
    assert post(house, "/api/tickets", body, token()).status_code == 200


def test_what_the_public_entrance_writes_is_stamped_and_stays_on_the_board(house):
    from apps.board import board

    r = post(house, "/api/board/backup-house", {"text": "Use the NAS", "route": "queue"}, token())
    assert r.status_code == 200
    rep = board.load(house.board)[0]["replies"][-1]
    assert rep["via"] == "public" and not rep["now"] and not rep["work"] and not rep.get("inbox_id")
    t = post(house, "/api/tickets", {"text": "Mail page is slow", "role": "frontend", "route": "now"}, token()).json()
    assert t["via"] == "public" and t["route"] == "public" and "inbox_id" not in t
    assert house.told == []  # nothing sent to a live session, nothing queued for a round
    c = house.db()
    assert c.execute("SELECT COUNT(*) FROM inbox").fetchone()[0] == 0  # and no build request filed
    j = post(house, "/api/active/say", {"text": "What is on my calendar tomorrow?"}, token())
    assert j.status_code == 200, j.text
    row = c.execute("SELECT role, via FROM active_messages WHERE role = 'owner' ORDER BY id DESC LIMIT 1").fetchone()
    assert tuple(row) == ("owner", "public")
    p = post(house, "/api/active/posts", {"text": "Find me a paper on TLS loss"}, token()).json()
    assert c.execute("SELECT via FROM active_messages WHERE id = ?", (p["id"],)).fetchone()[0] == "public"
    assert post(house, f"/api/active/posts/{p['id']}/comment", {"text": "And one on quasiparticles?"}, token()).status_code == 200


def test_every_get_route_was_reviewed_and_every_write_exists():
    """A GET route answers on the public entrance only once someone checked it reads and nothing else: a new one fails
    here until it is added to core/web/public.READS. Each listed write must still be a route."""
    from core.web import api

    routes = []
    for r in api.app.routes:
        for rr in (r.original_router.routes if type(r).__name__ == "_IncludedRouter" else [r]):
            if hasattr(rr, "methods"):
                routes += [(m, re.sub(r"\{[^}]+\}", "{}", rr.path)) for m in rr.methods]
    gets = {p for m, p in routes if m == "GET"}
    assert gets - set(public.READS) == set(), "review these GET routes, then list them in core/web/public.READS"
    assert set(public.WRITES) <= set(routes)


def test_the_tailnet_entrance_is_unchanged(monkeypatch):
    from core.web import api

    fake = SimpleNamespace(owner_login=OWNER_LOGIN, public=SimpleNamespace(team="", aud="", owner_email="", origin=""))
    monkeypatch.setattr(auth, "settings", lambda: fake)
    cl = TestClient(api.app)
    assert cl.get("/api/entrance", headers={"Tailscale-User-Login": OWNER_LOGIN}).json() == {"entrance": "tailnet", "writes": None}
    assert cl.get("/api/entrance", headers={"pa.entrance": "public"}).status_code == 403  # a header is not the scope


def test_the_tunnel_gets_only_its_token(tmp_path, monkeypatch):
    from core.web import tunnel

    env = tmp_path / ".env"
    env.write_text("ANTHROPIC_API_KEY=sk-secret\nTUNNEL_TOKEN=\"tok-123\"\nGMAIL_REFRESH_TOKEN=r\n")
    monkeypatch.setattr(tunnel.shutil, "which", lambda name: "/usr/bin/cloudflared")
    exe, argv, environ = tunnel.command(env)
    assert argv == ["/usr/bin/cloudflared", "--no-autoupdate", "tunnel", "run"]
    assert set(environ) == {"TUNNEL_TOKEN", "PATH", "HOME"} and environ["TUNNEL_TOKEN"] == "tok-123"
    env.write_text("ANTHROPIC_API_KEY=sk-secret\n")
    with pytest.raises(tunnel.NotReady):
        tunnel.command(env)
