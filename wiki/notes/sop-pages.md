---
group: Lab
---
# The SOP pages: one long Google Doc as 28 tool pages

*December 4, 2026, by the resource role, at the owner's request. They asked for their nanofab SOP under Lab, "divided into sections", with "something that helps me navigate the different sections easily (this doc will be frequently used and updated)". They chose the index-plus-tool-pages layout and hourly automatic copies. How the copy reaches the house is a separate design, [connector reads](connector-reads.md); this is what happens to it afterwards.*

## The shape of the problem

The document is 503 KB of Docs JSON: one title, 9 top-level headings, 28 second-level headings, 444 paragraphs, 13 tables, 248 list items and 39 photographs totalling 27 MB. The owner reads it on a phone. Rendered as one page it is a scroll of several minutes and about 30 MB over the wire.

So the document's own structure becomes the navigation. A HEADING_1 is a section, a HEADING_2 is a tool, and a tool is a page. That is not a layout decision so much as a reading of what the owner already wrote: the headings are the tools, one per machine, and the sections are where the machines live.

```
  sop.html                              sop-ox-gen.html
  ┌────────────────────────────┐        ┌────────────────────────────┐
  │ My SOP for Nanofab         │        │ ‹ SOP  5.1 Etching ▾       │  sticky; ▾ opens the same
  │ Copied 19:46 · Edit in Docs│        ├────────────────────────────┤  contents in a sheet
  │ ┌───────────────┐ ┌───────┐│        │ Ox-gen                     │
  │ │ Search        │ │Refresh││        │ Changed 2026-12-05 ·       │
  │ └───────────────┘ └───────┘│        │ Edit this part in Docs     │
  │ 1  Start                   │        │                            │
  │  1.1  Definitions ·········│        │ Accounts:                  │
  │  1.2  Resources ···········│        │ • chamber clean after Si…  │
  │ 2  EBL and Photolithography│        │                            │
  │  2.1  Raith EBPG ··········│        │ RECIPES FOR THIS TOOL      │
  │  2.2  Beamer ··· nothing yet│       │ Ox-gen etch · O2 descum…   │
  │ 5  Etching                 │        ├────────────────────────────┤
  │  5.1  Ox-gen ·········• 5 Dec│      │ ‹ KJL2        Oxford RIE › │
  └────────────────────────────┘        └────────────────────────────┘
     the right column carries the date a tool changed, or says
     when a heading has nothing under it yet
```

Search runs over tool names and the first 4,000 characters of each tool's text, from an index in the page itself: 28 tools is a few tens of kilobytes, so searching costs no request and needs no signal.

## Why it is numbered

The owner asked for the index to look like a table of contents, so it is one: a numbered section heading, a full-width numbered row per tool, a dotted leader, and the right column where a printed contents page puts the page number. The numbering is worked out once in the build, so the index, the search results and the sheet on a tool page all show the same number for the same tool.

The right column carries the date that tool last changed. When a heading has nothing under it yet, which is true of Beamer today, it says so, because that is worth knowing before walking to the bench rather than after. Most rows carry neither, and the leader simply runs out: a contents page with blank page numbers is what an unedited document looks like.

A row is 2.4 rem rather than the usual 2.75 rem tap target. A row spans the whole width, which is an easier target than a button twice as tall, and over 28 tools it buys about half a screen.

## The symbols

The owner asked for symbols, so each section and each tool carries one. They are inline SVG in the house's own
line style, the one the bottom bar uses: a 24-box, no fill, `currentColor` at 1.8, round caps. Nothing is
loaded from outside and there is no emoji, which the server has no font for and which every phone draws
differently anyway.

A tool's symbol is inferred from words in its name, not from a list of the 28 tools, so a tool the owner adds
to the document next month gets a sensible symbol with no config: "Oxford RIE" and "FCR Asher" both reach
plasma, "Nova SEM" and "Apreo SEM" both reach the microscope. A name that matches nothing falls back to its
section's symbol, which is always right if less specific.

`index_icons` in `config/gdocs.yaml` chooses the look: `off`, `line`, `colour` or `photo`.

On colour: each section may take a hue shared by its heading and its tools' symbols. The eight are the
validated categorical theme from the house's chart guidance, with the light steps darkened so every one clears
3:1 against `#ffffff`, which is the brightest surface any of the seven styles uses; both columns pass the
palette validator on white and on black, the two extremes.

Colour there is redundant and must stay that way. A section is already told apart by its heading, its position
and its own symbol shape, so nobody has to tell two hues apart to know what they are looking at. That matters,
because eight hues cannot be made colourblind-distinct as a set when any two may be compared: the guidance
caps that at three. These eight clear the adjacent-pair gates and group a section's rows. They never carry
meaning on their own.

On photographs: a thumbnail of the tool's first picture was tried and does not read. At 22 px a photograph of
a tool is an indistinct rectangle, and the symbol says more. The weight objection has since gone, because the
pictures are resized now, but the legibility one has not.

## The bar on a tool page

The back button, the section and one symbol. The owner asked for a bigger back button and a taller bar, then
for both slightly thinner, so the bar is 2.9 rem with controls of 2.35 rem.

"Edit this part in Google Docs" used to sit under the title as a sentence. It read identically on all 28
pages, which made it furniture rather than information, and it pushed the procedure a line further down on
every one. It is a pencil in the top right corner now, with the sentence kept as its label for a screen
reader and as the title a long press shows. The link itself is unchanged: it still opens that exact heading.

## What is not on the contents

The index carried a row of recently-opened tools for a while. The owner asked for it to go, and the code that
recorded each visit went with it, so the pages now keep nothing about what the owner has read. The contents is
short enough to scan and search finds anything in it, which is what the row was standing in for.

## A document with no headings

The navigation is the document's own headings, so a document without any used to convert to nothing at all.
The owner's Circuit Fab Process is a title, sixteen paragraphs and two tables, and it vanished. Such a
document now becomes one page, named from `heading:` in the config rather than its own title, which may
carry a prefix the owner does not want read twice. A one-page document carries no numbering either: "1.1"
in front of the only page, under a section of the same name, says nothing.

Parts are slugged before sections, so the page takes the plain name and the section the suffixed one.

## What "changed" means

Each tool's text is hashed on every copy. A tool whose hash is unchanged keeps the date it last moved, so the dot on the index means the owner edited that part, not that the hourly copy ran.

The first copy is a baseline and dates nothing. It has nothing to compare against, so dating it would mark all 28 tools as changed on the same day, which says less than marking none. A tool is dated the day its hash first differs, or the day it appears in a document that already had a baseline. The live first copy did mark everything, which is how the rule got written down.

What is hashed is everything the page shows, including the text inside tables and the identity of each photograph. Three of the SOP's tools keep their whole procedure in a table and one is a single photograph, so a hash built from paragraphs alone saw nothing in any of them, and neither did the search index.

## The document is data

The owner wrote the document, but it is still fetched content and it is handled as data the whole way through (CLAUDE.md). Every character of text is escaped, and the only HTML on these pages is the HTML the converter writes. A link is written only when it is `http` or `https`; anything else keeps its text and loses its link. A link to a heading inside this document becomes a link to that tool's page, but only when the URL is a bare fragment or names this document, because heading ids are not unique across Google Docs and `h.gjdgxs` is the first heading of almost every one.

The search index sits in the page as JSON inside a script tag, so every `</` in it is escaped to `<\/`. An HTML parser ends a script element at the first `</script`, wherever it appears, including inside a string.

Pictures are kept only when their own first bytes say PNG, JPEG, GIF or WebP, never from the URL and never from a content type the server claims. An SVG is never kept: it can carry script. They are fetched in the same minute as the read, because a Docs `contentUri` stops working after about half an hour, and a picture the copy did not keep is left out of the page rather than linked to Google, where it would be a broken image within the hour. Pillow shrinks anything wider than 1,400 px; without Pillow the full picture is kept rather than none.

## The pictures

The copies were the document's own originals: 39 photographs at up to 2,048 px, 27.6 MB in all. They are
resized to 1,400 px as they are fetched now, and the ones copied before Pillow was a dependency were resized
in place, 27.6 MB to 10.5 MB, a median of 243 KB with nothing over 563 KB. A tool page with three photographs
costs about a megabyte, and only the pictures scrolled to are fetched at all.

Resizing alone reached 18.8 MB. Three of the pictures were photographs saved as PNG, which costs about ten
times what JPEG does for the same picture, and rewriting those got the rest. That is a format decision rather
than a quality one, and the test for it is narrow: more colours than any screenshot has, and no transparency
to lose. A screenshot of a tool's software stays PNG, and so does anything with clear parts, which JPEG would
paint black. A rewritten picture changes its file name but never its object id, which is what the page and the
hash key on, so a tool is never marked as changed by it.

The pass is local work, no network and no connector read, and running it again does nothing: a picture at or
under the width is left alone, a rewrite is kept only when it is actually smaller, and a JPEG is never
re-encoded. The site's copy of a picture follows its source now rather than merely filling a gap, and a
picture the source no longer has is removed from the site.

## One thing the copy records without using

Each copy notes which suggestion view Google returned, today `SUGGESTIONS_INLINE` on all three documents.
Nothing here reads it. `read_doc` takes no view-mode parameter, so it is Google's own default rather than
something the piece asks for, and it is written down because only that view returns text indexes valid for a
later `batchUpdate`. If the agent is ever to suggest an edit back into a document, that is the assumption the
edit would rest on, and a change in Google's default would otherwise be found by a wrong edit rather than by
reading a file.

## When the copy fails

A copy is refused, rather than written, when the document is not the one named in `config/gdocs.yaml`, when its JSON is outside the size range, or when it has no body. The last good copy stays on the page and the failure is written above it with its time. Yesterday's SOP beats half of today's, and a procedure that silently truncates is worse than one that is a day old.

## What is not here

No model reads the document and no model decides anything about these pages. The one model call is the connector read itself, which holds Google Docs' read tool and nothing else.

Comments and suggestions in the document are not shown. Neither are its own table of contents, which the index replaces, or its fonts, colours and sizes: the house's own styles apply, so all seven looks and both colour schemes follow, which the document's own formatting would fight.

Refresh is capped at twenty copies a day, the timer's hourly ones counted, and only one runs at a time. The timer runs 07:00 to 23:00 because the document is edited in the lab rather than at night, and the Refresh button covers the exception.

**2026-12-12, run sheets read like a recipe.** The owner asked for the Circuit Fab Process run sheet to look like the Ox-gen recipe page. A doc marked `kind: runsheet` in config/gdocs.yaml now gets `<slug>.html` from `runsheet.py` + `pages/runsheet.html` instead of the contents index: the document's tables read as stages (a short one-cell row) and numbered step cards; a recipe cell's first line is the step's title, `label = value` and `label: value` lines become settings rows (several on one tab-separated line split apart; a ratio like 45:15 is not one), a line ending in a colon becomes a sub-heading, the rest a list; the notes cell sits under the step, with "Sunada:"-style lines naming who wrote what. A step whose title starts with a recipe's `sop:` tool (Ox-gen) links that tool's recipe pages. Text between tables ("Switch to Dolan process for ATS") is a divider; text after them is a last card. Steps and Outline views; Refresh as on the SOP. The step subpages are still built, so old links keep working. The text is the owner's document: data, shown escaped.
