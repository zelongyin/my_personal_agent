"""Request #33: the owner edits a recipe on its page; every save is a version in git and any version can come back."""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.wiki import content, edit, routes
from core import db
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}
RECIPE = "title: Etch\nsteps:\n  - name: Gas\n    set: {o2: 10 sccm}\n"


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def house(tmp_path, monkeypatch):
    """A repo of its own with one recipe, and something else changed and staged that a save must leave alone."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "T")
    (tmp_path / "wiki" / "recipes").mkdir(parents=True)
    (tmp_path / "wiki" / "recipes" / "etch.yaml").write_text(RECIPE)
    (tmp_path / "other.txt").write_text("a\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "first")
    (tmp_path / "other.txt").write_text("b\n")
    git(tmp_path, "add", "other.txt")
    monkeypatch.setattr(content, "WIKI_DIR", tmp_path / "wiki")
    monkeypatch.setattr(edit, "REPO", tmp_path)
    return tmp_path


def test_save_keeps_versions_and_one_comes_back(house):
    s = edit.source("etch")
    out = edit.save("etch", RECIPE.replace("10 sccm", "12 sccm"), s["digest"])
    assert out["changed"] and out["version"]
    assert git(house, "show", "--stat", "--format=%s", "HEAD").count("|") == 1  # only the recipe, not other.txt
    assert "M  other.txt" in git(house, "status", "--porcelain")  # still staged, untouched
    vs = edit.versions("etch")
    assert len(vs) == 2 and "edited on its page" in vs[0]["subject"]
    with pytest.raises(edit.EditError, match="changed since"):  # a page opened before the save
        edit.save("etch", RECIPE, s["digest"])
    back = edit.restore("etch", vs[1]["sha"])
    assert back["changed"] and (house / "wiki/recipes/etch.yaml").read_text() == RECIPE
    assert len(edit.versions("etch")) == 3 and "back to its version of" in edit.versions("etch")[0]["subject"]


def test_a_recipe_that_does_not_read_is_refused(house):
    d = edit.source("etch")["digest"]
    for bad, why in (("title: [unclosed", "does not read"), ("- just a list", "set of fields"), ("steps: 3", "steps must be a list")):
        with pytest.raises(edit.EditError, match=why):
            edit.save("etch", bad, d)
    assert (house / "wiki/recipes/etch.yaml").read_text() == RECIPE and len(edit.versions("etch")) == 1
    with pytest.raises(edit.EditError, match="no such recipe"):
        edit.source("../etch")
    with pytest.raises(edit.EditError, match="no such version"):
        edit.restore("etch", "deadbeef")


def test_routes_are_owner_only_and_rebuild(house, tmp_path, monkeypatch):
    built = []
    monkeypatch.setattr(routes, "REBUILD", lambda: built.append(1))
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    client = TestClient(api.app)
    assert client.get("/api/wiki/recipes/etch").status_code == 403
    j = client.get("/api/wiki/recipes/etch", headers=OWNER).json()
    assert j["text"] == RECIPE and len(j["versions"]) == 1
    r = client.post("/api/wiki/recipes/etch", json={"text": RECIPE + "summary: s\n", "base": j["digest"]}, headers=OWNER)
    assert r.status_code == 200 and len(r.json()["versions"]) == 2 and built == [1]
    assert client.post("/api/wiki/recipes/etch", json={"text": RECIPE, "base": j["digest"]}, headers=OWNER).status_code == 409
    assert client.post("/api/wiki/recipes/etch", json={"text": "x: [", "base": ""}, headers=OWNER).status_code == 422
    sha = r.json()["versions"][1]["sha"]
    assert client.post("/api/wiki/recipes/etch/restore", json={"sha": sha}, headers=OWNER).json()["changed"] is True
    assert client.get("/api/wiki/recipes/nope", headers=OWNER).status_code == 404
