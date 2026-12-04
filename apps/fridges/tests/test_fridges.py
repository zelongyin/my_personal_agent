"""The fridges piece: shaping the lab's fleet JSON, the page, and a lab site that is down."""
import json

import httpx
import pytest

from apps.fridges import build as fb
from apps.fridges import fleet

NOW = 100_000.0  # any clock; ages are measured against raw()["now"]


def cryo(cid, name, phase="base", base_k=0.012, last=None, alarms=(), error="", loc="SB01", now=NOW):
    return {"id": cid, "name": name, "type": "Bluefors", "location": loc, "phase": phase, "error": error,
            "message": "", "last_data": now if last is None else last, "alarms": list(alarms),
            "roles": {"base": {"label": "MXC", "unit": "K", "kind": "temperature", "value": base_k},
                      "still": {"label": "Still", "unit": "K", "kind": "temperature", "value": 0.9}}}


def raw(*cs, now=NOW):
    return {"now": now, "cryostats": list(cs)}


# --- reading the numbers --------------------------------------------------------------------

@pytest.mark.parametrize("value,unit,want", [
    (0.0232699, "K", "23.3 mK"), (0.9, "K", "900.0 mK"), (4.2, "K", "4.2 K"),
    (295.449, "K", "295 K"), (None, "K", "–"), (5.31e-06, "mbar", "5.31e-06 mbar"),
])
def test_a_temperature_reads_as_a_physicist_writes_it(value, unit, want):
    assert fleet.temp(value, unit) == want


def test_age_in_words():
    assert fleet.age_text(0.4) == "just now" and fleet.age_text(3) == "3 min ago"
    assert fleet.age_text(200) == "3 h ago" and fleet.age_text(5000) == "3 d ago"
    assert fleet.age_text(None) == "–"


# --- the order: worst news first ------------------------------------------------------------

def test_rows_are_sorted_by_what_is_wrong_not_by_name():
    rows = fleet.shape(raw(
        cryo("a", "Able"),                                   # fine, at base
        cryo("z", "Zulu", phase="warm", base_k=300),         # fine, warm
        cryo("s", "Stale", last=NOW - 40 * 60),              # no reading for 40 minutes
        cryo("e", "Err", error="collector offline"),         # an error
        cryo("m", "Alarmed", alarms=[{"id": 1}]),            # an alarm
    ))
    assert [r["name"] for r in rows] == ["Alarmed", "Err", "Stale", "Able", "Zulu"]
    assert rows[2]["stale"] is True and rows[0]["n_alarms"] == 1


def test_stale_is_measured_against_the_setting():
    one = raw(cryo("a", "Able", last=NOW - 25 * 60))
    assert fleet.shape(one, stale_minutes=20)[0]["stale"] is True
    assert fleet.shape(one, stale_minutes=30)[0]["stale"] is False


def test_summary_counts_what_the_heading_says():
    rows = fleet.shape(raw(cryo("a", "A"), cryo("b", "B", phase="warm", base_k=300), cryo("c", "C", alarms=[{}])))
    assert fleet.summary(rows) == {"n": 3, "at_base": 2, "alarms": 1, "stale": 0, "errors": 0}


def test_a_cryostat_with_no_base_reading_does_not_break_the_row():
    r = fleet.shape({"now": NOW, "cryostats": [{"id": "x", "name": "X", "roles": {}}]})[0]
    assert r["base"] is None and r["others"] == [] and r["name"] == "X"


# --- fetching -------------------------------------------------------------------------------

def test_fetch_rejects_an_answer_that_is_not_the_fleet():
    c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"oops": 1})))
    with pytest.raises(ValueError):
        fleet.fetch(c, "https://lab.test")
    c2 = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(httpx.HTTPStatusError):
        fleet.fetch(c2, "https://lab.test")


def test_fetch_reads_the_fleet_endpoint():
    seen = []

    def handler(r):
        seen.append(str(r.url))
        return httpx.Response(200, json=raw(cryo("a", "A")))

    got = fleet.fetch(httpx.Client(transport=httpx.MockTransport(handler)), "https://lab.test/")
    assert seen == ["https://lab.test/api/fleet"] and len(got["cryostats"]) == 1


# --- the page -------------------------------------------------------------------------------

def test_the_page_is_built_from_the_snapshot_not_the_network(tmp_path):
    snap = tmp_path / "f.json"
    snap.write_text(json.dumps({"taken_at": NOW, "fleet": raw(cryo("a", "Able"), cryo("m", "Bad", alarms=[{}]))}))
    out = fb.build(None, site_root=tmp_path / "site", log=lambda *_: None, snap_path=snap)
    assert {p.name for p in out} == {"fridges.html", "fridges.css"}
    page = (tmp_path / "site" / "private" / "fridges.html").read_text()
    assert "Able" in page and "Bad" in page
    assert page.index("Bad") < page.index("Able")          # the alarm is listed first
    assert "1 alarm" in page
    assert not (tmp_path / "site" / "public").exists()     # private only


def test_a_page_built_before_the_first_run_says_so(tmp_path):
    out = fb.build(None, site_root=tmp_path / "site", log=lambda *_: None, snap_path=tmp_path / "missing.json")
    page = (tmp_path / "site" / "private" / "fridges.html").read_text()
    assert "No reading yet" in page and len(out) == 2


def test_a_lab_site_that_is_down_keeps_the_last_reading_on_the_page(tmp_path):
    snap = tmp_path / "f.json"
    snap.write_text(json.dumps({"taken_at": NOW, "fleet": raw(cryo("a", "Able")),
                                "error": "ConnectError: no route"}))
    fb.build(None, site_root=tmp_path / "site", log=lambda *_: None, snap_path=snap)
    page = (tmp_path / "site" / "private" / "fridges.html").read_text()
    assert "Able" in page and "Last check failed" in page and "ConnectError" in page


# --- the trend half of the stat tile ---------------------------------------------------------

def series(values, step=900.0):
    return {"t": [NOW - step * (len(values) - 1 - i) for i in range(len(values))], "v": list(values)}


def test_spark_draws_a_path_with_the_last_point_marked():
    s = fleet.spark(series([1.0, 2.0, 3.0]), w=100, h=20, pad=2)
    assert s["d"].startswith("M2.0,18.0") and s["d"].count("L") == 2
    assert (s["x2"], s["y2"]) == (98.0, 2.0)                    # last point, top of the band
    assert (s["lo"], s["hi"], s["last"], s["change"]) == (1.0, 3.0, 3.0, 2.0)


def test_too_little_history_draws_nothing():
    assert fleet.spark(None) is None and fleet.spark({"v": []}) is None and fleet.spark({"v": [1.0]}) is None


def test_a_flat_trace_runs_down_the_middle_not_along_an_edge():
    s = fleet.spark(series([0.02, 0.02, 0.02]), w=100, h=20, pad=2)
    assert "10.0" in s["d"] and s["y2"] == 10.0                 # mid-height, not the floor


def test_noise_on_a_big_value_is_drawn_flat():
    """295.0 to 295.7 K is a tenth of a percent; autoscaling it drew a mountain range out of nothing."""
    wobble = [295.0, 295.7, 295.1, 295.6, 295.3]
    s = fleet.spark(series(wobble), w=100, h=20, pad=2)
    assert s["y2"] == 10.0 and set(p.split(",")[1] for p in s["d"].replace("M", "").split(" L")) == {"10.0"}
    # the same relative wobble on a cold fridge is real and is drawn
    cold = fleet.spark(series([0.020, 0.0207, 0.0201, 0.0206, 0.0203]), w=100, h=20, pad=2)
    assert len({p.split(",")[1] for p in cold["d"].replace("M", "").split(" L")}) > 1


@pytest.mark.parametrize("value,change,want", [
    (0.0233, 0.0011, "+1.1 mK"),      # at base, a millikelvin move
    (0.0262, 0.00002, "steady"),      # below the threshold
    (98.57, 1.4, "+1.4 K"),           # warm: not "+1400 mK"
    (295.3, -0.34, "-0.3 K"),
    (0.0794, -4.5119, "-4.5 K"),      # mid-cooldown: the move is big even though the value is small
    (0.0182, -0.2295, "-229.5 mK"),
])
def test_the_change_is_written_in_the_scale_of_what_it_sits_beside(value, change, want):
    assert fleet.change_text(change, "K", value) == want


def test_the_page_carries_a_sparkline_and_its_change(tmp_path):
    snap = tmp_path / "f.json"
    snap.write_text(json.dumps({"taken_at": NOW, "fleet": raw(cryo("a", "Able", base_k=0.0233)),
                                "sparks": {"a": {"base": series([0.0222, 0.0228, 0.0233])}}}))
    fb.build(None, site_root=tmp_path / "site", log=lambda *_: None, snap_path=snap)
    page = (tmp_path / "site" / "private" / "fridges.html").read_text()
    assert 'class="spk"' in page and "+1.1 mK" in page
    assert 'class="fr-chart"' in page and "24 h" in page       # the same trace, opened out


def test_a_warm_fridge_names_the_channel_its_number_came_from(tmp_path):
    """Four of the five warm cryostats read 0.1-101 K on the base thermometer beside 295 K plates: the sensor is
    out of its calibrated range, so "120.6 mK" under a WARM chip reads as a working fridge unless the channel is named."""
    snap = tmp_path / "f.json"
    snap.write_text(json.dumps({"taken_at": NOW, "fleet": raw(cryo("w", "Whistler", phase="warm", base_k=0.1206),
                                                              cryo("c", "Cold", phase="base", base_k=0.0233))}))
    fb.build(None, site_root=tmp_path / "site", log=lambda *_: None, snap_path=snap)
    page = (tmp_path / "site" / "private" / "fridges.html").read_text()
    assert '<span class="sn">MXC</span>' in page          # the warm one says which thermometer
    assert page.count('class="sn"') == 1                  # the fridge at base does not need telling
