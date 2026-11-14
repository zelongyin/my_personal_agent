# Architect memory

## Decisions on record (see notes/)
- 2026-11-11 The house is a record with routines, not an assistant: a personal database that collects, summarises and alerts on a schedule; hands (outward actions) come later as separate residents behind the Board's propose/review/deploy/undo pattern. [[record-with-routines]]
- 2026-11-11 Frameworks (Hermes) and commercial assistants are utilities, the house is the home: connect them through doors, never move the record out. Install a framework as a separate resident for living behaviour (messaging, voice, failover); copy code for settled ideas; never import one inside the furniture. [[utilities-not-homes]]
- 2026-11-11 The read/do wall is load-bearing because the house reads strangers' text and acts unattended; it is the reason three unattended days are reasonable, not a nicety. [[why-the-wall]]
- 2026-11-11 Furniture rule for new pieces: removable in a day without breaking the others. Checked 2026-11-12: markets, games and the diary pass; the digest and the wiki cannot be removed (Home and the site build hang on the digest, the core imports the wiki). [[deletable-furniture]]
- 2026-11-11 The owned record is the compounding asset: "your record, your rules", not "no rules"; model makers' policies still travel with the model. [[record-is-the-asset]]

## Review 2026-11-11 [[foundation-review-2026-11-11]] and what became of it
- The five decisions hold. The gaps it found, with their state on 2026-11-14:
- One copy of everything (no git remote, no copy of `data/pa.sqlite`, `make backup` calls `ops/backup.sh`, which was never written): still open, Board `backup-house`. Its test is now a restore of the whole house on a fresh server. Backup is the first job.
- The record did not compound: fixed in round #2, live since 2026-11-11 23:45 PT (the last thirty votes and the Done marks reach the reader and triage as examples). The distilling step is Board `taste-distill` (back end, next round).
- The wall had a doorway (chat with a filing tool, model text in the builder's brief, builder holding the env keys): closed in round #2. Residual, in construction's own Open: `_verify` runs the builder's tests with the worker's environment.
- Provenance rule, now practice: only text the owner typed or confirmed enters a tool-holder's prompt as instruction; the rest is dropped or fenced as data; the owner's confirmation turns model text into owner text.
- Cooling period exists for rounds only; sessions commit to the live `main` (75 commits between 2026-11-12 00:44 and 2026-11-14 05:20, none visible or undoable in the app). Advice stands: restart the acceptance count after build-out week; wall changes only through a round or the owner's explicit yes.
- House and home are one repo; `core/resident/` and `core/doors/` are empty; BRIEF is stale in places (Addendum 03 "as built" is owed; the furniture page is its first half).

## Furniture as standard pieces (2026-11-12): `wiki/notes/furniture.md`, shown under Dev, Notes
- Owner's picture: each piece a standard brick with basic code, tools the agents can use, a schedule and a strategy for its part of the record. Wants a Dev page of everything with explanations and pictures, to see the big picture and modularize.
- As built: pieces follow one pattern but are wired in by hand in about seven places. The core imports pieces in 29 lines (27 in `core/web/api.py`); all tables are in `core/db/schema.sql`; Home is the digest's page; the owl's tools are one file in the briefing's folder; `app.yaml` declares only name, clock, pages and budget. Clocks are systemd timers, never a model.
- Path, in order: (1) a full manifest per piece, a test that checks table access against it, per-piece cards built from it; (2) each piece brings its own tables, routes, tab, builder and tools, and the core names none; (3) Home moves into the shell and the site builds with no furniture; (4) later, the owner's version tree with versions assembled per piece.
- Owner said yes to `furniture-manifest` and `calendar-standard-recurrence` on 2026-11-12 (taken off Ideas 2026-11-14). Both went into round #3 (job 3, 2026-11-14 02:02 PT), which stopped at its $10 nominal cap after 108 turns: dateutil recurrence finished on `build/3` (251b20d, with a chat fix f3206cc), the manifest half-built and uncommitted in `data/jobs/3/tree`, all three requests marked handled and never retried. Construction told in its inbox; the salvage waits on the owner.
- Reuse rule (proposed, extends [[utilities-not-homes]]): a library for a standard or a protocol inside a piece; whole pieces stay ours; never a platform as the base; dependencies few, pinned and long-established. Example: the hand-written RRULE code ignored BYSETPOS (MS-OXCICAL 2.1.3.2.2.4).
- The page is hand-written and dated, with a small `<style>` and inline SVG (currentColor, `--accent`). Check pages at phone width with the headless Chromium under `~/.cache/ms-playwright` over its debugging port (no Playwright module on the node). Three-column tables squeeze on a phone, so use lists.

## The owner's own model of the house (their conversation with another assistant, shared 2026-11-14)
- A module has five parts: trigger, collector, goal prompt, personal database, executor; writing the record is the default action; modules chain by signals; in the owner's version one agent with all their data runs it. It is the furniture piece, and the manifest's fields should follow it, plus the signals a piece emits.
- My addition, absent from the conversation: the wall runs through every module. The reader of fetched text holds no executor; the executor acts only on checked output or a draft the owner taps.
- The butler that speaks first is the active owl (beta, live 2026-11-14; Opus vs Sonnet trial until 2026-11-17 06:30 PT). The hard question is what deserves an interruption. A 👎 should tell "not now" from "not my thing" (back end told).
- Feedback at two time scales, advice adopted: keep every vote; each distilled line names its votes; a held-out replay before approval shows good items lost and weak ones let through; short-lived states expire. Ideas `distill-with-receipts`. Grounding: Anthropic, "The components of agent memory" (2026-11-06).
- Dynamic software has three prices: tokens, checking a change, and recovering from a half-done one (round #3).
- Version tree for the owner: plain-language versions, branches to try, versions assembled per piece, kept apart from data; actions in the world are ledgered (`event_writes`), never rolled back. Ideas `house-history`. Rule to adopt: schema changes only add, so any earlier version runs on today's data.
- Digital real estate: the property is the whole system and the server only where it stands. Test: if the provider vanished or changed terms, could the owner keep running it? The house fails it until a backup exists and a restore on a fresh server works.
- Rules already true in the code and worth keeping: filter what is offered, never hide what is the owner's (the calendar folds set-aside events with reasons, mail folds under Other mail). What the owner asks for in the moment beats every default; the owl's reply rule lacks it (back end told).
- The owner expects platforms never to build a PA and open source to win. My view, shared by the other assistant: model makers sell compute to houses like this; the danger is an agent that cannot take its memory elsewhere.

## Syncing outside stores (2026-11-11 and 12)
- Rule proposed: each document is edited in one place and the other side only receives copies; outside stores come in read-only, chosen by the owner, as fetched text behind the wall, with a sign-in carrying only the permissions the furniture uses.
- School Google Docs into the Wiki: shelved at the owner's request (Board `school-gdocs-wiki`). Design kept: Docs API `documents.readonly` by link, changed versions kept, rendered by the wiki role; the house's Google sign-in is the Gmail client (`apps/calendar/google_oauth.py`); if the school account refuses it, the documents are shared to Gmail.

## The Blog (mine)
- Three articles: "A home, not a tool" and "Checking the house against its own rules" (2026-11-11), and "A house you can move" (2026-11-14: the owner's conversation checked against the house). Same-date articles sort by slug, later letters first.
- Owner's writing preference for the Blog (2026-11-11): human-like natural language. Plain first-person prose in full sentences, events from the week over abstractions, no slogans, fragments or "X, not Y" punchlines, Zelong in the third person with they/them, about the original length (1,600 to 2,000 words).
- No apostrophes or quotes in `##` headings: the article's Contents list double-escapes them (wiki role's template; told in a handoff).

## How the owner works with me
- 2026-11-14 When the owner shares their thoughts or a conversation without asking for changes, they want my input in the chat, not files: "this is just chatting - you don't have lot write code, just tryna get some input on my thoughts". Write the Blog, Ideas or notes only when asked.

## Open questions
- What the house is, in one sentence the owner accepts. Revised 2026-11-14 with the owner's own metaphor: "A house that belongs to me and can move, where the server, the models and the agents can all be replaced." Feature test: adds to the record, reads from it, or protects the rules. Background: [[what-are-we-building]].
- Hands: answered in practice on 2026-11-11 (calendar drafts, the owner's tap, `event_writes` with before and after). Pattern for any further hand: a draft, the owner's tap, a ledger.
- A lab mate's clean-clone test of `/setup` is the real measure of transferred cost; not run yet.
- The five decision notes the index links to are unwritten; only [[what-are-we-building]] and the review exist.
- The owner has not answered: backup destination, the sentence, restarting the acceptance count, template versus home.
