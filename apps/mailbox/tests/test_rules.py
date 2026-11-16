"""The owner's temporary mail rules (rules.py): saving, expiry, matching, the priority after triage, the push, the
Reader's prompt and the routes."""
from __future__ import annotations

import datetime as dt
import json
from email.message import EmailMessage
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.mailbox import imap, rules, store, triage
from apps.mailbox import run as mrun
from core import db
from core.notify import push
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}
QUIET = {"log": lambda *_: None}


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "m.sqlite")
    db.init(c)
    return c


def mail(mid: str, frm: str, subject: str, uid: int, list_id: str | None = None):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"], msg["Message-ID"] = frm, "Owner <o@example.com>", subject, mid
    msg["Date"] = "Mon, 09 Nov 2026 10:00:00 -0800"
    if list_id:
        msg["List-Id"] = list_id
    msg.set_content("Body.")
    return imap.parse_message(msg.as_bytes(), uid, 9)


def triaged(conn, ids):
    res = triage.MockTriage().triage(triage.inputs_for(conn, ids))
    store.apply_triage(conn, conn.execute("INSERT INTO runs(app) VALUES ('mailbox')").lastrowid, res.rows, "mock", "4")


def test_add_checks_what_it_saves(conn):
    today = rules.today()
    r = rules.add(conn, " Plassys ,  x, quac.org ", "High", push=True, note="waiting on the contract")
    assert r["match"] == "Plassys, quac.org" and r["priority"] == 8 and r["level"] == "high" and r["push"] is True
    assert r["until"] == (today + dt.timedelta(days=7)).isoformat() and r["source"] == "app" and r["note"] == "waiting on the contract"
    assert rules.add(conn, "Ada", 3, until=today.isoformat(), source="owl")["level"] == "low"
    assert rules.add(conn, "Bob", "5", until=today.isoformat(), source="someone")["source"] == "app"
    for bad in [{"match": " , x"}, {"priority": "urgent"}, {"priority": 11}, {"until": "Friday"},
                {"until": (today - dt.timedelta(days=1)).isoformat()}, {"until": (today + dt.timedelta(days=400)).isoformat()}]:
        with pytest.raises(rules.RuleError):
            rules.add(conn, bad.get("match", "Ada"), bad.get("priority", "high"), bad.get("until"))
    assert len(rules.active(conn)) == 3


def test_rules_end_by_themselves_and_stay_on_record(conn):
    today = rules.today()
    r = rules.add(conn, "Plassys", "high", until=today.isoformat())
    assert [x["id"] for x in rules.active(conn)] == [r["id"]]  # its last day is inclusive
    assert rules.active(conn, on=today + dt.timedelta(days=1)) == []
    assert rules.remove(conn, r["id"]) and not rules.remove(conn, r["id"]) and rules.active(conn) == []
    assert conn.execute("SELECT removed_at FROM mail_rules WHERE id = ?", (r["id"],)).fetchone()[0]  # kept, marked


def test_matching_is_plain_words_in_four_places():
    r = {"match": "plassys, Quac.org"}
    assert rules.matches(r, "PLASSYS Team", "", "", "")
    assert rules.matches(r, "", "news@quac.org", "", "")
    assert rules.matches(r, "", "", "QUAC.ORG members", "")
    assert rules.matches(r, "", "", "", "Re: the Plassys contract")
    assert not rules.matches(r, "Ada", "ada@example.com", None, "Hello")


def test_rules_set_priority_after_triage_and_push_once(conn, monkeypatch):
    ids = store.save(conn, "me@gmail.com", "INBOX", [
        mail("<a@x>", "Plassys Billing <billing@plassys.com>", "Invoice", 1),
        mail("<b@x>", "Ada <ada@example.com>", "Lunch?", 2),
        mail("<c@x>", "Shop <deals@shop.example>", "Plassys sale", 3),
        mail("<d@x>", "Bob <bob@example.com>", "Hello", 4)])
    hi = rules.add(conn, "plassys", "high")
    ada = rules.add(conn, "ada@example.com", "normal", push=True)
    lo = rules.add(conn, "sale", "low")
    triaged(conn, ids)
    assert rules.stamp(conn, ids) == 3
    m = {r["item_id"]: dict(r) for r in conn.execute("SELECT item_id, priority, rules, rule_push FROM mail")}
    assert (m[ids[0]]["priority"], json.loads(m[ids[0]]["rules"]), m[ids[0]]["rule_push"]) == (8, [hi["id"]], 0)
    assert (m[ids[1]]["priority"], json.loads(m[ids[1]]["rules"]), m[ids[1]]["rule_push"]) == (5, [ada["id"]], 1)  # a push rule, below 8
    assert m[ids[2]]["priority"] == 8 and json.loads(m[ids[2]]["rules"]) == [hi["id"], lo["id"]]  # the highest of the two
    assert (m[ids[3]]["priority"], m[ids[3]]["rules"]) == (6, None)  # no rule: the Reader's own
    sent = []
    monkeypatch.setattr(push, "send", lambda conn, title, body, **k: sent.append(title) or (1, 0))
    assert mrun.alert(conn, {"alert_threshold": 8}, dry=False, **QUIET) == 3  # two Plassys at 8, Ada's by her rule
    assert any("Ada" in t for t in sent) and not any("Bob" in t for t in sent)
    assert mrun.alert(conn, {"alert_threshold": 8}, dry=False, **QUIET) == 0  # once each


def test_a_push_rule_works_while_the_reader_is_down(conn, monkeypatch):
    ids = store.save(conn, "me@gmail.com", "INBOX", [mail("<e@x>", "Plassys <ceo@plassys.com>", "Contract", 5)])
    rules.add(conn, "plassys", "high", push=True)
    assert rules.stamp(conn, ids) == 1  # no triage ran (no API credit, say)
    assert store.untriaged_ids(conn) == ids  # so it is read again next run
    sent = []
    monkeypatch.setattr(push, "send", lambda conn, title, body, **k: sent.append(title) or (1, 0))
    assert mrun.alert(conn, {"alert_threshold": 8}, dry=False, **QUIET) == 1 and "Plassys" in sent[0]


def test_rules_reach_the_reader_as_the_owners_words(conn):
    rules.add(conn, "Plassys, quac.org", "high", push=True, note="the contract is due")
    system, version = triage.system_prompt(conn)
    block = system[system.index("<rules>"):system.index("</rules>")]
    assert version == "4" and "'Plassys' or 'quac.org'" in block and "priority 8" in block and "the contract is due" in block
    assert system.index("</rules>") < system.index("<examples>")
    assert triage.rules_text(None) == "(none in force)"


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    return TestClient(api.app)


def test_routes(client):
    assert client.get("/api/mail/rules").status_code == 403
    r = client.post("/api/mail/rules", json={"match": "Plassys", "priority": "high", "push": True, "until": None,
                                             "note": "the contract", "source": "owl"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["id"] and (r.json()["level"], r.json()["source"], r.json()["push"]) == ("high", "owl", True)
    assert [x["match"] for x in client.get("/api/mail/rules", headers=OWNER).json()["rules"]] == ["Plassys"]
    bad = client.post("/api/mail/rules", json={"match": "Plassys", "priority": "urgent"}, headers=OWNER)
    assert bad.status_code == 422 and "priority" in bad.json()["detail"]
    assert client.post("/api/mail/rules", json={"match": "Ada", "until": "Friday"}, headers=OWNER).status_code == 422
    rid = r.json()["id"]
    assert client.delete(f"/api/mail/rules/{rid}").status_code == 403
    assert client.delete(f"/api/mail/rules/{rid}", headers=OWNER).json() == {"ok": True}
    assert client.delete(f"/api/mail/rules/{rid}", headers=OWNER).status_code == 404
    assert client.get("/api/mail/rules", headers=OWNER).json() == {"rules": []}
