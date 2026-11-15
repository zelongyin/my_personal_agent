---
name: mailbox
title: Mail
purpose: Sort the owner's mail by what matters to them.
status: flagged
trigger:
  clock: "*:00/30"
sources:
  gmail: {origin: outside, access: IMAP, read-only; nothing is marked, moved or deleted}
goal:
  prompt: prompts/triage.v3.md
  tools: none
  output: Triage checked with pydantic, with at most one MailEvent per message
record:
  owns: [mail, mail_events]
  reads: [profile.md, events]
  frame: [items, scores, feedback, runs]
acts:
  - add events to the From the agent calendar, through the calendar's code: {gate: contained, ledger: event_writes}
emits: {}
listens: {}
shows: [Work, Mail]
budget: {run_cost_cap_usd: 0.2}
---

## What it is for

Every half hour it reads new mail and the Reader gives each message a priority, a kind, a one-line summary and whether it needs a reply. Priority 8 and above pushes a notification to the phone.

## How it decides

A tool-less model reads each message as data. It may attach one dated event, which plain code adds to the From the agent calendar, a calendar only the house writes. Article links from newsletters go to the reading tabs.

## Take it out and

The Mail page goes, events stop arriving from mail, and newsletter links leave the reading tabs. It does the calendar's job and the digest's job itself, which is its debt; signals will hand both back.
