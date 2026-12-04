---
group: House
---
# Feedback: everything you told the house, and where each went

*November 16, 2026, kept up to date. The owner asked to see how their feedback flows: every kind in one place, by day, with a tag saying what became of each piece. This is the design of the feedback piece (`apps/feedback`), which shows it, and of the receipts its tags come from.*

<div class="fig">
<svg viewBox="0 0 640 230" role="img" aria-label="Feedback is kept by the pieces that collect it; readers leave receipts; the Feedback page reads both" style="max-width:100%;height:auto;font-family:system-ui,sans-serif">
  <text x="10" y="18" font-size="13" font-weight="700">You give it</text>
  <g font-size="10.5">
    <rect x="10" y="28" width="150" height="150" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="20" y="48">votes, notes</text><text x="20" y="66">Done marks on mail</text><text x="20" y="84">event verdicts</text>
    <text x="20" y="102">owl ratings</text><text x="20" y="120">Board replies, Idea answers</text><text x="20" y="138">build requests</text>
    <text x="20" y="156">mail rules, reminders</text><text x="20" y="172" fill="#888" font-size="9">kept by the piece that collects it</text>
  </g>
  <text x="245" y="18" font-size="13" font-weight="700">Readers use it</text>
  <g font-size="10.5">
    <rect x="240" y="28" width="170" height="150" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="250" y="48">paper scorer</text><text x="250" y="66">mail triage, event finder</text><text x="250" y="84">morning briefing</text>
    <text x="250" y="102">taste distiller, replay</text><text x="250" y="120">build rounds</text><text x="250" y="138">owl memory updates</text>
    <text x="250" y="162" fill="#b4532a" font-size="9.5">each leaves a receipt</text>
  </g>
  <text x="485" y="18" font-size="13" font-weight="700">You see it</text>
  <g font-size="10.5">
    <rect x="480" y="28" width="150" height="150" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="490" y="48">Dev, Feedback</text><text x="490" y="70" fill="#b4532a">in use now</text><text x="490" y="88">acted on</text>
    <text x="490" y="106" fill="#888">used before</text><text x="490" y="124" fill="#94500c">waiting</text><text x="490" y="142" fill="#888">nothing reads it yet</text>
    <text x="490" y="166" fill="#888" font-size="9">plus Trends: per day, per week</text>
  </g>
  <path d="M160 100 H236" stroke="#888" fill="none" marker-end="url(#a)"/><path d="M410 100 H476" stroke="#888" fill="none" marker-end="url(#a)"/>
  <text x="320" y="210" font-size="10" text-anchor="middle" fill="#666">receipts: the frame's feedback_uses ledger, written only through core/feedback_uses.used</text>
  <defs><marker id="a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L8 4 L0 8z" fill="#888"/></marker></defs>
</svg>
</div>

## What it shows
Every piece of feedback you gave in the last 30 days (or 90, or a year), newest first, one fold per day, with chips to show one kind, a Trends fold of plain counts, and a search over your own words. Each entry carries tags. The piece owns no table: each kind stays with the piece that collects it, and the feedback piece only reads, every read declared in its module file.

## Where the tags come from
A tag comes from a record, never a guess.
- **Receipts.** A piece that puts feedback into a prompt or a round calls `core/feedback_uses.used(conn, reader, kind, ids)`. The ledger keeps one row per reader and item, with first and last use, so a reader that runs every five minutes adds no rows. A receipt from the reader's latest read is "in use now"; an older one has dropped out of that reader's window. It never commits a transaction its caller has open.
- **The owl's own record** of which ratings each memory update folded in.
- **The build inbox:** a request follows its round to deployed, failed or dismissed.
- **profile.md:** a vote cited in an approved line (`<!-- votes: 12, 15 -->`, written by the taste distiller) reads "In profile.md".

<details><summary>Adding a new reader of feedback</summary>

Call `used` with your own words for the reader ("mail triage") right where the feedback goes into the prompt, with the ids actually sent, and add `feedback_uses` to your module file's `frame:` list. The page picks the reader up by itself.
</details>

## Costs
None. Tags, Trends and search are plain code over the database; no model is called.
