"""The beam-write log: the sums (held to the lab sheet's own values when the house has its copy), the store, the
one-time import and the routes. The fixtures are made-up numbers; no lab data is kept in the repo."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.beamwrite import fields as F
from apps.beamwrite import load, routes, store
from core import db


@pytest.fixture
def c(tmp_path):
    conn = db.connect(tmp_path / "a.sqlite")
    db.init(conn)
    return conn


def test_the_sums_are_the_sheets():
    got = F.calc({"tl_x": "53.574", "br_x": "70.868", "tl_y": "149.073", "br_y": "164.944", "corner_x": "187.128",
                  "corner_y": "119.193", "corner_sem_x": "187.285", "corner_sem_y": "118.808", "mtl_x": "155.996",
                  "mtl_y": "165.139", "start": "13:05", "end": "14:50"})
    assert (got["center_x"], got["width_x"], got["center_y"], got["width_y"]) == (62.221, 17.294, 157.009, 15.871)
    assert (got["delta_x"], got["delta_y"]) == (0.157, -0.385)
    assert (got["atl_x"], got["atl_y"]) == (156.153, 164.754) and got["atr_x"] is None
    assert got["duration_min"] == 105
    assert F.calc({})["delta_x"] is None


def test_the_sums_match_every_write_in_the_houses_copy_of_the_sheet():
    if not load.SHEET.exists():
        pytest.skip("the house has no copy of the sheet here")
    data = json.loads(load.SHEET.read_text())
    grid = [r.get("values", []) for g in data["sheets"][0]["data"] for r in g.get("rowData", [])]
    row = {str((r[1].get("formattedValue") if len(r) > 1 else "") or "").strip(): r for r in reversed(grid)}
    checked = 0
    for col, f in load.columns(data):
        got = F.calc(f)
        for label, key in (("delta x", "delta_x"), ("approx TL x", "atl_x"), ("approx BR y", "abr_y"), ("Center x (expected)", "center_x")):
            jj = next(k for k in range(2, len(grid[0]) + 400) if load._letter(k) == col)
            cell = row[label][jj] if jj < len(row[label]) else {}
            want = F.num(cell.get("formattedValue"))
            formula = (cell.get("userEnteredValue") or {}).get("formulaValue", "")
            if want is None or got[key] is None or "47" in formula or "48" in formula:
                continue  # an empty cell, or the sheet's other route through the unaligned center
            assert abs(got[key] - want) < 0.0015, (col, label, got[key], want)
            checked += 1
    assert checked > 50


def test_a_copy_carries_every_field_but_the_date_and_the_mark_offsets(c):
    a = store.create(c, "2026-12-01")
    store.patch(c, a, {"pattern": "KATS01 M2", "ebpg": "1", "holder": "182", "quadrant": "TR", "corner_x": "187.0",
                       "corner_y": "119.0", "mtl_x": "156.0", "mtl_y": "165.5", "height_um": "1.2,1.5"})
    b = store.create(c, "2026-12-12", copy_from=store.last_id(c))
    w = store.one(c, b)
    assert w["fields"] == {"date": "2026-12-12", "pattern": "KATS01 M2", "ebpg": "1", "holder": "182", "quadrant": "TR",
                           "corner_x": "187.0", "corner_y": "119.0", "mtl_x": "156.0", "mtl_y": "165.5", "height_um": "1.2,1.5"}  # all but the date
    assert w["hints"] == {"mtl_x": -31.0, "mtl_y": 46.5} and w["copied_label"] == "KATS01 M2 · 2026-12-01"
    assert [x["id"] for x in store.listing(c)] == [b, a]  # newest first
    with pytest.raises(ValueError):
        store.patch(c, b, {"ebpg": "3"})
    with pytest.raises(ValueError):
        store.patch(c, b, {"nonsense": "1"})
    assert store.patch(c, b, {"pattern": ""})["fields"].get("pattern") is None  # an emptied field is gone
    store.delete(c, b)
    assert store.one(c, b) is None and [x["id"] for x in store.listing(c)] == [a]
    store.delete(c, b, undo=True)
    assert store.one(c, b)


def _sheet(cols):
    labels = ["Date", "People", "Pattern", "which EBPG", "chip corner x", "chip corner SEM x"]
    rows = [{"values": [{}, {}]}] + [{"values": [{}, {"formattedValue": lab}] + [{"formattedValue": col.get(lab)} for col in cols]} for lab in labels]
    return {"properties": {"title": "T"}, "sheets": [{"properties": {"title": "Sheet1"}, "data": [{"rowData": rows}]}]}


def test_the_sheet_is_brought_in_once_with_dates_carried_across(c, tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(_sheet([
        {"Date": "12/6/2026", "People": "ZY", "Pattern": "A", "which EBPG": "1", "chip corner x": "1.5"},
        {"Pattern": "B", "which EBPG": "9"},       # same session: no date of its own; an EBPG that is not 1 or 2 is dropped
        {"Date": "20240725", "Pattern": "C"},
        {"Date": "20240101"},                     # no pattern: not a write
    ])))
    assert load.load(c, p) == 3 and load.load(c, p) == 0
    got = {w["pattern"]: w for w in store.listing(c)}
    assert got["B"]["day"] == "2026-12-06" and got["B"]["ebpg"] == "" and got["C"]["day"] == "2024-07-25"
    assert {w["origin"] for w in got.values()} == {"sheet"}


def test_the_routes(c, monkeypatch):
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.owner_login] = lambda: "owner"
    app.dependency_overrides[routes.conn] = lambda: c
    monkeypatch.setattr(routes, "_today", lambda: "2026-12-12")
    cl = TestClient(app)
    w = cl.post("/api/beamwrite/writes", json={}).json()
    r = cl.post(f"/api/beamwrite/writes/{w['id']}", json={"fields": {"corner_x": "10", "corner_sem_x": "10.25", "mtl_x": "5"}})
    assert r.json()["calc"]["atl_x"] == 5.25
    assert cl.post(f"/api/beamwrite/writes/{w['id']}", json={"fields": {"quadrant": "XX"}}).status_code == 422
    assert cl.post("/api/beamwrite/writes", json={"copy_from": "last"}).json()["copied_from"] == w["id"]
    assert len(cl.get("/api/beamwrite/writes").json()["writes"]) == 2
    assert cl.get("/api/beamwrite/writes/999").status_code == 404
    assert cl.post(f"/api/beamwrite/writes/{w['id']}/delete").json()["deleted"]


def test_holder_list_matches_the_posted_sheet():
    from apps.beamwrite.fields import HOLDERS, QUADS
    ids = [r[0] for r in HOLDERS]
    assert len(ids) == len(set(ids)) == 25 and {0, 4, 5, 6, 8, 60, 61, 411, 412} <= set(ids)
    assert [r[3:] for r in HOLDERS if r[0] == 18] == [["182", "TR"]]  # what the sheet's writes already keep
    assert all(r[4] in QUADS + [""] for r in HOLDERS)
