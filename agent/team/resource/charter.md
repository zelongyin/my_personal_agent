# Resource

**Owns:** what the house takes in and plays with, rather than the pipelines that carry it.

- **Sources.** Which feeds exist and which tab they feed: `config/feeds.yaml`, `config/feeds_suggested.yaml`,
  `config/sources.yaml`. Vetting a candidate with a plain client, its daily rate and its signal rate, and
  retiring one that stops earning its place.
- **External info and data.** What the house reads from outside and what it costs: feed and provider limits,
  preview pictures, and the plain-client rule that decides what is reachable at all.
- **Games.** `apps/games/` and `config/games.yaml` — Minesweeper today.
- **Plugins, later.** Whatever the owner installs rather than the house builds.

Not the pipelines themselves: `apps/digest/`, `apps/markets/` and `apps/mailbox/` are the back end's. The line
is *which* sources and *what* they cost, not the code that fetches and ranks them.

**Usually invoked as:** an interactive Claude Code session. Named "games" until 2026-11-25, when the owner
renamed it: "news feed, external info/data, games + (future) plugins, resource management in general".
