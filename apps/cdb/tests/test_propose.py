"""The other way into cdb: a batch of steps read out of a fab document, staged for a person to review."""
import json

import httpx
import pytest

from apps.cdb import api, propose
from core import db


def step(**kw):
    base = {"op": "create_edge", "excerpt": "19:15 UV ozone 90C",
            "args": {"type": "dry_clean_etch", "inputs": ["n-aaa111"], "outputs": ["n-aaa111"]}}
    base.update(kw)
    return base


def body(**kw):
    out = {"summary": "two steps on quad C", "transcript": "19:15 UV ozone 90C\n19:24 6:1 BOE",
           "steps": [step()]}
    out.update(kw)
    return out


def test_a_good_file_passes():
    assert propose.check(body()) == []


@pytest.mark.parametrize("change, says", [
    ({"summary": ""}, "summary"),
    ({"transcript": ""}, "transcript"),
    ({"steps": []}, "no steps"),
    ({"steps": [step(op="cleave")]}, "op is"),
    ({"steps": [step(excerpt="")]}, "excerpt"),
    ({"steps": [{"op": "create_edge", "excerpt": "x", "args": {"inputs": ["n-a"], "outputs": ["n-a"]}}]}, "no type"),
    ({"steps": [{"op": "create_edge", "excerpt": "x", "args": {"type": "dicing"}}]}, "inputs and outputs"),
    ({"steps": [{"op": "create_char", "excerpt": "x", "args": {"type": "filmetrics"}}]}, "needs a node"),
])
def test_what_the_check_refuses(change, says):
    wrong = propose.check(body(**change))
    assert any(says in w for w in wrong), wrong


def test_the_door_sends_steps_and_measurements_and_nothing_else():
    """Rule 9's gate is cdb's reviewer, so what goes through the door still has to be a step or a
    measurement: cleave, create_node and the rest are not this piece's to send."""
    sent = []
    t = httpx.MockTransport(lambda r: (sent.append(json.loads(r.content)),
                                       httpx.Response(201, json={"id": "p-1", "open_steps": 1}))[1])
    with httpx.Client(transport=t, base_url="https://cdb.test") as http:
        out = api.propose(http, "https://cdb.test", body())
        assert out["id"] == "p-1" and sent[0]["summary"] == "two steps on quad C"
        with pytest.raises(ValueError, match="not an op this piece sends"):
            api.propose(http, "https://cdb.test", body(steps=[step(op="apply_runsheet")]))
    assert len(sent) == 1                      # the refused one never reached cdb


def test_the_transcript_travels_with_the_steps():
    """Rule 8: whatever cdb writes because of this keeps the words it came from — the whole document on the
    proposal, and the line it came from on each step."""
    sent = []
    t = httpx.MockTransport(lambda r: (sent.append(json.loads(r.content)),
                                       httpx.Response(201, json={"id": "p-1"}))[1])
    with httpx.Client(transport=t, base_url="https://cdb.test") as http:
        api.propose(http, "https://cdb.test", body())
    assert "19:24 6:1 BOE" in sent[0]["transcript"]
    assert sent[0]["steps"][0]["excerpt"] == "19:15 UV ozone 90C"


def test_every_step_lands_in_the_ledger():
    c = db.connect(":memory:")
    db.init(c)
    b = body(steps=[step(), step(args={"type": "filmetrics", "node": "n-bbb222"}, op="create_char")])
    n = propose.ledger(c, b, {"id": "p-7"}, {"n-aaa111": "KATS02_C", "n-bbb222": "KATS02_D"})
    rows = c.execute("SELECT op, node, node_name, step_type, entry_id, in_review FROM cdb_writes "
                     "ORDER BY id").fetchall()
    assert n == 2 and len(rows) == 2
    assert rows[0]["op"] == "create_edge" and rows[0]["node_name"] == "KATS02_C"
    assert rows[1]["op"] == "create_char" and rows[1]["step_type"] == "filmetrics"
    assert all(r["entry_id"] == "p-7" and r["in_review"] == 1 for r in rows)
