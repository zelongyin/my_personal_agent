---
name: feedback
title: Feedback
purpose: Show the owner every piece of feedback they gave, with where each went.
status: flagged
phase: workhorse
trigger:
  owner: [opening the Feedback page]
sources:
  owner's feedback: {origin: owner, access: "read from the pieces that collect it"}
  receipts: {origin: house, access: "the frame's feedback_uses, left by each reader"}
goal: none
record:
  owns: []
  reads: [profile.md, mail, event_feedback, active_ratings, active_messages, active_distill_inputs, active_distills, mail_rules, wiki/board.yaml, wiki/board-closed.yaml, wiki/suggestions.yaml]
  frame: [feedback, notes, items, inbox, jobs, conversation, feedback_uses]
acts: []
emits: {}
listens: {}
shows: [Dev, Feedback]
routes:
  - GET /api/feedback/all
  - GET /api/feedback/search
budget: {run_cost_cap_usd: 0}
notes: [wiki/notes/feedback.md]
flow:
  - wait: "When you open Dev, Feedback"
  - code: "Gathers every vote, mark, rating, reply and request from the pieces that keep them"
  - code: "Tags each with where it went, from the receipts readers leave and the votes profile.md cites"
  - code: "Counts the trends: a bar per day, a row per week, how much was used"
  - show: "Lists them by day, newest first, under the trends"
---

## What it is for

The owner gives feedback in many places: a vote on a paper or a message, a Done mark, a note, a verdict on an event from mail, a rating on the owl's thought, a reply on the Board, an answer on Ideas, a build request, a mail rule. Each piece keeps its own. This one gathers them by day, newest first, and tags each with where it went.

## How it decides

It does not decide anything. A tag comes from a record, never a guess. Readers that put feedback into a prompt or a round leave a receipt through the frame (`core/feedback_uses.used`): the paper scorer, the mail triage, the mail event finder, the morning briefing, the taste distiller and its replay, and each build round. A vote cited in an approved line of profile.md (the distiller writes `<!-- votes: … -->` beside it) is tagged "In profile.md". A receipt read in the reader's latest run is "in use now"; an older one has dropped out of that reader's window. The owl's ratings are tagged from the owl's own record of which ratings each memory update folded in. A request's tag follows it from the build inbox to its round. A piece of feedback that nothing has read says so.

## Take it out and

The Feedback page loses its list of past feedback. Every piece keeps collecting and using feedback as before, and the receipts keep accruing for when it comes back.
