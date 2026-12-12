"""apps/cdb: reading the chip database (a mocked API) and shaping it for the Chips pages."""
import datetime as dt
import json

import httpx
import pytest
from fastapi import HTTPException

from apps.cdb import api
from apps.cdb import routes as R
from core import db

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


# --- adding an entry: the owner's own, saved from the Lab page ------------------------------------------------

def write_transport(seen, answer=None, fail=False):
    def handle(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/v1/schema":
            return httpx.Response(200, json={"types": {
                "edge": [{"type": "resist_spin", "fields": ["location", "resist"], "open_fields": False},
                         {"type": "dry_clean_etch", "fields": ["location", "tool", "time"], "open_fields": False}],
                "char": [{"type": "filmetrics", "fields": ["thickness"], "open_fields": True}]}})
        if req.url.path == "/api/v1/catalog":
            return httpx.Response(200, json={"items": [{"name": "Ox-gen"}, {"name": "picotrack"}], "fields": ["location", "tool"]})
        if req.url.path == "/api/v1/ops/list_recent":
            return httpx.Response(200, json={"result": {"entries": [
                {"id": "e-2", "kind": "edge", "type": "resist_spin", "date": "2026-12-09T10:00", "fields": {"resist": "SPR"}},
                {"id": "e-1", "kind": "char", "type": "filmetrics", "date": "2026-12-10T10:00", "fields": {"thickness": "155 nm"}}]}})
        if req.url.path == "/api/v1/ops/list_process_templates":
            return httpx.Response(200, json={"result": {"templates": [
                {"id": "pt-1", "name": "Ox-gen descum", "kind": "edge", "type": "dry_clean_etch",
                 "fields": {"tool": "Ox-gen", "time": "30 s"}, "notes": "After liftoff.", "uses": 7},
                {"id": "pt-2", "name": "Rare one", "kind": "edge", "type": "resist_spin", "fields": {}, "uses": 0}]}})
        if req.url.path.startswith("/api/v1/ops/"):
            seen.append((req.url.path.rsplit("/", 1)[-1], json.loads(req.content)))
            if fail:
                return httpx.Response(400, json={"error": "unknown type"})
            return httpx.Response(200, json={"result": answer or {"id": "dry_clean_etch-20261211-009", "warnings": []}})
        return httpx.Response(404, json={"detail": "no"})
    return httpx.MockTransport(handle)


@pytest.fixture
def cdb(monkeypatch):
    """A house database and a fake cdb, with the route's client pointed at it."""
    c = db.connect(":memory:")
    db.init(c)
    seen: list = []
    state = {"fail": False, "answer": None}

    def fake():
        return httpx.Client(base_url="https://cdb.test", headers={"Authorization": "Bearer tok"},
                            transport=write_transport(seen, state["answer"], state["fail"])), "https://cdb.test"
    monkeypatch.setattr(R, "_cdb", fake)
    monkeypatch.setattr(R, "snapshot", lambda *a, **k: {"nodes": [{"id": "n-aaa111", "projects": ["KESTREL"]}]})
    return c, seen, state


def entry(**kw):
    return R.Entry(**{"key": "a" * 32, "node": "n-aaa111", "type": "dry_clean_etch", **kw})


def test_saving_an_entry_sends_what_the_form_showed_and_nothing_else(cdb):
    c, seen, _ = cdb
    out = R.cdb_entry(entry(node_name="MERLIN07", fields={"tool": "Ox-gen"}, date="2026-12-11"), login="o", c=c)
    assert out["ok"] and out["entry"] == "dry_clean_etch-20261211-009" and out["in_review"]
    name, args = seen[0]
    assert name == "create_edge"
    assert args == {"type": "dry_clean_etch", "inputs": ["n-aaa111"], "outputs": ["n-aaa111"],
                    "date": "2026-12-11", "fields": {"tool": "Ox-gen"},
                    "projects": ["KESTREL"]}      # nothing invented beyond the project cdb insists on


def test_a_measurement_goes_to_create_char_on_the_node(cdb):
    c, seen, _ = cdb
    R.cdb_entry(entry(kind="char", type="filmetrics", fields={"thickness": "155 nm"}), login="o", c=c)
    name, args = seen[0]
    assert name == "create_char" and args["node"] == "n-aaa111" and "inputs" not in args


def test_every_save_lands_in_the_ledger_with_what_cdb_answered(cdb):
    c, _, _ = cdb
    R.cdb_entry(entry(node_name="MERLIN07"), login="o", c=c)
    row = c.execute("SELECT * FROM cdb_writes").fetchone()
    assert row["op"] == "create_edge" and row["node"] == "n-aaa111" and row["node_name"] == "MERLIN07"
    assert row["status"] == "sent" and row["entry_id"] == "dry_clean_etch-20261211-009" and row["in_review"] == 1
    assert json.loads(row["sent"])["type"] == "dry_clean_etch"      # exactly what was posted
    assert "dry_clean_etch-20261211-009" in row["answer"]


def test_a_double_tap_makes_one_entry(cdb):
    c, seen, _ = cdb
    first = R.cdb_entry(entry(), login="o", c=c)
    again = R.cdb_entry(entry(), login="o", c=c)                   # the same form, tapped twice
    assert first["again"] is False and again["again"] is True
    assert len(seen) == 1 and c.execute("SELECT COUNT(*) FROM cdb_writes").fetchone()[0] == 1


def test_a_refusal_is_recorded_and_told_not_swallowed(cdb):
    c, _, state = cdb
    state["fail"] = True
    with pytest.raises(HTTPException) as e:
        R.cdb_entry(entry(), login="o", c=c)
    assert e.value.status_code == 502
    row = c.execute("SELECT status, error FROM cdb_writes").fetchone()
    assert row["status"] == "failed" and row["error"]


@pytest.mark.parametrize("bad", [
    {"node": "n-aaa111; drop"}, {"node": "../x"}, {"type": "Resist Spin"}, {"type": "../../etc"},
    {"key": "nope"}, {"kind": "cleave"}, {"date": "11/12/2026"}, {"fields": {"a b<script>": "1"}},
])
def test_an_entry_that_is_not_the_shape_we_asked_for_is_refused(cdb, bad):
    c, seen, _ = cdb
    with pytest.raises(HTTPException):
        R.cdb_entry(entry(**bad), login="o", c=c)
    assert seen == [] and c.execute("SELECT COUNT(*) FROM cdb_writes").fetchone()[0] == 0


def test_this_door_sends_only_the_two_ops_it_declares():
    """So nothing can reach cleave, create_node or any other write through it."""
    with pytest.raises(ValueError):
        api.write_entry(httpx.Client(transport=write_transport([])), "https://cdb.test", "cleave", {})
    assert api.WRITE_OPS == ("create_edge", "create_char")


def test_the_form_offers_cdb_s_own_lists_and_invents_none(cdb):
    """Operations, their fields, the tool names and the examples all come from cdb (owner, 2026-12-11:
    "i think this are implemented in cdb so we don't need to write them")."""
    c, _, _ = cdb
    out = R.cdb_form(login="o")
    assert [t["type"] for t in out["types"]["edge"]] == ["dry_clean_etch", "resist_spin"]
    assert out["types"]["edge"][0]["fields"] == ["location", "tool", "time"]
    assert out["catalog"] == ["Ox-gen", "picotrack"]          # what location and tool are picked from
    assert [t["name"] for t in out["templates"]] == ["Ox-gen descum", "Rare one"]
    assert out["recent"][0]["type"] == "filmetrics"           # newest first


def test_the_save_route_is_not_on_the_public_entrance():
    from core.web import public
    assert ("POST", "/api/cdb/entry") not in public.WRITES


def test_the_form_route_also_says_which_chips_can_be_picked(cdb, monkeypatch):
    """From our own last read, so opening the form costs a lab mate's server nothing extra."""
    c, _, _ = cdb
    monkeypatch.setattr(R, "snapshot", lambda *a, **k: {"nodes": [
        {"id": "n-bbb222", "name": "PIECE.1"}, {"id": "n-aaa111", "name": "MERLIN07"}, {"name": "no id"}]})
    out = R.cdb_form(login="o")
    assert [n["name"] for n in out["nodes"]] == ["MERLIN07", "PIECE.1"]   # by name, and the id-less one dropped


# --- finding a chip from its QR sticker ---------------------------------------------------------------------

@pytest.mark.parametrize("raw,want", [
    ("098146", "098146"),
    ("AUTHENTIC/098146", "AUTHENTIC/098146"),
    ("https://linqs-cdb.dev/q/AUTHENTIC/098146", "AUTHENTIC/098146"),
    ("  https://linqs-cdb.dev/q/AUTHENTIC/098146?from=qr  ", "AUTHENTIC/098146"),
    ("a/b/c/d", ""), ("", ""), ("drop table stickers", ""), ("x" * 300, ""),
])
def test_a_sticker_code_is_read_from_a_number_or_the_scanned_link(raw, want):
    assert api.sticker_code(raw) == want


def sticker_transport(nodes):
    def handle(req):
        if req.url.path == "/api/v1/ops/get_sticker":
            code = json.loads(req.content)["code"]
            return httpx.Response(200, json={"result": {"code": code, "display": code, "nodes": nodes}})
        return httpx.Response(404, json={"detail": "no"})
    return httpx.MockTransport(handle)


@pytest.fixture
def stickers(monkeypatch):
    state = {"nodes": []}

    def fake():
        return httpx.Client(base_url="https://cdb.test", transport=sticker_transport(state["nodes"])), "https://cdb.test"
    monkeypatch.setattr(R, "_cdb", fake)
    monkeypatch.setattr(R, "snapshot", lambda *a, **k: {"nodes": [{"id": "n-aaa111", "name": "MERLIN07"}]})
    return state


def test_a_sticker_on_a_chip_we_read_points_at_its_page_here(stickers):
    stickers["nodes"] = [{"id": "n-aaa111", "name": "MERLIN07", "type": "chip"}]
    out = R.cdb_sticker(code="https://linqs-cdb.dev/q/AUTHENTIC/098146", login="o")
    assert out["nodes"][0]["page"] == "chip-n-aaa111.html"


def test_a_sticker_on_a_chip_outside_our_projects_points_at_cdb(stickers):
    stickers["nodes"] = [{"id": "n-zzz999", "name": "SOMEONE_ELSE", "type": "chip"}]
    out = R.cdb_sticker(code="098146", login="o")
    assert out["nodes"][0]["page"] == "" and out["cdb"].endswith("/q/098146")


def test_a_sticker_on_nothing_says_so_rather_than_failing(stickers):
    """098146, the one in the owner's photo, is printed and stuck on but not yet attached in cdb."""
    out = R.cdb_sticker(code="098146", login="o")
    assert out["nodes"] == [] and out["display"] == "098146"


def test_something_that_is_not_a_code_never_reaches_cdb(stickers):
    with pytest.raises(HTTPException) as e:
        R.cdb_sticker(code="drop table stickers", login="o")
    assert e.value.status_code == 400


# --- pinning a run to the top --------------------------------------------------------------------------------

def test_a_pin_is_kept_in_the_record_so_every_device_agrees():
    c = db.connect(":memory:")
    db.init(c)
    assert R.cdb_pins(login="o", c=c) == {"pins": []}
    R.cdb_pin("n-aaa111", R.Pin(on=True), login="o", c=c)
    out = R.cdb_pin("n-bbb222", R.Pin(on=True), login="o", c=c)
    assert out["pins"] == ["n-bbb222", "n-aaa111"]                 # newest pin first
    assert R.cdb_pin("n-aaa111", R.Pin(on=False), login="o", c=c)["pins"] == ["n-bbb222"]
    assert R.cdb_pins(login="o", c=c)["pins"] == ["n-bbb222"]


def test_pinning_the_same_run_twice_does_not_list_it_twice():
    c = db.connect(":memory:")
    db.init(c)
    R.cdb_pin("n-aaa111", R.Pin(on=True), login="o", c=c)
    assert R.cdb_pin("n-aaa111", R.Pin(on=True), login="o", c=c)["pins"] == ["n-aaa111"]


def test_something_that_is_not_a_node_id_cannot_be_pinned():
    c = db.connect(":memory:")
    db.init(c)
    with pytest.raises(HTTPException):
        R.cdb_pin("../../etc", R.Pin(on=True), login="o", c=c)
    with pytest.raises(HTTPException):
        R.cdb_pin("n-aaa111; drop", R.Pin(on=True), login="o", c=c)


def test_rubbish_in_the_stored_pins_is_ignored_rather_than_served():
    from core.db import kv_set
    c = db.connect(":memory:")
    db.init(c)
    kv_set(c, R.PINS, '["n-aaa111", 7, "../x", null]')
    assert R.cdb_pins(login="o", c=c)["pins"] == ["n-aaa111"]


def test_a_field_left_empty_is_left_out_not_sent_as_nothing(cdb):
    """cdb picks location and tool from its own list, so "" is an invalid value and it refuses the whole
    entry. The owner's first real entry, a SEM note, was lost that way (2026-12-12)."""
    c, seen, _ = cdb
    R.cdb_entry(entry(kind="char", type="sem_microscopy",
                      fields={"location": "", "tool": "Apreo"}), login="o", c=c)
    assert seen[0][1]["fields"] == {"tool": "Apreo"}


def test_an_entry_with_every_field_empty_sends_no_fields_at_all(cdb):
    c, seen, _ = cdb
    R.cdb_entry(entry(fields={"location": "", "tool": "  "}), login="o", c=c)
    assert "fields" not in seen[0][1]


def test_cdb_s_own_reason_reaches_the_page_and_the_ledger(cdb):
    """A bare "400 Bad Request" told the owner nothing about what was wrong."""
    c, _, state = cdb
    state["fail"] = True
    with pytest.raises(HTTPException) as e:
        R.cdb_entry(entry(), login="o", c=c)
    assert "unknown type" in e.value.detail                  # the fake cdb's own words
    assert "unknown type" in c.execute("SELECT error FROM cdb_writes").fetchone()["error"]


def test_a_read_can_be_asked_for_now_and_only_one_at_a_time(monkeypatch):
    """The timer sleeps 23:00 to 07:00, so an evening step was not on the page until morning."""
    started = []
    monkeypatch.setattr(R.threading, "Thread", lambda **kw: type("T", (), {"start": lambda s: started.append(kw["name"])})())
    R._state.update(state="idle", error="", at="")
    assert R.cdb_read(login="o") == {"state": "running"} and started == ["cdb-read"]
    assert R.cdb_read(login="o") == {"state": "running"} and len(started) == 1   # the second tap does nothing
    R._state.update(state="idle")


def test_the_read_route_is_not_on_the_public_entrance():
    from core.web import public
    assert ("POST", "/api/cdb/read") not in public.WRITES


def test_an_entry_says_which_project_it_belongs_to(cdb, monkeypatch):
    """cdb refuses a create with no project: "no project selected". That, not the empty field, is what lost
    the owner's first entry (2026-12-12). The chip's own projects are used, the config is the fallback."""
    c, seen, _ = cdb
    monkeypatch.setattr(R, "snapshot", lambda *a, **k: {"nodes": [{"id": "n-aaa111", "projects": ["KESTREL"]}]})
    R.cdb_entry(entry(), login="o", c=c)
    assert seen[0][1]["projects"] == ["KESTREL"]


def test_a_chip_the_snapshot_does_not_know_falls_back_to_the_config(cdb, monkeypatch):
    c, seen, _ = cdb
    monkeypatch.setattr(R, "snapshot", lambda *a, **k: {"nodes": []})
    monkeypatch.setattr(R.api, "cfg", lambda *a, **k: {"projects": ["KESTREL"]})
    R.cdb_entry(entry(), login="o", c=c)
    assert seen[0][1]["projects"] == ["KESTREL"]
