# Chips: the lab's chip database in the house

*2026-12-07 · front end · piece [apps/cdb](../../apps/cdb/module.md)*

The owner's lab mate runs **cdb**, a chip-fabrication database with an API made for agents
(`https://linqs-cdb.dev/api/v1/skill`). The owner made a token for the house (scope: their project, KESTREL)
and asked to see the content live in Lab.

```
cdb API ──(hourly, code only, read)──▶ data/cdb/snapshot.json ──(site build)──▶ Lab › Chips, chip-<id>.html
```

- **Wall.** The read is code on a timer: no model sees cdb's answers, and no model sends anything to cdb.
- **One write, the owner's own.** The "+" on every CDB page opens a form; their tap on Save posts one
  `create_edge` or `create_char` and nothing else, and `cdb_writes` records what was sent and what cdb
  answered. No model is involved: code fills the boxes from cdb's own process templates. Our token answers
  `skips_review: false`, so every entry also waits in cdb's review queue, where the owner approves it.
  The route is owner-only and is not among the public entrance's writes. Nothing else here writes.
- **Find a chip by its sticker.** The Chips page has a scan control: the camera where the browser can read a
  QR itself (not Safari), and a box for the printed number or the whole link the sticker carries, which an
  iPhone's own camera app gives you. `GET /api/cdb/sticker` asks cdb what the sticker is on and the page jumps
  to that chip here, or out to cdb when the chip is in no project we read.
- **Pinned runs.** A pin in each row's own corner, laid over space the row already leaves clear so the box
  keeps its size, moves a run to a Pinned group above everything. The pins live in the record (`cdb.pinned_chips`
  in kv), not on one device, and the page reorders itself, so nothing waits for the hourly rebuild.
- **Speaking instead of typing.** Every box in the "+" form and the sticker box carry the owl's own microphone
  (apps/briefing `listen.js`, `data-listen-for`), rather than a second recogniser: it already handles this
  phone's quirks and runs the house's second pass over what it heard. It hides itself where the browser cannot
  listen, which today means Safari.
- **Read now.** The timer runs 07:00-23:00 only, so a step recorded in the evening was not on the page until
  morning, which is how the owner's first entry looked lost. A button on Chips starts one read, the same work
  the timer does, one at a time. It is owner-only and not on the public entrance: a read spends a lab mate's
  server, so it is not something the entrance should carry.
- **A create needs a project.** cdb refuses one without: "no project selected". The entry carries the chip's
  own projects, with the read list as the fallback. This is what lost the owner's first entry, and the reason
  it took two tries to find is that `raise_for_status` was hiding cdb's explanation behind "400 Bad Request".
- **One vocabulary now.** The owner renamed the nodes on 2026-12-12 so cdb reads as they speak: the KATS01
  wafer and `KATS01_A` to `_D`, and the S128 wafer as `KATS02` with `KATS02_A` to `_D`, the runs V2 to V4.
  Before that cdb called the second wafer `KATS01_v2`, a search for KATS02 found nothing, and that once
  looked like missing data rather than a different name.
- **The other direction: a document into cdb.** The "+" form is one step the owner types. A fab log is
  dozens of them, written in prose over weeks, and typing those in again is what stops cdb being current.
  `python -m apps.cdb.propose <file>.json` sends them as **one cdb proposal**: the document's whole text
  travels with it as the `transcript`, each step carries the line it came from as its `excerpt`, and a
  person approves, edits or rejects each one in cdb's pending queue. Nothing is in cdb until they do, no one
  else sees it meanwhile, and the owner can withdraw the lot — which is why the module file calls the gate
  contained rather than a tap. The door only passes `create_edge` and `create_char`, the same two ops as the
  form, so a batch cannot reach `cleave` or `create_node`; every step goes in `cdb_writes` with the proposal
  id, so the house can say later exactly what it sent. The composing — reading prose and deciding which step
  type each line is — is a session's job, not code's: the file it writes is checked (`propose.check`) before
  anything is sent, and the run refuses outright if the token turns out to skip review.
  First use: 27 steps of KATS02 quads C and D, 2026-12-13.
- **Load.** About thirty requests an hour in lab hours (the project's nodes, then each one's history), 0.2 s
  apart, and the API's 429 is honoured by waiting.
- **Token.** `CDB_TOKEN` in `.env`; it expires within 90 days and a 401 shows on the page.

<details><summary>Page layout</summary>

The list puts chips with a planned or started step first ("Next: Resist spin"), then every chip by its last
step; pieces with one shared history fold into a row with a count. A chip's page shows planned steps on top,
then done steps by day, each with its fields as small chips, its notes, the other chips it was done with
(linked), and a link to the entry in cdb.

</details>
