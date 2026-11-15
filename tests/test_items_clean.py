"""clean_lines keeps the owner's line breaks in reply boxes."""
from core.items import clean, clean_lines


def test_clean_lines_keeps_breaks_and_tidies_spaces():
    assert clean_lines("  first   line \r\n\n\n\n second\tline\n\n") == "first line\n\nsecond line"
    assert clean_lines("") == "" and clean_lines(None) == ""
    assert clean("a\nb") == "a b"  # the old helper is unchanged
