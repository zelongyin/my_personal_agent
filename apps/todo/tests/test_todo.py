import datetime as dt
import re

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
    assert todo.due_of("mon", TODAY) == (dt.date(2026, 11, 16), None) and todo.due_of("thu", TODAY) == (TODAY, None)
    assert todo.due_of("tomorrow", TODAY) == (dt.date(2026, 11, 13), None) and todo.due_of("1/5", TODAY) == (dt.date(2027, 1, 5), None)
    assert todo.due_of("3/26/26", TODAY) == (dt.date(2026, 3, 26), None) and todo.due_of("2026-11-15T14:00", TODAY) == (dt.date(2026, 11, 15), "14:00")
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
    assert re.fullmatch(r"- \[x\] Call Mom @20\d\d-11-15", f.read_text().splitlines()[plain["line"]])  # a plain line becomes a bullet; its date is written out
    sub = todo.read(today=TODAY)["sections"][0]["items"][2]
    todo.edit(sub["line"], sub["raw"], "renamed  step")
    assert f.read_text().splitlines()[sub["line"]] == "    - [ ] renamed step"
    cool = todo.read(today=TODAY)["sections"][0]["items"][3]
    todo.edit(cool["line"], cool["raw"], text="Cool down the fridge again", due="2026-11-20", time="09:00", repeat="weekly", flag=False)
    assert f.read_text().splitlines()[cool["line"]] == "- [ ] Cool down the fridge again @2026-11-20T09:00 @weekly"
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
    assert lines[n].startswith("- [ ] Book flights (added 20") and lines[n + 1] == "" and lines[n + 2] == "## Home"
    home = next(s for s in todo.read(today=TODAY)["sections"] if s["title"] == "Home")
    n = todo.add("Water plants @sat !", section=home["line"], created=None)
    lines = f.read_text().splitlines()
    assert lines[n].startswith("- [ ] Water plants @20") and lines[n].endswith(" !") and lines[n - 1] == "~~Pay rent~~" and lines[n + 1] == "---"
    last = todo.read(today=TODAY)["sections"][-1]
    n = todo.add("First of the empty list", section=last["line"], created=None, due="2027-01-02", repeat="every 2 weeks")
    assert f.read_text().splitlines()[n:] == ["- [ ] First of the empty list @2027-01-02 @every 2 weeks"]
    with pytest.raises(todo.Stale):
        todo.add("x", section=3)
    with pytest.raises(ValueError):
        todo.add("   ")


def test_add_creates_the_file(tmp_path):
    p = tmp_path / "new" / "todo.md"
    assert todo.add("hello", p=p, created=None) == 0 and p.read_text() == "- [ ] hello\n"
    assert todo.add("again", p=p) == 1 and " (added " in p.read_text().splitlines()[1]
    with pytest.raises(ValueError):
        todo.add("x", p=p, repeat="fortnightly")


def test_repeat_moves_on_when_ticked(tmp_path):
    p = tmp_path / "r.md"
    p.write_text("- [ ] Rent @2026-11-01 @monthly\n- [ ] Hotel credit @2027-09-03 @yearly\n- [ ] Standup @every 2 weeks\n- [ ] Leap @2024-02-29 @yearly\n")
    r = todo.read(p, TODAY)
    rent, hotel, standup, leap = r["sections"][0]["items"]
    assert rent["repeat"] == "monthly" and rent["overdue"] and rent["title"] == "Rent" and standup["repeat"] == "every 2 weeks"
    todo.toggle(rent["line"], rent["raw"], True, p, TODAY)
    assert p.read_text().splitlines()[0] == "- [ ] Rent @2026-12-01 @monthly"  # next occurrence after today, still open
    todo.toggle(hotel["line"], hotel["raw"], True, p, TODAY)
    assert p.read_text().splitlines()[1] == "- [ ] Hotel credit @2028-09-03 @yearly"  # a future date moves one period on
    todo.toggle(standup["line"], standup["raw"], True, p, TODAY)
    assert p.read_text().splitlines()[2] == "- [x] Standup @every 2 weeks"  # no date: a plain tick
    assert todo.next_due(dt.date(2024, 2, 29), "yearly", TODAY) == dt.date(2027, 2, 28)
    assert todo.next_due(dt.date(2026, 1, 31), "monthly", dt.date(2026, 1, 31)) == dt.date(2026, 2, 28)


def test_edit_moves_between_lists(f):
    r = todo.read(today=TODAY)
    it = r["sections"][0]["items"][0]
    home = r["sections"][1]
    n = todo.edit(it["line"], it["raw"], section=home["line"])
    lines = f.read_text().splitlines()
    assert lines[n] == "- [ ] Write up TWPA plots @2026-11-12" and lines[n - 1] == "~~Pay rent~~"
    assert "TWPA" not in "\n".join(lines[:5])
    again = todo.read(today=TODAY)
    it2 = next(i for i in again["sections"][1]["items"] if "TWPA" in i["title"])
    assert todo.edit(it2["line"], it2["raw"], section=again["sections"][1]["line"]) == it2["line"]  # same list: stays put


def test_tokens_in_typed_text_are_understood(tmp_path):
    p = tmp_path / "t.md"
    todo.add("Dentist @2026-12-01T09:30 @yearly !", p=p, created=None)
    it = todo.read(p, TODAY)["sections"][0]["items"][0]
    assert (it["title"], it["due"], it["time"], it["repeat"], it["flag"]) == ("Dentist", "2026-12-01", "09:30", "yearly", True)
    assert it["created"] is None
    todo.edit(it["line"], it["raw"], due="", p=p)
    it = todo.read(p, TODAY)["sections"][0]["items"][0]
    assert it["due"] is None and it["time"] is None and it["repeat"] == "yearly" and p.read_text() == "- [ ] Dentist ! @yearly\n"
