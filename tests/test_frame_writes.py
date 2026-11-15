"""The frame's functions for shared writes (module standard, step 1): the cost ledger, items and scores, the cost of a
model call and the result of a write, the taste file."""
import json
from types import SimpleNamespace

import pytest

from core import db, runs
from core.items import Item, insert_item, save_scores, set_extra, upsert_items
from core.llm.usage import WriteResult, usage_cost
from core.profile import profile_text


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "f.sqlite")
    db.init(c)
    return c


def test_the_cost_ledger_opens_updates_and_closes_a_run(conn):
    rid = runs.start(conn, "markets", "daily")
    r = conn.execute("SELECT app, kind, status, finished_at FROM runs WHERE id = ?", (rid,)).fetchone()
    assert (r["app"], r["kind"], r["finished_at"]) == ("markets", "daily", None)
    runs.update(conn, rid, status="partial", error="one source failed")
    runs.finish(conn, rid, status="ok", n_items=3, n_new=2, tokens_in=10, tokens_out=5, cost_usd=0.01, error=None)
    r = conn.execute("SELECT * FROM runs WHERE id = ?", (rid,)).fetchone()
    assert (r["status"], r["n_items"], r["n_new"], r["cost_usd"], r["error"]) == ("ok", 3, 2, 0.01, None)
    assert r["finished_at"].endswith("Z")
    with pytest.raises(ValueError, match="not a runs column"):
        runs.update(conn, rid, app="other")


def test_items_by_key_extra_and_scores(conn):
    mail = Item(app="mailbox", source="gmail", external_id="<a@x>", url="u", title="Hi", abstract="body")
    iid = insert_item(conn, mail, "mail:1:7")
    assert conn.execute("SELECT content_hash FROM items WHERE id = ?", (iid,)).fetchone()[0] == "mail:1:7"
    news = Item(app="digest", source="newsletter", external_id="k", url="v", title="Hi", abstract="body", extra={"kind": "news"})
    new, dups = upsert_items(conn, [news, news.model_copy(update={"external_id": "k2"})])  # same content: the second folds
    assert len(new) == 1 and dups == 1
    assert set_extra(conn, new[0], kind="markets") and not set_extra(conn, new[0], kind="markets")
    assert json.loads(conn.execute("SELECT raw FROM items WHERE id = ?", (new[0],)).fetchone()[0])["extra"]["kind"] == "markets"
    rid = runs.start(conn, "digest", "daily")
    save_scores(conn, [(new[0], rid, 7, "why", "[]", 0, "m", "v1")])
    save_scores(conn, [(new[0], rid, 2, "again", "[]", 0, "m", "v1")])  # the same item and run: the first stays
    assert conn.execute("SELECT score FROM scores WHERE item_id = ?", (new[0],)).fetchall()[0][0] == 7


def test_usage_write_result_and_profile():
    u = SimpleNamespace(input_tokens=1000, output_tokens=100, cache_read_input_tokens=2000, cache_creation_input_tokens=500)
    p = {"input": 4.0, "output": 20.0, "cached_input": 0.2, "cache_write": 5.0}
    assert usage_cost(u, p) == pytest.approx((1000 * 4 + 500 * 5 + 2000 * 0.2 + 100 * 20) / 1e6)
    r = WriteResult("an entry", "m", cost_usd=0.1)
    assert r.output == r.briefing == "an entry"
    from apps.briefing.write import WriteResult as Old  # the owl's import, kept until its trial ends
    from apps.briefing.write import usage_cost as old_cost
    assert Old is WriteResult and old_cost is usage_cost
    assert profile_text().startswith("#")
