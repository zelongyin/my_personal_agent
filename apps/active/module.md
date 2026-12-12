---
name: active
title: Active owl
purpose: Speak up in the Home chat when new data in the record deserves the owner's attention.
status: standard
phase: workhorse
trigger:
  clock: a loop inside pa-api, a look every 5 minutes and after each finished run
  owner: [a message in the chat, a rating]
sources:
  owner chat: {origin: owner, access: "what the owner types and rates"}
  web: {origin: outside, access: "Anthropic's web search and fetch, through a separate reader that sees no owner data (web.py)"}
goal:
  does: "Decide what new data is worth telling you, and fold your ratings into its notes"
  prompt: [prompts/think.v5.md, prompts/distill.v1.md, prompts/route.v1.md, prompts/voice.v1.md]
  tools: none
  output: JSON checked with pydantic, then the word, topic and repeat guards
record:
  owns: [active_messages, active_topics, active_seen, active_updates, active_calls, active_feedback, active_memory, active_ratings, active_distills, active_distill_inputs, active_cleared, active_reminders, active_web]
  reads: [mail, events, briefings, prices, data/todo.md, wiki/notes, wiki/diary, wiki/board.yaml, apps/*/module.md, agent/team/*/memory.md]
  frame: [items, scores, runs, notes]
  costs: active_calls     # its own cost table: every model call with tokens and dollars
acts:
  - answer through the Agent chat's tools: {gate: tap, ledger: "event_writes, mail_rules and the build inbox"}
  - push a reminder at the time the owner booked it: {gate: tap, ledger: active_reminders}
  - "send one cleaned question to the web reader (a read that leaves the house)": {gate: contained, ledger: active_web}
emits: {}
listens:
  briefing.written: {mode: contained, daily_cap: 3, does: "posts today's briefing on the Home feed when the feed is on, else says it in the chat when active mode is on (signals.py)"}
  round.update: {mode: contained, daily_cap: 40, does: "says in the chat when a round with a request filed here starts and ends, and its cost"}
  event.written: {mode: contained, daily_cap: 40, does: "pushes each event the calendar added to From the agent or moved to the owner's phone; push.sent then files it under the day's Calendar post"}
  push.sent: {mode: contained, daily_cap: 200, does: "files every push sent to your phone under one feed post per kind per day when the feed is on, else copies it into the chat"}
shows: [Home, the chat on the scene, Settings, Agent]
routes:
  - POST /api/active/drafts/{message_id}/{kind}
  - POST /api/active/uncap
  - POST /api/active/cleared
  - GET /api/active/reminders
  - POST /api/active/reminders
  - DELETE /api/active/reminders/{rid}
  - GET /api/active/voices
  - POST /api/active/voice
  - POST /api/active/answer-model
  - POST /api/active/redo
  - GET /api/active/feed
  - POST /api/active/feed
  - POST /api/active/posts
  - POST /api/active/voice/clean
  - POST /api/active/speak
  - GET /api/active/kokoro
  - GET /api/active/posts/{post_id}
  - POST /api/active/posts/{post_id}/comment
  - POST /api/active/posts/{post_id}/act
  - POST /api/active/posts/{post_id}/done
budget: {day_usd: 0.30, replies_day_usd: 1.00, web_day_usd: 0.50, trial_usd: 3.00}
notes: [wiki/notes/active-agent.md, wiki/notes/home-feed.md, wiki/notes/owl-reading.md, wiki/notes/owl-voices.md,
  wiki/notes/active-agent-context-trim.md, wiki/notes/owl-trial-report.md, wiki/notes/owl-voice.md]
flow:
  - wait: "Wakes when another piece finishes a run, and every 5 minutes"
  - signal: "Also hears the morning briefing, and says it in the chat"
  - code: "Collects one line per new thing: mail, events, to-dos, the digest's picks, big market moves"
  - model: "Picks at most three things worth saying, in a few words, with no tools"
  - code: "Drops repeats, topics already raised and topics you marked cleared (unless they really changed), keeps quiet at night, and stops at 8 a day"
  - save: "Posts what is left to the chat on Home"
  - wait: "Your rating or your reply"
  - code: "Searches the whole house for your words and hands the best three hits to the answer"
  - model: "Answers, searching and opening anything in the house as it needs, and drafting cards you tap"
  - fetch: "May ask a separate web reader one cleaned question, logged with its cost and shown with its sources"
  - model: "Every 15 ratings, folds them into its memory notes, which you can undo"
  - wait: "A reminder you booked with a tap on its card"
  - tell: "At its time, a push to your phone and a line in the chat, mode on or off"
  - signal: "Hears every push the house sends and keeps a copy in the chat, marked as a notification"
---

## What it is for

The owl volunteers short pieces about new mail, events, to-dos, the digest's picks and big market moves, at most eight a day and never in quiet hours. Off by default; Settings, Agent switches it on.

Its answers come from the model you pick under the chat: Opus, Sonnet or Auto, where Haiku reads only your new message and picks Opus for judgment and Sonnet for quick things (and Opus while only Opus still has the chat cached, since that costs less); each answer says which model gave it, and a Sonnet answer can be redone on Opus (`route.py`).

Every message is also a post for the Home feed (wiki/notes/home-feed.md): a headline of up to ten words, the details, the picture of the article it rests on, two asks to tap, and a bell when it was also pushed (three a day at most). Each post has a thread: the owner comments or taps Remind me or Less like this, and the owl answers there; with the feed on, its news on a topic it raised in the last three days goes into that thread instead of a new post. The owner can write a post too, and the owl answers in its thread with the chat's tools. Posts come newest first; Done folds a post away under the feed, where Undo brings it back, and the owl's next look sees it marked done.

It writes in the voice you pick under Settings, Agent, Voice (app.yaml `voices`: as built, a texting labmate, a warm assistant, a wry colleague or a gentle owl), in its own messages and its answers alike; the voice changes how it sounds, never what is true.

It also keeps the reminders you book through it ("remind me at 3 pm to check the EBPG"): the chat drafts one, your Save books it (`reminders.py`), and at its time the loop sends a push to your phone and a line in the chat, whether or not the mode is on, quiet hours included, once. Settings, Notifications lists the ones waiting.

## How it decides

A tool-less model reads one packet of new lines and returns JSON, which the house checks for length, repeats and topics already raised. The owner's ratings feed a memory document that updates itself every 15 ratings, with a version history and Undo. Until November 17 two models answer side by side.

## Take it out and

Home's chat goes back to the plain Agent card. Its replies borrow the briefing's chat engine and it reads four other pieces through their code, which is its debt; step 4 of the plan makes the owl one piece.
