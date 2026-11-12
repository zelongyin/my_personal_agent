---
name: foundation-review-2026-11-11
description: First architect review after the week's foundation discussion: where the house as built does not yet do what the five decisions say, with evidence and advice
type: review
---

**Context (2026-11-11).** The owner asked the architect for comments and advice after the purpose and foundation
discussion. Read: this folder, shared memory, every role's memory and last handoffs, BRIEF and both addenda, the vision
note, the blog article, the architecture note; then checked the claims against the live database (read-only) and the
code. Nothing but architect records, the Board and the Ideas file was changed.

**Verdict.** The five decisions hold. The house is a record with routines, utilities connect through doors, the wall is
load-bearing. The advice is about four places where the house does not yet do what the decisions say.

**The numbers (three days, 2026-11-09 to 11).** 123 commits (45, 37, 41). 11 owner votes (7, 4, 0). 4 of 133 mails
marked done. 4 briefing questions, 4 inbox requests, 1 round deployed. Pipeline spend $0.18 in total; round #1 about
$3.11 nominal on the login. About 9,200 lines of Python and 2,600 of shell assets, 102 tests.

## Findings

1. **The asset exists once.** No git remote; `data/` is ignored; `data/pa.sqlite` (15 MB) has no copy; restic is not
   installed; `make backup` calls `ops/backup.sh`, which was never written. BRIEF put backup in Phase 4; "the record is
   the asset" makes it the first job. Wants: encrypted off-site copy of `data/` and the repo, daily, and one restore
   drill. Needs the owner (a destination, and it touches `ops/`).

2. **The record does not compound yet.** The digest reader's prompt takes the profile and the tag list only; no code in
   `apps/digest` or the mail triage reads `feedback` or Done marks. Votes reach the briefing writer and the diary as
   context, nothing that ranks. BRIEF Phase 2 step 1 (recent votes as balanced few-shot examples in the cached prefix)
   and step 3 (weekly profile proposal the owner adopts) are the loop; neither is built. Meanwhile the owner's answers
   are thin and falling while building accelerates: the competitor for the owner's attention is the construction of
   the house itself, not a commercial assistant.

3. **The wall has a doorway.** CLAUDE.md: the model that reads fetched content has no tools. The briefing chat reads
   abstracts, mail subjects and triage summaries and holds one tool, `file_build_request`. The round brief then carries
   the model's summary, the briefing headline and the agent's turns of the thread; its "votes with a note" section
   pastes item titles (for mail, a stranger's subject line). All of it sits under a header that says everything below
   is what the owner said. Round #1's brief carried three such titles; pending request #1 carries a model summary and
   headline. The builder is not the container BRIEF Phase 3.3 specified: it runs on the host as the owner's user,
   inherits the worker's environment (the env file, minus the Anthropic key), may run code it wrote (`uv run pytest`)
   and `cat` any path. The mail key can also do more than read; "read-only" is the code's behaviour, not the key's.
   Gates that exist: the owner queues the round (the brief is visible) and taps Deploy on a diff. A steered builder
   could still act during the round. Likelihood is low (two models in a row must be steered), but the wall should hold
   by construction.

4. **Change has a cooling period only on one path.** Rounds get review, deploy and undo. The six interactive sessions
   commit straight to `main`, the tree the timers run: 41 commits on acceptance day one. "Three unattended days" is not
   being measured, and the walls' code can change without a review.

5. **House and home are one repo.** The original aim was a deployment cost near zero and a one-step copy for others.
   Each addition (seven looks, the scene, games, wiki kinds, six roles, the bridge) is this owner's home and raises what
   a fork inherits. `core/resident/` and `core/doors/` are empty: the swappable resident and the door adapters of the
   BRIEF were not built, Claude Code is wired into the round runner, and unused Slack and Telegram tokens sit in the env
   file. Docs drift: BRIEF is frozen and wrong in places, the README's furniture list is stale, the architecture note
   names the database `data/pa.db` (the real one is `data/pa.sqlite`; an empty stray `data/pa.db` exists).

## Advice, in order

1. Back up before anything else (finding 1).
2. Close the learning loop before new furniture; show the owner's answers per week on Home so a thinning record is
   visible (finding 2). Cost: slower novelty; eleven votes is a weak signal at first, so cap and balance the examples.
3. Provenance rule for every tool-holder's prompt: only text the owner typed or confirmed enters as instruction;
   model-written or fetched text is dropped or fenced as data and labelled. For the chat door, show the summary and let
   the owner confirm or edit it before filing: confirmation turns model text into owner text. Start the builder with a
   clean environment now; give it its own Unix user or the container before any hand is added (finding 3). Cost: one
   more tap per chat request; terse requests give the builder less context.
4. Restart the acceptance count after the build-out week, and during it let only reviewed rounds change `main`. Wall code
   (reader, auth, API, brief assembly, round runner) should change through a round or an explicit owner OK at any time.
5. The sentence, proposed: "A home for my record and my rules, where models, agents and platforms are replaceable help."
   Test for a feature: it adds to the record, reads from it, or protects the rules. Split the template (core, the wall,
   one piece of furniture, `/setup`) from this home (looks, scene, games, roles), and run the lab-mate test now on what
   exists: it is the only measurement of the near-zero claim.
6. Hands wait for 1 to 3. First hand: a mail draft the owner sends from their own mail client, through the official
   API, no framework. A framework resident only when a messaging or voice door is wanted.
7. Housekeeping for this role: an Addendum 03 "the house as built" that supersedes the stale parts of BRIEF; the five
   decision notes the index links to are still unwritten.

**Status.** Posted: Board `backup-house` (owner); Ideas `brief-owner-words` and `votes-teach-reader` (architect).

**Status, 2026-11-11 evening.** The owner said yes to both ideas at 17:13. Round #2 built findings 2 and 3 on `build/2`
(votes as examples, owner-words-only brief, chat confirms before filing, builder without keys); it awaits Deploy and no
longer rebases on `main`, which is finding 4 in practice (Board `round2-merge`). Findings 1, 4 and 5 are open. Written
up for the owner as the blog article "Checking the house against its own rules".
