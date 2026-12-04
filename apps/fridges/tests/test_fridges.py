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
