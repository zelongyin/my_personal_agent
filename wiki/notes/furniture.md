# The furniture, piece by piece

Every part of the house in one list: what each piece does, when it runs, what it reads and writes, what it has cost, and how firmly it is attached to the rest.

*As built on November 12, 2026, checked against the code and the database. The numbers will drift. The last section proposes generating this page so that it cannot. That page now exists: Dev, Furniture is drawn from every piece's module file and checked against the code at every build. This note stays as the record of November 12.*

<style>
.fp-i{width:1.3em;height:1.3em;vertical-align:-.25em;margin-right:.4em;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.fp-map text{font-family:inherit}
</style>

## What a piece is made of

The idea is that each piece is a standard brick. In the code today a piece has seven faces, and only the first sits fully inside its own folder.

- **Program.** A small Python package with one job. It lives in the piece's own folder, `apps/<name>/`.
- **Clock.** A timer with fixed times, kept under `ops/systemd/`.
- **Sources.** The outside services it reads, always by official API or feed. They are named in its code, with the keys in `.env`.
- **Model step.** One call inside a run that reads, ranks or writes. It goes through the shared Reader in `core/llm`.
- **Record.** The tables and files it writes, and the ones it reads. All tables are defined in one schema file in `core/db`.
- **Pages and buttons.** What you see and tap. The pages are its own templates, and the buttons are routes in `core/web/api.py`.
- **Tools for the owl.** What the Agent may look up or propose. All of them sit in one file, `apps/briefing/chat.py`.

Two things are easy to get wrong. The clock decides when a piece runs, never a model. The model is one step inside the run, it holds no tools, and what it costs is written down. And the pieces do not call each other or offer tools to agents as a rule. They meet in the record, and the owl is the only one that holds tools.

## The map

<figure style="margin:0 0 1.5rem">
<svg class="fp-map" viewBox="0 0 380 546" role="img" aria-label="Outside sources feed four collectors that run on clocks and write to the record. Two writers and the owl read across the record. Three surfaces and the phone show it, and the owner's answers flow back into the record. The house's core sits underneath.">
<defs>
<marker id="fp-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker>
<marker id="fp-ah-acc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" style="fill:var(--accent)"/></marker>
</defs>
<g fill="none" stroke="currentColor" stroke-width="1.2">
<rect x="10" y="8" width="340" height="52" rx="6"/>
<rect x="10" y="78" width="340" height="72" rx="6"/>
<rect x="18" y="100" width="76" height="42" rx="5"/>
<rect x="100" y="100" width="76" height="42" rx="5"/>
<rect x="182" y="100" width="76" height="42" rx="5"/>
<rect x="264" y="100" width="76" height="42" rx="5"/>
<rect x="10" y="168" width="340" height="52" rx="6" style="stroke:var(--accent)" stroke-width="1.6"/>
<rect x="10" y="238" width="340" height="72" rx="6"/>
<rect x="18" y="260" width="102" height="42" rx="5"/>
<rect x="129" y="260" width="102" height="42" rx="5"/>
<rect x="240" y="260" width="102" height="42" rx="5"/>
<rect x="10" y="328" width="340" height="72" rx="6"/>
<rect x="18" y="350" width="102" height="42" rx="5"/>
<rect x="129" y="350" width="102" height="42" rx="5"/>
<rect x="240" y="350" width="102" height="42" rx="5"/>
<rect x="10" y="418" width="340" height="44" rx="6"/>
<rect x="10" y="484" width="340" height="52" rx="6" stroke-dasharray="2 3"/>
</g>
<g stroke="currentColor" stroke-width="1.2" fill="none" marker-end="url(#fp-ah)">
<line x1="180" y1="60" x2="180" y2="77"/>
<line x1="180" y1="150" x2="180" y2="167"/>
<line x1="180" y1="220" x2="180" y2="237"/>
<line x1="180" y1="310" x2="180" y2="327"/>
<line x1="180" y1="400" x2="180" y2="417"/>
</g>
<g style="stroke:var(--accent)" stroke-width="1.4" stroke-dasharray="4 3" fill="none">
<path d="M350,440 H364 V194 H352" marker-end="url(#fp-ah-acc)"/>
</g>
<g fill="currentColor" font-size="10">
<text x="20" y="23" font-weight="700" letter-spacing=".04em" font-size="9.5">OUTSIDE</text>
<text x="20" y="38">arXiv · 18 feeds · GitHub · Hacker News</text>
<text x="20" y="52">Gmail · three calendar accounts · two price services</text>
<text x="20" y="93" font-weight="700" letter-spacing=".04em" font-size="9.5">COLLECTORS · EACH ON ITS OWN CLOCK</text>
<text x="56" y="118" text-anchor="middle" font-weight="600" font-size="11">Digest</text>
<text x="56" y="133" text-anchor="middle" font-size="9.5">06:00</text>
<text x="138" y="118" text-anchor="middle" font-weight="600" font-size="11">Mailbox</text>
<text x="138" y="133" text-anchor="middle" font-size="9.5">every 30 min</text>
<text x="220" y="118" text-anchor="middle" font-weight="600" font-size="11">Calendar</text>
<text x="220" y="133" text-anchor="middle" font-size="9.5">every 15 min</text>
<text x="302" y="118" text-anchor="middle" font-weight="600" font-size="11">Markets</text>
<text x="302" y="133" text-anchor="middle" font-size="9.5">14:30</text>
<text x="20" y="184" font-weight="700" letter-spacing=".04em" font-size="9.5" style="fill:var(--accent)">THE RECORD</text>
<text x="20" y="199">one SQLite file, 22 tables · files under wiki/ and config/</text>
<text x="20" y="212">the pieces meet here, they do not call each other</text>
<text x="20" y="253" font-weight="700" letter-spacing=".04em" font-size="9.5">WRITERS AND THE OWL · READ ACROSS THE RECORD</text>
<text x="69" y="278" text-anchor="middle" font-weight="600" font-size="11">Briefing</text>
<text x="69" y="293" text-anchor="middle" font-size="9.5">06:20</text>
<text x="180" y="278" text-anchor="middle" font-weight="600" font-size="11">Diary</text>
<text x="180" y="293" text-anchor="middle" font-size="9.5">23:30</text>
<text x="291" y="278" text-anchor="middle" font-weight="600" font-size="11">The owl</text>
<text x="291" y="293" text-anchor="middle" font-size="9.5">when you write</text>
<text x="20" y="343" font-weight="700" letter-spacing=".04em" font-size="9.5">SURFACES · NO CLOCK, NO MODEL</text>
<text x="69" y="368" text-anchor="middle" font-weight="600" font-size="10.5">Board and Ideas</text>
<text x="69" y="383" text-anchor="middle" font-size="9.5">two cards on Home</text>
<text x="180" y="368" text-anchor="middle" font-weight="600" font-size="10.5">Wiki and Dev</text>
<text x="180" y="383" text-anchor="middle" font-size="9.5">pages from files</text>
<text x="291" y="368" text-anchor="middle" font-weight="600" font-size="10.5">Games</text>
<text x="291" y="383" text-anchor="middle" font-size="9.5">Minesweeper</text>
<text x="20" y="433" font-weight="700" letter-spacing=".04em" font-size="9.5">YOUR PHONE</text>
<text x="20" y="449">Home · Work · Research · News · Markets · Games · Dev · Wiki</text>
<text x="374" y="317" font-size="9.5" text-anchor="middle" transform="rotate(-90 374 317)" style="fill:var(--accent)">your answers: votes · Done · notes · yes or no</text>
<text x="20" y="499" font-weight="700" letter-spacing=".04em" font-size="9.5">THE HOUSE UNDERNEATH</text>
<text x="20" y="514">the Reader and its wall · the schema · the site and app</text>
<text x="20" y="527">the private API · construction rounds · push</text>
</g>
</svg>
<figcaption class="small muted">Solid arrows carry data downward. The dashed line is you answering, which the next run reads. The accent box is the part that is meant to outlast everything else.</figcaption>
</figure>

## Collectors

They bring the outside in. Each reads its sources on a clock and writes rows of its own.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 16h7"/></svg>Digest

- **Does:** fetches new papers and news each morning, has the Reader score every item against your taste file, and builds Home, Research and News.
- **Runs:** 06:00 every day.
- **Reads from outside:** the arXiv API, 18 RSS feeds, GitHub releases and search, Hacker News. It also takes article links the mailbox exports from newsletters.
- **Model step:** Haiku as the Reader, with no tools. Since round two it also sees your last thirty votes as examples.
- **Writes:** `scores`, and through the shared archive code `items`. 656 items so far.
- **Reads from the record:** `feedback`, which holds your votes.
- **You see:** Home, Research, News, the archive by day, and a vote on every item. It is the only piece with a public build.
- **Size and cost:** 863 lines, 296 of tests. $0.04 in six runs.
- **Take it out and:** Home goes with it, and the whole site stops building. It cannot be removed today.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/></svg>Mailbox

- **Does:** reads Gmail every half hour and has the Reader sort each message: a priority from 0 to 10, a kind, a one-line summary, and whether it needs a reply. Priority 8 and above pushes a notification.
- **Runs:** every 30 minutes.
- **Reads from outside:** Gmail over IMAP with an app password. It is read-only by construction, so nothing is ever marked read, moved or deleted.
- **Model step:** Haiku as the Reader, with no tools. Since round two it sees your Done marks as examples.
- **Writes:** `mail`, and one row per message in the shared `items` and `scores` so mail can be searched. 143 messages so far, 5 marked done.
- **Reads from the record:** `feedback`.
- **You see:** the Mail page under Work, with Priority, Inbox and Completed, and a Done button.
- **Size and cost:** 918 lines, 172 of tests. $0.03 in 58 runs.
- **Take it out and:** the Work overview and the briefing each need a small edit, because they import its helpers.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>Calendar

- **Does:** copies your calendars into the house, ranks each event once by your policy file, and builds the Work pages. Since the night of November 11 it can also add, change and delete events on your own Google calendars, after you confirm a draft.
- **Runs:** every 15 minutes.
- **Reads from outside:** iCloud over CalDAV, the Google Calendar API, and three published Stanford feeds, which are read-only.
- **Model step:** Haiku as the Reader applies `config/calendar-policy.md` to each new or changed event.
- **Writes:** `events`, a cache from yesterday to two weeks ahead. `event_scores`. And `event_writes`, which keeps every change made to your calendar with its before and after. Four so far.
- **Reads from the record:** nothing.
- **You see:** the Work overview, the Calendar page in three views, and today's events in the briefing.
- **Size and cost:** 1,475 lines, the largest piece, with 330 of tests. $0.0015 in twelve runs.
- **Take it out and:** the Work tab goes, the owl loses two tools, and the briefing needs a small edit.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v16h16"/><path d="m7 15 4-4 3 3 5-6"/></svg>Markets

- **Does:** fetches daily closing prices for your watchlist after the US close, works out the usual indicators itself, and builds the Markets page.
- **Runs:** 14:30 every day.
- **Reads from outside:** Twelve Data, with Alpha Vantage as a fallback. Both are official APIs with free keys.
- **Model step:** none.
- **Writes:** `prices`. 27,899 rows for 8 symbols.
- **Reads from the record:** nothing.
- **You see:** Markets, where you add and remove tickers.
- **Size and cost:** 516 lines, 146 of tests. No model cost.
- **Take it out and:** one tab disappears and the briefing loses a line. It is the cleanest piece.

## Writers

They fetch nothing. They read across the record and write prose.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 18h18"/><path d="M7 18a5 5 0 0 1 10 0"/><path d="M12 6v3M5.6 9.6l2 2M18.4 9.6l-2 2"/></svg>Briefing

- **Does:** gathers the day at 06:20 and has a stronger model write a short numbered briefing for Home. The day means the top papers and news, priority mail, today's and tomorrow's events, market moves and open requests.
- **Runs:** 06:20 every day, after the digest.
- **Model step:** Sonnet, about 140 words, capped at $0.25 a run. It reads the day as data.
- **Writes:** `briefings`.
- **Reads from the record:** `items`, `scores`, `mail`, `events`, `feedback`, `inbox`, `jobs`.
- **You see:** the first thing on the Agent card. Dev keeps every briefing under History.
- **Size and cost:** 377 lines without the owl. $0.05 in three runs.
- **Take it out and:** the Agent card opens empty. It also imports four other pieces, which is the most of any.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 3v18"/><path d="M12.5 8h4M12.5 12h4"/></svg>Diary

- **Does:** writes one short entry about the house's day at 23:30, from the database, the git log and the team's handoffs. On Sundays it looks back over the week.
- **Runs:** 23:30 every day.
- **Model step:** Sonnet, about 150 words, capped at $0.10 a run.
- **Writes:** a file, `wiki/diary/<day>.md`. No table.
- **Reads from the record:** `briefings`, the chat, `feedback`, `items`, `mail`, `notes`, `scores`.
- **You see:** Diary under Dev.
- **Size and cost:** 307 lines, 89 of tests. $0.09 in nine runs.
- **Take it out and:** nothing else notices.

## The resident

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9c0-3 2.5-5 7-5s7 2 7 5v6a7 7 0 0 1-14 0z"/><circle cx="9" cy="11" r="2.2"/><circle cx="15" cy="11" r="2.2"/><path d="m11 15 1 1.5 1-1.5"/></svg>The owl

The owl is the Agent chat on Home. It is the one part of the house you talk to, and the only one that holds tools.

- **Does:** answers your questions from the day's material and the archive, keeps notes, changes the look of the app, and drafts build requests and calendar changes for you to confirm.
- **Runs:** when you write. At most 30 turns and $0.30 a day.
- **Model step:** Sonnet with nine tools.
- **Four tools that only look:** search the archive, read a role's memory, read the build status, list your events.
- **Three that act at once:** save a note in your own words, change the look on your device, change its own welcome line.
- **Two that only draft:** a build request and a calendar change. Nothing is filed or written until you tap the button.
- **Writes:** `briefing_chat`, `notes`, and after your tap `inbox` and your Google calendar.
- **Size and cost:** 569 lines in one file, inside the briefing's folder. $0.33 for 17 answers, more than all the scheduled pieces together.
- **The wall here:** what it reads from the archive arrives marked as data. Anything that leaves the house or reaches the builder waits for your tap.

## Surfaces

No clock and no model. They show files and take your answers.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 11h8M8 15h5"/><circle cx="12" cy="5" r="1.6"/></svg>Board and Ideas

- **Does:** shows two files the agents keep as two cards on Home. The Board holds what needs you. Ideas holds suggestions that want a yes or a no.
- **Record:** `wiki/board.yaml` and `wiki/suggestions.yaml`. Your replies are written back into them.
- **What a tap does:** a reply on a Board item reaches the session of the role that posted it. A Yes on an idea files a build request.
- **Size:** 192 lines, 59 of tests.
- **Take it out and:** Home and the owl each need a small edit.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6c-2-1.5-5-2-8-1.5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5v-13c-3-.5-6 0-8 1.5z"/><path d="M12 6v13"/></svg>Wiki and Dev

- **Does:** turns the files under `wiki/` and the team's memory under `agent/team/` into two sections. Wiki holds your own documents, which today means Recipes. Dev holds the house's writing: Blog, Notes, Diary, History, Team and Feedback.
- **Record:** the files themselves, versioned with the code. It reads `briefings` for History.
- **Size:** 369 lines, 175 of tests.
- **Take it out and:** the bottom bar breaks, because the core asks this piece for its two buttons.

### <svg class="fp-i" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16"/><circle cx="12" cy="12" r=".9"/></svg>Games

- **Does:** Minesweeper, as one static page.
- **Record:** nothing read, nothing written.
- **Size:** 56 lines, 96 of tests.
- **Take it out and:** nothing else notices.

## The house underneath

This is not furniture. It is what every piece stands on, about 4,000 lines of Python and 2,200 of app shell.

- **The record.** One SQLite file with 22 tables, defined in one schema file in `core/db`.
- **The Reader.** The wall. Fetched text goes in as data, the model has no tools, its answer is checked, and its cost is written to `runs`. In `core/llm`.
- **The archive unit.** Cleans items, removes duplicates and remembers how far each source was read. In `core/items.py`.
- **Site and app.** Builds the private and public sites and the phone app in seven looks. In `core/web`.
- **Private API.** 46 routes for your taps. It trusts only your Tailscale login.
- **Construction.** The inbox, the rounds, the builder in its side copy, Deploy and Undo. In `core/construction.py` and `core/jobs`.
- **Messages.** Push to your phone, and your Board replies to the role sessions. In `core/notify`.
- **Doors and resident.** Planned, and still empty folders.

## What it has cost to run

| What | Spent since November 9 |
|---|---|
| The six scheduled pieces together | $0.20 |
| The owl, 17 answers | $0.33 |
| Two construction rounds, at list price | $12.70 |

Building has cost more than twenty times what running has. The rounds are paid through the Claude Code login, not the API key.

## Where the pieces are not standard yet

A standard brick plugs in at one place. Ours follow one pattern but are wired in by hand.

1. **A piece is attached in about seven places.** Its folder, the schema file, the API file, the list of page builders, the tab row in `base.html`, a timer under `ops/`, and for the owl's tools the chat file.
2. **The core knows its furniture by name.** It imports pieces directly in 29 lines, 27 of them in the API file. A house should not need to know what stands in it.
3. **No piece owns its tables on paper.** All 22 are defined in one core file.
4. **Pieces reach into each other.** The briefing imports four pieces, the Work page imports the mailbox, the diary borrows the briefing's writer, and the mailbox writes into the digest's tables.
5. **Home belongs to the digest.** The site does not build until the digest has scored a day. Someone who wanted only mail and a calendar could not start.
6. **The owl lives in the briefing's folder.** Its nine tools sit in one file, so a new tool for any piece edits that file.
7. **The manifest is thin.** `app.yaml` names the piece, its clock, its pages and its budget. It says nothing about sources, keys, tables, routes or tools, so nothing can check them.

## Bought or built

The house already stands on established libraries for the generic parts: the web server, the page templates, feed parsing, validation, push, and the model client. Eleven in all. What we wrote ourselves is the pieces, and a few small parts inside them.

| Part | Today | Advice |
|---|---|---|
| Calendar recurrence rules | 157 lines of our own | use the usual library |
| iCalendar reader, CalDAV client | 270 lines of our own | keep for now, replace if they misread something |
| Mail HTML to text | 97 lines of our own | keep |
| Market indicators | 149 lines of our own | keep |
| Each whole piece | 300 to 1,500 lines of our own | keep |
| A platform under the house | none | keep it that way |

The calendar shows why the first row matters. Our recurrence code is right for all six repeating events on your calendars today, which are plain weekly ones. But Exchange writes "the third Sunday of every month" with a rule part our code ignores, and such a meeting would show on every Sunday. A [Microsoft specification](https://learn.microsoft.com/en-us/openspecs/exchange_server_protocols/ms-oxcical/47624472-cffc-4d8d-b1c8-ca55e1b404b6) gives exactly that form. The usual Python library for these rules, dateutil, has handled it for well over a decade.

The rule I would follow has three levels.

- **A standard or a protocol inside a piece:** use the established library. Being right over years is the hard part there, and thousands of users have already found the bugs.
- **A whole piece:** keep ours. Ready-made ones are either scripts that only send an email, or platforms with their own database, their own screen and an agent that reads your mail while holding tools. Neither writes into your record or keeps the wall. And ours are small.
- **A platform as the base:** no. n8n and Huginn are built from scheduled pieces much like ours, and Home Assistant shows how good a manifest per piece can be. They are worth copying ideas from, and not worth moving into.

Every library is also someone else's code running beside your mail and your keys. So the list stays short, pinned, and made of long-established names.

## What would make them standard

Three steps, in this order.

1. **Finish the manifest.** Each `app.yaml` declares everything on the seven faces: sources, keys, tables it owns and tables it reads, its model step, pages, routes and tools. A test fails when the code touches a table the manifest does not name. This page is then generated from the manifests. Nothing changes in how the house behaves.
2. **Let each piece bring its own parts.** Its tables, its routes, its tab, its page builder and its tools for the owl move into its folder, and the core finds pieces without naming any.
3. **Move Home into the house.** Each piece contributes a card, and the site builds with no furniture at all.

After the third step, a copy for someone else is the core, one piece and the setup interview.

*On November 12 the first step and the calendar fix went on the Ideas card.*
