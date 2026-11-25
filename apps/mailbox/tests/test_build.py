"""The Mail page build: message text goes to small files fetched on open."""
from __future__ import annotations


def test_bodies_are_files_fetched_on_open(tmp_path):
    from apps.mailbox import build as mbuild
    folder = tmp_path / "mailbody"
    (folder).mkdir()
    (folder / "99.txt").write_text("gone")
    assert mbuild.bodies(folder, [{"item_id": 1, "body": "Hello"}, {"item_id": 2, "body": ""}]) == 2
    assert (folder / "1.txt").read_text() == "Hello" and (folder / "2.txt").read_text() == "(no text in this message)"
    assert not (folder / "99.txt").exists()  # a message no longer listed loses its file
    assert mbuild.bodies(folder, [{"item_id": 1, "body": "Hello"}]) == 0  # unchanged text is not rewritten


def _mail(conn, n, *, kind, priority, days_ago=1, status="open", needs_reply=0, subject=None):
    import datetime as dt
    when = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash, published_at)"
                 " VALUES (?,'mailbox','gmail',?,?,?,?,?)",
                 (n, f"e{n}", f"https://m.test/{n}", subject or f"subject {n}", f"h{n}", when))
    conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_addr, from_name, kind, priority,"
                 " summary, needs_reply, status) VALUES (?,'me@x','INBOX',1,?, 'a@b.test','Sender',?,?,'s',?,?)",
                 (n, n, kind, priority, needs_reply, status))


def test_top_is_high_priority_or_waiting_on_a_reply_and_groups_are_by_kind(tmp_path, monkeypatch):
    from apps.mailbox import build as mb
    from core import db

    monkeypatch.setattr(mb, "cfg", lambda: {"priority_threshold": 7, "show_days": 14, "group_cap": 120})
    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    _mail(conn, 1, kind="work", priority=9)                      # Top: high
    _mail(conn, 2, kind="personal", priority=3, needs_reply=1)   # Top: waiting on a reply
    _mail(conn, 3, kind="promotion", priority=1)                 # group only
    _mail(conn, 4, kind="work", priority=8, days_ago=40)         # outside the window
    conn.commit()
    ctx = {}
    monkeypatch.setattr(mb.web_build, "write", lambda path, text: path)
    real = mb.web_build.env

    def spy_env():
        e = real()
        tpl = e.get_template

        def get(name):
            t = tpl(name)

            def r(**kw):
                ctx.update(kw)
                return ""
            t.render = r
            return t
        e.get_template = get
        return e

    monkeypatch.setattr(mb.web_build, "env", spy_env)
    mb.build(conn, site_root=tmp_path / "site", log=lambda *_: None)
    assert sorted(m["item_id"] for m in ctx["top"]) == [1, 2]        # 4 is too old, 3 too quiet
    assert ctx["aged"] == 1 and ctx["n_open"] == 3
    by = {g["kind"]: [m["item_id"] for m in g["rows"]] for g in ctx["groups"]}
    assert by == {"personal": [2], "work": [1], "promotion": [3]}    # no group for a kind with nothing
    assert [g["kind"] for g in ctx["groups"]] == ["personal", "work", "promotion"]  # the reading order


def test_a_group_is_capped_and_says_how_many_are_not_listed(tmp_path, monkeypatch):
    from apps.mailbox import build as mb
    from core import db

    monkeypatch.setattr(mb, "cfg", lambda: {"priority_threshold": 7, "show_days": 14, "group_cap": 2})
    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    for n in range(5):
        _mail(conn, n + 1, kind="promotion", priority=n)
    conn.commit()
    ctx = {}
    monkeypatch.setattr(mb.web_build, "write", lambda path, text: path)
    real_env = mb.web_build.env

    def spy_env():
        e = real_env()
        tpl = e.get_template

        def get(name):
            t = tpl(name)
            t.render = lambda **kw: (ctx.update(kw), "")[1]
            return t
        e.get_template = get
        return e

    monkeypatch.setattr(mb.web_build, "env", spy_env)
    mb.build(conn, site_root=tmp_path / "site", log=lambda *_: None)
    g = ctx["groups"][0]
    assert g["n"] == 5 and g["hidden"] == 3
    assert [m["priority"] for m in g["rows"]] == [4, 3]              # highest priority first


def test_top_runs_a_shorter_window_than_the_groups(tmp_path, monkeypatch):
    """Top is meant to be a screenful: a higher bar and a shorter window than the groups below it."""
    from apps.mailbox import build as mb
    from core import db

    monkeypatch.setattr(mb, "cfg", lambda: {"priority_threshold": 9, "show_days": 14, "top_days": 7, "group_cap": 120})
    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    _mail(conn, 1, kind="work", priority=9, days_ago=2)      # Top
    _mail(conn, 2, kind="work", priority=9, days_ago=10)     # too old for Top, still in the group
    _mail(conn, 3, kind="work", priority=8, days_ago=1)      # under the bar, still in the group
    _mail(conn, 4, kind="work", priority=2, days_ago=1, needs_reply=1)  # Top: waiting on a reply
    conn.commit()
    ctx = {}
    monkeypatch.setattr(mb.web_build, "write", lambda path, text: path)
    real_env = mb.web_build.env

    def spy_env():
        e = real_env()
        tpl = e.get_template

        def get(name):
            t = tpl(name)
            t.render = lambda **kw: (ctx.update(kw), "")[1]
            return t
        e.get_template = get
        return e

    monkeypatch.setattr(mb.web_build, "env", spy_env)
    mb.build(conn, site_root=tmp_path / "site", log=lambda *_: None)
    assert sorted(m["item_id"] for m in ctx["top"]) == [1, 4]
    assert ctx["top_days"] == 7
    # a high rule in force puts its mail in Top though high (8) is under the bar; a rule past its day does not
    from apps.mailbox import rules
    live = rules.add(conn, "subject 3", "high")
    conn.execute("UPDATE mail SET rules = ? WHERE item_id = 3", (f"[{live['id']}]",))
    _mail(conn, 5, kind="work", priority=8, days_ago=1)  # recent, but its rule is past its day
    conn.execute("INSERT INTO mail_rules(match, priority, until) VALUES ('subject 5', 8, '2020-01-01')")
    conn.execute("UPDATE mail SET rules = ? WHERE item_id = 5", (f"[{conn.execute('SELECT MAX(id) FROM mail_rules').fetchone()[0]}]",))
    conn.commit()
    mb.build(conn, site_root=tmp_path / "site", log=lambda *_: None)
    assert sorted(m["item_id"] for m in ctx["top"]) == [1, 3, 4]
    assert sorted(m["item_id"] for m in ctx["groups"][0]["rows"]) == [1, 2, 3, 4, 5]   # the group keeps them all
