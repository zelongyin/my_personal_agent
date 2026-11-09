"""Build fetchers from config/sources.yaml."""
from __future__ import annotations

from .arxiv import ArxivFetcher
from .base import Fetcher, FetchResult
from .github import GithubReleasesFetcher, GithubSearchFetcher
from .hn import HNFetcher
from .rss import RssFetcher

__all__ = ["FetchResult", "Fetcher", "build_fetchers"]


def build_fetchers(src: dict, github_token: str = "", log=print) -> list[Fetcher]:
    out: list[Fetcher] = []
    ax = src.get("arxiv") or {}
    if ax.get("categories") and ax.get("enabled", True):
        out.append(ArxivFetcher(ax["categories"], max_wait_minutes=ax.get("max_wait_minutes", 40),
                                extra_delay_days=ax.get("extra_delay_days", 0),
                                cold_start_days=ax.get("cold_start_days", 3), log=log))
    if src.get("github_releases"):
        out.append(GithubReleasesFetcher(src["github_releases"], log=log))
    if src.get("github_search"):
        out.append(GithubSearchFetcher(src["github_search"], token=github_token, log=log))
    hn = src.get("hn") or {}
    if hn and hn.get("enabled", True):
        out.append(HNFetcher(min_points=hn.get("min_points", 100), keywords=hn.get("keywords"), log=log))
    if src.get("rss"):
        out.append(RssFetcher(src["rss"], log=log))
    return out
