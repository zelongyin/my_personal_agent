"""Routes a piece brings itself (apps/<piece>/routes.py), which the frame mounts without naming the piece (module
standard, step 5): every one is mounted, owner-only, and answered by its piece."""
import importlib
import re
from types import SimpleNamespace

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Match

import core.auth
from core import db
from core.auth import owner_login
from core.config import ROOT
from core.web import api


def piece_routes() -> list[tuple[str, APIRoute]]:
    out = []
    for d in sorted((ROOT / "apps").iterdir()):
        if (d / "routes.py").is_file():
            out += [(d.name, r) for r in importlib.import_module(f"apps.{d.name}.routes").router.routes if isinstance(r, APIRoute)]
    return out


def needs(route: APIRoute) -> set:
    out, todo = set(), list(route.dependant.dependencies)
    while todo:
        d = todo.pop()
        out.add(d.call)
        todo += d.dependencies
    return out


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    return TestClient(api.app)


def test_every_piece_route_depends_on_owner_login():
    routes = piece_routes()
    assert routes, "no piece brings routes"
    for piece, r in routes:
        assert owner_login in needs(r), f"{piece}: {sorted(r.methods)} {r.path} must depend on owner_login"


def test_every_piece_route_is_mounted_and_refuses_anyone_else(client):
    for piece, r in piece_routes():
        path = re.sub(r"\{[^}]+\}", "1", r.path)
        for method in r.methods:
            for headers in ({}, {"Tailscale-User-Login": "intruder@example.com"}):
                got = client.request(method, path, json={}, headers=headers).status_code
                assert got == 403, f"{piece}: {method} {r.path} answered {got} to someone other than the owner"


def test_the_frame_closes_a_piece_route_that_forgot_the_check(monkeypatch):
    forgetful = APIRouter()

    @forgetful.get("/api/zz-test/open")
    def wide_open():
        return {"ok": True}

    target = FastAPI()
    api.include_piece(target, forgetful)
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    c = TestClient(target)
    assert c.get("/api/zz-test/open").status_code == 403
    assert c.get("/api/zz-test/open", headers={"Tailscale-User-Login": "owner@example.com"}).json() == {"ok": True}


def test_no_frame_route_answers_a_piece_path_first():
    """The first route that fully matches answers, and the frame's own come first: a frame route such as
    GET /api/mail/{item_id} would quietly take GET /api/mail/rules from the mailbox."""
    for piece, r in piece_routes():
        path = re.sub(r"\{[^}]+\}", "1", r.path)
        for method in r.methods:
            scope = {"type": "http", "path": path, "root_path": "", "method": method, "headers": []}
            first = next((x for x in api.app.routes if x.matches(dict(scope))[0] == Match.FULL), None)
            assert first is not None, f"{piece}: {method} {r.path} is not mounted"
            frame = isinstance(first, APIRoute) and not first.endpoint.__module__.startswith("apps.")
            assert not frame, f"{piece}: {method} {r.path} is answered first by the frame's {first.path}"
