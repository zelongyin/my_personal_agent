import datetime as dt
from pathlib import Path

import httpx
import pytest

FIX = Path(__file__).with_name("fixtures")
NOW = dt.datetime(2026, 11, 9, 11, 0, tzinfo=dt.UTC)   # Mon 06:00 ET
LONG_AGO = dt.datetime(2000, 1, 1, tzinfo=dt.UTC)


@pytest.fixture
def fixture_transport():
    """httpx.MockTransport that serves recorded fixtures by URL pattern."""
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "quantamagazine" in url:
            return httpx.Response(200, content=(FIX / "quanta.rss").read_bytes())
        if "releases.atom" in url:
            return httpx.Response(200, content=(FIX / "qutip_releases.atom").read_bytes())
        if "api.github.com/search" in url:
            return httpx.Response(200, content=(FIX / "gh_search.json").read_bytes())
        if "hn.algolia.com" in url:
            if "page=0" in url:
                return httpx.Response(200, content=(FIX / "hn.json").read_bytes())
            return httpx.Response(200, json={"hits": [], "nbPages": 1})
        if "public-api.wordpress.com" in url:
            return httpx.Response(200, content=(FIX / "wpcom.json").read_bytes(),
                                  headers={"content-type": "application/json"})
        if "dead.example" in url:
            return httpx.Response(403)
        return httpx.Response(404)
    return httpx.MockTransport(handler)
