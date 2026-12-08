---
name: wiki
title: Wiki and Dev
purpose: Render the house's written records as pages for the owner.
status: standard
phase: workhorse
trigger:
  build: [every site build]
  signals: [page.written]
  owner: [a pin on a note in Dev, Notes, an edit of a recipe on its page]
sources:
  wiki files: {origin: house, access: "wiki/, written by the owner and the agents"}
  team memory: {origin: house, access: "agent/team/"}
  module files: {origin: house, access: "apps/*/module.md, read through core.furniture"}
  the house's changes: {origin: house, access: "the git log of main, read through core.history (Dev, History, Changes; undo is the frame's)"}
goal: none
record:
  owns: []
  reads: [briefings, wiki/, agent/team/]
  frame: [runs, kv]   # and each piece's own cost table, when its module file names one; kv holds the pinned notes
acts: []
emits: {}
listens:
  page.written: {mode: contained, daily_cap: 20, does: "rebuilds the Wiki and Dev pages (signals.py)"}
shows: [Lab, Recipes, Wiki, Devices, Quantum Hardware, Dev, Furniture, Blog, Notes, Diary, History, Team]
routes:
  - POST /api/wiki/notes/{slug}/pin
  - GET /api/wiki/recipes/{slug}
  - POST /api/wiki/recipes/{slug}
  - POST /api/wiki/recipes/{slug}/restore
budget: {run_cost_cap_usd: 0}
notes: [wiki/notes/furniture.md, wiki/notes/piece-phases.md]
flow:
  - wait: "On every site build, and when another piece says a page was written"
  - code: "Reads wiki/, the team's memory, every piece's module file and the house's history"
  - show: "Builds Lab (Recipes; Fridges is apps/fridges), Wiki (Devices) and the Dev tabs: Furniture, Blog, Notes (in groups), Diary (by week), History (Changes and Briefings), Team"
  - wait: "Your pin on a note: Notes lists pinned ones first, then newest first"
  - save: "Keeps the pins in the house's key-value store and rebuilds the pages"
  - wait: "Your edit of a recipe on its page, or Bring back on one of its versions"
  - save: "Checks it reads as a recipe, writes the file and keeps it as a version in git (that file only), then rebuilds"
---

## What it is for

It turns the files under `wiki/` and the team's memory under `agent/team/` into the Wiki and Dev sections, and draws the Furniture tab from every piece's module file.

## How it decides

It does not. Plain code renders Markdown and YAML into pages on every site build.

## Take it out and

The Wiki and Dev sections go, and the bottom bar needs a small edit, because the frame asks this piece for its tabs.
