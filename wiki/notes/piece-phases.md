---
group: House
---
# Piece phases: trials and workhorses

*December 4, 2026. The owner said yes to Idea piece-phases: mark each piece as a trial or a workhorse, list them together on Dev, Furniture with how much each was used lately, and let only the owner's tap promote or revoke a trial. Built in construction round #12. The rule itself is in the module standard, under `phase`.*

## What you see

Dev, Furniture has a list called Trials and workhorses, trials first. Each row shows the piece, its phase, and its use over the last 14 days: page opens, taps and runs. A trial has two buttons, Make it a workhorse and Revoke. A revoked piece shows as off and has one button, Bring back. A workhorse can go back on trial. Every button asks once before it acts.

## What a tap does

| Tap | From | To | Effect |
|---|---|---|---|
| Make it a workhorse | trial | workhorse | A label, nothing else changes |
| Revoke | trial | off | Its clock stops and its own routes answer "switched off" |
| Bring back | off | trial | Switched on again, as it was |
| Back to trial | workhorse | trial | A label |

Revoking deletes nothing. The code, the tables, the files and the pages already built all stay. Nothing in the house revokes, promotes or removes a piece by itself.

<details><summary>How it is built</summary>

- **The starting phase** is `phase:` in the piece's module file. A piece with no `phase:` is a trial, so a new piece starts as one. On the first day taste, fridges and the SOP copy (gdocs) are trials and the other twelve are workhorses.
- **The owner's taps** are kept in the record, not in the file: kv `phase.<piece>` holds the list of taps, each with what it was before, what it became and when. The last tap wins over the file. An agent editing a module file cannot undo a tap.
- **The frame** does all of it in `core/phases.py` and names no piece. Routes: `GET /api/pieces`, `POST /api/pieces/{name}/phase`, `POST /api/pieces/seen`.
- **Off** means two things. `core.schedules.enabled()` answers no for a revoked piece's clocks, so its runs stop at their first line. The routes a piece brings in its own `routes.py` answer 409. Routes that still live in the frame's `api.py` (debt) and signals sent to the piece are not stopped yet.
- **Use** is counted by the frame per piece and day in kv `use.<piece>.<day>`: a page open when the shell reports the page's address (matched to the piece through `pages:` in its `app.yaml`), a tap when a non-GET request reaches the piece's own routes. Runs come from the cost ledger. Only counts are kept.

</details>

## Known limits

- Page opens are counted from the day this was deployed, so the first two weeks read low.
- Taps on routes that still live in the frame, such as the owl's chat, are not counted. Its page opens and runs are.
- A revoked piece's pages stay as last built, and its tab stays in the bar.
