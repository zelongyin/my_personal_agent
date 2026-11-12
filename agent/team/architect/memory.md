# Architect memory

## Decisions on record (see notes/)
- 2026-11-11 The house is a record with routines, not an assistant: a personal database that collects, summarises and alerts on a schedule; hands (outward actions) come later as separate residents behind the Board's propose/review/deploy/undo pattern. [[record-with-routines]]
- 2026-11-11 Frameworks (Hermes) and commercial assistants are utilities, the house is the home: connect them through doors, never move the record out. Install a framework as a separate resident for living behaviour (messaging, voice, failover); copy code for settled ideas; never import one inside the furniture. [[utilities-not-homes]]
- 2026-11-11 The read/do wall is load-bearing because the house reads strangers' text and acts unattended; it is the reason three unattended days are reasonable, not a nicety. [[why-the-wall]]
- 2026-11-11 Furniture rule for new pieces: removable in a day without breaking the others. Checked 2026-11-12: markets, games and the diary pass; the digest and the wiki cannot be removed (Home and the site build hang on the digest, the core imports the wiki). [[deletable-furniture]]
- 2026-11-11 The owned record is the compounding asset: "your record, your rules", not "no rules"; model makers' policies still travel with the model. [[record-is-the-asset]]

## Review 2026-11-11 [[foundation-review-2026-11-11]] and what became of it
- The five decisions hold. The gaps it found, with their state on 2026-11-12:
- One copy of everything (no git remote, no copy of `data/pa.sqlite`, `make backup` calls a script never written): still open, Board `backup-house`. Backup is the first job.
- The record did not compound: fixed in round #2, live since 2026-11-11 23:45 PT (the last thirty votes and the Done marks reach the reader and triage as examples). The owner's yes to both ideas came at 17:13.
- The wall had a doorway (a chat with a filing tool, model text and fetched titles in the builder's brief, a builder holding the env file's keys): closed in round #2 (the chat proposes and the owner confirms, the brief quotes only owner-typed or confirmed text and fences the rest, `builder_env()` strips every env name). Residual, in construction's own Open: `_verify` runs the builder's tests with the worker's environment.
- Provenance rule, now practice: only text the owner typed or confirmed enters a tool-holder's prompt as instruction; the rest is dropped or fenced as data; the owner's confirmation turns model text into owner text. The back end applied it to `save_note` and to calendar writes without being asked.
- Cooling period exists for rounds only; sessions commit to the live `main`. Round #2 clashed with session commits and was fitted by hand (original kept as `build/2-orig`). Advice stands: restart the acceptance count after build-out week; wall changes only through a round or the owner's explicit yes.
- House and home are one repo; `core/resident/` and `core/doors/` are empty; BRIEF is stale in places (Addendum 03 "as built" is owed; the furniture page is its first half).

## Furniture as standard pieces (2026-11-12): `wiki/notes/furniture.md`, shown under Dev, Notes
- Owner's picture: each piece a standard brick with basic code, tools the agents can use, a schedule and a strategy for its part of the record. Wants a Dev page of everything with explanations and pictures, to see the big picture and modularize.
- As built: nine pieces follow one pattern but are wired in by hand in about seven places (folder, schema file, API file, builders list, tab row, timer, chat file). The core imports pieces in 29 lines (27 in `core/web/api.py`); all 22 tables are in `core/db/schema.sql`; Home is the digest's page and the site does not build without a scored day; the owl's nine tools are one file in the briefing's folder; `app.yaml` declares only name, clock, pages and budget. Clocks are systemd timers, never a model.
- Proposed path, in order: (1) a full manifest per piece, a test that checks table access against it, the page's per-piece cards built from it (Ideas `furniture-manifest`); (2) each piece brings its own tables, routes, tab, builder and tools, and the core names none; (3) Home moves into the shell and the site builds with no furniture. Then the template is the core, one piece and the setup interview.
- Reuse rule (proposed, extends [[utilities-not-homes]]): a library for a standard or a protocol inside a piece; whole pieces stay ours; never a platform as the base; dependencies few, pinned and long-established. Evidence: `apps/calendar/rrule.py` ignores BYSETPOS, the form Exchange uses for the nth weekday of a month (MS-OXCICAL 2.1.3.2.2.4), and shows such a meeting on every matching weekday. The owner's six repeating events are plain weekly ones, so it is latent. Ideas `calendar-standard-recurrence` (python-dateutil).
- The page is hand-written and dated, with a small `<style>` and inline SVG (currentColor, `--accent`). Check pages at phone width with the headless Chromium under `~/.cache/ms-playwright` over its debugging port (no Playwright module on the node). Three-column tables squeeze on a phone, so use lists.

## Syncing outside stores (2026-11-11 and 12)
- Rule proposed: each document is edited in one place and the other side only receives copies; no two-way sync. Outside stores come into the record read-only, chosen by the owner's list, as fetched text behind the wall. A sign-in should carry only the permissions the furniture uses.
- Owner, 2026-11-12: wants some Google Docs from the school (Stanford) account added to the Wiki; shelved at their request, reminder on the Board (`school-gdocs-wiki`), idea taken off the Ideas card. Design kept: Docs API with `documents.readonly` by link (not `drive.readonly`, which reads the whole Drive), changed versions kept, pages rendered by the wiki role. The house's Google sign-in is the Gmail client (`GMAIL_*`, consent through `apps/calendar/google_oauth.py`); the school account may refuse it, in which case the documents are shared to Gmail.
- The Blog going out to Google Docs was not what the owner meant. It would be a write (`drive.file` is the narrowest scope) or a by-hand copy through a session's Google Docs connector, which is not signed in.

## The Blog (mine)
- Two articles, both dated 2026-11-11: "A home, not a tool" (revised that evening: plainer words, new section on where the idea came from, two corrections) and "Checking the house against its own rules" (the review and what followed). Same-date articles sort by slug, later letters first. The second carries a later note that round two went live.
- Owner's writing preference for the Blog (2026-11-11): human-like natural language. Plain first-person prose in full sentences, events from the week over abstractions, no slogans, fragments or "X, not Y" punchlines, Zelong in the third person with they/them, about the original length.
- No apostrophes or quotes in `##` headings: the article's Contents list double-escapes them (wiki role's template; told in the handoff).

## Open questions
- What the house is, in one sentence the owner accepts. Proposed 2026-11-11: "A home for my record and my rules, where models, agents and platforms are replaceable help." Feature test: adds to the record, reads from it, or protects the rules. Awaiting the owner. Background: [[what-are-we-building]].
- Hands: answered in practice on the night of 2026-11-11 by the owner with the back end. The owl drafts calendar adds, edits and deletes, the owner confirms, writes go only to the owner's own Google calendars, and each is kept in `event_writes` with before and after. Pattern for any further hand: a draft, the owner's tap, a ledger. My advice to wait for the backup was overtaken; the backup is still missing.
- A lab mate's clean-clone test of `/setup` is the real measure of transferred cost; not run yet. Someone who does not want the digest cannot start until step 3 above.
- The five decision notes the index links to are unwritten; only [[what-are-we-building]] and the review exist.
- The owner has not answered: backup destination, the sentence, restarting the acceptance count, template versus home.
