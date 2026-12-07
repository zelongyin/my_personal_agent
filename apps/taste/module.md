---
name: taste
title: Taste
purpose: Propose revisions of the owner's taste file from their votes, each line with its receipts.
status: standard
phase: trial
trigger:
  owner: ["Propose under Dev, Feedback, Taste", "python -m apps.taste.run"]
sources:
  owner's votes: {origin: owner, access: "the frame's feedback, on digest items; the items' titles are outside text"}
  taste file: {origin: owner, access: "profile.md"}
goal:
  does: "Propose a new taste file from your votes, each line citing the votes behind it"
  prompt: prompts/distill.v1.md
  tools: none
  output: Proposal checked with pydantic; a line citing a vote it was not shown is dropped
record:
  owns: []
  reads: [profile.md, apps/digest/prompts/score.v2.md]
  frame: [feedback, feedback_uses, items, profile_versions, runs]
acts:
  - save profile.md in git right after the owner approves a proposal, that file only (core/gitsave.owner_change): {gate: tap, ledger: "the git history and profile_versions"}
  - write profile.md: {gate: tap, ledger: "profile_versions"}
emits: {}
listens: {}
shows: [Dev, Feedback]
routes:
  - GET /api/taste/proposal
  - POST /api/taste/propose
  - POST /api/taste/{version_id}/{verdict}
budget: {run_cost_cap_usd: 0.1}
flow:
  - wait: "When you tap Propose under Dev, Feedback, Taste"
  - code: "Gathers your votes and keeps some recent ones aside for a test"
  - model: "Proposes revised lines, each naming its votes, with no tools"
  - code: "Replays the held-out votes under the old and the new file: good items lost, weak ones let through"
  - wait: "Your approval or rejection"
  - act: "Writes profile.md only after you approve, keeping the old version"
---

## What it is for

Votes reach the Readers only as a rolling window of the last thirty, so the thirty-first is forgotten. This piece folds them into `profile.md`, the way the owner wants taste to accumulate, and shows its work so the owner can judge the fold before it counts (Ideas `distill-with-receipts`, approved 2026-11-15).

## How it decides

Votes since the last approved file are split: every fifth is held out. A tool-less model reads the file and the other votes as data and proposes up to eight lines, each naming the votes it came from, and up to three short-lived "for now" lines with an end date at most 21 days away. A busy week is a state, not taste, so it expires instead of staying.

The held-out votes are then scored by the digest's Reader prompt twice, under the old file and the new one, with no vote examples, so the difference is the file's alone. The proposal shows how many good items the new file would lose and how many weak ones it would let through.

The new file keeps the owner's text untouched and adds the lines under `## Learned from votes` and `## For now`, each with a `<!-- votes: … -->` receipt. Readers see the file without receipts and without expired lines (`core.profile.readable`). Nothing is written until the owner taps Approve; the old text is kept in `profile_versions`.

Not yet: compressing the file when it grows, and a clock. Both wait for the owner's view of the first proposals.

## Take it out and

The Taste card on the Feedback page shows nothing; `profile.md` stays as it is, and the Readers keep using the last thirty votes as before.
