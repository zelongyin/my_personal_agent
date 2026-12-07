"""apps/cdb: reading the chip database (a mocked API) and shaping it for the Chips pages."""
import datetime as dt
import json

import httpx

from apps.cdb import api

NODES = [{"id": "n-aaa111", "name": "MERLIN07", "type": "chip", "projects": ["KESTREL"]},
         {"id": "n-bbb222", "name": "PIECE.1", "type": "chip", "projects": ["KESTREL"]},
         {"id": "n-ccc333", "name": "PIECE.2", "type": "chip", "projects": ["KESTREL"]}]
DICE = {"id": "dicing-20261201-001", "kind": "edge", "type": "dicing", "fields": {}, "inputs": ["W (n-w)"],
        "outputs": ["PIECE.1 (n-bbb222)", "PIECE.2 (n-ccc333)"], "date": "2026-12-01T10:00:00", "status": None, "notes": ""}
HIST = {
    "n-aaa111": [
        {"id": "resist_spin-20261202-002", "kind": "edge", "type": "resist_spin", "fields": {"resist": "SPR3612", "tool": ""},
         "inputs": ["MERLIN07 (n-aaa111)", "MERLIN06_A (n-zzz999)"], "outputs": [], "date": None, "status": "planned", "order": 1, "notes": "Dicing resist."},
        {"id": "dry_clean_etch-20261202-003", "kind": "edge", "type": "dry_clean_etch", "fields": {"tool": "Ox-gen"}, "inputs": ["MERLIN07 (n-aaa111)"],
         "outputs": ["MERLIN07 (n-aaa111)"], "date": "2026-12-02T21:09:00", "status": None, "notes": "over-etch test"},
        {"id": "filmetrics-20261117-001", "kind": "char", "type": "filmetrics", "fields": {"thickness": "155 nm"}, "node": "MERLIN07 (n-aaa111)",
         "date": "2026-11-04T19:05:34", "status": None, "notes": ""}],
    "n-bbb222": [DICE], "n-ccc333": [DICE]}


def transport():
    def handle(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "Bearer tok" and req.method in ("GET", "POST")
        if req.url.path == "/api/nodes/recent":
            return httpx.Response(200, json={"nodes": NODES, "total": 3, "next_offset": None})
        if req.url.path == "/api/v1/projects":
            return httpx.Response(200, json={"projects": [{"name": "KESTREL", "entries": 108}], "users": []})
        if req.url.path == "/api/v1/ops/get_history":
            nid = json.loads(req.content)["node"]
            return httpx.Response(200, json={"result": {"history": HIST[nid], "total": len(HIST[nid])}})
        return httpx.Response(404, json={"detail": "no"})
    return httpx.MockTransport(handle)


def test_fetch_reads_nodes_and_their_histories_only():
    with api.client("tok", transport=transport()) as http:
        got = api.fetch(http, "https://cdb.test", ["KESTREL"])
    assert [n["id"] for n in got["nodes"]] == ["n-aaa111", "n-bbb222", "n-ccc333"] and len(got["history"]["n-aaa111"]) == 3
    assert got["all_projects"] == [{"name": "KESTREL", "entries": 108}]


def test_a_refused_token_says_so():
    t = httpx.MockTransport(lambda req: httpx.Response(401, json={"detail": "expired"}))
    with api.client("tok", transport=t) as http:
        try:
            api.fetch(http, "https://cdb.test", ["KESTREL"])
        except PermissionError as e:
            assert "expired" in str(e) and "API tokens" in str(e)
        else:
            raise AssertionError("no error")


def test_shape_orders_steps_and_folds_pieces_with_one_history():
    rows = api.shape({"nodes": NODES, "history": HIST}, dt.date(2026, 12, 7))
    m = next(r for r in rows if r["name"] == "MERLIN07")
    assert [s["status"] for s in m["steps"]] == ["planned", "done", "done"]
    assert m["next"]["title"] == "Resist spin" and m["last"]["title"] == "Dry clean etch" and m["n_done"] == 2
    assert m["steps"][0]["with"] == [{"name": "MERLIN06_A", "id": "n-zzz999"}]
    assert ("tool", "") not in m["steps"][0]["fields"]  # blank values are left out
    folded = api.fold(rows)
    assert len(folded) == 2 and [t["name"] for t in next(r for r in folded if r["name"].startswith("PIECE"))["twins"]] in (["PIECE.1"], ["PIECE.2"])


def test_the_project_menu_adds_known_projects_and_keeps_the_default(tmp_path, monkeypatch):
    import pytest
    from fastapi import HTTPException

    from apps.cdb import build, routes
    cfg, snap = tmp_path / "cdb.yaml", tmp_path / "snapshot.json"
    cfg.write_text("default: KESTREL\nprojects: [KESTREL]\nlogs: []\n")
    snap.write_text(json.dumps({"all_projects": [{"name": "KESTREL", "entries": 108}, {"name": "test", "entries": 71}]}))
    monkeypatch.setattr(api, "CFG", cfg)
    monkeypatch.setattr(api, "SNAPSHOT", snap)
    monkeypatch.setattr(build, "snapshot", lambda path=None: json.loads(snap.read_text()))
    monkeypatch.setattr(routes, "snapshot", lambda path=None: json.loads(snap.read_text()))
    monkeypatch.setattr(routes, "_run", lambda: routes._state.update(state="done"))
    routes._state.update(state="idle")
    assert routes.pick(routes.Pick(name="test"), login="o")["reading"] == ["KESTREL", "test"]
    routes._state.update(state="idle")
    with pytest.raises(HTTPException):
        routes.pick(routes.Pick(name="nope"), login="o")
    with pytest.raises(HTTPException):
        routes.pick(routes.Pick(name="KESTREL", on=False), login="o")
    assert api.cfg(cfg)["default"] == "KESTREL" and api.cfg(cfg)["projects"] == ["KESTREL", "test"]
