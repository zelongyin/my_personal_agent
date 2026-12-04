"""Bulletin board: YAML → board.json, bad rows skipped, Home gets the card and the switch."""
from __future__ import annotations

import json

from apps.board import build as bbuild
from apps.board import suggestions as sg


def test_items_are_cleaned(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Do the thing\n  who: owner\n  since: 2026-11-10\n- text: ''\n- text: Agent work\n  who: nobody\n- just a string\n")
    its = bbuild.items(f)
    assert [i["id"] for i in its] == ["a", "item-3"] and its[1]["who"] == "agent" and its[0]["who"] == "owner"


def test_a_closed_item_is_kept_with_its_replies(tmp_path):
    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Forward Stanford mail\n  who: owner\n- id: b\n  text: Other\n")
    assert board.keep_closed(f) == []
    board.reply("a", "Done, forwarded on Nov 12", path=f, today="2026-11-12")
    f.write_text("items:\n- id: b\n  text: Other\n")  # an agent closes `a` by deleting it
    closed = board.keep_closed(f, today="2026-11-13")
    assert [c["id"] for c in closed] == ["a"] and closed[0]["closed"] == "2026-11-13"
    assert closed[0]["replies"][0]["text"] == "Done, forwarded on Nov 12"
    assert board.keep_closed(f) == closed and board.load_closed(f) == closed  # nothing new: kept once


def test_build_publishes_json_and_script(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Paste the key\n  who: owner\n")
    out = bbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, board_file=f)
    j = json.loads((tmp_path / "site" / "private" / "board.json").read_text())
    assert j["items"][0]["text"] == "Paste the key" and any(p.name == "board.js" for p in out)
    assert bbuild.items(tmp_path / "missing.yaml") == []


def test_live_board_file_parses():
    """The two files every agent edits by hand, as they stand: no YAML error, no key written twice, an id, a
    sentence and a title on every item, and the Board under ten items (CLAUDE.md). A stray indent used to show
    up only as an empty card after `make site`."""
    from apps.board import board
    items, ideas = bbuild.items(), sg.load()
    assert all(i["text"] and i["id"] and i["title"] for i in items + ideas)
    assert board.repeated_keys() == [] and board.repeated_keys(sg.FILE) == []
    assert len([i for i in items if i.get("by") != "owner"]) <= 10, "the agents' items are meant to stay under ten (the owner's tickets do not count)"


def test_suggestions_load_review_and_publish(tmp_path):
    f = tmp_path / "suggestions.yaml"
    f.write_text("items:\n- id: a\n  text: An idea\n  who: wiki\n  status: weird\n- text: ''\n- text: Second\n  status: yes\n")
    its = sg.load(f)
    assert [i["id"] for i in its] == ["a", "idea-3"] and its[0]["status"] == "open" and its[1]["who"] == "agent"
    assert its[1]["status"] == "yes"  # unquoted yes parses as a boolean
    it = sg.review("a", "no", "not now", path=f, today="2026-11-11")
    assert it["status"] == "no" and it["replied"] == "2026-11-11" and sg.load(f)[0]["reply"] == "not now"
    out = bbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, board_file=tmp_path / "none.yaml", suggestions_file=f)
    j = json.loads((tmp_path / "site" / "private" / "suggestions.json").read_text())
    assert j["items"][0]["status"] == "no" and any(p.name == "suggestions.json" for p in out)
    assert all(i["text"] and i["id"] and i["status"] in sg.STATUSES for i in sg.load())  # the live file parses


def test_board_titles_and_replies(tmp_path):
    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("# kept\nitems:\n- id: a\n  text: Phase 1 acceptance — three unattended days\n  who: agent\n- id: b\n  title: Short\n  text: Long sentence here.\n")
    its = board.load(f)
    assert its[0]["title"] == "Phase 1 acceptance" and its[1]["title"] == "Short" and its[0]["replies"] == []
    it = board.reply("a", "  looks   good ", path=f, today="2026-11-11")
    it = board.reply("a", "please also log it", work=True, path=f, today="2026-11-11")
    assert [r["text"] for r in it["replies"]] == ["looks good", "please also log it"] and it["replies"][1]["work"] and not it["replies"][0]["work"]
    assert f.read_text().startswith("# kept\n") and board.load(f)[1]["title"] == "Short"
    assert board.title_of("x" * 100).endswith("…") and len(board.title_of("word " * 30)) <= 61
    import pytest
    with pytest.raises(KeyError):
        board.reply("zzz", "hi", path=f)
    with pytest.raises(ValueError):
        board.reply("a", "   ", path=f)


def test_commands_are_parsed_with_their_explanation(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Switch it on\n  who: owner\n  commands:\n"
                 "  - run: make install-units\n    why: Installs the units\n"
                 "  - run: df -h /\n    why: How much room is left\n    optional: true\n"
                 "  - 'systemctl list-timers'\n  - run: '   '\n")
    cmds = bbuild.items(f)[0]["commands"]
    assert [c["run"] for c in cmds] == ["make install-units", "df -h /", "systemctl list-timers"]  # blank dropped
    assert cmds[0]["why"] == "Installs the units" and cmds[0]["optional"] is False
    assert cmds[1]["optional"] is True and cmds[2]["why"] == ""


def test_items_without_commands_still_carry_the_field(tmp_path):
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: Just a note\n  who: agent\n")
    assert bbuild.items(f)[0]["commands"] == []


def test_a_key_written_twice_is_reported_rather_than_lost(tmp_path):
    """Several agents edit wiki/board.yaml; a second `note:` used to replace the first in silence."""
    from apps.board import board

    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  text: t\n  note: first\n  note: second\n")
    assert board.repeated_keys(f) == ["note"]
    assert board.repeated_keys(tmp_path / "missing.yaml") == []


def test_a_reply_can_be_taken_back_and_its_work_withdrawn(tmp_path):
    import pytest

    from apps.board import board
    from core import construction as con
    from core import db
    f = tmp_path / "board.yaml"
    f.write_text("# kept\nitems:\n- id: a\n  text: Choose where the backup goes\n  who: owner\n")
    board.reply("a", "AAA", path=f, today="2026-11-14")
    board.reply("a", "line one\nline two", work=True, path=f, today="2026-11-14")
    assert board.load(f)[0]["replies"][1]["text"] == "line one\nline two"  # new lines are kept
    it, gone = board.unreply("a", 0, path=f)
    assert gone["text"] == "AAA" and [r["text"] for r in it["replies"]] == ["line one\nline two"] and f.read_text().startswith("# kept\n")
    with pytest.raises(IndexError):
        board.unreply("a", 5, path=f)
    with pytest.raises(KeyError):
        board.unreply("zzz", 0, path=f)
    board.unreply("a", 0, path=f)
    assert board.load(f)[0]["replies"] == [] and "replies" not in f.read_text()
    # the construction side: two work replies on one item are two requests; deleting one withdraws only it
    c = db.connect(tmp_path / "w.sqlite")
    db.init(c)
    a = con.file_request(c, "o", "From the board item “Backup”: use restic", source="board", context={"board_item": "a"})
    b = con.file_request(c, "o", "From the board item “Backup”: and test a restore", source="board", context={"board_item": "a"})
    assert a != b and len(con.pending(c)["requests"]) == 2
    assert con.withdraw(c, "board", "use restic", board_item="a") == "inbox"
    assert [r["id"] for r in con.pending(c)["requests"]] == [b]
    con.queue(c, workdir=tmp_path / "jobs")
    assert con.withdraw(c, "board", "and test a restore", board_item="a") == "built"
    assert con.withdraw(c, "board", "never filed", board_item="a") is None


def test_agents_answer_in_the_items_thread(tmp_path):
    import pytest

    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  title: Backup\n  text: Decide where the backup goes.\n  who: owner\n  role: backend\n")
    board.reply("a", "B2, nightly", path=f, today="2026-11-14", now=True)
    it = board.say("a", "backend", "Set up B2.\nFirst run tonight.", path=f, today="2026-11-14")
    assert [r["by"] for r in it["replies"]] == ["", "backend"] and it["replies"][-1]["text"] == "Set up B2.\nFirst run tonight."
    with pytest.raises(ValueError):
        board.say("a", "nobody", "hi", path=f)
    with pytest.raises(KeyError):
        board.say("zzz", "backend", "hi", path=f)


def test_each_yes_says_what_became_of_it(tmp_path):
    """After a round the card is right by itself: each yes reads its request and the round that took it (owner, 2026-11-18)."""
    import json as _json

    from core import construction as con
    from core import db
    conn = db.connect(tmp_path / "s.sqlite")
    db.init(conn)
    f = tmp_path / "s.yaml"
    f.write_text("items:\n" + "".join(f"- id: {i}\n  text: Idea {i}\n  who: backend\n" for i in "abcdef"))
    for i in "abcde":
        sg.review(i, "yes", path=f)
    req = {i: con.file_request(conn, "o", f"Approved idea “{i}”", source="ideas", context={"idea": i, "who": "backend"}) for i in "abcd"}

    def round_(status, payload):
        return conn.execute("INSERT INTO jobs(kind, status, payload) VALUES ('repo-change', ?, ?)", (status, _json.dumps(payload))).lastrowid

    ready = round_("awaiting_approval", {})
    shipped = round_("done", {"deploy": {"at": "2026-11-18T00:55:51Z"}})
    conn.execute("UPDATE inbox SET job_id = ?, handled_at = '2026-11-17T23:40:30Z' WHERE id = ?", (ready, req["b"]))
    conn.execute("UPDATE inbox SET job_id = ?, handled_at = '2026-11-17T23:40:30Z' WHERE id = ?", (shipped, req["c"]))
    conn.execute("UPDATE inbox SET handled_at = '2026-11-15T04:14:08Z' WHERE id = ?", (req["d"],))  # withdrawn: already built
    conn.commit()
    got = {it["id"]: it.get("build") for it in sg.progress(conn, sg.load(f))}
    assert got["a"]["stage"] == "waiting" and not got["a"]["done"] and f"#{req['a']}" in got["a"]["label"]
    assert got["b"]["stage"] == "ready" and got["b"]["label"] == f"Built in round #{ready}; it waits for your Deploy."
    assert got["c"]["stage"] == "deployed" and got["c"]["done"] and got["c"]["label"] == f"Built in round #{shipped}, deployed on Nov 17."
    assert got["d"]["stage"] == "closed" and got["d"]["done"]
    assert got["e"] is None and got["f"] is None  # a yes with no request on record, and an open idea, say nothing
    assert sg.progress(None, sg.load(f)) == sg.load(f)  # no database (a dry build): the file as it is
    out = bbuild.build(conn, site_root=tmp_path / "site", log=lambda *_: None, board_file=tmp_path / "none.yaml", suggestions_file=f)
    j = _json.loads((tmp_path / "site" / "private" / "suggestions.json").read_text())
    assert any(p.name == "suggestions.json" for p in out) and {it["id"]: (it.get("build") or {}).get("stage") for it in j["items"]}["c"] == "deployed"



def test_the_owner_raises_a_ticket_and_the_role_hears_of_it(tmp_path, monkeypatch):
    """The owner (2026-12-04): raise a ticket for a role from Home; "now" reaches that role's session, "queue" the next
    build round, and the agent's answer in its thread is pushed to the owner's phone."""
    import pytest
    from fastapi.testclient import TestClient

    import core.auth
    from apps.board import board, say
    from core import db
    from core.notify import push, sessions
    from core.web import api

    f = tmp_path / "board.yaml"
    f.write_text("# kept\nitems:\n- id: old\n  text: An agent's item\n  who: owner\n")
    it = board.raise_ticket("Make the Mail page load faster", "backend", path=f, today="2026-12-04", at="12:30")
    assert (it["id"], it["by"], it["who"], it["role"], it["route"], it["at"]) == ("ticket-1204-1", "owner", "agent", "backend", "now", "12:30")
    assert board.raise_ticket("Second", "frontend", queue=True, path=f, today="2026-12-04")["id"] == "ticket-1204-2"
    assert [i["id"] for i in board.load(f)] == ["ticket-1204-2", "ticket-1204-1", "old"] and f.read_text().startswith("# kept\n")
    with pytest.raises(ValueError):
        board.raise_ticket("x", "nobody", path=f)
    with pytest.raises(ValueError):
        board.raise_ticket("   ", "backend", path=f)

    path = tmp_path / "p.sqlite"
    db.init(db.connect(path))
    real = db.connect
    told, pushed = [], []
    monkeypatch.setattr(board, "FILE", f)
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: type("S", (), {"owner_login": "owner@example.com"})())
    monkeypatch.setattr(sessions, "notify_role", lambda role, text, **k: told.append((role, text)) or {"inbox": True})
    monkeypatch.setattr(push, "send", lambda conn, title, body, url="", tag="", log=print: pushed.append((title, tag)) or (1, 0))
    cl, h = TestClient(api.app), {"Tailscale-User-Login": "owner@example.com"}
    assert cl.post("/api/tickets", json={"text": "Hi", "role": "backend"}).status_code == 403
    j = cl.post("/api/tickets", json={"text": "The Plassys slot looks wrong", "role": "backend"}, headers=h).json()
    assert j["by"] == "owner" and j["route"] == "now" and j["id"].startswith("ticket-")
    assert told[-1][0] == "backend" and "act on it now" in told[-1][1] and f"apps.board.say {j['id']} backend" in told[-1][1]
    q = cl.post("/api/tickets", json={"text": "Redo the icons", "role": "frontend", "route": "queue"}, headers=h).json()
    assert q["route"] == "queue" and int(q["inbox_id"]) > 0 and told[-1][0] == "frontend" and "Do not work on it" in told[-1][1]
    assert cl.post("/api/tickets", json={"text": "x", "role": "nobody"}, headers=h).status_code == 422
    assert say.main([j["id"], "backend", "Fixed: the slot ends at midnight now."]) == 0
    assert pushed == [(f"🛠 Backend answered: {j['title']}", f"ticket-{j['id']}")]
    assert say.main(["old", "backend", "Done."]) == 0 and len(pushed) == 1  # an agent's own item is not pushed


def test_a_deployed_round_answers_the_ticket_and_the_reply_it_built(tmp_path, monkeypatch):
    """Construction's round.update (deployed, e6e789f): the Board answers a queued ticket and a queued reply in their
    threads, pushes it, hands a live ticket to the owner to check, and never answers twice."""
    from apps.board import board
    from apps.board import signals as bsig
    from core.notify import push
    from core.signals import Signal

    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: agent-item\n  text: Pick the backup place\n  who: agent\n  role: backend\n")
    monkeypatch.setattr(board, "FILE", f)
    pushed = []
    monkeypatch.setattr(push, "send", lambda conn, title, body, url="", tag="", log=print: pushed.append((title, body, tag)) or (1, 0))
    t = board.raise_ticket("Redo the icons", "frontend", queue=True, path=f, today="2026-12-04")
    board.mark(t["id"], inbox_id=7)
    board.reply("agent-item", "Use the NAS", work=True, inbox_id=8, path=f)

    def sig(status, reqs):
        return Signal(1, "round.update", {"job_id": 12, "status": status, "requests": reqs}, "frame", "house", "", "", 0, "")
    assert bsig.round_update(None, [sig("building", [{"id": 7, "source": "board"}])])[0].status == "skipped"
    assert bsig.round_update(None, [sig("deployed", [{"id": 7, "source": "active-chat"}])])[0].status == "skipped"
    [o] = bsig.round_update(None, [sig("deployed", [{"id": 7, "source": "board"}, {"id": 8, "source": "board"}])])
    assert o.status == "acted" and sorted(o.data["items"]) == sorted([t["id"], "agent-item"])
    got = {i["id"]: i for i in board.load(f)}
    assert got[t["id"]]["replies"][-1] == {**got[t["id"]]["replies"][-1], "by": "construction",
                                           "text": "Built in round #12 and deployed, so request #7 is live. Check it, and reply here if it needs more."}
    assert got[t["id"]]["who"] == "owner" and got["agent-item"]["who"] == "agent"  # a live ticket is the owner's to check; an agent's item keeps its who
    assert "request #8 is live" in got["agent-item"]["replies"][-1]["text"]
    assert [p[0] for p in pushed] == ["🛠 Live: Redo the icons", "🛠 Live: Pick the backup place"]
    assert bsig.round_update(None, [sig("deployed", [{"id": 7, "source": "board"}])])[0].status == "skipped"  # not twice
    assert len(pushed) == 2
