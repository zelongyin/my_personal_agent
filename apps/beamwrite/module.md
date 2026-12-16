---
name: beamwrite
title: Beamwrite
purpose: Keep the owner's EBPG beam-write log and work out the sheet's alignment sums as they type.
status: standard
phase: trial
trigger:
  clock: none
  listens: []
sources:
  the owner: {origin: owner, access: "the four-step form, from the CDB page's Beamwrite button (tailnet only)"}
  lab sheet copy: {origin: outside, access: "data/sheets/ats-ebpg-beamwrites-2024-2025.json, the Docs piece's copy, brought in once by load.py"}
goal: none
record:
  owns: [beam_writes]
  reads: ["data/sheets/"]
  frame: []
acts: []
routes:
  - GET /api/beamwrite/writes
  - GET /api/beamwrite/writes/{wid}
  - POST /api/beamwrite/writes
  - POST /api/beamwrite/writes/{wid}
  - POST /api/beamwrite/writes/{wid}/delete
emits: {}
listens: {}
shows: [Lab, CDB, Beamwrite]
notes: [wiki/notes/beam-writes.md]
budget: {run_cost_cap_usd: 0}
flow:
  - wait: "The owner fills in a write at the tool, step by step: setup, optical alignment, pattern config, find chip in SEM, write"
  - code: "Works out the chip center and width, the corner's offset from optical to SEM, and where each mark should be in the SEM"
  - save: "Keeps each field a moment after it is typed, in the house's own log"
  - show: "Lists the writes newest first, opened from the CDB page, with Copy on each to start a new write from it"
---

## What it is for

The lab logged every EBPG write in a Google Sheet, "ATS EBPG Beamwrites 2024-2025", one column per write, with
formulas that turn the optical alignment into SEM coordinates. The owner wanted the same on Lab, on the phone, at the
tool (2026-12-12), not a copy that follows the sheet. The sheet's 104 writes were brought in once so Copy works
from the first day; the sheet itself is not watched.

## How it decides

No model. The sums are the sheet's own: center = (TL + BR) / 2 and width = |TL − BR| from the optical chip corners;
Δ = chip corner in the SEM − chip corner optical; each mark's expected SEM position = its optical position + Δ. A
copied write also shows where to look for each optical mark (the new corner plus the old mark's offset from its
corner). `fields.py` holds the fields and the sums; `beamwrite.js` does the same sums live, and the tests hold
`fields.calc` to the values the sheet itself computed. Holder and Quadrant are entered as one pick from the tool's posted holder list (`fields.HOLDERS`), and each time has a Now button; both are kept as the sheet keeps them.
