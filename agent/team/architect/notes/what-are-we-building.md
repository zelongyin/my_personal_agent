---
name: what-are-we-building
description: The three readings of the project (personal agent, smart database, malleable app) and how they fit as layers
type: decision
---

**Context (2026-11-11).** The owner's first concept was a meta-app: an app whose shape, style and constitution change on
demand, driven by a coding agent, as the ideal place to hold a personal agent. Over the experiment the idea oscillated
between a personal agent (Hermes-like: talk to it, it acts), a smart database (routines the owner defines, today's
shape) and a malleable app (the PWA plus construction rounds). The owner's deeper claim: a personal agent represents
the user's values, so it is structurally against platforms that hold the database and the channel; a successful one
takes over the interface between the user and the public internet and turns platforms into data retailers.

**Decision.** Treat the three as layers of one thing, with the record primary. The smart database is the foundation:
everything else derives from it. The malleable app is the view of the record, and the construction loop already makes
it change shape on request, with a cooling period (a round, a review, a deploy) instead of live mutation. The personal
agent is the hands-and-voice layer on top, added later as doors and separate residents. "Interface to the public
internet" is true today for reading (feeds, mail, markets enter through the house's door, filtered by the owner's
taste) and becomes true for acting when hands are added.

**Consequences.** Build and judge features by what they add to the record first. Keep the meta-app ambition but with
the cooling period: live self-mutation would make the record unstable and the walls unverifiable. Accept the limit
that the house controls the interface only where a platform offers an official read API or where the data is already
the owner's (email); official APIs only, no scraping, so some platforms will stay opaque.
