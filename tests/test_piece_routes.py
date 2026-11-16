"""Routes a piece brings itself (apps/<piece>/routes.py), which the frame mounts without naming the piece (module
standard, step 5): every one is mounted and owner-only."""
import importlib
import re
from types import SimpleNamespace

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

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
