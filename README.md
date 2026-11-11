# pa — a home for a personal agent

`pa` is a plain, self-hosted **home** (files, SQLite, systemd timers, a web shell, a few doors) in which a swappable **resident** agent lives and maintains the **furniture** (mini-apps) its owner asked for. Results appear through **windows** (a phone-first PWA, private over Tailscale and read-only public via Caddy); the owner speaks through **doors** (web chatbox, Claude Remote Control, later Telegram/Slack) that all lead to one **inbox**. Furniture so far: `apps/digest/` (daily digest), `apps/markets/` (watchlist and daily closes) and `apps/games/` (Minesweeper, private). The first piece of furniture is `apps/digest/`: every morning it fetches the owner's open sources (arXiv, GitHub, RSS, Hacker News), ranks them against `profile.md` with an LLM, renders a page and pushes a notification; feedback on items improves the ranking. Design and roadmap are in [BRIEF.md](BRIEF.md); vocabulary in `agent/261109_vision_home.md`.

## Environment (verified 2026-11-09)

| | |
|---|---|
| Host | `pa-node-1`, Ubuntu 24.04.5 LTS, kernel 6.8.0-149-generic |
| Size | 2 vCPU, 3.8 GiB RAM, 2 GiB swap, 77 GB disk (71 GB free) |
| Network | public IP 137.184.92.11; Tailscale 100.114.47.71; MagicDNS `pa-node-1.tail36af8d.ts.net` |
| Timezone | America/Los_Angeles |
| Runtimes | Python 3.12.3 · uv 0.13.7 · Node 22.23.4 · Docker 29.9.3 · Tailscale 1.104.5 · Claude Code 2.1.319 · git 2.43.0 |
| Firewall | ufw: deny incoming except OpenSSH and 41641/udp. Phase P adds 80,443/tcp for Caddy (the one sanctioned exception). |
| User / repo | `zelong`, `/home/zelong/pa` |
| Prior art | `~/ref/arxiv-digest` (read-only clone of github.com/zelongyin/arxiv-digest) |

Rules: nothing listens on 0.0.0.0 except Caddy; everything else binds 127.0.0.1 and is exposed with `tailscale serve`. No new ufw ports without the owner. Secrets live only in `.env` (chmod 600, never committed).

## Moving in

On a fresh fork, open Claude Code in the repo and run `/setup`: it interviews you, writes `config/settings.yaml` (your name, the agent's name, timezone), `profile.md`, your feeds and, with your permission, `.env`, then runs the first digest. By hand: `cp profile.example.md profile.md`, edit `config/settings.yaml` → `owner:`, `cp config/.env.example .env && chmod 600 .env`, then `make setup && make doctor`.

## Common commands

```
make setup         # uv sync, create DB, diff .env against .env.example
make doctor        # what is configured, what is missing, what ran last (read-only)
make run           # digest pipeline: fetch → rank → build → notify
make run DRY=1     # no LLM calls; mocks; whole path exercised
make site          # rebuild private + public static sites only
make serve         # dev: 8080 (static) + 8081 (api) on 127.0.0.1
make test          # pytest
make report        # last 7 runs: counts, tokens, cost
make worker        # run jobs worker in foreground (dev)
make backup        # restic now
make update-check  # list upgradable deps/skills; do nothing
```
