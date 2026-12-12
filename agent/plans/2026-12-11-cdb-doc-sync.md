# Keep the fab docs in step with CDB

Started 2026-12-11. Max 40 lines, 12 words a bullet. Add bullets anywhere.
Later. Build `2026-12-11-cdb-add-entry.md` first.

## What I want

- Each fab run links to its Google doc, read through the connector.
- New CDB updates become suggested edits in the doc.
- Old fab docs not in CDB: an agent converts them.
- A Sync button, and a status bar showing what is behind.

## Already here

- KATS01 and KATS02 fab docs are already copied hourly.
- Missing: the link from a run id to its doc.
- The suggesting-mode plan covers how a doc edit gets reviewed.

## Do one direction first

- CDB to doc writes prose from fields. I review every suggestion.
- Doc to CDB pulls structure from prose. Lossy, and quietly wrong.
- That direction puts bad data in a shared database. Do it later.
- Two-way sync also needs a rule for when both sides moved.

## The hard part is not the button

- "In step" must mean something before a bar can show it.
- Per run, per step, or per field? Settle this before any code.
- Until then there is nothing for the bar to compute.

## Open questions

- What does "in step" mean?
- Does it suggest on its own, or only on Sync?
- What happens to a suggestion I reject? Does it come back?
