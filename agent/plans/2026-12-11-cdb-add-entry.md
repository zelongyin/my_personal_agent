# Add a CDB entry from the Lab page

Started 2026-12-11. Max 40 lines, 12 words a bullet. Add bullets anywhere.
Build this first. The doc sync is a separate plan, same date.

## What I want

- A "+" button everywhere in Lab, to add an entry without leaving.
- Templates from past runs. One click fills the fields, then I edit.
- Entries save to CDB and show in my agent.
- I will try it once it is built.

## Already here

- CDB is read hourly, shown in Lab, Chips. Read only.
- Past runs are in the snapshot, so templates need no new source.
- The piece already has owner-only routes and its own API client.

## Why this one is simpler than the doc writes

- No connector. CDB is a direct API, our own token.
- So no wall, no door, no per-call approval prompt.
- I am the author. My tap on Save is the action.
- Rule 9 is satisfied by that tap. Nothing new is needed.

## Care needed

- CDB is my lab mate's shared database, not my notebook.
- A wrong entry reaches colleagues. Higher bar than my own doc.
- CDB has a review queue for writes. Learn what it queues.
- Token is scoped to KESTREL and expires within 90 days.

## Open questions

- Which fields may the "+" form offer, and which never?
- Does my own entry go through CDB's review queue too?
- Which pages get the "+": every Lab page, or the chip ones?
- What does the form do when CDB is down?
