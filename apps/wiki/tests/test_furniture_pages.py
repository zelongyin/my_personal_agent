"""Dev, Furniture: the map, a page per piece with its five-part diagram, the queue, built from a small house."""
from apps.wiki import build as wbuild
from apps.wiki import furniture as fw
from tests.test_furniture import house_at


def test_furniture_pages_render(tmp_path):
    house_at(tmp_path)  # writes the small house
    paths = {"apps": tmp_path / "apps", "core": tmp_path / "core", "schema": tmp_path / "schema.sql", "debt_path": tmp_path / "debt.yaml"}
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=tmp_path / "wiki",
                       team_dir=tmp_path / "no-team", furniture_paths=paths)
    fdir = tmp_path / "site" / "private" / "dev" / "furniture"
    assert {fdir / "index.html", fdir / "alpha.html", fdir / "beta.html", fdir / "gamma.html"} <= set(out)
    index = (fdir / "index.html").read_text()
    assert 'class="fu-map"' in index and 'class="on">Furniture' in index and "New since the list was made" in index
    assert "Trials and workhorses" in index and 'data-piece="alpha" data-phase="trial" data-off="0"' in index  # no phase in the file: a trial
    assert "<code>runs</code>" in index  # the check's `code` spans become <code>
    alpha = (fdir / "alpha.html").read_text()
    assert 'class="fp-chart"' in alpha and 'popovertarget="pop-alpha-goal"' in alpha and 'id="pop-alpha-talks" popover' in alpha
    assert "Uses the code of beta" in alpha and "event.found" in alpha
    assert "every half hour, it says" in alpha and "Every 30 minutes (*:00/30)" in alpha  # a setting with its own comment
    gamma = (fdir / "gamma.html").read_text()
    assert 'class="fp-flow"' in gamma and "Keeps a row of its own" in gamma and "k-signal" in gamma
    assert "<h2>What it is for</h2>" in (fdir / "alpha.html").read_text() or "What it is for" in alpha


def test_ring_order_puts_linked_pieces_together():
    pieces = [{"name": n} for n in ("a", "b", "c", "d")]
    links = [{"from": "a", "to": "c"}, {"from": "c", "to": "a"}, {"from": "b", "to": "d"}]
    order = [p["name"] for p in fw.ring_order(pieces, links)]
    assert order.index("c") == order.index("a") + 1 or order.index("a") == order.index("c") + 1
