# Beamwrite

The EBPG beam-write log, opened from the Beamwrite button on the CDB page (owner, 2026-12-12) (`apps/beamwrite`), asked for by the owner on 2026-12-12: the lab's sheet "ATS EBPG
Beamwrites 2024-2025", rebuilt as a phone form that does the sheet's sums as you type.

```
 Setup ──▶ Optical alignment ──────────▶ Find chip in SEM ─────────────▶ Write
           TL, BR  → center, width        corner SEM → Δ = SEM − optical   start, end → duration
           corner, 4 marks (optical)      marks: expected = optical + Δ
```

- **One table**, `beam_writes`, owned here: one row per write, fields as JSON (the list is `fields.py`). Origin
  `owner` for writes typed here, `sheet` for the 104 brought in by `load.py` from the Docs piece's copy of the sheet.
- **Saves as you type**, 0.7 s after the last key. Delete sets `deleted_at` with an Undo; nothing is removed.
- **Copy last** starts a write with the previous one's setup (pattern, people, EBPG, beam, holder, quadrant, mark
  type, corner) and shows, under each optical mark, the new corner plus that mark's old offset.
- **Recalibrate** (on the Found line): once a mark is found in the SEM, the others' hints are their optical
  positions plus that mark's offset (the mean, when several are found) instead of the corner's Δ.
- **Tailnet only** for saves: the public entrance carries messages, not records. Reads are reviewed for it.

<details><summary>The sheet's layout, for reference</summary>

Sheet1 is transposed: column B holds the field names, each column from C on is one write (newest first). Rows 20–27
are the optical chip corners and their center and width, 30–40 the corner and the four marks, 49–60 the corner in the
SEM, Δ and the marks' expected SEM positions, 61–68 the marks as found. A tab "Approx time" estimates a write's
minutes from dose, area and current; the owner did not ask for it here.
</details>
