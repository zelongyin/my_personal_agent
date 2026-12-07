# Chips: the lab's chip database in the house

*2026-12-07 · front end · piece [apps/cdb](../../apps/cdb/module.md)*

The owner's lab mate runs **cdb**, a chip-fabrication database with an API made for agents
(`https://linqs-cdb.dev/api/v1/skill`). The owner made a token for the house (scope: their project, KESTREL)
and asked to see the content live in Lab.

```
cdb API ──(hourly, code only, read)──▶ data/cdb/snapshot.json ──(site build)──▶ Lab › Chips, chip-<id>.html
```

- **Wall.** The read is code on a timer: no model sees cdb's answers, and no model sends anything to cdb.
- **Read only.** cdb lands agent writes unconfirmed in its review queue, but this piece sends none. A writing
  piece (the owl drafting a step for the owner's tap, sent as a cdb proposal) is the natural next step.
- **Load.** About thirty requests an hour in lab hours (the project's nodes, then each one's history), 0.2 s
  apart, and the API's 429 is honoured by waiting.
- **Token.** `CDB_TOKEN` in `.env`; it expires within 90 days and a 401 shows on the page.

<details><summary>Page layout</summary>

The list puts chips with a planned or started step first ("Next: Resist spin"), then every chip by its last
step; pieces with one shared history fold into a row with a count. A chip's page shows planned steps on top,
then done steps by day, each with its fields as small chips, its notes, the other chips it was done with
(linked), and a link to the entry in cdb.

</details>
