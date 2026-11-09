import datetime as dt
import xml.etree.ElementTree as ET

from apps.digest.sources.arxiv import ArxivFetcher, _parse_feed, latest_announced_cutoff, normalize_id

from .conftest import FIX

UTC = dt.UTC


def test_parse_fixture():
    items, total = _parse_feed(ET.parse(FIX / "arxiv.atom").getroot())
    assert len(items) == 3 and total > 1000
    it = items[0]
    assert it.source == "arxiv" and it.url == f"https://arxiv.org/abs/{it.external_id}"
    assert "v" not in it.external_id.split(".")[-1]
    assert it.title and it.abstract and it.authors and it.published_at.tzinfo
    assert "quant-ph" in it.extra["categories"] and it.extra["pdf_url"].endswith(it.external_id)
    assert it.raw["categories"] == it.extra["categories"]


def test_normalize_id():
    assert normalize_id("arXiv:2610.01234v2 ") == "2610.01234"
    assert normalize_id("2610.01234") == "2610.01234"


def test_announcement_cutoff_weekend_and_weekday():
    # Monday 06:00 ET: newest announcement was Sunday 20:00 ET covering Friday's 14:00 deadline.
    mon = dt.datetime(2026, 11, 9, 11, 0, tzinfo=UTC)
    assert latest_announced_cutoff(mon) == dt.datetime(2026, 11, 6, 19, 0, tzinfo=UTC)
    # Tuesday 06:00 ET: Monday 20:00 announcement, Monday 14:00 deadline.
    tue = dt.datetime(2026, 11, 10, 11, 0, tzinfo=UTC)
    assert latest_announced_cutoff(tue) == dt.datetime(2026, 11, 9, 19, 0, tzinfo=UTC)
    # Saturday: Thursday's 20:00 announcement is the newest (nothing announced Fri/Sat).
    sat = dt.datetime(2026, 11, 14, 11, 0, tzinfo=UTC)
    assert latest_announced_cutoff(sat) == dt.datetime(2026, 11, 12, 19, 0, tzinfo=UTC)


def test_window_from_watermark_and_empty_on_weekend():
    f = ArxivFetcher(["quant-ph"], log=lambda *_: None)
    wm = dt.datetime(2026, 11, 5, 19, 0, tzinfo=UTC)
    start, end = f.window(wm, dt.datetime(2026, 11, 9, 11, 0, tzinfo=UTC))
    assert (start, end) == (wm, dt.datetime(2026, 11, 6, 19, 0, tzinfo=UTC))
    # Nothing new on Saturday after Friday's run: start >= end → fetch() returns no items, no watermark change.
    res = ArxivFetcher(["quant-ph"], log=lambda *_: None).fetch(
        dt.datetime(2026, 11, 5, 19, 0, tzinfo=UTC), dt.datetime(2026, 11, 7, 11, 0, tzinfo=UTC))
    assert res.items == [] and res.complete_until is None and res.error is None
