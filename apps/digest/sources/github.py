"""GitHub fetchers: releases.atom for watched repos; the search API for new repos."""
from __future__ import annotations

import datetime as dt

import feedparser

from core.items import Item, clean

from .base import Fetcher, FetchResult, cold_start, http_client
from .rss import entries_to_items


class GithubReleasesFetcher(Fetcher):
    name = "github_releases"

    def __init__(self, repos: list[str], log=print):
        self.repos = repos
        self.log = log

    def fetch(self, since: dt.datetime | None, until: dt.datetime) -> FetchResult:
        res = FetchResult(source=self.name)
        since = cold_start(since, until)
        errors = []
        with http_client(transport=self.transport) as client:
            for repo in self.repos:
                try:
                    r = client.get(f"https://github.com/{repo}/releases.atom")
                    r.raise_for_status()
                    got = entries_to_items(feedparser.parse(r.content), self.name, repo, since, until,
                                           id_prefix=f"{repo}#",
                                           extra={"repo": repo, "image": f"https://github.com/{repo.split('/')[0]}.png?size=96"})
                    for it in got:
                        it.title = f"{repo} · {it.title}"
                    res.items += got
                    self.log(f"  github_releases: {repo}: {len(got)} new")
                except Exception as e:
                    errors.append(f"{repo}: {type(e).__name__}: {e}")
        if errors:
            res.error = "; ".join(errors)
        res.complete_until = until if len(errors) < max(1, len(self.repos)) else None
        return res


class GithubSearchFetcher(Fetcher):
    name = "github_search"

    def __init__(self, queries: list[dict], token: str = "", per_query: int = 30, log=print):
        self.queries = queries
        self.token = token
        self.per_query = per_query
        self.log = log

    def fetch(self, since: dt.datetime | None, until: dt.datetime) -> FetchResult:
        res = FetchResult(source=self.name)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        since = cold_start(since, until)
        since_day = since.date().isoformat()
        errors = []
        with http_client(headers=headers, transport=self.transport) as client:
            for q in self.queries:
                query = q["query"].replace("{since}", since_day)
                try:
                    r = client.get("https://api.github.com/search/repositories",
                                   params={"q": query, "sort": "stars", "order": "desc", "per_page": self.per_query})
                    r.raise_for_status()
                    n = 0
                    for repo in r.json().get("items", []):
                        created = dt.datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00"))
                        if created < since:
                            continue
                        res.items.append(Item(
                            source=self.name,
                            external_id=repo["full_name"],
                            url=repo["html_url"],
                            title=f"{repo['full_name']}",
                            abstract=clean(repo.get("description") or ""),
                            authors=[repo["owner"]["login"]],
                            published_at=created,
                            raw={k: repo.get(k) for k in ("full_name", "description", "stargazers_count", "language",
                                                            "topics", "created_at", "pushed_at", "html_url")},
                            extra={"query": q["name"], "stars": repo.get("stargazers_count", 0),
                                   "language": repo.get("language"), "image": repo["owner"].get("avatar_url")},
                        ))
                        n += 1
                    self.log(f"  github_search: {q['name']}: {n} new")
                except Exception as e:
                    errors.append(f"{q['name']}: {type(e).__name__}: {e}")
        if errors:
            res.error = "; ".join(errors)
        res.complete_until = until if len(errors) < max(1, len(self.queries)) else None
        return res
