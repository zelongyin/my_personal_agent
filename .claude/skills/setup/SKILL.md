---
name: setup
description: First-run interview for a fresh fork of this personal-agent house. Asks who the owner is and what they read, writes config/settings.yaml (owner section), profile.md, config/feeds.yaml, optionally config/markets.yaml and .env, then runs make doctor and a dry run. Use when the user says "set up", "get started", "/setup", or when make doctor shows REPLACE ME placeholders.
---

# /setup — move into the house

You are helping a new owner configure their own copy of this repo. Be brief and concrete; most answers are one line.
Work in this order and stop to ask only where marked. Never print secrets back, never commit `.env`.

## 0. Look first
Run `make doctor --no-net` (or `uv run python -m core.doctor --no-net`). It tells you what is already set.
Skip any step below that is already OK. If `uv` is missing, say so and stop: https://docs.astral.sh/uv/

## 1. Who lives here (ask, one message, four questions)
- Their first name, and what the agent should be called (default "<Name>’s agent").
- Timezone (IANA, e.g. Europe/Zurich). Push, digest and briefing times follow it.
- How they will reach the app: (a) just this machine, (b) a server on their Tailscale tailnet, (c) something else.
  For (b) ask the Tailscale login email; it becomes `owner_login`, the only identity the private API accepts.
Write the answers into `config/settings.yaml`: `owner.name`, `owner.agent_name`, `tz`, `owner_login`.
Set `notify.email: false` unless they ask for a daily email (that needs Gmail OAuth, a later step).

## 2. Their taste (the heart of it: profile.md)
Ask three things in one message: what they work on, what they want to see first (two or three tiers, with
examples), what they are tired of seeing. Then write `profile.md` following `profile.example.md`'s three
sections, first person, in their words where you can, under 600 words. Show it, ask for edits once.

## 3. Sources
`config/feeds.yaml` ships a starter list; `config/feeds_suggested.yaml` has vetted options by field.
From their profile, propose a set of 8–15 feeds (keep the generic ones they would plausibly read, drop the
rest, add suggested ones that fit). Show the list, apply on a yes. arXiv categories live in
`config/sources.yaml` under `arxiv.categories`; propose categories that match the profile and apply the same way.
Markets (`config/markets.yaml`) are optional: ask if they want a watchlist; if not, leave the file and move on.

## 4. Secrets (ask before writing; write exactly what they paste; never echo it)
Only `ANTHROPIC_API_KEY` is required (console.anthropic.com → API keys; it is billed per use, cents a day
here). Explain that, ask for it, then:
`cp -n config/.env.example .env && chmod 600 .env`, and set the line with Edit. Optional keys can wait;
tell them which furniture each one unlocks: Gmail app password → mailbox, Twelve Data → markets,
push keys are generated on first use. Do not set up Gmail OAuth or doors in this interview.

## 5. First run
1. `make setup` (deps, database).
2. `make run DRY=1` — the whole path with mock scores, no cost. Fix anything it reports.
3. `make run` — real fetch and scoring; say the expected cost first (a few cents) and wait for a yes.
4. `make serve`, then tell them to open http://127.0.0.1:8080/ (tier 0). The Home page, Research and News
   should show today's items; the Feedback tab teaches the reader.
5. `make doctor` once more and read them the `--` lines: that is their menu of optional pieces.

## 6. The house on a server (only if they chose (b) in step 1)
Point them at `ops/tailscale-serve.md` for the two `tailscale serve` commands, then `make install-units`
(needs sudo; it enables the timers so the house runs unattended at the times in each `apps/*/app.yaml`).
Tell them to open the tailnet URL on their phone and "Add to Home Screen". Do not run sudo yourself.

## 7. Close
Summarise in five lines what is on, what is off, where each thing is configured, and that `profile.md` is the
one file worth revisiting after a week of voting on the Feedback tab.
