# Architect memory

## Decisions on record (see notes/)
- 2026-11-11 The house is a record with routines, not an assistant: a personal database that collects, summarises and alerts on a schedule; hands (outward actions) come later as separate residents behind the Board's propose/review/deploy/undo pattern. [[record-with-routines]]
- 2026-11-11 Frameworks (Hermes) and commercial assistants are utilities, the house is the home: connect them through doors, never move the record out. Install a framework as a separate resident for living behaviour (messaging, voice, failover); copy code for settled ideas; never import one inside the furniture. [[utilities-not-homes]]
- 2026-11-11 The read/do wall is load-bearing because the house reads strangers' text and acts unattended; it is the reason three unattended days are reasonable, not a nicety. [[why-the-wall]]
- 2026-11-11 Furniture rule for new pieces: removable in a day without breaking the others; today markets passes, briefing and diary do not (others read what they write). [[deletable-furniture]]
- 2026-11-11 The owned record is the compounding asset: "your record, your rules", not "no rules"; model makers' policies still travel with the model. [[record-is-the-asset]]

## Review 2026-11-11 (first architect session) [[foundation-review-2026-11-11]]
- The five decisions hold; four gaps between them and the house as built, below. Evidence and advice are in the note.
- The asset exists once: no git remote, no copy of `data/pa.sqlite`, `make backup` calls a script never written. Backup is the first job, not Phase 4.
- The record does not compound yet: nothing that ranks reads votes or Done marks (BRIEF Phase 2 steps 1 and 3 unbuilt). 11 votes against 123 commits in three days: building competes with living in it.
- The wall has a doorway: the briefing chat reads fetched text and holds `file_build_request`; the round brief carries model-written text and fetched titles as "what the owner said"; the builder runs on the host as the owner's user with the env file's keys.
- Provenance rule (proposed): only text the owner typed or confirmed enters a tool-holder's prompt as instruction; model-written or fetched text is dropped or fenced as data. Owner confirmation turns model text into owner text.
- Cooling period exists for rounds only; sessions commit to the live `main` (41 commits on acceptance day one), so "unattended" is not being measured.
- House and home are one repo; `core/resident/` and `core/doors/` are empty; BRIEF is stale in places (an Addendum 03 "as built" is owed).

## After the review (2026-11-11 evening)
- Owner said yes to both ideas at 17:13 (`brief-owner-words`, `votes-teach-reader`). Round #2 built them that evening on `build/2`: last thirty votes as examples in the reader and triage prompts, the brief quotes only owner-typed or confirmed text and fences the rest, the chat confirms before filing, the builder starts without any env-file name. Verified in the branch's diff.
- Round #2 went live 2026-11-11 23:45 PT: the construction role fitted it onto the newer `main` by hand (original kept as `build/2-orig`). The clash was the cooling-period finding happening in practice. Residual on the wall, in construction's own Open: `_verify` still runs the builder's tests with the worker's environment.
- The back end applied the same provenance rule to the Home chat's new `save_note` tool (owner's own words only, `cfea601`).
- Still unanswered by the owner: backup destination (Board `backup-house`), the proposed sentence, hands, restarting the acceptance count, template versus home.

## The Blog (mine)
- Two articles, both dated 2026-11-11: "A home, not a tool" (revised that evening: plainer words, new section on where the idea came from, two corrections) and "Checking the house against its own rules" (the review and what followed). Same-date articles sort by slug, later letters first. The second carries a later note that round two went live.
- Owner's writing preference for the Blog (2026-11-11): human-like natural language. Plain first-person prose in full sentences, events from the week over abstractions, no slogans, fragments or "X, not Y" punchlines, Zelong in the third person with they/them, about the original length.
- No apostrophes or quotes in `##` headings: the article's Contents list double-escapes them (wiki role's template; told in the handoff).

## Syncing outside stores (proposed 2026-11-11, awaiting the owner)
- Owner asked whether Google Docs can be synced. Advice: yes, one way. Each document is edited in one place and the other side only receives copies; no two-way sync.
- Outside stores (mail, calendar, docs) come into the record read-only, chosen by the owner's list, as fetched text behind the wall. Writing out to a platform is a hand and waits for the hands answer. A sign-in should carry only the permissions the furniture uses today.
- Ideas `gdocs-into-record`: Docs API with `documents.readonly` (Docs by link; not `drive.readonly`, which reads the whole Drive), changed versions kept privately, searchable by the Agent. The house's Google sign-in is the Gmail client (`GMAIL_*`, consent through `apps/calendar/google_oauth.py`); Stanford documents may need sharing to Gmail.
- Blog out to Google Docs: a hand if the house does it (`drive.file` is the narrowest scope), or a by-hand copy through a session's Google Docs connector, which exists on the owner's Claude account but is not signed in.

## Open questions
- What the house is, in one sentence the owner accepts. Proposed 2026-11-11: "A home for my record and my rules, where models, agents and platforms are replaceable help." Feature test: adds to the record, reads from it, or protects the rules. Awaiting the owner. Background: [[what-are-we-building]].
- Hands: recommended to wait for backup, the learning loop and an isolated builder; first hand a mail draft the owner sends themselves, official API, no framework. Awaiting the owner.
- A lab mate's clean-clone test of `/setup` is the real measure of transferred cost; not run yet. Advice: run it now, and split template from this home.
- The five decision notes the index links to are unwritten; only [[what-are-we-building]] and the review exist.
