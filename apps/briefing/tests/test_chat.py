"""Follow-up thread under the briefing: stored pairs, caps, clearing, API routes."""
from __future__ import annotations

import pytest

from apps.briefing import chat
from apps.briefing import run as brun
from core import db

from .test_briefing import seed


def _ready(tmp_path):
    dbp, site = tmp_path / "c.sqlite", tmp_path / "site"
    conn = db.connect(dbp)
    db.init(conn)
    seed(conn)
    conn.close()
    assert brun.main(["--dry", "--db", str(dbp), "--site", str(site)]) == 0
    return db.connect(dbp)


def test_dry_briefing_stores_its_material(tmp_path):
    conn = _ready(tmp_path)
    day = chat.latest_day(conn)
    row = conn.execute("SELECT data FROM briefings WHERE day = ?", (day,)).fetchone()
    assert "Fluxonium readout" in row["data"] and "Ada: Can you review" in row["data"]


def test_ask_stores_pairs_and_counts_cost(tmp_path):
    conn = _ready(tmp_path)
    day = chat.latest_day(conn)
    out = chat.ask(conn, day, "  What did Ada want?  ", dry=True)
    assert out["reply"].startswith('Mock answer to "What did Ada want?"') and out["day"] == day
    assert [t["role"] for t in out["turns"]] == ["owner", "agent"]
    out = chat.ask(conn, day, "And the readout paper?", dry=True)
    assert len(out["turns"]) == 4 and out["spent_usd"] == pytest.approx(0.002)
    m = chat.material(conn, conn.execute("SELECT * FROM briefings WHERE day = ?", (day,)).fetchone(), 24)
    assert m.startswith(f'<briefing day="{day}">') and "<data>" in m and "A quiet start to the day" in m
    assert chat.clear(conn, day) == 4 and chat.turns(conn, day) == []


def test_ask_refuses_bad_input_and_spent_budget(tmp_path):
    conn = _ready(tmp_path)
    day = chat.latest_day(conn)
    with pytest.raises(chat.ChatError):
        chat.ask(conn, day, "   ", dry=True)
    with pytest.raises(chat.ChatError):
        chat.ask(conn, "1999-01-01", "hello", dry=True)
    conn.execute("INSERT INTO briefing_chat(day, role, text, cost_usd) VALUES (?, 'owner', 'x', 0), (?, 'agent', 'y', 9.0)", (day, day))
    conn.commit()
    with pytest.raises(chat.ChatError, match="budget"):
        chat.ask(conn, day, "one more", dry=True)


def test_material_falls_back_when_data_missing(tmp_path):
    conn = _ready(tmp_path)
    day = chat.latest_day(conn)
    conn.execute("UPDATE briefings SET data = NULL WHERE day = ?", (day,))
    assert "Fluxonium readout" in chat.material(conn, conn.execute("SELECT * FROM briefings WHERE day = ?", (day,)).fetchone(), 24)
