"""Bulletin board: YAML → board.json, bad rows skipped, Home gets the card and the switch."""
from __future__ import annotations

import json

from apps.board import build as bbuild
from apps.board import suggestions as sg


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


def test_suggestions_load_review_and_publish(tmp_path):
    f = tmp_path / "suggestions.yaml"
    f.write_text("items:\n- id: a\n  text: An idea\n  who: wiki\n  status: weird\n- text: ''\n- text: Second\n  status: yes\n")
    its = sg.load(f)
    assert [i["id"] for i in its] == ["a", "idea-3"] and its[0]["status"] == "open" and its[1]["who"] == "agent"
    assert its[1]["status"] == "yes"  # unquoted yes parses as a boolean
    it = sg.review("a", "no", "not now", path=f, today="2026-11-11")
    assert it["status"] == "no" and it["replied"] == "2026-11-11" and sg.load(f)[0]["reply"] == "not now"
    out = bbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, board_file=tmp_path / "none.yaml", suggestions_file=f)
    j = json.loads((tmp_path / "site" / "private" / "suggestions.json").read_text())
    assert j["items"][0]["status"] == "no" and any(p.name == "suggestions.json" for p in out)
    assert all(i["text"] and i["id"] and i["status"] in sg.STATUSES for i in sg.load())  # the live file parses


def test_board_titles_and_replies(tmp_path):
    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("# kept\nitems:\n- id: a\n  text: Phase 1 acceptance — three unattended days\n  who: agent\n- id: b\n  title: Short\n  text: Long sentence here.\n")
    its = board.load(f)
    assert its[0]["title"] == "Phase 1 acceptance" and its[1]["title"] == "Short" and its[0]["replies"] == []
    it = board.reply("a", "  looks   good ", path=f, today="2026-11-11")
    it = board.reply("a", "please also log it", work=True, path=f, today="2026-11-11")
    assert [r["text"] for r in it["replies"]] == ["looks good", "please also log it"] and it["replies"][1]["work"] and not it["replies"][0]["work"]
    assert f.read_text().startswith("# kept\n") and board.load(f)[1]["title"] == "Short"
    assert board.title_of("x" * 100).endswith("…") and len(board.title_of("word " * 30)) <= 61
    import pytest
    with pytest.raises(KeyError):
        board.reply("zzz", "hi", path=f)
    with pytest.raises(ValueError):
        board.reply("a", "   ", path=f)


def test_commands_are_parsed_with_their_explanation(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Switch it on\n  who: owner\n  commands:\n"
                 "  - run: make install-units\n    why: Installs the units\n"
                 "  - run: df -h /\n    why: How much room is left\n    optional: true\n"
                 "  - 'systemctl list-timers'\n  - run: '   '\n")
    cmds = bbuild.items(f)[0]["commands"]
    assert [c["run"] for c in cmds] == ["make install-units", "df -h /", "systemctl list-timers"]  # blank dropped
    assert cmds[0]["why"] == "Installs the units" and cmds[0]["optional"] is False
    assert cmds[1]["optional"] is True and cmds[2]["why"] == ""


def test_items_without_commands_still_carry_the_field(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Just a note\n  who: agent\n")
    assert bbuild.items(f)[0]["commands"] == []


def test_a_key_written_twice_is_reported_rather_than_lost(tmp_path):
    """Several agents edit wiki/board.yaml; a second `note:` used to replace the first in silence."""
    from apps.board import board

    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: t\n  note: first\n  note: second\n")
    assert board.repeated_keys(f) == ["note"]
    assert board.repeated_keys(tmp_path / "missing.yaml") == []
