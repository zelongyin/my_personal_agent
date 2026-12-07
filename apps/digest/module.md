---
name: digest
title: Daily digest
purpose: Bring in the day's reading, ranked by the owner's taste.
status: standard
phase: workhorse
trigger:
  clock: "06:00"
  signals: [links.found]
sources:
  arxiv: {origin: outside, access: "the arXiv API"}
  feeds: {origin: outside, access: "the RSS feeds in config/feeds.yaml"}
  github: {origin: outside, access: "the official API, releases and search"}
  hacker news: {origin: outside, access: "the official API"}
goal:
  does: "Score each new paper and story against your taste"
  prompt: prompts/score.v2.md
  tools: none
  output: a score and a reason per item, checked
record:
  owns: []
  reads: [profile.md, config/feeds.yaml]
  frame: [items, scores, feedback, feedback_uses, source_state, runs]
acts: []
emits: {}
listens:
  links.found: {mode: contained, daily_cap: 200, does: "files each link once as a newsletter item on its tab (signals.py)"}
shows: [Home, Research, News, Markets news, the archive by day, Dev, Feedback]
budget: {run_cost_cap_usd: 0.5}
flow:
  - fetch: "Reads arXiv, the RSS feeds, GitHub and Hacker News each morning"
  - save: "Files new items in the archive, without duplicates"
  - signal: "Adds article links that mail found in newsletters"
  - model: "Scores each new item from 0 to 10 against your taste file and your recent votes, with no tools"
  - show: "Builds Research, News and the archive by day"
---

## What it is for

Each morning it fetches new papers and news from official APIs and feeds, and the Reader scores every item against the owner's taste file. Its items fill the Research, News and Markets tabs, and its Feedback page collects the owner's votes.

## Where each item goes

Every item gets one category: research, news or markets. That decides its tab (Research, News, or the news under
the prices on Markets). Each kind of source sets the category in its own config, and `tab_of` in
`core/web/build.py` reads it.

| Source | Configured in | Category |
|---|---|---|
| arXiv | `config/sources.yaml` → `arxiv` | always research |
| RSS and Atom feeds (journals, blogs, market news) | `config/feeds.yaml` | the feed's `kind:` (research, news or markets; news if missing) |
| Newsletters in the owner's mail | `apps/mailbox/app.yaml` → `newsletter_kinds` | per sender: news (default), markets, research, or off (kept in the mailbox only) |
| Hacker News, GitHub releases and search, Hugging Face daily papers | `config/sources.yaml` | always news |

A feed's kind is read live, so changing it in the Sources editor moves its items at once. A newsletter's kind is
stamped on its links when the mail is read, so a change applies to newsletters that arrive after it.

## How it decides

A tool-less model scores each item from 0 to 10 with a reason. It sees the last thirty votes as examples.

## Take it out and

Today the whole site stops building, because the frame builds Home and the day pages from the digest's scored days. That is the frame's debt.
