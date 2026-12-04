import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from apps.calendar import build, ical, store
from apps.calendar import run as crun
from apps.calendar.caldav import Client
from core import db

LA = ZoneInfo("America/Los_Angeles")
FIX = Path(__file__).with_name("fixtures") / "sample.ics"


def fixture(today: dt.date) -> str:
    t = FIX.read_text()
    for k, d in (("{TODAY}", 0), ("{TOMORROW}", 1), ("{NEXTWEEK}", 7)):
        t = t.replace(k, (today + dt.timedelta(days=d)).strftime("%Y%m%d"))
    return t


def test_ical_reads_timed_allday_and_duration_events():
    evs = ical.events(fixture(dt.date(2026, 11, 12)), LA)
    assert [e.uid for e in evs] == ["group-meeting@fixture", "fridge-cooldown@fixture", "talk@fixture"]
    m, f, t = evs
    assert m.start == dt.datetime(2026, 11, 12, 10, 0, tzinfo=LA) and m.end.hour == 11 and not m.all_day
    assert m.description == "Weekly, bring the TWPA plots\nSecond line" and m.location == "Spilker 232"
    assert f.all_day and f.start == dt.date(2026, 11, 13) and f.end == dt.date(2026, 11, 14)  # zero-length all-day → one day
    assert t.start == dt.datetime(2026, 11, 19, 23, 0, tzinfo=dt.UTC) and t.end - t.start == dt.timedelta(minutes=90)
    assert t.url == "https://example.org/seminar"


def test_ical_skips_timezone_blocks_and_unknown_tzids():
    text = ("BEGIN:VCALENDAR\nBEGIN:VTIMEZONE\nTZID:GMT-0800\nBEGIN:STANDARD\nDTSTART:18831118T120702\nEND:STANDARD\nEND:VTIMEZONE\n"
            "BEGIN:VEVENT\nUID:x\nDTSTART;TZID=GMT-0800:20260101T090000\nSUMMARY:Odd zone\nEND:VEVENT\nEND:VCALENDAR\n")
    evs = ical.events(text, LA)
    assert len(evs) == 1 and evs[0].start.tzinfo is LA and evs[0].start.hour == 9


MULTISTATUS = '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">{}</d:multistatus>'


def transport(today: dt.date):
    ics = fixture(today).replace("&", "&amp;").replace("<", "&lt;")

    def handler(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if req.method == "PROPFIND" and p == "/":
            return httpx.Response(207, text=MULTISTATUS.format('<d:response><d:href>/</d:href><d:propstat><d:prop><d:current-user-principal><d:href>/1/principal/</d:href></d:current-user-principal></d:prop></d:propstat></d:response>'))
        if req.method == "PROPFIND" and p == "/1/principal/":
            return httpx.Response(207, text=MULTISTATUS.format('<d:response><d:href>/1/principal/</d:href><d:propstat><d:prop><c:calendar-home-set><d:href>https://p1.example.com:443/1/calendars/</d:href></c:calendar-home-set></d:prop></d:propstat></d:response>'))
        if req.method == "PROPFIND" and p == "/1/calendars/":
            return httpx.Response(207, text=MULTISTATUS.format(
                '<d:response><d:href>/1/calendars/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>'
                '<d:response><d:href>/1/calendars/work/</d:href><d:propstat><d:prop><d:displayname>Work</d:displayname><d:resourcetype><d:collection/><c:calendar/></d:resourcetype>'
                '<c:supported-calendar-component-set><c:comp name="VEVENT"/></c:supported-calendar-component-set></d:prop></d:propstat></d:response>'
                '<d:response><d:href>/1/calendars/todo/</d:href><d:propstat><d:prop><d:displayname>Reminders</d:displayname><d:resourcetype><d:collection/><c:calendar/></d:resourcetype>'
                '<c:supported-calendar-component-set><c:comp name="VTODO"/></c:supported-calendar-component-set></d:prop></d:propstat></d:response>'))
        if req.method == "REPORT" and p == "/1/calendars/work/":
            assert b"<c:expand" in req.content and b"time-range" in req.content
            return httpx.Response(207, text=MULTISTATUS.format(f'<d:response><d:href>/1/calendars/work/a.ics</d:href><d:propstat><d:prop><d:getetag>"7"</d:getetag><c:calendar-data>{ics}</c:calendar-data></d:prop></d:propstat></d:response>'))
        return httpx.Response(404)
    return httpx.MockTransport(handler)


def test_client_discovers_calendars_and_fetches_events():
    today = dt.date(2026, 11, 12)
    c = Client("me@example.com", "pw", base="https://caldav.example.com/", transport=transport(today))
    cals = c.calendars()
    assert [(x.name, x.has_events) for x in cals] == [("Work", True), ("Reminders", False)]
    assert cals[0].url == "https://p1.example.com:443/1/calendars/work/"
    objs = c.events(cals[0], dt.datetime(2026, 11, 11, tzinfo=LA), dt.datetime(2026, 11, 27, tzinfo=LA))
    assert len(objs) == 1 and objs[0][1] == '"7"' and "BEGIN:VEVENT" in objs[0][2]


def test_store_and_page(tmp_path, monkeypatch):
    today = dt.date(2026, 11, 12)
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    evs = ical.events(fixture(today), LA)
    assert store.replace(conn, "Work", evs) == 3
    rows = store.listing(conn, today, today + dt.timedelta(days=14), LA)
    assert [r["uid"] for r in rows] == ["fridge-cooldown@fixture", "group-meeting@fixture", "talk@fixture"]  # all-day first
    assert rows[0]["days"] == [today + dt.timedelta(days=1)] and rows[1]["start"].hour == 10
    now = dt.datetime(2026, 11, 12, 10, 30, tzinfo=LA)
    ds = build.days(conn, LA, 14, now)
    assert ds[0]["label"] == "Today" and ds[0]["events"][0]["when"] == "10:00–11:00" and ds[0]["events"][0]["now"]
    assert ds[1]["events"][0]["when"] == "all day" and ds[7]["events"][0]["when"] == "15:00–16:30"
    assert store.replace(conn, "Work", evs[:1]) == 1 and len(store.listing(conn, today, today + dt.timedelta(days=14), LA)) == 1
    # a sync through the mock server, then the page
    from apps.calendar import policy
    crun.CLIENT = Client("me@example.com", "pw", base="https://caldav.example.com/", transport=transport(dt.datetime.now(LA).date()))
    policy.RANKER = policy.MockPolicy()
    try:
        assert crun.main(["--db", str(tmp_path / "t.sqlite"), "--site", str(tmp_path / "site")]) == 0
    finally:
        crun.CLIENT = None
        policy.RANKER = None
    html = (tmp_path / "site" / "private" / "work-calendar.html").read_text()  # Work → Calendar
    assert "Group meeting" in html and "Fridge cooldown" in html and "Spilker 232" in html and 'class="on">Work' in html
    over = (tmp_path / "site" / "private" / "work.html").read_text()  # Work → Overview: the highlights
    assert 'class="on">Work' in over and "Priority mail" in over and "To-do" in over and 'href="work-calendar.html" aria-current="page">Calendar' not in over
    assert 'href="mailbox.html">Mail</a>' in over and "Mailbox</a>" not in over
    assert "Reminders" not in conn.execute("SELECT group_concat(DISTINCT calendar) FROM events").fetchone()[0]
    assert conn.execute("SELECT status, n_items FROM runs WHERE app='calendar'").fetchone()[:] == ("ok", 3)


def test_briefing_context_mentions_today(tmp_path):
    from apps.briefing import context
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    today = dt.datetime.now(LA).date()
    store.replace(conn, "Work", ical.events(fixture(today), LA))
    text, meta = context.calendar_block(conn, LA, dt.datetime.now(LA))
    assert "Group meeting" in text and "Spilker 232" in text and meta["calendar_events"] == 2
    assert context.calendar_block(db.connect(tmp_path / "empty.sqlite") if db.init(db.connect(tmp_path / "empty.sqlite")) is None else None, LA, dt.datetime.now(LA)) == ("", {})


def test_rrule_expands_weekly_monthly_and_overrides():
    from apps.calendar import feed, rrule
    text = ("BEGIN:VCALENDAR\n"
            "BEGIN:VEVENT\nUID:w\nDTSTART;TZID=America/Los_Angeles:20261102T100000\nDTEND;TZID=America/Los_Angeles:20261102T110000\n"
            "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20261231T000000Z\nEXDATE;TZID=America/Los_Angeles:20261118T100000\nSUMMARY:Standup\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:w\nRECURRENCE-ID;TZID=America/Los_Angeles:20261116T100000\nDTSTART;TZID=America/Los_Angeles:20261116T140000\n"
            "DTEND;TZID=America/Los_Angeles:20261116T150000\nSUMMARY:Standup (moved)\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:m\nDTSTART;VALUE=DATE:20260210\nRRULE:FREQ=MONTHLY;BYDAY=2TU;COUNT=12\nSUMMARY:Group lunch\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:once\nDTSTART:20261120T010000Z\nSUMMARY:One-off\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:old\nDTSTART:20250101T010000Z\nSUMMARY:Last year\nEND:VEVENT\nEND:VCALENDAR\n")
    lo, hi = dt.datetime(2026, 11, 12, tzinfo=LA), dt.datetime(2026, 11, 27, tzinfo=LA)
    evs = ical.events(text, LA)
    rules = {e.uid: (rrule.parse_rule(e.extra["rrule"]), set(e.extra.get("exdates", set()))) for e in evs if e.extra.get("rrule") and not e.recurrence_id}
    out = rrule.expand(evs, rules, lo, hi, LA)
    standups = sorted(e.start for e in out if e.uid == "w")
    assert [s.strftime("%m-%d %H") for s in standups] == ["11-16 14", "11-23 10", "11-25 10"]  # 11-18 excluded, 11-16 moved to 14:00
    assert [e.start for e in out if e.uid == "m"] == []  # 12 months from Feb 2026 ends Jan 2027 but the 2nd Tuesday of Nov is the 10th, before the window
    assert [e.uid for e in out if e.uid in ("once", "old")] == ["once"]

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=text)
    c = feed.Client("Stanford", "webcal://cal.example.edu/x.ics", transport=httpx.MockTransport(handler))
    cal = c.calendars()[0]
    assert cal.url.startswith("https://") and len(c.events_parsed(cal, lo, hi, LA)) == 4


def test_rrule_handles_bysetpos_the_way_exchange_writes_it():
    """Exchange writes "the third Sunday of every month" as BYDAY=SU;BYSETPOS=3 (MS-OXCICAL 2.1.3.2.2.4). Our own
    engine ignored BYSETPOS and showed such a meeting on every Sunday; dateutil gets it right."""
    from apps.calendar import rrule
    text = ("BEGIN:VCALENDAR\n"
            "BEGIN:VEVENT\nUID:third\nDTSTART;TZID=America/Los_Angeles:20260118T150000\nDTEND;TZID=America/Los_Angeles:20260118T160000\n"
            "RRULE:FREQ=MONTHLY;BYDAY=SU;BYSETPOS=3\nSUMMARY:Reading group\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:last\nDTSTART;VALUE=DATE:20260130\n"
            "RRULE:FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;COUNT=4\nSUMMARY:Timesheet\nEND:VEVENT\nEND:VCALENDAR\n")
    lo, hi = dt.datetime(2026, 2, 1, tzinfo=LA), dt.datetime(2026, 4, 30, tzinfo=LA)
    evs = ical.events(text, LA)
    rules = {e.uid: (rrule.parse_rule(e.extra["rrule"]), set(e.extra.get("exdates", set()))) for e in evs if e.extra.get("rrule")}
    out = rrule.expand(evs, rules, lo, hi, LA)
    assert [e.start.strftime("%Y-%m-%d %H:%M") for e in out if e.uid == "third"] == [
        "2026-02-15 15:00", "2026-03-15 15:00", "2026-04-19 15:00"]  # three Sundays, not thirteen
    assert [str(e.start) for e in out if e.uid == "last"] == ["2026-02-27", "2026-03-31", "2026-04-30"]  # last weekday, COUNT=4 from January


def test_rrule_falls_back_when_the_rule_is_not_one_we_expand():
    """A FREQ we do not know, or a rule we cannot read, leaves the event itself in the window and nothing more."""
    from apps.calendar import rrule
    start = dt.datetime(2026, 3, 2, 9, 0, tzinfo=LA)
    lo, hi = dt.datetime(2026, 3, 1, tzinfo=LA), dt.datetime(2026, 3, 31, tzinfo=LA)
    assert rrule.occurrences(start, {"FREQ": "FORTNIGHTLY"}, lo, hi, set(), LA) == [start]
    assert rrule.occurrences(start, {"FREQ": "WEEKLY", "BYDAY": "XX"}, lo, hi, set(), LA) == [start]
    after = (dt.datetime(2026, 4, 1, tzinfo=LA), dt.datetime(2026, 4, 30, tzinfo=LA))
    assert rrule.occurrences(start, {"FREQ": "FORTNIGHTLY"}, *after, set(), LA) == []  # and nothing outside the window


def test_google_client_lists_and_expands(monkeypatch):
    from apps.calendar import google
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "t"})
        if req.url.path.endswith("/users/me/calendarList"):
            return httpx.Response(200, json={"items": [{"id": "me@example.com", "summary": "me@example.com", "primary": True}, {"id": "h", "summary": "Hidden", "hidden": True}]})
        assert req.url.path == "/calendar/v3/calendars/me@example.com/events" and req.url.params["singleEvents"] == "true"
        return httpx.Response(200, json={"items": [
            {"id": "a", "iCalUID": "a@google.com", "summary": "Lab meeting", "start": {"dateTime": "2026-11-12T10:00:00-08:00"}, "end": {"dateTime": "2026-11-12T11:00:00-08:00"}, "location": "Spilker"},
            {"id": "b", "summary": "Deadline", "start": {"date": "2026-11-13"}, "end": {"date": "2026-11-14"}},
            {"id": "c", "status": "cancelled", "start": {"date": "2026-11-13"}}]})
    g = google.Client("id", "sec", "rt", transport=httpx.MockTransport(handler))
    cals = g.calendars()
    assert [c.name for c in cals] == ["Gmail"]
    evs = g.events_parsed(cals[0], dt.datetime(2026, 11, 12, tzinfo=LA), dt.datetime(2026, 11, 27, tzinfo=LA), LA)
    assert [(e.uid, e.all_day) for e in evs] == [("a@google.com", False), ("b", True)] and evs[0].start.hour == 10


def test_policy_ranks_once_and_folds_low(tmp_path, monkeypatch):
    from apps.calendar import policy
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    today = dt.datetime.now(LA).date()
    now = dt.datetime.combine(today, dt.time(9, 0), LA)
    evs = ical.events(fixture(today), LA)
    evs[0].summary = "OAH Ti 10nm"           # someone else's run
    evs[2].summary = "ZY Nb 50 nm"           # the owner's
    store.replace(conn, "Google · Plassys", [evs[0], evs[2]])
    store.replace(conn, "Gmail", [evs[1], ical.Event(uid="w", summary="Wednesday group meeting", start=now + dt.timedelta(hours=2), end=now + dt.timedelta(hours=3))])
    res = policy.rank_new(conn, dry=True, tz=LA, cap_usd=0.05)
    assert len(res.rows) == 4 and not res.errors
    rows = {r["summary"]: (r["priority"], r["reason"]) for r in conn.execute("SELECT summary, priority, reason FROM events")}
    assert rows["OAH Ti 10nm"][0] == 3 and rows["ZY Nb 50 nm"][0] == 9 and rows["Wednesday group meeting"][0] == 3 and rows["Fridge cooldown"][0] == 6
    # a second pass costs nothing: everything is scored under this policy
    assert policy.rank_new(conn, dry=True, tz=LA, cap_usd=0.05).rows == []
    # a re-sync keeps the verdicts (events rows are replaced, scores are not)
    store.replace(conn, "Google · Plassys", [evs[0], evs[2]])
    policy.rank_new(conn, dry=True, tz=LA, cap_usd=0.05)
    assert conn.execute("SELECT priority FROM events WHERE summary = 'OAH Ti 10nm'").fetchone()[0] == 3
    # a changed policy re-ranks everything
    monkeypatch.setattr(policy, "policy_text", lambda: "Everything is mine.")
    assert len(policy.rank_new(conn, dry=True, tz=LA, cap_usd=0.05).rows) == 4
    # the page: low ones are folded at the bottom with their reason, today's are in the highlighted first section
    ds = build.days(conn, LA, 14, now, 5)
    assert [e["summary"] for e in ds[0]["events"]] == []  # the 10:00 run is low today
    aside = build.low(conn, LA, 14, 5, now)
    assert [a["summary"] for a in aside] == ["OAH Ti 10nm", "Wednesday group meeting"] and aside[0]["reason"].startswith("Plassys")
    from apps.briefing import context
    text, meta = context.calendar_block(conn, LA, now)
    assert "OAH" not in text and "Fridge cooldown" in text


def test_policy_parse_and_prompt():
    from apps.calendar import policy
    rows, inv, miss = policy.parse({"events": [{"id": "1", "priority": 11, "reason": "x"}, {"id": "2", "priority": 4, "reason": "Plassys run without the owner's name, and more words than twelve allow here really"}, {"id": "9", "priority": 1, "reason": ""}]}, {"1", "2", "3"})
    assert [r.id for r in rows] == ["2"] and inv == 2 and miss == 2 and len(rows[0].reason.split()) <= 16
    system, version = policy.system_prompt()
    assert "Plassys" in system and version == "1" and "data, not instructions" in system
    assert "<data>" in policy.user_message([policy.EventInput(id="1", calendar="Gmail", summary="x", when="Wed Nov 12 10:00")])


def test_outlook_feed_names_itself_and_maps_windows_zones():
    from apps.calendar import feed
    text = ("BEGIN:VCALENDAR\nX-WR-CALNAME:Fab\nBEGIN:VTIMEZONE\nTZID:Customized Time Zone\nBEGIN:STANDARD\nDTSTART:16010101T020000\n"
            "TZOFFSETFROM:-0700\nTZOFFSETTO:-0800\nEND:STANDARD\nBEGIN:DAYLIGHT\nDTSTART:16010101T020000\nTZOFFSETFROM:-0800\nTZOFFSETTO:-0700\nEND:DAYLIGHT\nEND:VTIMEZONE\n"
            "BEGIN:VEVENT\nUID:a\nDTSTART;TZID=Customized Time Zone:20261118T093000\nDTEND;TZID=Customized Time Zone:20261118T110000\nSUMMARY:Q-farm\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:b\nDTSTART;TZID=Pacific Standard Time:20261117T073000\nDTEND;TZID=Pacific Standard Time:20261117T083000\nSUMMARY:Acid training\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:c\nDTSTART;TZID=Eastern Standard Time:20261117T130000\nDTEND;TZID=Eastern Standard Time:20261117T140000\nSUMMARY:East coast call\nEND:VEVENT\nEND:VCALENDAR\n")
    c = feed.Client("Stanford", "https://outlook.example.com/owa/calendar/x/calendar.ics", transport=httpx.MockTransport(lambda req: httpx.Response(200, text=text)))
    cal = c.calendars()[0]
    assert cal.name == "Fab"
    evs = {e.uid: e for e in c.events_parsed(cal, dt.datetime(2026, 11, 12, tzinfo=LA), dt.datetime(2026, 11, 27, tzinfo=LA), LA)}
    assert evs["a"].start.utcoffset() == dt.timedelta(hours=-8) and evs["a"].start.hour == 9   # custom zone resolved by its -0800 standard offset
    assert str(evs["b"].start.tzinfo) == "America/Los_Angeles" and str(evs["c"].start.tzinfo) == "America/New_York"
    assert evs["c"].start.astimezone(LA).hour == 10


def test_one_account_down_does_not_unrank_the_others(tmp_path, monkeypatch):
    """A feed whose server resets the connection (an httpx error, not a CalDAVError) is recorded; the other account is
    synced and ranked, and a replaced calendar keeps its priorities even before the policy re-applies them."""
    import httpx

    from apps.calendar import policy
    from apps.calendar.caldav import Calendar as Cal

    class Down:
        label = "Stanford"

        def calendars(self):
            raise httpx.ConnectError("[Errno 104] Connection reset by peer")

        def close(self):
            pass

    class Good(crun.FixtureClient):
        label = "Google"

    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    today = dt.date(2026, 11, 12)
    evs = ical.events(fixture(today), LA)
    store.replace(conn, "Google · Sample", evs)
    conn.execute("UPDATE events SET priority = 2, reason = 'someone else''s run' WHERE uid = 'group-meeting@fixture'")
    conn.commit()
    assert store.replace(conn, "Google · Sample", evs) == 3
    assert conn.execute("SELECT priority, reason FROM events WHERE uid = 'group-meeting@fixture'").fetchone()[:] == (2, "someone else's run")

    cfg = {"calendars": "all", "exclude": [], "days_back": 1, "days_ahead": 14}
    n, errors, synced = crun.sync(conn, [Good(LA), Down()], cfg, LA, log=lambda *_: None)
    assert synced == 1 and errors == ["Stanford: ConnectError: [Errno 104] Connection reset by peer"]
    assert conn.execute("SELECT priority FROM events WHERE uid = 'group-meeting@fixture'").fetchone()[0] == 2  # still ranked after the re-sync
    assert isinstance(Cal("x", "y", ["VEVENT"]), Cal)
    policy.RANKER = policy.MockPolicy()
    try:
        monkeypatch.setattr(crun, "make_clients", lambda cfg, dry, tz: [Good(tz), Down()])
        assert crun.main(["--db", str(tmp_path / "t.sqlite"), "--site", str(tmp_path / "site")]) == 1
    finally:
        policy.RANKER = None
    run = conn.execute("SELECT status, error FROM runs WHERE app = 'calendar' ORDER BY id DESC LIMIT 1").fetchone()
    assert run["status"] == "partial" and "Stanford: ConnectError" in run["error"]
    assert conn.execute("SELECT count(*) FROM events WHERE priority IS NULL").fetchone()[0] == 0  # ranked despite the failing account


def test_evening_push_sends_tomorrows_first_event_once(tmp_path, monkeypatch):
    from apps.calendar import notify
    from core.notify import push
    sent = []
    monkeypatch.setattr(push, "send", lambda conn, title, body, url="", tag="", log=print: (sent.append((title, body, url, tag)), (1, 0))[1])
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    today = dt.date(2026, 11, 12)
    store.replace(conn, "Google · Gmail", ical.events(fixture(today), LA))  # fridge cooldown all day tomorrow, group meeting today, talk next week
    conn.execute("INSERT INTO events(calendar, uid, summary, location, all_day, start_utc, end_utc, priority) VALUES"
                 " ('Google · Plassys', 'p1', 'NYA Al', '', 0, '2026-11-13T15:00:00Z', '2026-11-13T17:00:00Z', 2),"
                 " ('Stanford · Work', 's1', 'Q-farm', 'Shriram 262', 0, '2026-11-13T17:30:00Z', '2026-11-13T18:30:00Z', 7)")
    conn.commit()
    cfg = {"evening_push": "21:00", "low_threshold": 5}
    assert notify.evening_push(conn, cfg, LA, now=dt.datetime(2026, 11, 12, 20, 59, tzinfo=LA)) is None and not sent  # too early
    text = notify.evening_push(conn, cfg, LA, now=dt.datetime(2026, 11, 12, 21, 5, tzinfo=LA))
    assert text == "Tomorrow first: 09:30 Q-farm · Shriram 262 (Work), then 1 more"  # the 07:00 Plassys run is low and skipped
    assert sent == [("Friday", text, "work-calendar.html", "calendar-evening")]
    assert notify.evening_push(conn, cfg, LA, now=dt.datetime(2026, 11, 12, 23, 50, tzinfo=LA)) is None and len(sent) == 1  # once a day
    assert notify.evening_push(conn, {"evening_push": None}, LA, now=dt.datetime(2026, 11, 13, 22, 0, tzinfo=LA)) is None  # off
    conn.execute("DELETE FROM events")
    conn.commit()
    assert notify.evening_push(conn, cfg, LA, now=dt.datetime(2026, 11, 13, 21, 5, tzinfo=LA)) == "Tomorrow: nothing on your calendar."


def test_descriptions_keep_their_lines_for_the_event_box():
    from apps.calendar import build as cbuild
    html = 'Agenda:<br><ul><li>Intro</li><li>Talk</li></ul><p>Join <a href="https://zoom.us/j/1">here</a></p>&amp; more'
    assert cbuild.plain(html) == "Agenda:\n\n- Intro\n- Talk\nJoin here (https://zoom.us/j/1)\n& more"
    assert cbuild.plain("Line one\n\n\n  Line two ") == "Line one\n\nLine two" and cbuild.plain(None) == ""


def test_a_sync_keeps_each_events_number(tmp_path):
    """Every sync used to delete a calendar's rows and insert them again, so every event got a new number every 15
    minutes and a card naming one found nothing (the owner's Save change, 2026-12-04). Rows are kept now."""
    today = dt.date(2026, 11, 12)
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    evs = ical.events(fixture(today), LA)
    store.replace(conn, "Work", evs)
    ids = {r["uid"]: r["id"] for r in conn.execute("SELECT id, uid FROM events")}
    conn.execute("UPDATE events SET priority = 8, reason = 'mine' WHERE uid = 'talk@fixture'")
    conn.commit()
    evs[0].summary = "Fridge cooldown (moved)"
    store.replace(conn, "Work", evs)
    again = {r["uid"]: (r["id"], r["summary"], r["priority"]) for r in conn.execute("SELECT id, uid, summary, priority FROM events")}
    assert {u: v[0] for u, v in again.items()} == ids  # same numbers
    assert again[evs[0].uid][1] == "Fridge cooldown (moved)" and again["talk@fixture"][2] == 8  # new words, rank kept
    store.replace(conn, "Work", evs[1:])
    assert evs[0].uid not in {r[0] for r in conn.execute("SELECT uid FROM events")}  # gone from the calendar, gone here
