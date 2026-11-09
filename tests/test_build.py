from core.web.build import group


def test_group_partitions_every_item_once():
    items = [{"score": s, "forced": 0} for s in range(11)] + [{"score": 1, "forced": 1}]
    bands = group(items)
    assert sum(len(b["entries"]) for b in bands) == len(items)
    by = {b["key"]: [i["score"] for i in b["entries"]] for b in bands}
    assert by["must"] == [8, 9, 10, 1] and by["relevant"] == [6, 7] and by["glance"] == [4, 5] and by["rest"] == [0, 1, 2, 3]
