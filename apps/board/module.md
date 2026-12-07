---
name: board
title: Board and Ideas
purpose: Hold what the house wants from the owner, with their answers.
status: standard
phase: workhorse
trigger:
  owner: [a reply, a yes or a no in the app]
sources:
  agents' items: {origin: house, access: "written by the role sessions"}
  owner's answers: {origin: owner, access: "taps in the app"}
goal: none
record:
  owns: [wiki/board.yaml, wiki/suggestions.yaml, wiki/board-closed.yaml]
  reads: [inbox, jobs]  # what became of each yes: its build request and the round that took it
acts:
  - save the owner's answer on an Idea in git, that file only, right after the tap (core/gitsave.owner_change): {gate: tap, ledger: the git history}
  - send a ticket the owner raised to that role's live session and inbox file, or file it for the next build round: {gate: tap, ledger: the role's inbox file and the git history}
  - "push a round's answer on the owner's ticket or queued reply to their phone": {gate: contained, ledger: the item's thread}
emits: {}
listens:
  round.update: {mode: contained, daily_cap: 40, does: "answers the owner's ticket or queued reply when its build round is deployed or fails, and pushes it (signals.py)"}
shows: [Dev, Board]
routes:
  - GET /api/suggestions
  - POST /api/suggestions/{sid}
  - POST /api/tickets
budget: {run_cost_cap_usd: 0}
notes: [wiki/notes/home-feed.md]  # the owner's own tickets and posts
flow:
  - code: "Reads the Board and Ideas files the agents keep"
  - show: "Shows them under Dev, Board"
  - wait: "Your reply, yes or no"
  - save: "Writes your answer back into the file"
  - code: "Hands a reply to the role that posted it; a yes becomes a build request"
  - code: "Says under each yes what became of it: waiting, building, built and waiting for Deploy, deployed"
---

## What it is for

Two lists the agents keep for the owner. The Board holds what needs them now, and Ideas holds suggestions that want a yes, a no or a line of feedback.

## How it decides

It does not. It shows the two files and writes the owner's answers back into them. Under each yes it says what became of it, read from the construction inbox and the rounds, so the card is right after every round without an agent editing the file; built and deployed ideas, and noes, fold into Done. A reply reaches the role that posted the item, and a yes on an idea files a build request through the frame. The owner can delete a reply; one that went to the agents' work is withdrawn from the construction inbox through the frame, unless a round already took it.

## Take it out and

The Board tab goes, and the agents lose their way to ask the owner anything.
