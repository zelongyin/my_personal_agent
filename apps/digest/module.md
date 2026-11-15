---
name: digest
title: Daily digest
purpose: Bring in the day's reading, ranked by the owner's taste.
status: flagged
trigger:
  clock: "06:00"
sources:
  arxiv: {origin: outside, access: the arXiv API}
  feeds: {origin: outside, access: the RSS feeds in config/feeds.yaml}
  github: {origin: outside, access: the official API, releases and search}
  hacker news: {origin: outside, access: the official API}
goal:
  prompt: prompts/score.v2.md
  tools: none
  output: a score and a reason per item, checked
record:
  owns: []
  reads: [profile.md, config/feeds.yaml]
  frame: [items, scores, feedback, source_state, runs]
acts: []
emits: {}
listens: {}
shows: [Home, Research, News, Markets news, the archive by day, Dev, Feedback]
budget: {run_cost_cap_usd: 0.5}
---

## What it is for

Each morning it fetches new papers and news from official APIs and feeds, and the Reader scores every item against the owner's taste file. Its items fill the Research, News and Markets tabs, and its Feedback page collects the owner's votes.

## How it decides

A tool-less model scores each item from 0 to 10 with a reason. It sees the last thirty votes as examples.

## Take it out and

Today the whole site stops building, because the frame builds Home and the day pages from the digest's scored days. That is the frame's debt.
