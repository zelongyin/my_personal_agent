"""sheet.py: one sheet's layout and formulas, read once on the owner's command; the connector read is faked here."""
import json
from types import SimpleNamespace

import pytest

from apps.gdocs import sheet
from core import db


def test_a_sheet_is_saved_with_its_formulas_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(sheet, "ROOT", tmp_path)
    body = {"properties": {"title": "ATS EBPG Beamwrites 2024-2025"}, "sheets": [{"properties": {"title": "Log"}, "data": [
        {"rowData": [{"values": [{"userEnteredValue": {"formulaValue": "=B2*C2"}, "formattedValue": "12"}]}]}]}]}
    asked = []

    def fake(q, tools, **k):
        asked.append((q, tools))
        return SimpleNamespace(payloads=[{"tool": sheet.GET, "text": json.dumps(body)}], answer="done", cost_usd=0.004,
                               tokens_in=10, tokens_out=2)
    c = db.connect(tmp_path / "a.sqlite")
    db.init(c)
    out = sheet.read("ATS EBPG Beamwrites 2024-2025", reader=fake, conn=c)
    assert out["tabs"] == ["Log"] and out["file"] == "data/sheets/ats-ebpg-beamwrites-2024-2025.json"
    assert "=B2*C2" in (tmp_path / out["file"]).read_text() and asked[0][1] == [sheet.SEARCH, sheet.GET]
    with pytest.raises(SystemExit):
        sheet.read("Another sheet", reader=fake, conn=c, asked_by="chat")  # the title must match what was found
    assert [r["kind"] for r in c.execute("SELECT kind FROM runs")] == ["sheet-ssh", "sheet-chat"]  # who asked, in the ledger
    with pytest.raises(SystemExit):
        sheet.read("ATS EBPG Beamwrites 2024-2025", reader=fake, conn=c, asked_by="timer")
    assert sheet.kept()[0]["tabs"] == ["Log"]


def test_the_read_button_starts_one_read_in_its_own_process(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from apps.gdocs import routes
    started = []
    monkeypatch.setattr(routes.threading, "Thread", lambda target, args, **k: SimpleNamespace(start=lambda: started.append(args)))
    monkeypatch.setattr(routes, "_sheet", {"state": "idle", "error": "", "at": ""})
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.owner_login] = lambda: "owner"
    cl = TestClient(app)
    assert cl.post("/api/gdocs/sheet", json={"title": "line\nbreak"}).status_code == 422
    assert cl.post("/api/gdocs/sheet", json={"title": "ATS EBPG Beamwrites 2024-2025"}).json()["state"] == "running"
    assert started == [("ATS EBPG Beamwrites 2024-2025",)]
    assert cl.post("/api/gdocs/sheet", json={"title": "Other"}).json()["state"] == "running"  # one at a time
    assert len(started) == 1 and cl.get("/api/gdocs/sheet").json()["state"] == "running"


def test_the_connector_wrapper_is_taken_off():
    inner = {"properties": {"title": "T"}, "sheets": []}
    assert sheet.unwrap({"content": inner}) == inner
    assert sheet.unwrap({"content": __import__("json").dumps(inner)}) == inner
    assert sheet.unwrap(inner) == inner
