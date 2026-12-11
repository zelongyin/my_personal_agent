---
name: briefing
title: Briefing and Agent chat
purpose: Write the owner's morning briefing and answer them in the Agent chat.
status: flagged
phase: workhorse
trigger:
  clock: "06:20"
  owner: [a message in the Agent chat]
sources:
  owner chat: {origin: owner, access: "what the owner types"}
goal:
  does: "Write your morning briefing, and answer you in the Agent chat"
  prompt: [prompts/brief.v3.md, prompts/chat.v4.md]
  tools: none for the briefing; twelve for the chat, four that look (list, search_items, search_feedback, read_memory), two that change something small at once (save_note, settings), six that only draft for the owner's tap (calendar, calendar_rule, build_request, todo, which adds, ticks, unticks, changes or removes one line and whose card goes to the to-do list's own route, mail_rule once the mailbox has its table, reminder once the reminders table exists); a caller may hand over its own lookups in place of search_items and read_memory (the owl's house search and web reader)
  output: the briefing as checked text; the chat's drafts wait for a tap
record:
  owns: [briefings, briefing_chat]
  reads: [mail, events, mail_rules, active_reminders, feedback, notes, event_feedback, active_ratings, inbox, wiki/board.yaml, wiki/board-closed.yaml, config/calendar-policy.md, data/todo.md]
  frame: [items, scores, feedback, feedback_uses, inbox, jobs, notes, runs]
acts:
  - change the owner's Google calendars: {gate: tap, ledger: "event_writes"}
emits:
  briefing.written: {origin: outside, key: "the day and the text", to: "the owl, which says it in its chat in active mode"}
listens:
  round.update: {mode: contained, daily_cap: 40, does: "says in the chat when a round with a request filed here starts and ends, and its cost (signals.py)"}
shows: [Home, the Agent card, Dev, History]
routes:
  - POST /api/brief/chat/reminder-noted
budget: {run_cost_cap_usd: 0.25, chat_cost_cap_usd: 0.3}
notes: [wiki/notes/home-feed.md]  # the feed's cards and threads are drawn by this piece's pages
flow:
  - wait: "At 06:20, after the digest and the mail"
  - code: "Gathers the day: top papers and news, priority mail, today's events, market moves, open requests"
  - model: "Writes a short numbered briefing from it, with no tools"
  - save: "Keeps it"
  - show: "Shows it on Home, in the Agent card"
  - signal: "Tells the owl it is written, so the owl can say it in its chat"
  - wait: "Your message in the Agent chat"
  - model: "Answers with tools that look things up or draft a change"
  - act: "Changes your calendar only after you tap the draft"
---

## What it is for

At 06:20 it gathers the day, from the top papers and news to priority mail, events, market moves and open requests, and a stronger model writes a short numbered briefing for Home. The same folder holds the Agent chat, the one part of the house that holds tools.

## How it decides

The briefing's model reads the day as data and has no tools. The chat's model has twelve tools, one for each kind of thing it changes plus its lookups: four only look, two change something small inside the house at once (a note, the look or the welcome line), and six only draft a calendar change, a calendar rule, a mail rule, a reminder, a to-do item or a build request for the owner's tap.

## Take it out and

Home loses its briefing and its chat, and the active owl loses the engine it answers with. Its purpose needs an "and", so it is two pieces in one folder.
