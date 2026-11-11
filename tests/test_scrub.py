from core import config


def test_scrub_replaces_secret_values(monkeypatch):
    monkeypatch.setattr(config, "env", lambda: {"A_KEY": "ABCDEFGH12345678", "SHORT": "abc", "EMPTY": ""})
    assert config.scrub("key ABCDEFGH12345678 rejected, abc fine") == "key <secret> rejected, abc fine"
    assert config.scrub("") == "" and config.scrub(None) == ""
