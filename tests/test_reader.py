from core.llm.reader import DATA_PREAMBLE, MockReader, ScoreInput, parse_scores, user_message


def test_parse_scores_validates_and_counts():
    raw = {"scores": [
        {"id": "1", "score": 9, "reason": " ".join(["w"] * 40), "tags": ["A", "B", "C", "D"]},
        {"id": "2", "score": 11, "reason": "too high", "tags": []},      # invalid: score
        {"id": "9", "score": 5, "reason": "unknown id", "tags": []},     # invalid: not in batch
        {"id": "1", "score": 3, "reason": "duplicate", "tags": []},      # invalid: dup
        "garbage",
    ]}
    scores, invalid, missing = parse_scores(raw, {"1", "2", "3"})
    assert [s.id for s in scores] == ["1"]
    assert len(scores[0].reason.split()) == 20 and scores[0].tags == ["A", "B", "C"]
    assert invalid == 4 and missing == 2


def test_parse_scores_tolerates_json_string():
    scores, inv, miss = parse_scores({"scores": '[{"id":"7","score":4,"reason":"ok","tags":["X"]}]'}, {"7"})
    assert scores[0].score == 4 and inv == 0 and miss == 0


def test_user_message_wraps_data():
    msg = user_message([ScoreInput(id="1", title="T <b>", abstract="A", source="rss")])
    assert msg.startswith(DATA_PREAMBLE) and "<data>" in msg and '<item id="1" source="rss">' in msg


def test_mock_reader_is_deterministic():
    items = [ScoreInput(id=str(i), title="t") for i in range(20)]
    a = MockReader(["X", "Y"]).score(items)
    b = MockReader(["X", "Y"]).score(items)
    assert [s.score for s in a.scores] == [s.score for s in b.scores]
    assert all(0 <= s.score <= 10 and s.tags[0] in ("X", "Y") for s in a.scores)
