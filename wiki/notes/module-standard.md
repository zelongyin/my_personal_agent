# The module standard

How a piece of furniture is defined, how pieces talk to each other, and how the house checks itself. The Furniture tab in Dev is generated from the files it describes.

*Draft 1, November 14, 2026, by the architect. It follows the owner's five-part module and their direction of the same day: everything above the record is defined by its pieces, their boundaries and the links between them, and a piece that breaks the standard is phased out in time. The short rules are in `agent/CONSTITUTION.md`, which every agent loads. The first three rounds below were built the same day at the owner's request.*

<style>
.ms-d{width:100%;max-width:420px;height:auto;display:block;margin:1em auto}
.ms-d text{font-family:inherit;fill:currentColor}
.ms-d .k{font-size:9.5px;font-weight:700;letter-spacing:.06em;opacity:.7}
.ms-d .t{font-size:11px}
.ms-d .b{font-size:13px;font-weight:700}
</style>

## Three layers

- **The record** is the database and the owner's files. It is what the house remembers, and the only place pieces meet.
- **The frame** serves pages, checks who is asking, keeps the clocks and the wall, carries signals and runs the build worker. It has no goal prompt and names no piece.
- **The pieces** are everything with a goal. Each one is a folder under `apps/` with one module file.

The line between the frame and a piece is simple. Anything with a goal prompt is a piece. By that rule the construction round is a piece too, although today it lives in the frame.

## The module file

Each piece has `apps/<piece>/module.md`. Its header holds the five parts of the owner's module, with the executor split in two and the signals named. The check reads the header and the diagram is drawn from it. Below the header comes plain prose.

This is the mail piece as it would look after its first fix:

```yaml
---
name: mailbox
purpose: Sort the owner's mail by what matters to them.
status: flagged            # standard | flagged | retiring
phase: workhorse           # trial | workhorse: the owner's call
trigger:
  clock: "*:00/30"         # its timer; a model never starts a piece
  listens: []              # signal kinds that start it between clocks
sources:
  gmail: {origin: outside, access: read-only}
goal:
  does: "Sort each new message by what it asks of you"   # in plain words, for the page
  prompt: prompts/triage.v3.md
  returns: Triage          # the validated shape; this step holds no tools
record:
  owns: [mail, mail_events]
  reads: [feedback, profile.md]
  frame: [items, runs]     # shared tables, written through the frame's functions
acts: []                   # mail never sends, moves or deletes a message
emits:
  event.found: {key: message id}
  links.found: {key: url}
shows: [Work, Mail]
budget: {run_usd: 0.20}
notes: [wiki/notes/mail.md]  # design notes that explain the piece
flow:
  - fetch: "Reads new mail from Gmail, read-only"
  - model: "Sorts each message, with no tools"
  - signal: "Sends events it found to the calendar"
  - show: "Rebuilds the Mail page"
---
```

Quote any value that has a comma in it inside braces or brackets. YAML reads `{access: an API, read-only}` as two fields, and the check fails on the stray one.

What each field means:

- **purpose** is one sentence. If it needs an "and" between two jobs, the piece is two pieces.
- **status** is standard, flagged or retiring. Beta, the old word for a piece on trial, becomes phase: trial.
- **phase** is trial or workhorse. A new piece starts as a trial. Dev, Furniture lists trials and workhorses together, each with how much the owner used it lately. Only the owner's tap promotes a trial to a workhorse or revokes it. Revoking switches the piece off and keeps its code and data, so it can come back. Nothing is switched off or removed by itself (owner, 2026-12-04).
- **trigger** is what starts the piece: a clock, a signal it listens for, or the owner's tap or message. A model never starts a piece.
- **sources** are what it reads from outside the record, each marked with its origin. Each source also says how it is reached. A source in the owner's accounts is reached through the frame's connector door (`core/connector.py`), where the owner signed in once and the house keeps no key (rule 6, 2026-12-11). A source with no connector, such as the markets feeds or cdb, keeps its key in `.env` and is listed in `apps/debt.yaml` with the date and the reason. A piece that already holds a sign-in of its own moves to the door once the connector has done the same job beside it for two weeks; the working path is never switched off first.
- **goal** is the prompt and the validated shape the model must return, or none for plain code. The model in this step holds no tools. Its **does** line says in plain words what the model is asked.
- **record** lists the tables and files it owns, which only it writes, and the ones it reads.
- **acts** lists its actions in the world, each with its gate. Writing its own tables is the default and needs no entry.
- **emits** and **listens** are the signals it sends and handles. A listener names its rule and its mode.
- **shows** and **budget** are its pages and its spending caps.
- **flow** is the piece's inside, step by step, in plain words. Each step is one of fetch, model, code, save, signal, show, tell, act or wait, and the page draws the flow as a flowchart. The flow covers the whole job: a piece that only shows a static page still has its build step, and every file in the record's reads is read in some step, or the flow and the record contradict each other. A piece with a page builder and no show step gets a warning; the rest is for the reader to check, since a step says in plain words what happens, not which file.
- **notes** lists the design notes in `wiki/notes/` that explain the piece. A big change, such as a new piece, table, signal or way to interact, adds a note or updates one. A note is short and plain: what changed and why, a figure, chart or table where it explains better than prose, and details folded behind `<details>`. The check flags a piece with no note and a module file whose tables, routes or signals changed in a commit that touched none of its notes. These are warnings on Dev, Furniture, since only a reader can judge a note (owner, 2026-12-04).
- **routes** are the paths in the piece's own `routes.py`, the doors the owner's taps come through. A piece with a `routes.py` lists every route, no path has two owners, and the frame answers them for the owner only.

Below the header come three short sections in plain words: what the piece is for, how it decides, and what breaks if it is taken out.

A piece's own styles and scripts belong in its folder too. Most still sit in the frame's `app.css` and `app.js`, about ninety of the stylesheet's 451 lines, so taking a piece out leaves its styles behind and "what breaks if it is taken out" understates the leftovers. The check does not see this yet, so it is on the debt list by hand. Games moved its styles out first, on November 14.

Moving a piece's styles out of the frame has one trap and one check:

- **The order flips.** A piece links its sheet through the head block of `base.html`, which comes after the site's style sheet. Its rules used to load before that sheet and now load after it, so any rule that ties with a site style on specificity changes sides.
- **Diff the computed styles.** Compare them before and after the move, across every site style, light and dark, and the piece's own variants. The games move checked 42 combinations, about 2,856 computed properties, with no differences.
- **Diff fixed elements, never the live page.** Build a few elements with the piece's classes and measure those. A live page with changing content, such as a new Minesweeper board on every load, gives convincing false differences.

Every piece is drawn the same way, so pieces that are alike look alike and an odd one stands out:

<svg class="ms-d" viewBox="0 0 360 350" role="img" aria-label="The mail piece as a five-part module. A clock every 30 minutes and Gmail, an outside source, feed it. Its goal is the triage prompt, with no tools. It owns the mail tables and reads the feedback and the taste file. It takes no actions outside the house and sends one signal, event found, which the calendar checks and writes to the From the agent calendar.">
<defs><marker id="ms-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="currentColor"/></marker></defs>
<g fill="none" stroke="currentColor" stroke-width="1.2">
<rect x="110" y="6" width="140" height="46" rx="8"/>
<rect x="4" y="78" width="96" height="46" rx="8"/>
<rect x="4" y="150" width="96" height="46" rx="8" stroke-dasharray="4 3"/>
<rect x="120" y="74" width="120" height="124" rx="10" stroke="var(--accent)" stroke-width="2"/>
<rect x="262" y="78" width="94" height="46" rx="8"/>
<rect x="262" y="150" width="94" height="46" rx="8" stroke="var(--accent)"/>
<rect x="56" y="222" width="240" height="54" rx="8"/>
<rect x="262" y="290" width="94" height="56" rx="8"/>
</g>
<g fill="none" stroke="currentColor" stroke-width="1.2">
<path d="M180 52V71" marker-end="url(#ms-a)"/>
<path d="M100 101H117" marker-end="url(#ms-a)"/>
<path d="M100 173H117" marker-end="url(#ms-a)"/>
<path d="M240 101H259" marker-end="url(#ms-a)"/>
<path d="M240 173H259" marker-end="url(#ms-a)" stroke="var(--accent)"/>
<path d="M180 201V219" marker-start="url(#ms-a)" marker-end="url(#ms-a)"/>
<path d="M309 196V287" marker-end="url(#ms-a)" stroke="var(--accent)"/>
</g>
<text x="180" y="24" text-anchor="middle" class="k">GOAL</text>
<text x="180" y="41" text-anchor="middle" class="t">triage prompt, no tools</text>
<text x="52" y="96" text-anchor="middle" class="k">TRIGGER</text>
<text x="52" y="113" text-anchor="middle" class="t">every 30 min</text>
<text x="52" y="168" text-anchor="middle" class="k">SOURCES</text>
<text x="52" y="185" text-anchor="middle" class="t">Gmail, outside</text>
<text x="180" y="132" text-anchor="middle" class="b">Mailbox</text>
<text x="180" y="150" text-anchor="middle" class="t">sort the mail</text>
<text x="309" y="96" text-anchor="middle" class="k">ACTIONS</text>
<text x="309" y="113" text-anchor="middle" class="t">none outside</text>
<text x="309" y="168" text-anchor="middle" class="k">SIGNAL</text>
<text x="309" y="185" text-anchor="middle" class="t">event.found</text>
<text x="176" y="239" text-anchor="middle" class="k">RECORD</text>
<text x="176" y="254" text-anchor="middle" class="t">owns mail, mail_events</text>
<text x="176" y="269" text-anchor="middle" class="t">reads feedback, profile.md</text>
<text x="309" y="310" text-anchor="middle" class="b">Calendar</text>
<text x="309" y="325" text-anchor="middle" class="t">checks, writes</text>
<text x="309" y="339" text-anchor="middle" class="t">From the agent</text>
</svg>

## Signals

A piece starts another by sending a signal, never by calling its code.

- **A signal is a row** in the frame's `signals` table. It holds its kind, a payload, the sender, where its content came from, the record it came from, a key, its hop count and, later, the outcome.
- **The frame delivers it at once.** When the sender's run commits, the frame hands each new signal to every piece that listens for its kind. A missed delivery waits for the receiver's next run, so nothing is lost and nothing waits for a clock in the normal case.
- **The kinds are a shared dictionary.** Each kind and its payload shape live in the frame, so both sides agree on the shape without importing each other.
- **The frame sends only its own events.** It may send a signal about something it does itself, listed in `FRAME_SENDS` with its reason, and never sends on a piece's behalf. While construction rounds run in the frame, `round.update` is such a signal (round #6); when construction becomes a piece, the signal moves into its module file.
- **The receiver decides.** It checks the payload again, treats every text field as data, applies its own rules and writes the outcome on the signal. The same rules then apply to every sender.
- **Each arrow has limits.** A signal sent while handling another counts one hop more, and the frame drops anything past three hops. Each arrow also has a daily cap, a key so a retry never acts twice, and its own off switch in Settings.

### Where content came from

Every signal carries an origin. It is **owner** for what the owner typed or tapped, **house** for what plain code computed from the record, and **outside** for anything derived from fetched text, such as mail, feeds or other people's invitations. A signal takes the least trusted origin of what went into it, and whatever is written because of it keeps the label. Only the owner's tap turns outside content into the owner's. A line a piece writes into a chat by code is not the owner's words either, and it may carry text another model wrote, such as the morning briefing: a chat whose model holds tools hands such lines to its model fenced as data, never as its own earlier turns.

Each arrow runs in one of three modes (rule 9, reworded 2026-12-11):

- **Draft.** Every action the arrow leads to waits for the owner's tap. New arrows start here.
- **Contained.** Actions happen at once, but only into a place the owner set aside for the house. Only the house writes there, every change goes into a ledger and can be undone, and nothing there reaches other people.
- **Reviewed.** Actions happen at once, but only in a form the owner reviews before it takes effect, such as a suggestion in a Google Doc or a draft in a drafts folder. Code sets that form itself and checks the outside service's answer shows it was used: a write that cannot prove it is a failure, said loudly. The owner keeps the list of places it may write and a daily cap.

What cannot be taken back, such as a sent message, stays a draft whatever its record. The owner promotes an arrow from draft to reviewed or contained when its record is good, and can send it back at any time. The Furniture tab shows each arrow's record: its signals in the last 30 days, how many were acted on or refused, and how many the owner undid. Where exactly each line sits is found by trial, one arrow at a time.

The origin label is the idea behind Google DeepMind's CaMeL design, which tags every value with where it came from and checks the tag before any action ([Debenedetti and others, 2025](https://arxiv.org/abs/2503.18813)).

## Mail to calendar, a worked example

**Today.** The mail triage reads each message with no tools and may attach one dated event in a validated shape: a title of up to 200 characters, a date, a start and end time, and a location. Plain code in the mail piece then checks the calendar's table for duplicates, writes the event to the owner's From the agent calendar through the calendar's own write code, records it in `event_writes`, ranks it with the calendar's policy and rebuilds the Work pages. On November 12 and 13 it put 12 events on that calendar and skipped one duplicate, and none has been edited or deleted from the app since.

The wall already holds here. The reader has no hands, the hands are plain code acting on a narrow shape, and the calendar is contained. Only the shape is wrong, because the mail piece does the calendar's job.

**Under the standard.** The mail piece emits `event.found` with origin outside, the message as its record and the message id as its key. The calendar listens. It skips past dates and events already on a calendar, writes to From the agent, ranks the event with the owner's policy and rebuilds its pages. The arrow runs contained, since From the agent is a calendar only the house writes, every write is in `event_writes`, and the house cannot add guests, so nothing reaches other people.

**Two hops on.** The active owl reads the next three days of the calendar, so a stranger's mail reaches the owl's context two hops later. That chain is safe because the owl's actions are drafts the owner taps. The check will see this from the files and show it on the map.

## The check

`make test` reads every module file and compares it with the code, in `core/furniture.py`. The test that holds the line is `test_the_real_house_has_no_new_debt` in `tests/test_furniture.py`.

For each piece:

- The module file exists, every field is filled, and the purpose is one sentence.
- The tables its code writes are the ones it owns, and the ones it reads are declared.
- It imports no other piece.
- Every signal it sends or handles is declared, with a kind the frame knows.
- Its clock matches the timer list in `core/schedules.py`.

For the whole house:

- Every table has exactly one owner, and the frame writes none of the pieces' tables.
- The frame imports no piece.
- Every kind that is sent has a listener, and every listener has a sender.
- **The wall holds along every chain.** Following the arrows from each outside source, every path that reaches an action in the world passes a tap or ends in a contained place. A piece that holds private data, reads outside content and can reach other people without a tap fails the build. Simon Willison calls that combination the lethal trifecta ([June 2025](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)).

Today's violations go in `apps/debt.yaml`, one entry each, with the piece, the rule, what breaks it, since when and the plan. A violation that is not on the list fails the build. An entry that no longer matches the code fails too, so whoever fixes one deletes its entry, and the list can only shrink. Where an entry counts lines, as for the frame naming a piece, the count may only fall: a line more is new debt, and a line fewer asks for the entry to be lowered.

The check reads code, not prompts. A goal prompt that quietly takes on a second job passes every test, so the architect reads the purpose sentences and the prompts side by side from time to time.

## Non-standard pieces

A piece is flagged for one of three reasons, the owner's own:

- **Its definition is unclear.** A field is empty or vague, or the code does what the file does not declare.
- **Its boundary is ambiguous.** Two pieces write one table, one piece imports another, or one piece does another's job.
- **It is too big.** Its purpose needs an "and" between two jobs. Size alone only warns, from about 1,500 lines of code.

A flagged piece gets a dated entry and a plan: split, merge or rewrite. One that is still flagged after 30 days goes to the Board for the owner. Phasing out never deletes the owner's data, and removing a piece is the owner's call.

## The Furniture tab

The tab is generated at every site build from the module files and the check's result, never by hand. It replaces the hand-written note on the furniture, which stays as the record of November 12.

- **The map** comes first. The record sits at the bottom, the frame above it and the pieces on top, with outside sources at the edge and an arrow for every signal, drawn by its mode.
- **Each piece has a page.** Its five parts are boxes with a few plain words each, and a tap opens the full story. A flowchart shows how it works inside, its settings come from its `app.yaml` with the comment beside each, and its debt, its own description and the developer's facts follow.
- **The queue** is the debt list with dates, so the owner can watch it shrink.

## Where it stands

1. **Module files.** Done on November 14: one per piece, true to the code as it was that day, written by the architect at the owner's request.
2. **The check.** Done: it runs in `make test`, with `apps/debt.yaml` as its baseline.
3. **The Furniture tab.** Done: the map, a page per piece with its five-part diagram, and the queue.

## The plan from here

Agreed with the owner on November 14. Six steps take the debt list from 39 to zero, each one round or one session, and the Furniture tab shows the count falling.

1. **Frame functions for shared writes.** The frame gains functions for the cost ledger, notes and item scores, and the helpers that pieces borrow from the briefing move into the frame: the cost of a model call, the result of a write, the taste file's text. Pieces call those instead of writing the frame's tables with their own SQL. It removes 12 entries, with no change in behavior. Done by the back end on November 14 in 9f6069b, from 39 to 29; the two notes writes, in the Agent chat and the active owl, wait until the owl's trial ends on November 17.
2. **Signals.** The frame gains the signals table and its delivery. Mail's events reach the calendar as `event.found`, newsletter links reach the digest as `links.found`, and the diary's new entry reaches the wiki as a signal instead of a call to its builder. It removes 2 entries, in a construction round of its own, on the owner's yes in Ideas. Done in round #5 on November 16 (from 29 to 27): `core/signals.py` holds the kinds (`event.found`, `links.found`, `page.written`), `send` and `deliver`; the tables are `signals` and `signal_outcomes`; a listener handles its kinds in `apps/<piece>/signals.py` (`HANDLERS`) and declares them under `listens:` with a mode and a daily cap; each arrow's switch and record are in Settings, Signals; the check fails when a piece sends or handles a kind its module file does not declare. The calendar's own import of mail's pages remains, under step 3.
3. **Read rows, not code.** Where a piece imports another only to read its data, it reads the other's tables or files instead and declares them, and the owner of the data publishes what readers need, such as the watchlist's indicators. It removes 8 entries: the active owl's reads of the calendar, mail, markets and to-do, the briefing's of mail and markets, and the calendar's of mail and to-do. It starts after the trial.
4. **The owl, one piece.** The Agent chat leaves the briefing and joins the active owl as one piece, the house's only holder of tools, and the briefing keeps the morning note. The chat's tools reach other pieces through reads and signals, never their code. It removes 4 entries, the rule 3 one among them, after the trial.
5. **A frame that names no piece.** Each piece brings its own routes, page builder, loop and stylesheet, and the frame finds them through the module files. Home moves into the shell and the digest builds its own pages. It removes 12 entries, a piece at a time, by the back end and the front end, and every route keeps the owner-only sign-in, with a test for it. Begun on November 16: the frame mounts each piece's `routes.py` without naming the piece, and mail's rules are the first (7b4d09b). The frame attaches its own owner check when it mounts a piece's routes, so a piece that forgets it is still closed, and a test fails if a frame route would answer a piece's path first (2e39e2d).
6. **Construction as a piece.** The round's brief and its rules move into a piece with its own module file, and the worker stays in the frame. It removes the last entry. It touches `core/jobs/`, so it waits for the owner's go.

Features fit in between. Request #15, the owl's reactions, was withdrawn because the owl's ratings already do that job. Request #16, taste updates with their sources, can take any round as its own piece. Request #17, the house's history, is a new piece built to the standard from its first line. The owl's reading (Dev, Notes, The owl's reading, November 20) gives its answers one search across the house and, on a second yes, a separate web reader that never sees the owner's data; its tools live in the owl's own folder, so it can go ahead of step 4.

## The debt on November 14

The live list is on the Furniture tab, built from the code and `apps/debt.yaml` at every site build. On the first day it held 38 entries:

- **Rule 3, one purpose:** 1. The morning briefing and the Agent chat share a piece.
- **Rule 4, signals instead of imports:** 14 imports between pieces. The calendar and mail import each other.
- **Rule 5, one writer per table:** 11 places where a piece writes the frame's tables with its own SQL, mostly the cost ledger.
- **Rule 6, a frame that names no piece:** the frame names 10 pieces in 62 lines, builds Home from the digest's days, and holds the construction round, which has a goal prompt.

Two pieces are worth a look for a second job on size alone: the active owl at 2,212 lines and the calendar at 1,625.
