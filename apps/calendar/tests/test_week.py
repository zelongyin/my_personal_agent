"""The week view's layout (build.lay_out, build.timegrid): overlaps side by side, near-touching events share a column,
an event widens over free columns, and long timed events ride in the day's strip."""
import datetime as dt
from zoneinfo import ZoneInfo

from apps.calendar import build

TZ = ZoneInfo("America/Los_Angeles")


def ev(s, f):
    return {"s": s, "f": f}


def test_overlaps_split_and_touching_share():
    a, b, c = ev(600, 695), ev(690, 780), ev(960, 1020)  # 10:00–11:35 and 11:30–13:00 overlap 5 min; 16:00 alone
    build.lay_out([a, b, c])
    assert a["w"] == b["w"] == c["w"] == 100 and a["left"] == b["left"] == 0


def test_real_overlap_and_widening():
    a, b, c = ev(600, 720), ev(630, 660), ev(690, 720)  # a long one beside two that do not meet
    build.lay_out([a, b, c])
    assert (a["left"], a["w"]) == (0, 50) and (b["left"], b["w"]) == (50, 50) and (c["left"], c["w"]) == (50, 50)
    x, y, z = ev(600, 660), ev(600, 630), ev(600, 615)  # three at once: thirds
    build.lay_out([x, y, z])
    assert sorted(e["w"] for e in (x, y, z)) == [33.33] * 3


def test_long_timed_event_sits_on_the_grid_cut_to_each_day():
    def t(d, h):
        return dt.datetime(2026, 12, d, h, tzinfo=TZ)
    over = {"all_day": False, "start": t(6, 22), "end": t(7, 17), "summary": "booking"}
    short = {"all_day": False, "start": t(7, 16), "end": t(7, 17), "summary": "meeting"}
    g = build.timegrid([{"day": "2026-12-06", "label": "Sun", "date": "Sun Dec 6", "events": [over]},
                        {"day": "2026-12-07", "label": "Mon", "date": "Mon Dec 7", "events": [over, short]}])
    assert not g["cols"][0]["allday"] and not g["cols"][1]["allday"]  # only all-day events ride at the top (owner, 2026-12-07)
    sun, = g["cols"][0]["timed"]
    assert (sun["s"], sun["f"]) == (22 * 60, 24 * 60)
    assert sorted(e["summary"] for e in g["cols"][1]["timed"]) == ["booking", "meeting"]
    assert min(e["s"] for e in g["cols"][1]["timed"]) == 0
    assert g["hours"] == list(range(24))  # the whole day, zoomed on the page (owner, 2026-12-07)


def test_a_long_event_is_a_band_that_does_not_push_others_aside():
    def t(h, m=0):
        return dt.datetime(2026, 12, 8, h, m, tzinfo=TZ)
    long = {"all_day": False, "start": t(12, 30), "end": t(20, 30), "summary": "ZY-JJ"}
    talk = {"all_day": False, "start": t(15, 30), "end": t(16, 30), "summary": "AP colloquium"}
    late = {"all_day": False, "start": t(21), "end": t(22), "summary": "call"}
    g = build.timegrid([{"day": "2026-12-08", "label": "Tue", "date": "Tue Dec 8", "events": [long, talk, late]}])
    ev = {e["summary"]: e for e in g["cols"][0]["timed"]}
    assert ev["ZY-JJ"].get("band") and ev["ZY-JJ"]["w"] == 100
    assert ev["AP colloquium"]["w"] == 100 and ev["AP colloquium"]["on_band"]  # full width, set in on the band (owner, 2026-12-07)
    assert not ev["call"]["on_band"]
