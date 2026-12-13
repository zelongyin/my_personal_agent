---
name: cdb
title: CDB
purpose: Show the owner's chips from the lab's fabrication database.
status: standard
phase: trial
trigger:
  clock: "hourly at :20, 07:00-23:00"
sources:
  chip database: {origin: outside, access: "linqs-cdb.dev, a lab mate's service, its own HTTP API with the owner's token"}
goal: none
record:
  owns: [cdb_writes]
  reads: [config/cdb.yaml, data/cdb/snapshot.json, data/cdb/fab/]
  frame: [runs]
acts:
  - "save the entry the owner filled in to cdb": {gate: tap, ledger: cdb_writes}
  # contained: a proposal is staged, not applied. Nothing is in cdb until a person approves each step in
  # its pending queue, no one else sees it meanwhile, and the owner can withdraw the whole thing.
  - "propose the steps read out of a fab document to cdb": {gate: contained, ledger: cdb_writes}
routes:
  - GET /api/cdb/projects
  - POST /api/cdb/projects
  - GET /api/cdb/form
  - POST /api/cdb/read
  - GET /api/cdb/pins
  - POST /api/cdb/pins/{node}
  - GET /api/cdb/sticker
  - GET /api/cdb/entries
  - POST /api/cdb/entry
emits: {}
listens: {}
shows: [Lab, CDB]
notes: [wiki/notes/cdb-chips.md, agent/plans/2026-12-11-cdb-add-entry.md]
budget: {run_cost_cap_usd: 0}
flow:
  - fetch: "Every hour in lab hours, reads the project's wafers and chips, then each one's process history"
  - save: "Keeps the last reading in a file, so a site build does no network work"
  - show: "Lays the chips out on the Lab tab: work in progress first, then by last step, and a page per chip"
  - wait: "The owner's tap on Save in the + form, which is the only thing that writes to cdb"
  - act: "Sends that one entry to cdb, which holds it in its own review queue"
  - act: "On the owner's ask, sends a batch read out of a fab document as one cdb proposal: the document's
         text travels with it and each step carries the line it came from, and a person approves, edits or
         rejects each one in cdb's pending queue (python -m apps.cdb.propose)"
---

## What it is for

The lab records its fabrication in cdb, a chip database a lab mate runs: every wafer, piece and chip, each
process step with its tool and recipe, and each measurement. The owner wanted that inside their own house,
read on the phone beside the SOPs. This reads the owner's project (KESTREL in `config/cdb.yaml`) and lays it out:
the chips with a planned or started step first, then every chip by its last step, and one page per chip with its
whole history, newest first, planned steps on top.

## How it decides

No model. The frame does not build these pages: the hourly run does, after its read, and each page carries a
fingerprint of its content so an open page reloads only when its chips changed. Pieces that share their whole history (a wafer diced and processed together) fold into one row with
a count. A step's blank fields are left out. A failed read keeps the last good copy and says why at the top.

## The project menu

The page opens on `default` (KESTREL) and its menu switches between the projects read every hour. A project not
yet read can be added from the menu after a yes that says its size (measured 2026-12-07: all eight projects are 607
chips, a 4.3 MB copy, 17 MB peak memory and about 2.5 minutes, so the cost is the lab mate's server, about one
request per chip an hour, not the house). The menu writes `projects:` in `config/cdb.yaml` and starts a read.

## Fab data and writes

`data/cdb/fab/` is a temporary folder for the owner's fab files and notes (long term they live on OneDrive). Writes
to cdb are not made by this piece: on 2026-12-07 the front-end session, asked by the owner, sent two proposals
drafted from the KATS fab logs (KATS01_v1, KATS01_v2 with quadrants A-D); they wait in the owner's cdb review
queue, and each request and answer is kept in `data/cdb/writes/`.

## Its limits

Read only: this piece sends no write, so nothing lands in cdb's review queue. Writing (the owl drafting a step
from a note for the owner to send) would be a later piece with its own tap. The token is `CDB_TOKEN` in `.env`;
cdb makes every token expire within 90 days, and a refused token shows on the page.
