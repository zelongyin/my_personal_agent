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

## Simpler than the doc writes

- No connector. CDB is a direct API, our own token.
- No wall, no door, no approval prompt per call.
- I am the author. My tap on Save is the action.

## But not nothing (architect, 2026-12-11)

- A ledger table: what was sent, what CDB answered.
- Module file gains the action, the route, the table, a note.
- Owner-only route. Never on the public entrance. No model tool.
- The form shows every field it sends. Nothing hidden.
- One submission key, so a double tap makes one entry.
- Code fills the template, not a model. Past runs are others' words.

## Care needed

- CDB is my lab mate's shared database, not my notebook.
- It has a review queue for writes. Learn what it queues.
- Can I delete my own entry? Learn that at the same time.

## Open questions

- Which fields may the form offer, and which never?
- Which pages get the "+": all of Lab, or the chip ones?
- Does writing need a different token or scope than reading?
