# Plan: a forkable house (template track), 2026-11-10

Owner decisions (2026-11-10): project name stays open, "Zelong’s agent" is now config (`settings.yaml owner:`);
license MIT, added at publication; **not publishing yet**: more ideas and agent-interactive feedback first;
one-shot `/setup` by Claude Code is the onboarding; many doors (web app, Claude during development, later
Slack/Telegram/others), Tailscale is only the easy way to reach the web app, not the identity of the project.

2026-11-25: the owner is thinking of publishing a test version now, before it is complete, on GitHub and their
website, to get feedback. The architect's advice: keep this repo private as the backup; publish from an export
(code, example files, nothing personal) with a privacy check that fails on the owner's name, email, tailnet host,
taste file, notes or team memory, one fresh commit per release; a lab-mate runs the dry mode first; screenshots
for the website, a demo from made-up data later; public issues are outside text and reach the inbox only through the owner.

2026-12-04, the owner's message for readers: "share my agent with their agents to build/exchange ideas". So the public
repo is built first for coding agents: a reader points their own agent at it to fork the house, lift one piece or trade
an idea back. What that asks of the export:
- README in two parts: a short pitch for people, then a section addressed to their coding agent, with prompts to paste,
  such as "read the constitution and the module standard, then build me a piece for X" or "compare this house with mine
  and propose one idea each way".
- `AGENTS.md` beside CLAUDE.md, so agents other than Claude Code find the same entry points.
- Pieces as the unit of exchange: each `apps/<piece>/` with its module file stands alone, since removable in a day also
  means portable in a day. The furniture check and Dev, Furniture ship, so a fork's agent can check its own pieces.
- The rails ship with it: the hard rules, the wall, `.claude/settings.json`. A fork inherits them.
- Ideas coming back are outside text: issues, pull requests and other agents' notes reach the house as data through a
  door, and the owner decides, the same as any feed.
- The privacy check matters more now: whatever the repo holds, other people's agents will read and may repeat.
- `agent/team/` ships with empty roles as the pattern for a team of sessions, with a write-up of how it ran here.
- Worth weighing: the Claude Code side (the /setup skill, the settings, the standard) as a plugin, installed in one step.

## Done today (3422f76)
- `owner:` section; `agent_name` / `owner_name` Jinja globals; manifest rendered; my pages, push title, triage
  prompt, user-agent de-personalised. Shell files still hardcode the name (front-end session informed).
- `make doctor` (core/doctor.py): config, secrets per furniture, key validity, last runs, spend, services, tailscale.
- `profile.example.md`, `CLAUDE.md`, `.claude/skills/setup/SKILL.md`.

## Next (in order)
1. Shell sweep by the front-end session (base.html, settings.html, manifest.json, scene, sw.js, games, wiki).
2. systemd units as templates: `ops/systemd/*.in` with `@USER@ @REPO@ @UV@`, rendered by `make install-units`
   (ask the owner first: touches ops/systemd).
3. Tier 0 proof: a fresh clone with only ANTHROPIC_API_KEY, `make setup && make run DRY=1 && make run && make serve`;
   fix whatever breaks (expected: notify.email default true → set false in the example settings).
4. `config/settings.example.yaml` (owner-free) and a `make init` that copies the four example files;
   `settings.yaml` itself becomes gitignored in the public repo.
5. Doors: keep BRIEF §9; the inbox exists; the first non-web door should be the one the owner actually uses.
6. Lab-mate test of `/setup` on a laptop (tier 0). Collect friction, fix, repeat.
7. Team memory in the worker (ask-first, `core/jobs/kinds/repo_change`): the round brief carries the tagged roles'
   charter, memory and last handoffs; a round that changed code without a handoff fails. The template ships
   `agent/team/` with empty roles.
8. Publication: fresh history (this repo's history has profile.md, email, tailnet host), GitHub template repo,
   LICENSE (MIT), README rewritten as a pitch for people, a section for their coding agents and the tier table, plus AGENTS.md, Phase 1 acceptance (3 unattended days) first.
