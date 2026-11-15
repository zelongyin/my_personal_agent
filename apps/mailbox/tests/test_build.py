"""The Mail page build: message text goes to small files fetched on open."""
from __future__ import annotations


def test_bodies_are_files_fetched_on_open(tmp_path):
    from apps.mailbox import build as mbuild
    folder = tmp_path / "mailbody"
    (folder).mkdir()
    (folder / "99.txt").write_text("gone")
    assert mbuild.bodies(folder, [{"item_id": 1, "body": "Hello"}, {"item_id": 2, "body": ""}]) == 2
    assert (folder / "1.txt").read_text() == "Hello" and (folder / "2.txt").read_text() == "(no text in this message)"
    assert not (folder / "99.txt").exists()  # a message no longer listed loses its file
    assert mbuild.bodies(folder, [{"item_id": 1, "body": "Hello"}]) == 0  # unchanged text is not rewritten
