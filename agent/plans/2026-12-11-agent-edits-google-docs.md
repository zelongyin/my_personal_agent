# The agent suggests edits to my Google Docs

Started 2026-12-11. Max 40 lines, 12 words a bullet. Add bullets anywhere.

## What I want

- The agent proposes changes to my doc. I approve each one.
- Owner, 2026-12-11: without more write access the agent goes obsolete.

## How the review works

- Google Docs has a Suggesting mode, the one a colleague uses.
- A suggestion is coloured text with a tick and a cross.
- Tick puts it in, cross throws it away.
- I review in Google Docs, where I already work.

## Where it stands

- The connector can write, suggest mode included. Not proven live yet.
- You approved it. Rule 9 now allows a reviewed change.
- Blocked: the connector wants a person to approve each write call.
- A timed run cannot answer that, so it is shut for now.

## The risk

- Leave the mode off and Google edits the doc directly. Confirmed.
- Google returns created suggestion ids. Empty means it wrote directly.

- Architect designs it, back end builds, resource keeps the doc list.

## Your move

- Check claude.ai connector settings: can Docs write unapproved?
- If not: a live session's tap, or our own Google sign-in.

## Open questions

- Which docs may it touch? Only the SOP, or others?
- May it suggest on its own, or only when I ask?
- Where do I see a waiting suggestion: the app, or Docs?
