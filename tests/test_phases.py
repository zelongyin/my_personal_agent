"""Piece phases (core/phases.py): a piece starts as its module file says, only the owner's tap moves it, a revoked
piece is off with its code and data kept, and use is counted per piece."""
from types import SimpleNamespace

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

import core.auth
from core import db, phases, schedules

OWNER = {"Tailscale-User-Login": "owner@example.com"}


@pytest.fixture
def house(tmp_path, monkeypatch):
    apps = tmp_path / "apps"
    for name, head, pages in (("alpha", "status: standard\nphase: workhorse\n", "pages:\n  - route: /alpha.html\n"),
                              ("beta", "status: standard\n", "pages:\n  - route: /lab/beta/\n"),
                              ("gamma", "status: standard\nphase: someday\n", "")):
        (apps / name).mkdir(parents=True)
        (apps / name / "module.md").write_text(f"---\nname: {name}\n{head}---\n\nphase: workhorse in the prose does not count\n")
        (apps / name / "app.yaml").write_text(f"name: {name}\n{pages}")
    (apps / "notapiece").mkdir()
    monkeypatch.setattr(phases, "APPS", apps)
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    return conn


def test_a_piece_starts_as_its_file_says_and_only_a_tap_moves_it(house):
    conn = house
    assert phases.pieces() == ["alpha", "beta", "gamma"]
    assert [phases.declared(p) for p in phases.pieces()] == ["workhorse", "trial", "trial"]  # no phase, or an unknown one: a trial
    assert phases.state(conn, "beta") == {"phase": "trial", "off": False, "since": None}
    with pytest.raises(phases.PhaseError):
        phases.change(conn, "alpha", "revoked")  # only a trial can be revoked
    with pytest.raises(phases.PhaseError, match="no such piece"):
        phases.change(conn, "notapiece", "workhorse")
    off = phases.change(conn, "beta", "revoked")
    assert off["phase"] == "trial" and off["off"] and off["since"]
    with pytest.raises(phases.PhaseError):
        phases.change(conn, "beta", "workhorse")  # a piece that is off comes back first
    assert phases.change(conn, "beta", "trial")["off"] is False
    assert phases.change(conn, "beta", "workhorse")["phase"] == "workhorse"
    assert phases.change(conn, "alpha", "trial")["phase"] == "trial"  # a workhorse can go back on trial
    assert [(t["was"], t["to"]) for t in phases.taps(conn, "beta")] == [("trial", "revoked"), ("revoked", "trial"), ("trial", "workhorse")]


def test_a_revoked_piece_stops_its_clock(house, tmp_path, monkeypatch):
    conn = house
    monkeypatch.setattr(phases, "settings", lambda: SimpleNamespace(paths=SimpleNamespace(db=str(tmp_path / "t.sqlite")), tz="UTC"))
    monkeypatch.setattr(schedules, "FILE", tmp_path / "schedules.yaml")
    assert schedules.enabled("beta") and not phases.off("beta")
    phases.change(conn, "beta", "revoked")
    assert phases.off("beta") and not schedules.enabled("beta") and schedules.enabled("alpha")
    phases.change(conn, "beta", "trial")
    assert schedules.enabled("beta")
    monkeypatch.setattr(phases, "settings", lambda: SimpleNamespace(paths=SimpleNamespace(db=str(tmp_path / "none.sqlite")), tz="UTC"))
    assert not phases.off("beta")  # no database: nothing is off


def test_use_is_counted_per_piece(house, monkeypatch):
    conn = house
    monkeypatch.setattr(phases, "settings", lambda: SimpleNamespace(tz="UTC"))
    assert phases.piece_of("/alpha.html") == "alpha" and phases.piece_of("lab/beta/x.html?y=1") == "beta"
    assert phases.piece_of("/lab/beta/") == "beta" and phases.piece_of("/elsewhere.html") is None
    for what in ("opens", "opens", "taps", "nonsense"):
        phases.used(conn, "beta", what)
    db.kv_set(conn, "use.beta.2020-01-01", '{"opens": 50}')  # long ago: not counted
    rows = {x["name"]: x for x in phases.listing(conn)}
    assert rows["beta"]["use"]["opens"] == 2 and rows["beta"]["use"]["taps"] == 1 and rows["alpha"]["use"]["opens"] == 0


def test_the_routes_are_the_owners_and_a_revoked_piece_answers_409(house, monkeypatch):
    from core.web import api
    from core.web.deps import conn as conn_dep
    conn = house
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    monkeypatch.setattr(phases, "settings", lambda: SimpleNamespace(tz="UTC"))
    piece = APIRouter()

    @piece.post("/api/zz-beta/do")
    def do():
        return {"ok": True}

    target = FastAPI()
    target.dependency_overrides[conn_dep] = lambda: conn
    api.app.dependency_overrides[conn_dep] = lambda: conn
    api.include_piece(target, piece, "beta")
    try:
        c, mine = TestClient(api.app), TestClient(target)
        assert c.get("/api/pieces").status_code == 403 and c.post("/api/pieces/beta/phase", json={"to": "revoked"}).status_code == 403
        assert mine.post("/api/zz-beta/do").status_code == 403
        assert mine.post("/api/zz-beta/do", headers=OWNER).json() == {"ok": True}
        assert c.post("/api/pieces/seen", json={"path": "/lab/beta/index.html"}, headers=OWNER).json() == {"ok": True}
        beta = next(p for p in c.get("/api/pieces", headers=OWNER).json()["pieces"] if p["name"] == "beta")
        assert beta["phase"] == "trial" and beta["use"]["opens"] == 1 and beta["use"]["taps"] == 1
        assert c.post("/api/pieces/alpha/phase", json={"to": "revoked"}, headers=OWNER).status_code == 409
        assert c.post("/api/pieces/nobody/phase", json={"to": "trial"}, headers=OWNER).status_code == 404
        assert c.post("/api/pieces/beta/phase", json={"to": "deleted"}, headers=OWNER).status_code == 422
        assert c.post("/api/pieces/beta/phase", json={"to": "revoked"}, headers=OWNER).json()["off"] is True
        r = mine.post("/api/zz-beta/do", headers=OWNER)
        assert r.status_code == 409 and "switched off" in r.json()["detail"]
        assert c.post("/api/pieces/beta/phase", json={"to": "trial"}, headers=OWNER).json()["off"] is False
        assert mine.post("/api/zz-beta/do", headers=OWNER).status_code == 200
    finally:
        api.app.dependency_overrides.pop(conn_dep, None)
