import datetime as dt

import pytest

from apps.todo import todo

TODAY = dt.date(2026, 11, 12)  # a Thursday
SAMPLE = """# Lab

- [ ] Write up TWPA plots @2026-11-12
- [x] Order He-3 dewar
    - [ ] sub-step with indent
- Cool down the fridge @fri !

## Home

Call Mom @11/15
~~Pay rent~~
---
# Empty list
"""


@pytest.fixture
def f(tmp_path, monkeypatch):
    p = tmp_path / "todo.md"
    p.write_text(SAMPLE)
    monkeypatch.setattr(todo, "FILE", p)
    return p


def test_read_is_lenient_about_format(f):
    r = todo.read(today=TODAY)
    assert [s["title"] for s in r["sections"]] == ["Lab", "Home", "Empty list"]
    lab, home, empty = r["sections"]
    assert [(i["title"], i["done"], i["depth"]) for i in lab["items"]] == [
        ("Write up TWPA plots", False, 0), ("Order He-3 dewar", True, 0), ("sub-step with indent", False, 2), ("Cool down the fridge", False, 0)]
    assert lab["items"][0]["due"] == "2026-11-12" and lab["items"][0]["today"]
    assert lab["items"][3]["due"] == "2026-11-13" and lab["items"][3]["flag"]
    assert [(i["title"], i["done"], i["due"]) for i in home["items"]] == [("Call Mom", False, "2026-11-15"), ("Pay rent", True, None)]
    assert empty["items"] == [] and r["n_open"] == 4 and r["n_done"] == 2
    assert [i["title"] for i in r["now"]] == ["Write up TWPA plots", "Cool down the fridge"]  # due today first, then flagged


def test_read_without_headings_and_missing_file(tmp_path):
    p = tmp_path / "plain.md"
    assert todo.read(p, TODAY)["sections"] == [{"title": "To do", "line": None, "items": [], "end": 0, "n_open": 0, "n_done": 0}]
    p.write_text("milk\neggs\n")
    r = todo.read(p, TODAY)
    assert r["sections"][0]["title"] == "To do" and [i["title"] for i in r["sections"][0]["items"]] == ["milk", "eggs"]


def test_overdue_and_relative_dates():
    assert todo.due_of("mon", TODAY) == dt.date(2026, 11, 16) and todo.due_of("thu", TODAY) == TODAY
    assert todo.due_of("tomorrow", TODAY) == dt.date(2026, 11, 13) and todo.due_of("1/5", TODAY) == dt.date(2027, 1, 5)
    assert todo.due_of("13/45", TODAY) is None
    it = todo.parse_item("- [ ] late @2026-11-01", 0, "x", TODAY)
    assert it["overdue"] and it["title"] == "late"


def test_toggle_edit_remove_change_only_their_line(f):
    r = todo.read(today=TODAY)
    it = r["sections"][0]["items"][0]
    todo.toggle(it["line"], it["raw"], True)
    assert f.read_text().splitlines()[2] == "- [x] Write up TWPA plots @2026-11-12"
    plain = todo.read(today=TODAY)["sections"][1]["items"][0]
    todo.toggle(plain["line"], plain["raw"], True)
    assert f.read_text().splitlines()[plain["line"]] == "- [x] Call Mom @11/15"  # a plain line becomes a bullet
    sub = todo.read(today=TODAY)["sections"][0]["items"][2]
    todo.edit(sub["line"], sub["raw"], "renamed  step")
    assert f.read_text().splitlines()[sub["line"]] == "    - [ ] renamed step"
    todo.remove(sub["line"], "    - [ ] renamed step")
    assert "renamed" not in f.read_text() and f.read_text().count("\n") == SAMPLE.count("\n") - 1


def test_edits_refuse_a_changed_line(f):
    with pytest.raises(todo.Stale):
        todo.toggle(2, "- [ ] something else", True)
    with pytest.raises(todo.Stale):
        todo.toggle(0, "# Lab", True)  # a heading is not an item
    assert f.read_text() == SAMPLE


def test_add_goes_to_the_end_of_its_list(f):
    n = todo.add("Book flights", section=None)  # the first list (Lab, whose heading is line 0)
    lines = f.read_text().splitlines()
    assert lines[n] == "- [ ] Book flights" and lines[n + 1] == "" and lines[n + 2] == "## Home"
    home = next(s for s in todo.read(today=TODAY)["sections"] if s["title"] == "Home")
    n = todo.add("Water plants", section=home["line"])
    lines = f.read_text().splitlines()
    assert lines[n] == "- [ ] Water plants" and lines[n - 1] == "~~Pay rent~~" and lines[n + 1] == "---"
    last = todo.read(today=TODAY)["sections"][-1]
    n = todo.add("First of the empty list", section=last["line"])
    assert f.read_text().splitlines()[n:] == ["- [ ] First of the empty list"]
    with pytest.raises(todo.Stale):
        todo.add("x", section=3)
    with pytest.raises(ValueError):
        todo.add("   ")


def test_add_creates_the_file(tmp_path):
    p = tmp_path / "new" / "todo.md"
    assert todo.add("hello", p=p) == 0 and p.read_text() == "- [ ] hello\n"
    assert todo.add("again", p=p) == 1
