"""sheet.py: one sheet's layout and formulas, read once on the owner's command; the connector read is faked here."""
import json
from types import SimpleNamespace

import pytest

from apps.gdocs import sheet


def test_a_sheet_is_saved_with_its_formulas_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(sheet, "ROOT", tmp_path)
    body = {"properties": {"title": "ATS EBPG Beamwrites 2024-2025"}, "sheets": [{"properties": {"title": "Log"}, "data": [
        {"rowData": [{"values": [{"userEnteredValue": {"formulaValue": "=B2*C2"}, "formattedValue": "12"}]}]}]}]}
    asked = []

    def fake(q, tools, **k):
        asked.append((q, tools))
        return SimpleNamespace(payloads=[{"tool": sheet.GET, "text": json.dumps(body)}], answer="done", cost_usd=0.004)
    out = sheet.read("ATS EBPG Beamwrites 2024-2025", reader=fake)
    assert out["tabs"] == ["Log"] and out["file"] == "data/sheets/ats-ebpg-beamwrites-2024-2025.json"
    assert "=B2*C2" in (tmp_path / out["file"]).read_text() and asked[0][1] == [sheet.SEARCH, sheet.GET]
    with pytest.raises(SystemExit):
        sheet.read("Another sheet", reader=fake)  # the title must match what was found
