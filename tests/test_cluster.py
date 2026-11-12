"""Clustering the same story from several outlets (core/web/cluster.py)."""
from core.web.cluster import cluster, overlap, similar, tokens


def it(n, title, score=5, source="rss", feed="Outlet", url=""):
    return {"id": n, "title": title, "score": score, "source": source,
            "url": url or f"https://e.test/{n}", "extra": {"feed": feed}}


def test_tokens_drop_stopwords_punctuation_and_short_words():
    assert tokens("Nvidia's board to decide Jensen Huang’s fate") == {"nvidia", "board", "decide", "jensen", "huang", "fate"}
    assert tokens("") == frozenset() and tokens(None) == frozenset()


def test_overlap_uses_the_shorter_headline():
    a, b = frozenset("abcd"), frozenset("abxyzw")
    assert overlap(a, b) == 0.5                      # 2 shared / min(4, 6)
    assert overlap(frozenset(), a) == 0.0
    assert similar(frozenset(["alpha"]), frozenset(["alpha"])) is False   # one shared word is a coincidence


def test_same_story_from_several_outlets_becomes_one_card():
    items = [it(1, "Nvidia board to decide Jensen Huang's fate", score=7, feed="FT"),
             it(2, "Who could run Nvidia after Jensen Huang?", score=6, feed="WSJ"),
             it(3, "October inflation runs hotter than expected", score=8, feed="CNBC")]
    out = cluster(items)
    assert [i["id"] for i in out] == [1, 3]          # cluster sits where its first member was
    assert [d["id"] for d in out[0]["covered_by"]] == [2]
    assert out[0]["covered_by"][0]["outlet"] == "WSJ"
    assert "covered_by" not in out[1]


def test_lead_is_the_highest_scoring_member_and_the_original_is_untouched():
    items = [it(1, "Nvidia board to decide Jensen Huang's fate", score=4, feed="WSJ"),
             it(2, "Nvidia board set to decide Jensen Huang fate today", score=9, feed="FT")]
    out = cluster(items)
    assert len(out) == 1 and out[0]["id"] == 2 and out[0]["score"] == 9
    assert [d["id"] for d in out[0]["covered_by"]] == [1]
    assert "covered_by" not in items[1]              # the caller's dicts are not mutated


def test_boilerplate_does_not_chain_unrelated_stories():
    """The failure that set the threshold: 'stock market' is in every other headline."""
    items = [it(1, "Stock Market: Will S&P 500 Open Up or Down Today?"),
             it(2, "Stock Market News for Nov 12, 2026"),
             it(3, "Gold dims amid rising Fed rate-hike expectations")]
    assert len(cluster(items)) == 3


def test_distinct_stories_sharing_one_subject_stay_apart():
    items = [it(1, "Decision Models in Hugging Face"),
             it(2, "Pay for Hugging Face Hub with your Google Cloud Account")]
    assert len(cluster(items)) == 2


def test_order_is_preserved_and_edges_are_safe():
    items = [it(1, "Tin smelters curb output as prices slide"),
             it(2, "Barn owls return to the Somerset Levels"),
             it(3, "Cement makers face a carbon levy from April"),
             it(4, "Ferry crossings cancelled by a winter storm")]
    assert [i["id"] for i in cluster(items)] == [1, 2, 3, 4]
    assert cluster([]) == []
    assert len(cluster([it(1, "")])) == 1            # an empty title clusters with nothing


def test_one_line_per_outlet_even_when_it_runs_the_story_twice():
    items = [it(1, "Nvidia board to decide Jensen Huang's fate", score=7, feed="CNBC"),
             it(2, "Nvidia board set to decide Jensen Huang's fate", score=6, feed="CNBC"),
             it(3, "Nvidia board decides Jensen Huang's fate today", score=5, feed="WSJ")]
    out = cluster(items)
    assert len(out) == 1
    assert [d["outlet"] for d in out[0]["covered_by"]] == ["WSJ"]   # CNBC is already the lead's outlet
