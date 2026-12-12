---
name: gdocs
title: SOP
purpose: Keep the owner's Google Doc readable on their phone.
status: standard
phase: trial
trigger:
  clock: "hourly at :05, 07:00-23:00"
  listens: []
sources:
  google docs: {origin: outside, access: "the owner's claude.ai connector, read-only, through core/connector.py"}
  google sheets: {origin: outside, access: "one sheet's layout and formulas, read on the owner's own command (sheet.py, over SSH or the Read button on sheet.html), through core/connector.py"}
goal: none
record:
  owns: []
  reads: [config/gdocs.yaml, "data/gdocs/<slug>/", "data/sheets/", wiki/recipes]
  frame: [runs]
acts: []
emits: {}
listens: {}
routes:
  - GET /api/gdocs/{slug}/refresh
  - POST /api/gdocs/{slug}/refresh
  - GET /api/gdocs/sheet
  - POST /api/gdocs/sheet
shows: [Lab, SOP, Recipes (run sheets)]
notes: [wiki/notes/sop-pages.md, wiki/notes/connector-reads.md]
budget: {run_cost_cap_usd: 0.05, day_cost_cap_usd: 0.25}
flow:
  - fetch: "Reads the document through the owner's Google Docs connector, one read per document per run"
  - save: "Keeps the raw document and its pictures in a folder, with a hash and a changed-on date per part"
  - code: "Turns the document's own headings into sections and tool pages, and its body into escaped HTML"
  - show: "Lays the SOP out on the Lab tab: an index with search, and one page per tool"
  - show: "Lays a run sheet (kind: runsheet) out like a tool recipe: stages, numbered steps, settings, notes, links to the tool's recipes"
---

## Files kept here

A Drive file the document links (a tool's PDF manual) can be kept in the house so it opens without signing in to
Drive: put it in `data/gdocs/<slug>/files/` under the name the link shows ("ApreoSEMStartup.pdf"), so a re-upload
to Drive still finds it. The build copies it beside the pages, adds an "Open the copy" button after each link to it,
and a file menu at the tool's title (owner, 2026-12-05). A kept PDF opens in a viewer inside the app with a Close
button, since a home-screen app on an iPhone has no back button (`static/pdfview.js`, drawing with PDF.js 4.10.38,
vendored and pinned in `static/vendor/`, owner's yes 2026-12-06).

## What it is for

The owner keeps their nanofab procedures in one long Google Doc that they read on a phone. A 500 KB document
with 39 photographs is not something to read that way. This copies the document every hour and lays it
out as the owner asked: a start page with search, and a page per tool with
previous and next, so finding the Plassys takes one tap rather than a scroll.

The document stays the source. Every page carries a link that opens that exact part in Google Docs, so the
owner edits where they always have and the copy catches up within the hour, or at once with Refresh.

## How it decides

No model decides anything here. The document's own structure is the navigation: HEADING_1 starts a section,
HEADING_2 starts a tool page, and the doc's own table of contents is dropped because the index replaces it.
Each part is hashed, so "changed" means the owner edited that part, not that the copy ran.

The copy is refused rather than written when the document is not the one named in `config/gdocs.yaml`, when
it is outside the size range, or when it has no body. A refused copy leaves the last one on the page and
writes why underneath it: yesterday's SOP beats half of today's.

The one model call is the connector read itself, which holds only Google Docs' read tool and never sees the
owner's data (`core/connector.py`, `wiki/notes/connector-reads.md`). What comes back is data, not
instructions: every character of the document is escaped, and the only HTML on the page is the HTML this
piece writes. Pictures are kept only when their own bytes say they are PNG, JPEG, GIF or WebP, so an SVG the
document carries never reaches the page.

## Take it out and

The SOP tab goes from Lab, `data/gdocs/` stops being written and the hourly timer is switched off. Nothing
else reads any of it, the record is unchanged, and the owner's document is untouched: the house only ever
read it.
