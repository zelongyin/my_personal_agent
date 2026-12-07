---
name: mailbox
title: Mail
purpose: Sort the owner's mail by what matters to them.
status: standard
phase: workhorse
trigger:
  clock: "*:00/5"
  owner: ["a mail rule saved or removed on the Mail page, or saved from the owl's card"]
sources:
  gmail: {origin: outside, access: "IMAP, read-only; nothing is marked, moved or deleted"}
  owner's mail rules: {origin: owner, access: "typed on the Mail page, or drafted by the owl and saved by the owner's tap"}
goal:
  does: "Sort each new message: priority, kind, a one-line summary, whether it needs a reply, and any event it announces"
  prompt: prompts/triage.v5.md
  tools: none
  output: Triage checked with pydantic, with at most one MailEvent per message
record:
  owns: [mail, mail_events, mail_rules]
  reads: [profile.md, events, event_feedback]
  frame: [items, scores, feedback, feedback_uses, runs]
acts: []
emits:
  event.found: {origin: outside, key: "the message id", to: "the calendar, which decides and writes the outcome back"}
  links.found: {origin: outside, key: "the message id", to: "the digest, which files the links on a reading tab"}
listens: {}
shows: [Work, Mail]
routes:
  - GET /api/mail/rules
  - POST /api/mail/rules
  - PUT /api/mail/rules/{rule_id}
  - DELETE /api/mail/rules/{rule_id}
budget: {run_cost_cap_usd: 0.2}
flow:
  - fetch: "Reads new mail from Gmail every 5 minutes, read-only"
  - model: "Sorts each message, with no tools"
  - code: "Applies your mail rules on top"
  - signal: "Sends events it found to the calendar, and newsletter links to the digest"
  - tell: "Pushes priority 8 and above, and whatever a rule says to push"
  - show: "Rebuilds the Mail page: what to read first, then a group per kind, the last two weeks only"
---

## What it is for

Every five minutes it reads new mail and the Reader gives each message a priority, a kind, a one-line summary and whether it needs a reply. Priority 8 and above pushes a notification to the phone.

The owner can also set rules for a while, such as "mail from Plassys is high priority until Friday, and push it". A rule is a few words, a priority, a last day and whether to push. The owner sets rules on the Mail page, or the owl drafts one and the owner taps Save. Rules end by themselves after their last day. Code: `rules.py`; routes: `routes.py`.

## How it decides

A tool-less model reads each message as data. It may attach one dated event, which plain code sends to the calendar as `event.found` (origin outside, keyed by the message); the calendar decides and the outcome is copied into `mail_events`. Article links from newsletters go to the digest as `links.found`, and it files them on the reading tabs.

Rules in force are part of the Reader's instructions, as the owner's words, outside the mail's `<data>`. After the Reader answers, plain code applies them again: a message is matched when one of the rule's comma-separated words appears in its sender's name, its address, its list or its subject, ignoring case. A matched message gets the rule's priority, the highest one when several rules match. A push rule pushes each matched message once, through the usual alert path, even below priority 8. The Reader's own priority stays in its `scores` row for comparison, and `mail.rules` notes which rules matched.

Routes (the frame mounts `routes.py`; owner only): `GET /api/mail/rules` lists the rules in force, `POST /api/mail/rules` takes `{match, priority (0-10 or high/normal/low), until (YYYY-MM-DD, inclusive, local; empty means a week), push, note, source (app or owl)}` and returns the rule or a 422 with the reason, and `DELETE /api/mail/rules/{id}` takes a rule off. A rule taken off or past its day stays on record.

The page lists a window, the last `show_days` (14) by send date, and caps each group at `group_cap`
(120) rows. Older and capped-out messages stay in the record and in the archive; they are simply not
listed, because the owner reads the top few and leaves the rest. Only Top draws full cards. A rule in force that the owner set high also keeps its mail in Top, though high (8) is under Top's bar.

## Take it out and

The Mail page goes, events stop arriving from mail, and newsletter links leave the reading tabs. The owl's mail-rule cards stop working: Save gets a 404. Since 2026-11-16 it hands events to the calendar and links to the digest by signal, so it no longer does their jobs.
