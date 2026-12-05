---
group: Lab
---
# The SOP pages: one long Google Doc as 28 tool pages

*December 4, 2026, by the resource role, at the owner's request. They asked for their nanofab SOP under Lab, "divided into sections", with "something that helps me navigate the different sections easily (this doc will be frequently used and updated)". They chose the index-plus-tool-pages layout and hourly automatic copies. How the copy reaches the house is a separate design, [connector reads](connector-reads.md); this is what happens to it afterwards.*

## The shape of the problem

The document is 503 KB of Docs JSON: one title, 9 top-level headings, 28 second-level headings, 444 paragraphs, 13 tables, 248 list items and 39 photographs totalling 27 MB. The owner reads it at the tool, on a phone, often with gloves on. Rendered as one page it is a scroll of several minutes and about 30 MB over the wire.

So the document's own structure becomes the navigation. A HEADING_1 is a section, a HEADING_2 is a tool, and a tool is a page. That is not a layout decision so much as a reading of what the owner already wrote: the headings are the tools, one per machine, and the sections are where the machines live.

```
  sop.html                              sop-ox-gen.html
  ┌────────────────────────────┐        ┌────────────────────────────┐
  │ My SOP for Nanofab         │        │ ‹ SOP   Etching ▾          │  sticky; ▾ opens every
  │ Copied 19:46 · Edit in Docs│        ├────────────────────────────┤  section and tool
  │ ┌───────────────┐ ┌───────┐│        │ Ox-gen                     │
  │ │ Search        │ │Refresh││        │ Changed 2026-12-04 ·       │
  │ └───────────────┘ └───────┘│        │ Edit this part in Docs     │
  │ RECENT                     │        │                            │
  │ [Plassys] [Ox-gen]         │        │ Accounts:                  │
  │ ETCHING                    │        │ • chamber clean after Si…  │
  │ [Ox-gen •] [Oxford RIE]    │        │                            │
  │ [Ion Mill]                 │        │ RECIPES FOR THIS TOOL      │
  │ DEPOSITION                 │        │ Ox-gen etch · O2 descum…   │
  │ [Lesker 03] [Plassys] …    │        ├────────────────────────────┤
  └────────────────────────────┘        │ ‹ KJL2        Oxford RIE › │
     • a part whose text moved          └────────────────────────────┘
       in the last week
```

Every tool button clears the 2.75 rem tap target, which is what makes the index usable with gloves. Search runs over tool names and the first 4,000 characters of each tool's text, from an index in the page itself: 28 tools is a few tens of kilobytes, so searching costs no request and works with the phone in a cleanroom with no signal.

## What "changed" means

Each tool's text is hashed on every copy. A tool whose hash is unchanged keeps the date it last moved, so the dot on the index means the owner edited that part, not that the hourly copy ran.

The first copy is a baseline and dates nothing. It has nothing to compare against, so dating it would mark all 28 tools as changed on the same day, which says less than marking none. A tool is dated the day its hash first differs, or the day it appears in a document that already had a baseline. The live first copy did mark everything, which is how the rule got written down.

What is hashed is everything the page shows, including the text inside tables and the identity of each photograph. Three of the SOP's tools keep their whole procedure in a table and one is a single photograph, so a hash built from paragraphs alone saw nothing in any of them, and neither did the search index.

## The document is data

The owner wrote the document, but it is still fetched content and it is handled as data the whole way through (CLAUDE.md). Every character of text is escaped, and the only HTML on these pages is the HTML the converter writes. A link is written only when it is `http` or `https`; anything else keeps its text and loses its link. A link to a heading inside this document becomes a link to that tool's page, but only when the URL is a bare fragment or names this document, because heading ids are not unique across Google Docs and `h.gjdgxs` is the first heading of almost every one.

The search index sits in the page as JSON inside a script tag, so every `</` in it is escaped to `<\/`. An HTML parser ends a script element at the first `</script`, wherever it appears, including inside a string.

Pictures are kept only when their own first bytes say PNG, JPEG, GIF or WebP, never from the URL and never from a content type the server claims. An SVG is never kept: it can carry script. They are fetched in the same minute as the read, because a Docs `contentUri` stops working after about half an hour, and a picture the copy did not keep is left out of the page rather than linked to Google, where it would be a broken image within the hour. Pillow shrinks anything wider than 1,400 px; without Pillow the full picture is kept rather than none.

## When the copy fails

A copy is refused, rather than written, when the document is not the one named in `config/gdocs.yaml`, when its JSON is outside the size range, or when it has no body. The last good copy stays on the page and the failure is written above it with its time. Yesterday's SOP beats half of today's, and a procedure that silently truncates is worse than one that is a day old.

## What is not here

No model reads the document and no model decides anything about these pages. The one model call is the connector read itself, which holds Google Docs' read tool and nothing else.

Comments and suggestions in the document are not shown. Neither are its own table of contents, which the index replaces, or its fonts, colours and sizes: the house's own styles apply, so all seven looks and both colour schemes follow, which the document's own formatting would fight.

Refresh is capped at twenty copies a day, the timer's hourly ones counted, and only one runs at a time. The timer runs 07:00 to 23:00 because the document is edited in the lab rather than at night, and the Refresh button covers the exception.
