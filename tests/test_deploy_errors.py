"""Round #5's Deploy (2026-11-16): main moved, then `uv` could not be found under systemd and the API answered a
plain-text 500, which Safari shows as "The string did not match the expected pattern". Both halves, fixed."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

import core.auth
from core import db
from core.jobs.kinds import repo_change as rc
from core.web import api


def test_sync_finds_uv_where_systemd_hides_it(monkeypatch, tmp_path):
    fake = tmp_path / "uv"
    fake.write_text('#!/bin/sh\necho "$@" > "$(dirname "$0")/args"\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")  # as under systemd: no ~/.local/bin
    monkeypatch.setenv("UV", str(fake))  # what `uv run` tells its children
    monkeypatch.setattr(rc, "ROOT", tmp_path)
    assert rc._sync() is True and (tmp_path / "args").read_text().strip() == "sync --frozen"
    monkeypatch.setenv("UV", str(tmp_path / "missing" / "uv"))
    assert rc._sync() is False  # recorded as not synced, not a crash halfway through a deploy


def test_an_unexpected_error_answers_in_json(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))

    def broken(conn, job_id, log=print):
        raise FileNotFoundError(2, "No such file or directory", "uv")

    monkeypatch.setattr(rc, "deploy", broken)
    r = TestClient(api.app, raise_server_exceptions=False).post("/api/construction/rounds/5/deploy",
                                                                 headers={"Tailscale-User-Login": "owner@example.com"})
    assert r.status_code == 500 and r.json()["detail"].startswith("FileNotFoundError:") and "uv" in r.json()["detail"]
