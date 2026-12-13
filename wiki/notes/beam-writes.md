# Beamwrite

The EBPG beam-write log, opened from the Beamwrite button on the CDB page (owner, 2026-12-12) (`apps/beamwrite`), asked for by the owner on 2026-12-12: the lab's sheet "ATS EBPG
Beamwrites 2024-2025", rebuilt as a phone form that does the sheet's sums as you type.

```
 Setup ─▶ Optical alignment ────────▶ Pattern config ──────▶ Find chip in SEM ─────────────▶ Write
          TL, BR → center, width       file, cview marks,      corner SEM → Δ = SEM − optical   start, end
          corner, 4 marks (optical)    beam, BSS, dose, freq,  marks: go to = optical + Δ        → duration
          pumping, transferred         Cjob, chip size, marker found → hints for the rest
```
Pattern config (owner, 2026-12-12) follows the owner's own notes; the beam settings moved there from Setup, and the
optical "Mark type" became the job's Global marker (same key, `mark_type`).

- **One table**, `beam_writes`, owned here: one row per write, fields as JSON (the list is `fields.py`). Origin
  `owner` for writes typed here, `sheet` for the 104 brought in by `load.py` from the Docs piece's copy of the sheet.
- **Saves as you type**, 0.7 s after the last key. Delete sets `deleted_at` with an Undo; nothing is removed.
- **Copy**, on every past write and on an open one, starts a new write with all of that write's fields, dated today
  (owner, 2026-12-12); a mark left empty shows the new corner plus that mark's old offset.
- **Go to** is always from the corner's Δ. The yellow hints under **Found** follow the marks already found (each
  unfound mark: its optical position plus the found marks' mean offset), on by default; the button on that line says
  which ("≈ from TL", or "≈ from corner"), and a tap switches them back to the corner.
- **Tailnet only** for saves: the public entrance carries messages, not records. Reads are reviewed for it.

<details><summary>The sheet's layout, for reference</summary>

Sheet1 is transposed: column B holds the field names, each column from C on is one write (newest first). Rows 20–27
are the optical chip corners and their center and width, 30–40 the corner and the four marks, 49–60 the corner in the
SEM, Δ and the marks' expected SEM positions, 61–68 the marks as found. A tab "Approx time" estimates a write's
minutes from dose, area and current; the owner did not ask for it here.
</details>
