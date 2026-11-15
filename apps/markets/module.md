---
name: markets
title: Markets
purpose: Track the watchlist's daily prices, with the usual indicators.
status: flagged
trigger:
  clock: "14:30"
sources:
  twelve data: {origin: outside, access: the official API with a free key}
  alpha vantage: {origin: outside, access: the official API, as the fallback}
goal: none
record:
  owns: [prices]
  reads: [config/markets.yaml]
  frame: [runs]
acts: []
emits: {}
listens: {}
shows: [Markets]
budget: {run_cost_cap_usd: 0}
---

## What it is for

Daily closing prices for the watchlist after the US close, and every ten minutes during trading hours once that timer is on. It works out the indicators itself.

## How it decides

Plain code. There is no model step.

## Take it out and

The Markets tab goes and the briefing loses a line. Its only debt is writing the cost ledger with its own SQL.
