---
name: diary
title: Diary
purpose: Write a short entry about the house's week every Sunday night.
status: standard
phase: workhorse
trigger:
  clock: "23:30"   # nightly timer; with app.yaml cadence: weekly only Sunday writes
sources:
  history and handoffs: {origin: house, access: "the git log and agent/team/*/log.md"}
goal:
  does: "Write a short entry about the house's week"
  prompt: prompts/diary.v2.md
  tools: none
  output: a short entry, checked
record:
  owns: [wiki/diary/]
  reads: [briefings, briefing_chat, mail]
  frame: [items, scores, feedback, notes, runs]
acts:
  - save its page in the house's own git repo, by path (core/gitsave.py), so the GitHub backup holds it: {gate: contained, ledger: the git history}
emits:
  page.written: {origin: house, key: "the day and the run", to: "the wiki, which rebuilds Dev, Diary"}
listens: {}
shows: [Dev, Diary]
budget: {run_cost_cap_usd: 0.1}
flow:
  - wait: "At 23:30 on Sundays (the timer fires nightly; other nights it stops here)"
  - code: "Gathers the week from the database, the git log and the team's handoffs"
  - model: "Writes about 260 words looking back over the week, with no tools"
  - save: "Saves the entry as a page under wiki/diary/"
  - signal: "Tells the wiki a page was written, and the wiki rebuilds Dev, Diary"
---

## What it is for

One entry a week, on Sunday at 23:30, looking back over the week, written from the database, the git log and the team's handoffs. Until 2026-11-24 it wrote every night; `cadence: daily` in app.yaml brings that back.

## How it decides

A tool-less model reads the day as data and writes about 150 words.

## Take it out and

Nothing else notices. When an entry is written it sends `page.written`, and the wiki rebuilds its pages; it no longer calls the wiki's builder (since 2026-11-16).
