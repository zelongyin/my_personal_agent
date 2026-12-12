# Add CDB entries from Lab, and keep the fab docs in step

Started 2026-12-11. Max 40 lines, 12 words a bullet. Add bullets anywhere.

## What I want

- A "+" button everywhere in Lab, to add an entry without leaving.
- Templates from past runs. One click fills the fields, then I edit.
- Entries save to CDB and show in my agent.
- Each fab run links to its Google doc, read through the connector.
- Old fab docs not in CDB: an agent converts them.
- New CDB updates become suggested edits in the doc.
- A Sync button, and a status bar showing what is behind.

## Already here

- CDB is read hourly, shown in Lab, Chips. Read only.
- KATS01 and KATS02 fab docs are already copied hourly.
- Past runs are in the snapshot, so templates need no new source.
- Missing: the link from a run id to its doc.

## What is new

- Writing to CDB. CDB has its own review queue for writes.
- Writing to a doc. That is the suggesting-mode plan, approved.

## Resource's warnings

- CDB is your lab mate's shared database, not your notebook.
- A wrong agent entry there reaches colleagues. Higher bar than your doc.
- Doc to CDB is extraction. Lossy, and wrong answers look right.
- CDB to doc is writing prose. Safer, and you review every suggestion.
- Two-way sync needs a rule for when both sides changed.
- Suggest: one way first, CDB to doc. Add the other later.

## Open questions

- Which CDB fields may the agent fill, and which never?
- Does your own "+" entry go through CDB's review queue too?
- Is "in step" per run, per step, or per field?
