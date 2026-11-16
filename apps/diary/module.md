---
name: diary
title: Diary
purpose: Write a short entry about the house's day every night.
status: standard
trigger:
  clock: "23:30"
sources:
  history and handoffs: {origin: house, access: "the git log and agent/team/*/log.md"}
goal:
  does: "Write a short entry about the house's day"
  prompt: prompts/diary.v2.md
  tools: none
  output: a short entry, checked
record:
  owns: [wiki/diary/]
  reads: [briefings, briefing_chat, mail]
  frame: [items, scores, feedback, notes, runs]
acts: []
emits:
  page.written: {origin: house, key: "the day and the run", to: "the wiki, which rebuilds Dev, Diary"}
listens: {}
shows: [Dev, Diary]
budget: {run_cost_cap_usd: 0.1}
flow:
  - wait: "At 23:30 every night"
  - code: "Gathers the day from the database, the git log and the team's handoffs"
  - model: "Writes about 150 words, with no tools; on Sundays it looks back over the week"
  - save: "Saves the entry as a page under wiki/diary/"
  - signal: "Tells the wiki a page was written, and the wiki rebuilds Dev, Diary"
---

## What it is for

One short entry about the house's day at 23:30, written from the database, the git log and the team's handoffs. On Sundays it looks back over the week.

## How it decides

A tool-less model reads the day as data and writes about 150 words.

## Take it out and

Nothing else notices. When an entry is written it sends `page.written`, and the wiki rebuilds its pages; it no longer calls the wiki's builder (since 2026-11-16).
