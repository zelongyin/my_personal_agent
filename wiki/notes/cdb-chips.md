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
- **Two vocabularies.** The owner says KATS02 for the run series on the S128 wafer, covering runs V2 to V4,
  one quadrant each (V4 is quadrant D). cdb calls the wafer `KATS01_v2` and its pieces `KATS01_v2_A` to `_D`,
  and records nothing about which run a quadrant belongs to. So searching cdb for KATS02 finds nothing, which
  once looked like missing data rather than a different name. The wafer's own note is the only place the two
  are tied together: "KATS01 v2 (KATS02 Fabrication doc), diced into quadrants".
- **Load.** About thirty requests an hour in lab hours (the project's nodes, then each one's history), 0.2 s
  apart, and the API's 429 is honoured by waiting.
- **Token.** `CDB_TOKEN` in `.env`; it expires within 90 days and a 401 shows on the page.

<details><summary>Page layout</summary>

The list puts chips with a planned or started step first ("Next: Resist spin"), then every chip by its last
step; pieces with one shared history fold into a row with a count. A chip's page shows planned steps on top,
then done steps by day, each with its fields as small chips, its notes, the other chips it was done with
(linked), and a link to the entry in cdb.

</details>
