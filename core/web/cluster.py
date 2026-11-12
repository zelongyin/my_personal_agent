"""Group items that are the same story told by different outlets, for display only.

Seven outlets reporting one event give seven items: dedupe upstream is by (source, external_id) and content
hash, which cannot see that. This clusters by headline wording — no model call, no network, deterministic —
and the page shows the best-scoring item with the others listed under it. Nothing is deleted: every item keeps
its row, its score and its vote buttons, and a cluster that is wrong only costs a line of links on one card.

News only. Paper titles are short and share their field's vocabulary, so the same rule merges distinct arXiv
papers ("A Compiler for Fault Tolerant Quantum Computing" with "A Universal Fault-Tolerant Quantum Computing
Architecture"), and hiding a paper costs more than hiding a second telling of a news story.
"""
from __future__ import annotations

import re

# Words that carry no story: grammar, and the filler that headlines share regardless of subject.
STOP = frozenset("""
a an the and or but nor for yet so of in on at to from by with without about into over under after before
during against between through is are was were be been being has have had do does did will would can could
may might must shall should it its this that these those as if then than there here when where why how what
which who whom whose all any both each few more most other some such no not only own same too very s t don
now up down out off again further once he she they them his her their we our you your i me my
says say said report reports reported new news latest update updates live amid ahead after as-it-happened
analysis opinion exclusive breaking watch video photos first look why how what
""".split())

WORD = re.compile(r"[a-z0-9]+")
MIN_SHARED = 2      # fewer shared words than this is a coincidence, whatever the ratio
THRESHOLD = 0.62    # shared / smaller headline; tuned on a real day's feeds (see the sources note)


def tokens(title: str) -> frozenset[str]:
    """Content words of a headline: lowercase, punctuation and stopwords dropped, 1-2 letter words dropped."""
    out = {w for w in WORD.findall((title or "").lower()) if len(w) > 2 and w not in STOP}
    return frozenset(out)


def overlap(a: frozenset[str], b: frozenset[str]) -> float:
    """Shared words over the smaller headline. Beats Jaccard here: headlines differ a lot in length."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def similar(a: frozenset[str], b: frozenset[str], threshold: float = THRESHOLD) -> bool:
    return len(a & b) >= MIN_SHARED and overlap(a, b) >= threshold


def outlet(item: dict) -> str:
    extra = item.get("extra") or {}
    return extra.get("feed") or extra.get("repo") or {
        "hn": "Hacker News", "github_search": "GitHub", "github_releases": "GitHub", "arxiv": "arXiv",
    }.get(item.get("source", ""), item.get("source", ""))


def cluster(items: list[dict], threshold: float = THRESHOLD) -> list[dict]:
    """One card per story, in the order given, each lead carrying `covered_by` for the rest of its cluster.

    Single-link: an item joins a cluster when it resembles any member, so a story told three ways still
    gathers. The lead is the highest-scoring member, ties going to the earliest. Clusters appear where their
    first member did. Candidates come from a word index, so this stays quick on a day with hundreds of items.
    """
    toks = [tokens(i.get("title", "")) for i in items]
    members: dict[int, list[int]] = {}          # first index of a cluster -> its members
    where: dict[str, set[int]] = {}             # word -> clusters whose members use it
    for n, t in enumerate(toks):
        candidates = {c for w in t for c in where.get(w, ())}
        hit = next((c for c in sorted(candidates)
                    if any(similar(t, toks[m], threshold) for m in members[c])), None)
        if hit is None:
            hit = n
            members[n] = [n]
        else:
            members[hit].append(n)
        for w in t:
            where.setdefault(w, set()).add(hit)
    out = []
    for group in members.values():              # dicts keep insertion order = first appearance
        if len(group) == 1:
            out.append(items[group[0]])
            continue
        best = max(group, key=lambda m: (items[m].get("score", 0), -m))
        lead = dict(items[best])
        seen: set[str] = {outlet(items[best])}
        covered = []
        for m in group:
            name = outlet(items[m])
            if m == best or name in seen:      # one line per outlet, its best-scoring telling
                continue
            seen.add(name)
            covered.append({"id": items[m].get("id"), "outlet": name, "url": items[m].get("url", ""),
                            "title": items[m].get("title", ""), "score": items[m].get("score", 0)})
        lead["covered_by"] = covered
        out.append(lead)
    return out
