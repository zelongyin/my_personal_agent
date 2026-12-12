# The agent suggests edits to my Google Docs

Started 2026-12-11. Max 40 lines, 12 words a bullet. Add bullets anywhere.

## What I want

- The agent proposes changes to my doc. I approve each one.
- Nothing changes in the doc until I tap approve.
- Owner, 2026-12-11: without more write access the agent goes obsolete.

## How the review works

- Google Docs has a Suggesting mode, the one a colleague uses.
- A suggestion shows as coloured text with a tick and a cross.
- Tick puts it in. Cross throws it away. Nothing else changes.
- The agent writes in that mode, so its changes arrive as suggestions.
- I review in Google Docs itself, where I already work.

## What is missing

- The house blocks every write tool today. Reads only, by default.
- Unknown: can the Claude Google Docs connector write at all?
- Needs a second door through the wall, like the Slack send door.

## The risk

- If the write mode is left off, Google edits the doc directly.
- Google returns created suggestion ids. Code must check they exist.
- Empty list means it wrote directly. Treat as a failure, loudly.

## Who does what

- Architect: decides the door, checks what the connector can write.
- Back end: builds it.
- Resource: keeps the config of which docs are writable.

## Open questions

- Which docs may it touch? Only the SOP, or others?
- May it suggest on its own, or only when I ask?
- Where do I see a waiting suggestion: the app, or Docs?
