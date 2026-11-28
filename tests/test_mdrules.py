import pytest

from core import mdrules

TEXT = """# Policy

## Priority scale
- 8-10: mine.

## My rules
1. The Plassys calendar is a shared booking. Mine only when
   the title names me.
2. Group meetings are low (3).

3. Holidays are normal (5).

## Later
Something else.
"""


def test_read_joins_continuations():
    rules = mdrules.read(TEXT, "My rules")
    assert [n for n, _ in rules] == [1, 2, 3]
    assert rules[0][1] == "The Plassys calendar is a shared booking. Mine only when the title names me."


def test_add_appends_and_keeps_the_rest():
    new, before, after = mdrules.change(TEXT, "My rules", "add", rule="Plassys maintenance is normal (6).")
    assert before == "" and after == "Plassys maintenance is normal (6)."
    assert "3. Holidays are normal (5).\n4. Plassys maintenance is normal (6).\n\n## Later" in new
    assert "   the title names me." in new  # the owner's own line break stays


def test_edit_and_remove_renumber():
    new, before, after = mdrules.change(TEXT, "My rules", "edit", 2, "Group meetings are normal (5).")
    assert before == "Group meetings are low (3)." and "2. Group meetings are normal (5).\n\n3. Holidays" in new
    new, before, _ = mdrules.change(TEXT, "My rules", "remove", 1)
    assert before.startswith("The Plassys") and new.count("Plassys") == 0
    assert "1. Group meetings are low (3).\n\n2. Holidays are normal (5)." in new
    assert new.endswith("## Later\nSomething else.\n")


def test_refusals():
    with pytest.raises(mdrules.RuleError):
        mdrules.change(TEXT, "My rules", "remove", 9)
    with pytest.raises(mdrules.RuleError):
        mdrules.change(TEXT, "My rules", "add", rule="   ")
    with pytest.raises(mdrules.RuleError):
        mdrules.change(TEXT, "Nope", "add", rule="x")
