---
name: fridges
title: Fridges
purpose: Show the lab's cryostat fleet at a glance.
status: standard
phase: trial
trigger:
  clock: "*:00/10"
sources:
  lab fleet site: {origin: outside, access: "fleet.circuitqed.com, its own open JSON API, read-only"}
goal: none
record:
  owns: []
  reads: [config/fridges.yaml, data/fridges.json]
  frame: [runs]
acts: []
emits: {}
listens: {}
shows: [Lab, Fridges]
notes: [wiki/notes/fridges-page.md]
budget: {run_cost_cap_usd: 0}
flow:
  - fetch: "Every 10 minutes, reads the lab's own fleet API"
  - save: "Keeps the last reading in a file, so a site build does no network work"
  - show: "Lays the fridges out on the Lab tab, worst news first: alarms, then not reporting, then furthest from base"
---

## What it is for

The lab runs thirteen cryostats across four rooms and already has a site for them. That site is a
single-page app, so this reads the same open JSON API it reads and lays the numbers out for a phone: one line
per fridge with its phase and base temperature, opened for the still, 4 K, 50 K, pressures, flow and
compressor. The owner asked for their own layout, not an embed.

## How it decides

No model. Rows are sorted by what is wrong rather than by name: anything with an alarm or an error first,
then anything that has stopped reporting (no reading for `stale_minutes`, 20 by default), then by how far the
fridge is from base, then by name. Temperatures read as millikelvin below 1 K and kelvin above.

`run.py` does the one network call and writes `data/fridges.json`; `build.py` only reads that file, so the
page is rebuilt with every site build without touching the lab. When the lab site is down the run is recorded
partial, the last good reading stays on the page and the failure is printed under it.

Only what the site serves to anyone is read. `/api/logbook` needs a sign-in and is left alone.

## Take it out and

The Fridges tab goes and `data/fridges.json` stops being written. Nothing else reads it, nothing in the
record changes, and the lab's own site is untouched.
