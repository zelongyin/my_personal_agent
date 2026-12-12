# The constitution

The house's standing rules for every agent that builds it, beside the hard rules in CLAUDE.md. The architect keeps this file. It changes only with the owner's yes, and it stays one screen long, so a new rule merges with an old one or replaces it. The reasons and the details are in the module standard, `wiki/notes/module-standard.md`.

New work follows every rule, and `make test` fails when code breaks one in a new way. Code that broke one on the first day is listed in `apps/debt.yaml`, which only shrinks, and Dev, Furniture shows it. Leave that code alone unless your task is to fix it, and delete an entry when you fix it.

1. Everything above the record is defined by its pieces, their boundaries and the signals between them.
2. Each piece is defined by its module file, `apps/<piece>/module.md`, and keeps the module shape: trigger, sources, goal, record, actions and signals. Code that does what its file does not declare is a bug. A big change, such as a new piece, table, signal or way to interact, also leaves a design note in `wiki/notes/` that the module file links: short, with details folded away and a figure where it explains better than words.
3. A piece has one purpose. If its purpose sentence needs an "and" between two jobs, it is two pieces.
4. Pieces trigger each other with signals: typed rows in the record that the frame delivers at once and the receiver checks against its own rules. No piece imports another piece's code.
5. Each table has one owner, the only piece that writes it. The frame's shared tables, such as the cost ledger, are written through the frame's own functions.
6. The frame serves pages, checks who is asking, keeps the clocks and the wall, and carries signals. It has no goal prompt and names no piece. No piece holds a credential: the frame keeps one door to the owner's accounts and prefers a standard connector the owner signs into once. A key of the house's own is debt with a dated reason.
7. Any piece can be taken out in a day without breaking the others.
8. Every signal says where its content came from, and whatever is written because of it keeps that label.
9. An action in the world needs one of three things: the owner's tap before it; a form the owner reviews before it takes effect, such as a suggestion or a draft; or an undo the house has tested, where no one else relies on it first. Code checks which one holds for each action. What cannot be taken back, such as a sent message, always waits for the tap. Every action goes into a ledger with before and after.
10. A piece that breaks the standard is flagged with a dated reason and phased out in time. Phasing out never deletes the owner's data.

Adopted 2026-11-14 from the architect's draft, which the owner accepted. Rules 4, 8 and 9 follow the owner's note of the same day: pieces may trigger each other to build larger functions, and the cascade must be safeguarded so risk does not travel along it, with the exact line found by trial. Rule 2's last sentence follows the owner's request of 2026-12-04, so the agents keep the development docs. Rule 6's last two sentences have the owner's yes of 2026-12-11: they do not want a separate key kept for every application. Rule 9 was reworded with the owner's yes on 2026-12-11: the agent may act where they can review the result before it takes effect, or where it can be rolled back, with Google Docs' suggesting mode as the example.
