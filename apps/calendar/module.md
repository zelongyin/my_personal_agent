---
name: calendar
title: Calendar
purpose: Keep the owner's calendars in the house, each event ranked by their policy.
status: flagged
phase: workhorse
trigger:
  clock: "*:05/15"
  signals: [event.found]
sources:
  icloud: {origin: outside, access: "CalDAV, read-only"}
  google calendar: {origin: outside, access: "the Calendar API with the events scope"}
  stanford feeds: {origin: outside, access: "three published .ics links, read-only"}
goal:
  does: "Rank each new or changed event by your calendar policy"
  prompt: prompts/policy.v1.md
  tools: none
  output: a priority and a reason per event, checked
record:
  owns: [events, event_scores, event_writes, calendar_notices, event_feedback, event_marks]
  reads: [config/calendar-policy.md, mail_events, mail, items]
  frame: [runs]
acts:
  - change events on the owner's Google calendars: {gate: tap, ledger: "event_writes"}
  - add events heard as event.found to the From the agent calendar: {gate: contained, ledger: "event_writes"}
  - "take an event off From the agent at the owner's 👎, with Undo": {gate: tap, ledger: "event_writes"}
  - "add, change or delete an event from the Calendar page's form": {gate: tap, ledger: "event_writes"}
  - "add, change or remove a rule of config/calendar-policy.md from the owl's card": {gate: tap, ledger: "git, as the owner's change"}
routes:
  - GET /api/calendar/rules
  - POST /api/calendar/rules
  - GET /api/calendar/writable
  - POST /api/calendar/page/event
  - POST /api/calendar/event/remove
  - POST /api/calendar/event/restore/{write_id}
  - POST /api/calendar/mark
emits:
  event.written: {origin: "outside (the mail's)", key: "the event.found signal", to: "the owl, which tells the owner on the Home feed"}
listens:
  event.found: {mode: contained, daily_cap: 30, does: "skips past and known events, writes the rest to From the agent (signals.py)"}
shows: [Work, Calendar]
budget: {run_cost_cap_usd: 0.05}
notes: [wiki/notes/home-feed.md]  # event.written: the owl tells the owner what it added
flow:
  - fetch: "Reads iCloud, Google and three Stanford feeds, from yesterday to two weeks ahead"
  - code: "Expands repeating events and leaves out calendars you excluded"
  - save: "Replaces its copy of your calendars"
  - signal: "Picks up events mail found, and adds them to From the agent"
  - model: "Ranks each new or changed event by your policy, with no tools"
  - show: "Rebuilds the Work pages"
  - tell: "At night, pushes tomorrow's first event to your phone"
---

## What it is for

It copies the owner's calendars into the house every 15 minutes, from yesterday to two weeks ahead, and builds the Work pages. The night before, it pushes tomorrow's first event to the phone.

## How it decides

A tool-less model applies `config/calendar-policy.md` once to each new or changed event. Events on the owner's own calendars, and the ones they asked for, are never set aside. Changes to a calendar are drafts the owner taps, each kept in `event_writes` with its before and after.

An event the mail pipeline added shows the message it came from: `mail_events` names the item, and its sender, subject and time are read from the mailbox's `mail` and the digest's `items`. Read only, and labelled as from mail wherever it shows.

Recurrence rules from published feeds are expanded by python-dateutil (`rrule.py`); the window, EXDATE and RECURRENCE-ID overrides stay the house's own.

## Take it out and

The Work tab goes, the owl loses its calendar tools, and the events mail finds wait as signals until the calendar comes back.
