"""Calendar writes the owl drafts and the owner confirms: checks, writable calendars only, Google calls, the local row."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from apps.calendar import write
from core import db

LA = ZoneInfo("America/Los_Angeles")


class FakeGoogle:
    def __init__(self):
        self.calls = []

    def _get(self, path, **params):
        return {"items": [{"id": "primary-id", "primary": True, "accessRole": "owner", "summary": "me@example.com"},
                          {"id": "plassys-id", "accessRole": "owner", "summary": "Plassys"},
                          {"id": "hol-id", "accessRole": "reader", "summary": "Holidays in United States"}]}

    def write(self, method, path, body):
        self.calls.append((method, path, body))
        return {"id": "new-ev", "iCalUID": "new-ev@google.com", "etag": "e1"}


@pytest.fixture
def conn(tmp_path, monkeypatch):
    c = db.connect(tmp_path / "t.sqlite")
    db.init(c)
    write.CLIENT = FakeGoogle()
    check = write.check  # the dates below were written in mid-November 2026: apply() checks them against that day, not the clock
    monkeypatch.setattr(write, "check", lambda d, tz, today=None: check(d, tz, today or dt.date(2026, 11, 14)))
    yield c
    write.CLIENT = None


def test_check_cleans_and_refuses():
    d = write.check({"action": "add", "title": "Fridge check", "date": "2026-11-20", "start": "14:00"}, LA, dt.date(2026, 11, 12))
    assert d["end"] == "15:00" and not d["all_day"]
    assert write.check({"action": "add", "title": "Trip", "date": "2026-11-20", "all_day": True, "start": "09:00"}, LA, dt.date(2026, 11, 12))["start"] == ""
    for bad in ({"action": "drop"}, {"action": "edit", "date": "2026-11-20"}, {"action": "add", "title": "x", "date": "Nov 20"},
                {"action": "add", "title": "x", "date": "2026-11-20", "start": "15:00", "end": "14:00"},
                {"action": "add", "title": "x", "date": "2020-01-01", "start": "10:00"}):
        with pytest.raises(write.WriteError):
            write.check(bad, LA, dt.date(2026, 11, 12))


def test_add_writes_to_google_and_shows_locally(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=2)).isoformat()
    out = write.apply(conn, {"action": "add", "calendar": "Plassys", "title": "Fridge check", "date": day, "start": "14:00", "end": "14:30"})
    method, path, body = write.CLIENT.calls[-1]
    assert method == "POST" and path == "/calendars/plassys-id/events" and body["summary"] == "Fridge check"
    assert body["start"] == {"dateTime": f"{day}T14:00:00", "timeZone": "America/Los_Angeles"}
    assert out["calendar"] == "Plassys"
    row = conn.execute("SELECT calendar, summary, href FROM events").fetchone()
    assert tuple(row) == ("Google · Plassys", "Fridge check", "new-ev")
    with pytest.raises(write.WriteError, match="not one of your writable"):
        write.apply(conn, {"action": "add", "calendar": "Holidays in United States", "title": "x", "date": day, "all_day": True})


def test_edit_patches_the_event_and_only_on_own_calendars(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=3)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u1', 'Group meeting', 0, ?, ?, 'ev-1'), ('Stanford · Work', 'u2', 'Seminar', 0, ?, ?, 'x')",
                 (f"{day}T20:00:00Z", f"{day}T21:00:00Z", f"{day}T22:00:00Z", f"{day}T23:00:00Z"))
    conn.commit()
    gid, sid = (r[0] for r in conn.execute("SELECT id FROM events ORDER BY id"))
    write.apply(conn, {"action": "edit", "ref": gid, "date": day, "start": "13:30", "end": "14:30"})
    method, path, body = write.CLIENT.calls[-1]
    assert method == "PATCH" and path == "/calendars/primary-id/events/ev-1" and "summary" not in body  # the title is kept
    assert conn.execute("SELECT summary FROM events WHERE id = ?", (gid,)).fetchone()[0] == "Group meeting"
    with pytest.raises(write.WriteError, match="read-only"):
        write.apply(conn, {"action": "edit", "ref": sid, "date": day, "start": "10:00"})


def test_edit_from_the_page_changes_or_clears_the_notes_and_place(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=3)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, location, description, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u5', 'Cooldown', 'B12', 'old notes', 0, ?, ?, 'ev-5')", (f"{day}T20:00:00Z", f"{day}T21:00:00Z"))
    conn.commit()
    ref = conn.execute("SELECT id FROM events").fetchone()[0]
    base = {"action": "edit", "ref": ref, "title": "Cooldown", "date": day, "start": "12:00", "end": "13:00"}
    write.apply(conn, base | {"location": "B12", "exact": True, "notes": "Fridge 3, check the PT\nthen log it"})
    body = write.CLIENT.calls[-1][2]
    assert body["description"] == "Fridge 3, check the PT\nthen log it" and body["location"] == "B12"
    write.apply(conn, base | {"location": "", "exact": True, "notes": ""})
    body = write.CLIENT.calls[-1][2]
    assert body["description"] == "" and body["location"] == ""  # emptied boxes clear them on Google
    assert tuple(conn.execute("SELECT location, description FROM events WHERE id = ?", (ref,)).fetchone()) == (None, None)
    write.apply(conn, base | {"location": ""})  # the owl's edits keep the old ways: no notes key, no place given
    assert "description" not in write.CLIENT.calls[-1][2] and "location" not in write.CLIENT.calls[-1][2]


def test_every_write_is_recorded(conn):
    import json
    day = (dt.date.today() + dt.timedelta(days=2)).isoformat()
    out = write.apply(conn, {"action": "add", "calendar": "Plassys", "title": "ZY Nb 50 nm", "date": day, "start": "09:00", "end": "11:00"}, login="owner@example.com")
    rows = conn.execute("SELECT action, calendar, google_id, before, after, by_login FROM event_writes ORDER BY id").fetchall()
    assert [tuple(r)[:3] for r in rows][-1] == ("add", "Google · Plassys", out["id"]) and rows[-1]["before"] is None
    assert json.loads(rows[-1]["after"])["title"] == "ZY Nb 50 nm" and rows[-1]["by_login"] == "owner@example.com"
    ref = conn.execute("SELECT id FROM events WHERE summary = 'ZY Nb 50 nm'").fetchone()[0]
    write.apply(conn, {"action": "edit", "ref": ref, "date": day, "start": "10:00", "end": "12:00"})
    last = conn.execute("SELECT action, before FROM event_writes ORDER BY id DESC LIMIT 1").fetchone()
    assert last["action"] == "edit" and json.loads(last["before"])["summary"] == "ZY Nb 50 nm"



def test_delete_removes_the_event_after_confirmation_and_records_it(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=4)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u3', 'Phone call', 0, ?, ?, 'ev-3'), ('Google · LINQS Meetings Calendar', 'u4', 'Group', 0, ?, ?, 'ev-4')",
                 (f"{day}T06:00:00Z", f"{day}T06:20:00Z", f"{day}T20:00:00Z", f"{day}T21:00:00Z"))
    conn.commit()
    mine, shared = (r[0] for r in conn.execute("SELECT id FROM events ORDER BY id"))
    assert write.check({"action": "delete", "ref": mine}, LA)["date"] == ""
    out = write.apply(conn, {"action": "delete", "ref": mine, "date": day}, login="o@example.com")
    method, path, body = write.CLIENT.calls[-1]
    assert method == "DELETE" and path == "/calendars/primary-id/events/ev-3" and body is None
    assert out["title"] == "Phone call" and out["date"] == day
    assert conn.execute("SELECT COUNT(*) FROM events WHERE id = ?", (mine,)).fetchone()[0] == 0
    rec = conn.execute("SELECT action, before FROM event_writes ORDER BY id DESC LIMIT 1").fetchone()
    assert rec["action"] == "delete" and "Phone call" in rec["before"]
    with pytest.raises(write.WriteError, match="read-only"):
        write.apply(conn, {"action": "delete", "ref": shared})
    with pytest.raises(write.WriteError):
        write.check({"action": "delete"}, LA)


def test_an_event_over_several_days_is_one_event(conn):
    d = write.check({"action": "add", "title": "Workshop", "date": "2026-11-19", "end_date": "2026-11-20", "all_day": True}, LA, dt.date(2026, 11, 12))
    assert d["end_date"] == "2026-11-20"
    with pytest.raises(write.WriteError):
        write.check({"action": "add", "title": "W", "date": "2026-11-19", "end_date": "2026-11-18", "all_day": True}, LA, dt.date(2026, 11, 12))
    assert write.check({"action": "add", "title": "W", "date": "2026-11-19", "end_date": "2026-11-19", "all_day": True}, LA, dt.date(2026, 11, 12))["end_date"] == ""
    d0, d1, d2 = ((dt.date.today() + dt.timedelta(days=n)).isoformat() for n in (7, 8, 9))  # apply() checks against today
    out = write.apply(conn, {"action": "add", "title": "Workshop", "date": d0, "end_date": d1, "all_day": True})
    body = write.CLIENT.calls[-1][2]
    assert body["start"] == {"date": d0} and body["end"] == {"date": d2} and out["end_date"] == d1
    assert conn.execute("SELECT end_utc FROM events WHERE summary = 'Workshop'").fetchone()[0] == d2
    write.apply(conn, {"action": "add", "title": "Trip", "date": d0, "end_date": d2, "start": "18:00", "end": "09:00"})
    assert write.CLIENT.calls[-1][2]["end"]["dateTime"] == f"{d2}T09:00:00"
    # the Calendar page's form (request #29): a timed event from one day to another, through the page route's shape
    out = write.apply(conn, {"action": "add", "title": "Run", "date": d0, "end_date": d1, "start": "22:00", "end": "02:00"}, source="page")
    assert out["end_date"] == d1 and write.CLIENT.calls[-1][2]["start"]["dateTime"] == f"{d0}T22:00:00"


def test_events_the_owner_made_are_never_set_aside(conn):
    from apps.calendar import store
    ids = iter(["g-fab", "g-seminar"])
    write.CLIENT.write = lambda method, path, body: {"id": (i := next(ids)), "iCalUID": i + "@google.com", "etag": "e"}  # one id per event
    write.apply(conn, {"action": "add", "title": "Fab start", "date": "2026-11-20", "start": "19:00", "end": "22:00"}, login="owner@example.com")
    conn.execute("UPDATE events SET priority = 2 WHERE summary = 'Fab start'")
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href, priority) VALUES ('Google · Gmail', 'x', 'Spam', 0, '2026-11-20T20:00:00Z', '2026-11-20T21:00:00Z', 'other', 2)")
    rows = {r["summary"]: r for r in store.listing(conn, dt.date(2026, 11, 20), dt.date(2026, 11, 20), LA)}
    assert rows["Fab start"]["priority"] == store.OWNER_MADE_FLOOR and rows["Fab start"]["mine"]
    assert rows["Spam"]["priority"] == 2 and not rows["Spam"].get("mine")
    write.apply(conn, {"action": "add", "title": "Seminar", "date": "2026-11-20", "start": "10:00"}, login="mailbox")
    conn.execute("UPDATE events SET priority = 2 WHERE summary = 'Seminar'")
    seminar = next(r for r in store.listing(conn, dt.date(2026, 11, 20), dt.date(2026, 11, 20), LA) if r["summary"] == "Seminar")
    assert seminar["priority"] == 2  # a mailbox write alone does not count; its calendar does (set_own)


def test_everything_on_the_owners_own_calendars_stays(conn):
    from apps.calendar import store
    for cal, uid in (("Google · Plassys", "p"), ("Google · From the agent", "m"), ("Google · LINQS Meetings Calendar", "l")):
        conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href, priority) VALUES (?, ?, ?, 0, '2026-11-20T20:00:00Z', '2026-11-20T21:00:00Z', ?, 2)",
                     (cal, uid, uid, uid))
    store.set_own(conn, ["Google · Plassys"])  # stands in for the primary calendar here
    pr = {r["summary"]: r["priority"] for r in store.listing(conn, dt.date(2026, 11, 20), dt.date(2026, 11, 20), LA)}
    assert pr == {"p": store.OWNER_MADE_FLOOR, "m": store.OWNER_MADE_FLOOR, "l": 2}  # From the agent is never filtered again; others are ranked


def test_only_the_primary_calendar_is_the_owners():
    from apps.calendar import google
    c = google.Client.__new__(google.Client)
    c._get = lambda path, **kw: {"items": [{"id": "me", "primary": True, "accessRole": "owner"},
                                            {"id": "q", "summary": "QUAC", "accessRole": "owner"},
                                            {"id": "a", "summary": "From the agent", "accessRole": "owner"}]}
    assert {x.name: x.own for x in c.calendars()} == {"Gmail": True, "QUAC": False, "From the agent": False}


def test_thumbs_down_removes_a_contained_event_and_undo_puts_it_back(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=3)).isoformat()
    write.CLIENT._get = lambda path, **p: {"items": [{"id": "fta-id", "accessRole": "owner", "summary": "From the agent"},
                                                     {"id": "primary-id", "primary": True, "accessRole": "owner"}]}
    for cal, href in (("Google · From the agent", "g-old"), ("Google · Gmail", "g-mine")):
        conn.execute("INSERT INTO events(calendar, uid, recurrence_id, summary, all_day, start_utc, end_utc, href, etag)"
                     " VALUES (?, ?, '', 'WeGreened webinar', 0, ?, ?, ?, 'e')", (cal, href, f"{day}T18:00:00Z", f"{day}T19:00:00Z", href))
    conn.execute("INSERT INTO event_feedback(google_id, calendar, summary, verdict) VALUES ('g-old', 'Google · From the agent', 'x', -1)")
    with pytest.raises(write.WriteError):
        write.remove_contained(conn, "g-mine", "From the agent")  # the owner's own calendars are never touched
    out = write.remove_contained(conn, "g-old", "From the agent")
    assert write.CLIENT.calls[-1][0] == "DELETE" and "g-old" in write.CLIENT.calls[-1][1]
    assert not conn.execute("SELECT 1 FROM events WHERE href = 'g-old'").fetchone()
    back = write.restore(conn, out["write_id"])
    method, path, body = write.CLIENT.calls[-1]
    assert method == "POST" and "fta-id" in path and body["summary"] == "WeGreened webinar"
    assert back["start"] == dt.datetime.fromisoformat(f"{day}T18:00:00+00:00").astimezone(LA).strftime("%H:%M")
    assert not conn.execute("SELECT 1 FROM event_feedback").fetchone()  # the 👎 is lifted; there was no note to keep
    with pytest.raises(write.WriteError):
        write.restore(conn, out["write_id"])


def test_turned_down_events_wait_in_the_folded_list_until_put_back(conn):
    import json

    from apps.calendar import build as cbuild
    now = dt.datetime(2026, 11, 17, 9, 0, tzinfo=LA)
    before = {"summary": "Bargaining rally", "location": None, "all_day": 0, "start_utc": "2026-11-18T20:00:00Z", "end_utc": "2026-11-18T21:00:00Z"}
    conn.execute("INSERT INTO event_feedback(google_id, calendar, summary, verdict) VALUES ('g9', 'Google · From the agent', 'Bargaining rally', -1)")
    wid = conn.execute("INSERT INTO event_writes(action, calendar, google_id, before, after) VALUES ('delete', 'Google · From the agent', 'g9', ?, '{}')",
                       (json.dumps(before),)).lastrowid
    got = cbuild.turned_down(conn, LA, 14, now)
    assert [(e["summary"], e["date"], e["when"], e["write_id"]) for e in got] == [("Bargaining rally", "Tomorrow", "12:00", wid)]
    conn.execute("INSERT INTO event_writes(action, calendar, google_id, after) VALUES ('restore', 'Google · From the agent', ?, '{}')", (str(wid),))
    assert cbuild.turned_down(conn, LA, 14, now) == []


def test_a_highlight_follows_its_event_occurrence_across_syncs(conn):
    from apps.calendar import build as cbuild
    now = dt.datetime(2026, 11, 17, 8, 0, tzinfo=LA)
    row = ("Stanford · Work", "u1", "Reply to Uli", 0, "2026-11-17T18:00:00Z", "2026-11-17T19:00:00Z")
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES (?,?,?,?,?,?)", row)
    key = cbuild.mark_key({"calendar": row[0], "uid": row[1], "start_utc": row[4]})
    conn.execute("INSERT INTO event_marks(key, color) VALUES (?, 'red')", (key,))
    conn.execute("DELETE FROM events")  # a fresh sync: the row comes back with a new id
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES (?,?,?,?,?,?)", row)
    ev = cbuild.days(conn, LA, 2, now)[0]["events"][0]
    assert ev["mark"] == "red" and ev["box"]["mark"] == "red" and ev["box"]["mark_key"] == key


def test_owl_and_agent_events_have_a_default_highlight_the_owner_can_override(conn):
    from apps.calendar import build as cbuild
    now = dt.datetime(2026, 11, 18, 8, 0, tzinfo=LA)
    for cal, uid in (("Google · Gmail", "a"), ("Google · Gmail", "mine"), ("Google · From the agent", "b"), ("Stanford · Work", "c")):
        conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES (?,?,?,0,'2026-11-18T18:00:00Z','2026-11-18T19:00:00Z',?)", (cal, uid, uid, "g-" + uid))
    conn.execute("INSERT INTO event_writes(action, calendar, google_id, after, by_login, source) VALUES ('add', 'Google · Gmail', 'g-a', '{}', 'me', 'owl')")
    marks = {e["summary"]: e["mark"] for e in cbuild.days(conn, LA, 1, now)[0]["events"]}
    assert marks == {"a": "green", "mine": "", "b": "amber", "c": ""}  # green only for what the owl added
    conn.execute("INSERT INTO event_marks(key, color) VALUES (?, 'none')", (cbuild.mark_key({"calendar": "Google · Gmail", "uid": "a", "start_utc": "2026-11-18T18:00:00Z"}),))
    conn.execute("INSERT INTO event_marks(key, color) VALUES (?, 'red')", (cbuild.mark_key({"calendar": "Google · From the agent", "uid": "b", "start_utc": "2026-11-18T18:00:00Z"}),))
    marks = {e["summary"]: e["mark"] for e in cbuild.days(conn, LA, 1, now)[0]["events"]}
    assert marks == {"a": "", "mine": "", "b": "red", "c": ""}  # the owner's pick wins: none clears a default, a colour replaces it


def test_identical_events_on_one_calendar_show_once_and_spans_say_which_day(conn):
    from apps.calendar import build as cbuild
    now = dt.datetime(2026, 11, 28, 8, 0, tzinfo=LA)
    for uid in ("x1", "x2"):  # two mails about one booking
        conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES ('Google · From the agent', ?, 'Flight DL1732', 0, '2026-11-28T20:00:00Z', '2026-11-28T21:00:00Z')", (uid,))
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES ('Google · Gmail', 'y', 'Flight DL1732', 0, '2026-11-28T20:00:00Z', '2026-11-28T21:00:00Z')")
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES ('Google · LINQS', 'z', 'Away', 1, '2026-11-26', '2026-12-01')")
    evs = cbuild.days(conn, LA, 1, now)[0]["events"]
    flights = [e for e in evs if e["summary"] == "Flight DL1732"]
    assert [(e["calendar"], e.get("copies")) for e in flights] == [("Google · From the agent", 2), ("Google · Gmail", None)]  # other calendars stay
    assert next(e for e in evs if e["summary"] == "Away")["when"] == "day 3 of 5"



def test_an_all_day_event_given_a_time_clears_its_date(conn):
    """The owner's Save change did nothing (2026-12-04): Google merges an edit into the stored event, so an all-day event
    given a time kept its date beside it and Google answered HTTP 400. The edit clears the other kind of time."""
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=5)).isoformat()
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u9', 'Nelson and Pau party', 1, ?, ?, 'ev-9')", (day, nxt))
    conn.commit()
    eid = conn.execute("SELECT id FROM events WHERE uid = 'u9'").fetchone()[0]
    write.apply(conn, {"action": "edit", "ref": eid, "title": "Send-off", "date": day, "start": "17:30", "end": "20:30",
                       "location": "Alpine Inn"})
    method, _, body = write.CLIENT.calls[-1]
    assert method == "PATCH" and body["start"] == {"dateTime": f"{day}T17:30:00", "timeZone": "America/Los_Angeles", "date": None}
    assert body["end"]["date"] is None and body["summary"] == "Send-off" and body["location"] == "Alpine Inn"
    write.apply(conn, {"action": "edit", "ref": eid, "date": day, "all_day": True})
    body = write.CLIENT.calls[-1][2]
    assert body["start"] == {"date": day, "dateTime": None} and body["end"] == {"date": nxt, "dateTime": None}
    write.apply(conn, {"action": "add", "title": "Fridge check", "date": day, "start": "14:00"})
    assert "date" not in write.CLIENT.calls[-1][2]["start"]  # a new event sends only its own kind of time


def test_a_refused_write_says_googles_reason():
    from apps.calendar import google

    class R:
        def __init__(self, status, body):
            self.status_code, self._b = status, body

        def json(self):
            return self._b

    assert google._why(R(400, {"error": {"message": "Invalid start time."}})) == " (Invalid start time.)"
    assert google._why(R(400, {})) == ""


def test_a_card_finds_its_event_after_it_was_renumbered(conn):
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=6)).isoformat()
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u7', 'Nelson and Pau party', 1, ?, ?, 'ev-7')", (day, nxt))
    conn.commit()
    eid = conn.execute("SELECT id FROM events WHERE uid = 'u7'").fetchone()[0]
    assert write.find(conn, eid)["id"] == eid
    assert write.find(conn, 999, {"gid": "ev-7", "on": "Gmail"})["id"] == eid  # a card made since cards keep the Google id
    assert write.find(conn, 999, {"was": "Nelson and Pau party", "date": day})["id"] == eid  # an older card: its title and day
    assert write.find(conn, 999, {"was": "Nelson and Pau party", "date": nxt}) is None and write.find(conn, 999) is None
    write.apply(conn, {"action": "edit", "ref": 999, "was": "Nelson and Pau party", "date": day, "start": "17:30", "end": "20:30",
                       "title": "Send-off"})
    assert write.CLIENT.calls[-1][1] == "/calendars/primary-id/events/ev-7"
    assert tuple(conn.execute("SELECT summary, all_day FROM events WHERE id = ?", (eid,)).fetchone()) == ("Send-off", 0)  # under its own number


def test_the_owls_card_keeps_how_it_finds_its_event_through_the_route(conn):
    """Request #45: the owl's card for #106443 (all day to 17:30-20:30 at the Alpine Inn) failed on Confirm. The card
    keeps the event's Google id so it is found after a sync renumbers it, but the route's model dropped gid, on and was,
    so only the old number reached write.apply. The route now keeps them, and the edit goes through."""
    from core.web.api import EventIn
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=7)).isoformat()
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES"
                 " ('Google · Gmail', 'u8', 'Nelson and Pau party', 1, ?, ?, 'ev-8')", (day, nxt))
    conn.commit()
    eid = conn.execute("SELECT id FROM events WHERE uid = 'u8'").fetchone()[0]
    card = {"action": "edit", "ref": eid + 500, "calendar": "Gmail", "title": "Send-off for Yun, Pau and Nelson", "date": day,
            "end_date": "", "start": "17:30", "end": "20:30", "all_day": False, "location": "Alpine Inn, 3915 Alpine Rd, Portola Valley",
            "was": "Nelson and Pau party", "gid": "ev-8", "on": "Gmail"}  # as briefing.js posts the kept draft
    sent = EventIn(**card).model_dump()
    assert (sent["gid"], sent["on"], sent["was"]) == ("ev-8", "Gmail", "Nelson and Pau party")
    out = write.apply(conn, sent)
    method, path, body = write.CLIENT.calls[-1]
    assert method == "PATCH" and path == "/calendars/primary-id/events/ev-8"
    assert body["start"]["dateTime"] == f"{day}T17:30:00" and body["start"]["date"] is None and body["end"]["date"] is None
    assert body["location"] == "Alpine Inn, 3915 Alpine Rd, Portola Valley" and out["start"] == "17:30" and out["end"] == "20:30"
    row = conn.execute("SELECT summary, all_day, location FROM events WHERE id = ?", (eid,)).fetchone()
    assert tuple(row) == ("Send-off for Yun, Pau and Nelson", 0, "Alpine Inn, 3915 Alpine Rd, Portola Valley")


def test_an_event_heard_from_mail_tells_the_owl_it_was_added(conn, monkeypatch):
    import json

    from apps.calendar import signals as csig
    from core import signals
    from apps.calendar import build as cbuild
    from apps.calendar import policy
    monkeypatch.setattr(write, "writable", lambda client: {"From the agent": "fta-id"})
    # the handler ranks and rebuilds the Work pages after a write: never from a test's database into the live site
    # (2026-12-12: this test blanked the owner's Calendar page twice before these two lines)
    monkeypatch.setattr(cbuild, "build", lambda *a, **k: None)
    monkeypatch.setattr(policy, "rank_new", lambda *a, **k: None)
    day = (dt.datetime.now(LA).date() + dt.timedelta(days=5)).isoformat()
    ev = {"title": "Cleanroom winter closure", "date": day, "start": "18:00", "end": "19:00", "location": "Spilker", "description": ""}
    signals.send(conn, "event.found", ev, sender="mailbox", origin="outside", key="m1")
    signals.deliver(conn, handlers={("calendar", "event.found"): csig.on_event_found}, log=lambda *_: None)
    row = conn.execute("SELECT payload, origin, hop FROM signals WHERE kind = 'event.written'").fetchone()
    p = json.loads(row["payload"])
    assert (p["action"], p["title"], p["date"], p["start"], p["calendar"]) == ("added", "Cleanroom winter closure", day, "18:00", "From the agent")
    assert row["origin"] == "outside" and row["hop"] == 1  # the mail's words keep the mail's label (constitution rule 8)
