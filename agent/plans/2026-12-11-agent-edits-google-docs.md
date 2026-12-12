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

## Where it stands

- The connector can write, suggest mode included. Not proven live yet.
- The house still blocks it. Needs one write door, shared with Slack.

## The risk

- Leave the mode off and Google edits the doc directly. Confirmed.
- Google returns created suggestion ids. Code must check they exist.
- Empty list means it wrote directly. Treat as a failure, loudly.

## Who does what

- Architect: designs the door. Back end: builds it.
- Resource: keeps the list of docs it may touch.

## Open questions

- Which docs may it touch? Only the SOP, or others?
- May it suggest on its own, or only when I ask?
- Where do I see a waiting suggestion: the app, or Docs?
- The live test needs a scratch doc. Will you make one?
