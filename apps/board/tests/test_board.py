"""Bulletin board: YAML → board.json, bad rows skipped, Home gets the card and the switch."""
from __future__ import annotations

import json

from apps.board import build as bbuild


def test_items_are_cleaned(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Do the thing\n  who: owner\n  since: 2026-11-10\n- text: ''\n- text: Agent work\n  who: nobody\n- just a string\n")
    its = bbuild.items(f)
    assert [i["id"] for i in its] == ["a", "item-3"] and its[1]["who"] == "agent" and its[0]["who"] == "owner"


def test_build_publishes_json_and_script(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Paste the key\n  who: owner\n")
    out = bbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, board_file=f)
    j = json.loads((tmp_path / "site" / "private" / "board.json").read_text())
    assert j["items"][0]["text"] == "Paste the key" and any(p.name == "board.js" for p in out)
    assert bbuild.items(tmp_path / "missing.yaml") == []


def test_live_board_file_parses():
    assert all(i["text"] and i["id"] for i in bbuild.items())
