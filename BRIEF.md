# BRIEF.md — `pa`: a home for a personal agent

> **Reader:** the coding agent running on `pa-node-1` (Claude Code today; any resident later). This file sits at the repo root. Read all of it, then start at §14.
> **Owner:** Zelong — single user, researcher. Success = "every morning I *want* to open it, and within 5 minutes I've seen something useful to me."
> **Supersedes:** `agent/261108_PA_context_01.md` (v1, Chinese). Vision and vocabulary: `agent/261109_vision_home.md`.

---

## 0. Read me first: the frame

This repo is a **home** for a personal agent. A home is a plain, self-hosted house — files, SQLite, systemd timers, a web shell, a few doors — with zero intelligence of its own. A swappable **resident** (the agent runtime) lives in it and maintains the **furniture** (mini-apps) the owner asked for. Results are shown through **windows** (a PWA, private and public). The owner speaks through **doors** (website chatbox, Claude Remote Control, later Telegram/Slack) that all lead to one **inbox**. **Memory** (profile, feedback, conversation, run history) is what makes Tuesday's agent know what Monday's learned.

Use these words in code, directories, docs and commit messages:

| Word | Means | Lives in |
|---|---|---|
| home | the house; stands when the resident is asleep, replaced or out of tokens | `~/pa` (this repo) |
| resident | agent runtime that reads the inbox, runs jobs, edits the repo | `core/resident/` adapter; runtime on host / in Docker |
| furniture | a mini-app with `app.yaml` (name, schedule, routes, prompts) | `apps/<name>/`; first is `apps/digest/` |
| windows | web shell, two modes: private (interactive, Tailscale) / public (read-only, Caddy) | `core/web/`, output `data/site/{private,public}/` |
| doors | channel adapters; normalize messages into the inbox, route replies back | `core/doors/` |
| inbox | one table of owner messages, whatever door they came through | `data/pa.sqlite: inbox` |
| memory | `profile.md`, `feedback`, `conversation`, `runs`, `jobs` | `profile.md` + tables |
| jobs | anything the resident does *with tools*; capped and sandboxed | `data/pa.sqlite: jobs`, `core/jobs/` |

The first piece of furniture is **digest**: a daily ranked feed of open sources. Most of this document is about building it, because a home with no furniture is an empty room. But build it *as furniture*: anything that a second app would also need goes in `core/`, not `apps/digest/`.

**Prior art you must read first.** The owner already built and ran a working arXiv digest: fetch new arXiv papers daily → LLM ranking → email push. It is at <https://github.com/zelongyin/arxiv-digest>. It proved the idea and the owner knows its output is useful, so **port, don't reinvent**: clone it read-only to `~/ref/arxiv-digest` (outside this repo), study the fetch logic, the ranking prompt and whatever taste signals it encodes, and carry them into `apps/digest/sources/arxiv.py`, `apps/digest/prompts/` and the first draft of `profile.md`. Where its behaviour and this BRIEF disagree (e.g. email vs PWA, no feedback loop), this BRIEF wins; where this BRIEF is silent, prefer what already worked.

---

## 1. Goals and non-goals

**Goals, in priority order**
1. Every day at 06:00 (America/Los_Angeles) fetch the owner's configured open sources (arXiv, GitHub, RSS, HN; later email newsletters, HF daily papers), rank them against the owner's taste with an LLM, render a phone-friendly page, push a notification.
2. The owner marks items useful / not useful (+ optional one-liner); ranking improves from that.
3. On request, produce "second-order" artifacts for chosen items: interactive HTML explainers, 3Blue1Brown-style Manim videos.
4. The owner can change the home by talking to it — from the phone — and everything interactive is reachable only by the owner.
5. A read-only public view of the digest (and demos) at the owner's domain.

**Non-goals (now)**
- Multi-user / multi-tenant, accounts, public write access.
- Scraping closed platforms (WeChat, Zhihu, Xiaohongshu, Douyin, X).
- General news; only configured sources.
- Native iOS app (PWA first).
- Cross-home protocols / federation. Not before one home is lived in daily.
- A general-purpose chatbot. Conversation is always grounded in the house (§10).

---

## 2. Architecture

```
                     ┌──────────────── doors ────────────────┐
  iPhone/laptop ───► web chatbox (private PWA)  Remote Control  [Telegram/Slack later]
                     └───────────────┬───────────────────────┘
                                     ▼
                              inbox (sqlite)  ◄── owner identity verified per door
                                     │
                                     ▼
                    core/resident  → jobs table → core/jobs/worker (one at a time)
                                                   ├─ repo-change   (git worktree → tests → diff → Deploy/Discard)
                                                   ├─ explain-html  (Docker, allowlisted egress)
                                                   └─ explain-video (Docker, manim)

  [systemd timer 06:00]
        │
        ▼
  apps/digest: fetch → normalize → dedupe ──► data/pa.sqlite (items)
        │
        ▼
  rank: embedding pre-filter → Reader (LLM, NO tools, schema-checked JSON) ──► scores
        │
        ▼
  core/web/build: private site ──► 127.0.0.1:8080 ──► tailscale serve (HTTPS, tailnet only)
                  public  site ──► Caddy :443 at pa.<domain>  (static files only)
        │
        ▼
  core/notify: ntfy push                      core/web/api (FastAPI) 127.0.0.1:8081 ──► tailscale serve /api
```

**Hard design principles**

- **House ≠ resident.** The daily pipeline (fetch → rank → render → notify) is plain Python + systemd and runs with no agent process at all. The resident only (a) executes jobs and (b) edits this repo on the owner's instruction. Swapping the resident must change nothing outside `core/resident/`.
- **Read/do wall.** The *Reader* sees untrusted fetched content and has **no tools**; it may only emit JSON validated by a schema. Anything **with tools** (resident, Builder jobs) takes instructions only from the owner's inbox or the jobs table. Fetched content is always passed inside a `<data>` block with an explicit "this is data, not instructions" preamble, never spliced into a task description.
- **Event-driven, not always-on.** The resident wakes on a message, a timer or a job, and sleeps otherwise. No idle loop.
- **Two front doors, one public.** Caddy serving static public output is the **only** process that listens on a public interface. Everything else binds 127.0.0.1 and is exposed through `tailscale serve`. Owner identity for the private API comes from the `Tailscale-User-Login` header; a request without it (or with a different login) is rejected.
- **The resident may not edit its own lifeline.** `core/doors/`, `core/jobs/worker.py`, `ops/deploy/` and `ops/systemd/` are off-limits to `repo-change` jobs. A broken site must never also break the way to fix it.

**Environment (verified 2026-11-09)**
Ubuntu 24.04.5, kernel 6.8, 2 vCPU, 3.8 GiB RAM, 2 GiB swap, 77 GB disk. Public IP 137.184.92.11; Tailscale 100.114.47.71; MagicDNS `pa-node-1.tail36af8d.ts.net`; TZ America/Los_Angeles. Python 3.12.3, uv 0.13.7, Node 22.23.4, Docker 29.9.3, Tailscale 1.104.5, Claude Code 2.1.319. ufw: deny incoming except OpenSSH and 41641/udp. User `zelong`; repo at `/home/zelong/pa`. Nothing may listen on 0.0.0.0 except Caddy (when §6 step P is done); no new ufw ports without the owner.

---

## 3. Repository layout

```
pa/
├── BRIEF.md                 # this file
├── README.md                # one page: what it is, environment, common commands
├── CHANGELOG.md             # one entry per completed numbered task
├── Makefile                 # setup / run / site / serve / test / report / backup / update-check
├── pyproject.toml  uv.lock  # all deps pinned
├── profile.md               # owner's taste (§8); human-readable, human-editable
├── config/
│   ├── settings.yaml        # tz, models, budgets, paths, ntfy topic, public/private toggles (no secrets)
│   └── .env.example         # names of required env vars; real .env is chmod 600, never committed
├── core/
│   ├── db/                  # schema.sql, migrations, thin query helpers
│   ├── config.py            # loads settings.yaml + .env; the only place that reads env
│   ├── auth.py              # owner identity from Tailscale header (and per-door allowlists)
│   ├── scheduler/           # reads every apps/*/app.yaml, emits systemd timer units into ops/systemd/
│   ├── notify/              # ntfy
│   ├── doors/               # web.py (chatbox API), remote_control.md (how-to), telegram.py (later)
│   ├── inbox.py             # append/read messages; conversation log
│   ├── resident/            # adapter: turns inbox messages into jobs; claude_code.py today
│   ├── jobs/
│   │   ├── worker.py        # polls jobs, runs one at a time, enforces caps, writes cost
│   │   ├── kinds/
│   │   │   ├── repo_change/ # worktree → claude -p → make test → diff+summary → await Deploy
│   │   │   ├── explain_html/   # components/, templates/, prompts/
│   │   │   └── explain_video/  # storyboard → manim → tts → ffmpeg
│   │   └── Dockerfile       # Builder image: python, manim, texlive-small, ffmpeg, node, claude
│   ├── llm/                 # Anthropic client wrappers: batch, caching, cost accounting, schema validation
│   └── web/
│       ├── api.py           # FastAPI 127.0.0.1:8081: /feedback /jobs /inbox /deploy /health
│       ├── build.py         # renders private & public sites from DB + app page templates
│       ├── shell/           # base templates, PWA manifest, sw.js, CSS; NO external CDN
│       └── public/          # (gitignored) data/site symlink target for Caddy / http.server
├── apps/
│   └── digest/
│       ├── app.yaml         # name, schedule "06:00", pages, prompts, budgets
│       ├── sources/         # one fetcher per source type → Item
│       ├── rank/            # embed.py, score.py (Reader)
│       ├── prompts/         # versioned prompt files; nothing hard-coded in .py
│       ├── pages/           # Jinja templates for this app's views (private + public variants)
│       └── tests/
├── ops/
│   ├── systemd/             # generated + hand-written units: api, worker, digest.timer, backup.timer, profile-weekly.timer
│   ├── caddy/Caddyfile      # public static site (step P)
│   ├── deploy/              # deploy.sh (fast-forward + restart), undo.sh (git revert + restart)
│   ├── backup.sh            # restic → S3-compatible
│   └── tailscale-serve.md   # record of the serve config
├── data/                    # .gitignored: pa.sqlite, embeddings cache, site/, job workdirs
├── skills-lock.md           # installed skills: source + commit
└── tests/                   # cross-cutting tests; fetchers use recorded fixtures; LLM is mocked
```

Rule of placement: if `apps/<other>/` would need it too, it goes in `core/`. If only digest needs it, `apps/digest/`.

---

## 4. Data model (SQLite, `core/db/schema.sql`, migration-managed)

| Table | Key fields | Notes |
|---|---|---|
| items | id, app, source, external_id, url, title, abstract, authors, published_at, fetched_at, content_hash | unique (app, source, external_id) |
| embeddings | item_id, model, vector BLOB | pre-filter |
| scores | item_id, run_id, score 0–10, reason, tags JSON, model, prompt_version | one row per run |
| feedback | id, item_id, verdict (+1/−1/skip), note, created_at | owner's votes |
| runs | id, app, started_at, finished_at, status, n_items, tokens_in, tokens_out, cost_usd, error | per pipeline run |
| jobs | id, kind, app, item_id?, payload JSON, status (queued/running/awaiting_approval/done/failed/discarded), budget_tokens, budget_seconds, attempts, output_path, cost_usd, error, created_at | resident's work |
| inbox | id, door, door_user_id, text, attachments JSON, created_at, handled_at, job_id? | every owner message |
| conversation | id, inbox_id?, role (owner/resident/system), text, created_at | the dialogue, across doors |
| profile_versions | id, content, created_at, approved | profile.md history; auto-rewrites need owner approval |
| apps | name, enabled, schedule, last_run_id | registry built from app.yaml files |

---

## 5. `app.yaml` (furniture contract)

Minimal, by convention, not a framework:

```yaml
name: digest
title: Daily digest
schedule: "06:00"            # local time; scheduler emits a systemd timer
entry: apps.digest.run:main  # python callable for the scheduled run
pages:
  - route: /                 # private view
    template: pages/index.html
  - route: /                 # public view (read-only variant)
    template: pages/index_public.html
    public: true
prompts_dir: prompts/
budgets:
  run_cost_cap_usd: 0.5
```

---

## 6. Phases and acceptance

### Phase 1 — See (week 1)
1. `config/sources.yaml` + ≥4 fetchers: arXiv (API or `rss.arxiv.org`), GitHub (search API + `releases.atom`), RSS/OPML (feedparser), Hacker News (official API). IMAP in Phase 2.
2. Dedupe (content_hash + external_id); incremental fetch (watermarks).
3. Pre-filter: local multilingual embedding (`multilingual-e5-small` class by default; configurable to bge-m3 or Voyage/OpenAI). Cold start: query vector = embedding of `profile.md`; keep top-150.
4. Reader: `claude-haiku-5-5` via Message Batches API; prompt prefix (rules + profile.md + few-shot) under `cache_control`; ≤100K tokens per prompt. Output `{score, reason ≤20 words, tags}`, pydantic-validated; invalid output dropped and counted.
5. Private PWA: phone-first; grouped by score; expandable abstracts; useful / not-useful + optional note; "Make explainer" button; dark mode; manifest + service worker caching today's data; **no external CDN**.
6. `core/web/api.py`: `POST /feedback`, `POST /jobs`, `POST /inbox`, `GET /health`; every request checked by `core/auth.py`.
7. `tailscale serve`: `/` → 127.0.0.1:8080 (private static), `/api` → 8081. Record in `ops/tailscale-serve.md`.
8. systemd: `digest.timer` 06:00 with `TimeoutStartSec`; failure → ntfy with the error.
9. ntfy: on success, "N items today; top 3 titles".
10. `make report`: last 7 runs — counts, tokens, cost.

**Accept:** 3 consecutive unattended successful days; each run < `daily_cost_cap_usd` (default 0.5); PWA added to the iPhone home screen opens yesterday's page offline; `pytest` green.

### Phase 2 — Learn (week 2)
1. Reader prompt includes the last 30 ± feedback items (title + first 300 chars + owner note) as few-shot, balanced.
2. Pre-filter = weighted max-similarity-to-liked-set + similarity-to-profile; weights in settings.yaml.
3. `profile-weekly.timer` (Sun 20:00): a job reads the week's feedback, writes a proposed `profile.md` into `profile_versions` (approved=0), ntfy. Owner taps **Adopt** on the private page to replace `profile.md`.
4. "Why this?" on each item (reason + matched tags).
5. IMAP fetcher: dedicated mailbox; one newsletter = one item; HTML → text. **Private-only** content (never in the public build).
6. Optional: Semantic Scholar recommendations seeded by liked arXiv ids.

**Accept:** useful ratio flat or rising for a week; one full profile rewrite cycle (propose → adopt) completed.

### Phase P — Public window (any time after Phase 1 has content; ~20 min)
1. `core/web/build.py` emits `data/site/public/` from the `public: true` pages: titles, links, short abstracts, scores, explain/ outputs. **Never** profile.md, feedback, IMAP bodies, or anything under `.env`.
2. Caddy from the official apt repo, `ops/caddy/Caddyfile`: `pa.<domain> { root * /home/zelong/pa/data/site/public; file_server; encode zstd gzip }`. Auto-TLS.
3. `ufw allow 80,443/tcp` — the one sanctioned exception; recorded in README.
4. DNS A/AAAA `pa.<domain>` → Droplet (already prepared).

**Accept:** public URL shows today's digest from any network; private URL still tailnet-only; `curl -I https://pa.<domain>/api/health` is 404.

### Phase 3 — Do (weeks 3–4)
1. `core/jobs/worker.py` as `worker.service`: polls queued jobs, one at a time, three hard caps per job (tokens, seconds, attempts), writes `cost_usd`, marks failed + ntfy on cap.
2. **`repo-change` first.** Inbox message → job → `git worktree add` on a branch → `claude -p "<owner message>"` with `--max-turns` from settings, cwd = worktree, repo-wide `CLAUDE.md` forbidding `core/doors/`, `core/jobs/worker.py`, `ops/deploy/`, `ops/systemd/` → `make test` → diff + ≤10-line summary → status `awaiting_approval` → private page shows **Deploy / Discard** → `ops/deploy/deploy.sh` fast-forwards main, restarts affected units, one commit per job (conventional commit). `ops/deploy/undo.sh` = `git revert` + restart. Later: an allowlist of low-risk change types that auto-deploy when tests pass.
3. Builder container (`core/jobs/Dockerfile`): official Claude Code CLI, non-interactive `claude -p`, JSON output for usage; auto-approve permissions **only inside the container**; each job has its own workdir (no session-resume prompts); mounts only the job workdir and `data/site/*/explain/<item_id>/`; never `~/.ssh`, `~/.claude`, `.env`. Egress allowlist §10.
4. `explain-html`: prefer `kinds/explain_html/components/` (sliders, stepped diagrams, formula highlights, comparison tables). Builder emits "data + component declarations JSON"; template renders it. Custom JS only when components don't suffice.
5. `explain-video`: installed 3b1b/manim skill; storyboard JSON → Manim code → `manim -ql` draft → retry with error ≤3 → `-qh` → TTS (edge-tts default) → ffmpeg → explain dir. Optional SSH offload of rendering.
6. Queued jobs show progress on the private page; done → ntfy.

**Accept:** chatbox request → Deploy button in ≤10 min for a small change; click → watchable video ≤30 min; each job < `job_cost_cap_usd` (default 3); a failed job never affects the next morning's digest.

### Phase 4 — Maintain (ongoing)
1. `backup.timer` daily: restic of `data/`, `profile.md`, `data/site/*/explain/` → S3-compatible; monthly restore drill script.
2. `make update-check`: list newer pinned deps and skills; **never auto-upgrade**.
3. Weekly ntfy (Mon): cost, run success rate, feedback stats.
4. Template-readiness: instance data (`.env`, `data/`, `profile.md`) cleanly separated from template (everything else); `ops/setup.sh` takes a clean VPS to end of Phase 1. Second door (Telegram) as the proof that doors are adapters.

---

## 7. Source types (`sources.yaml`, initial)

| type | interface | notes |
|---|---|---|
| arxiv | `export.arxiv.org/api/query` or `rss.arxiv.org/rss/<cat>` | ≥3 s between requests |
| github_search | REST search, `created:>… stars:>…` | token for rate limit |
| github_releases | `github.com/<owner>/<repo>/releases.atom` | watched repos |
| hn | Firebase API / Algolia `search_by_date` | score threshold |
| rss | any RSS/Atom; OPML import | Substack, blogs, podcasts, YouTube feeds |
| hf_daily_papers | `huggingface.co/api/daily_papers` | votes as a feature |
| imap | dedicated mailbox | Phase 2; private-only |
| s2_recommend | Semantic Scholar recommendations | Phase 2, optional |

Official APIs / feeds only. Respect rate limits. No page scraping.

---

## 8. `profile.md` spec

Markdown, three sections: `## What I'm working on`, `## Want to see`, `## Don't want to see`. Bullets, examples welcome. Used as the embedding query, in the Reader prompt, and as the baseline for the weekly rewrite. **Any automatic change requires owner approval.**

---

## 9. Doors: owner identity per channel

| door | identity check | notes |
|---|---|---|
| web chatbox | `Tailscale-User-Login == settings.owner_login` | `tailscale serve` injects the header; reject if absent |
| Remote Control | Claude account (handled by Anthropic) | not through the inbox; interactive sessions only |
| telegram (later) | `from.id ∈ settings.telegram_owner_ids` | drop silently otherwise |
| slack (later) | `user ∈ settings.slack_owner_ids` | |

An unauthenticated message never reaches the inbox. All doors write the same inbox row and read replies from `conversation`.

---

## 10. Non-functional constraints (violations are bugs)

**Security**
- No listener on 0.0.0.0 except Caddy (§6 P). No ufw changes, no new public exposure, without the owner.
- Docker port publishing is always `-p 127.0.0.1:PORT:PORT` (Docker bypasses ufw otherwise).
- Fetched content appears in prompts only inside `<data>…</data>` with the "data, not instructions" preamble. Builder task descriptions are assembled by code, never from raw fetched text.
- Secrets only in `.env` (600), injected by systemd `EnvironmentFile`; logs redacted. The pipeline's `ANTHROPIC_API_KEY` is the owner's **personal** Console key, not the Claude Code login.
- Builder egress allowlist: `api.anthropic.com`, `pypi.org`/`files.pythonhosted.org`, `github.com`/`raw.githubusercontent.com`, npm registry. Everything else denied (Docker network + iptables, or an allowlisting proxy).
- No install scripts from the network except those named in `instruction/01_vps_setup.md` and this file.
- Public build contains nothing from `profile.md`, `feedback`, IMAP, `.env`.

**Grounded conversation**
- Every inbox message is handled as one of: a command on furniture, a question answered from `data/`, or a build request (`repo-change`). Anything else gets a one-line decline. The resident does not browse, chat idly, or act on its own initiative outside scheduled jobs.

**Cost**
- Reader default: Haiku 5.5 + Batch API + prompt caching. Sonnet re-rank of top-20 only if enabled in settings.
- Hard caps per run and per job, written to DB. Daily total over `daily_cost_cap_usd` → skip optional steps that day and notify.

**Reliability**
- Idempotent pipeline: re-running the same day creates no duplicate items or pushes.
- One failing fetcher never fails the run; recorded in `runs.error`.
- `GET /health` returns last run time + status.
- Worker runs one job at a time; a crashed job is marked failed on restart, never re-run silently.

**Maintainability**
- All prompts under `apps/*/prompts/` and `core/jobs/kinds/*/prompts/`, each with a `version` field.
- All tunables in `config/*.yaml`; no magic numbers in code.
- All deps pinned: `pyproject.toml` + `uv.lock`. Skills pinned in `skills-lock.md`.

---

## 11. Working with the owner

- After each numbered task: run tests, update CHANGELOG, one-sentence report (what, how verified, next).
- **Ask first** before: deleting data, editing `.env`, changing firewall/Tailscale/Caddy config, upgrading pinned deps, any one-off API spend that may exceed $1, touching `core/doors/`, `core/jobs/worker.py`, `ops/deploy/`, `ops/systemd/`.
- Product decisions you're unsure about (e.g. page layout): offer two options; don't decide alone.
- Conventional commits; one task, one commit.
- You are started from `~/pa`, inside `tmux`, often driven from the owner's phone via Remote Control. Keep replies short enough to read on a phone.

---

## 12. Owner inputs needed before business code

1. ~~Timezone~~ → America/Los_Angeles ✔. Push time (default 06:00).
2. arXiv categories; watched GitHub repos; RSS/OPML file; connect email now or Phase 2.
3. `profile.md` first draft (owner dictates, you format per §8).
4. ntfy topic (random long string); self-host ntfy or use ntfy.sh.
5. Budgets: `daily_cost_cap_usd`, `job_cost_cap_usd`.
6. Embedding: local model or API.
7. Skills installed / to install → `skills-lock.md`.
8. Domain name for the public window (DNS A record already prepared by the owner).

---

## 13. Makefile targets

```
make setup         # uv sync, create DB, diff .env against .env.example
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

---

## 14. Your first steps

1. Confirm the environment (§2) matches what you see: `python3 --version`, `uv --version`, `docker ps`, `tailscale status`, `df -h`. Write README.md with a one-paragraph description, the §2 environment block, and §13.
2. `git clone https://github.com/zelongyin/arxiv-digest ~/ref/arxiv-digest` and read it (§0 "Prior art"). Summarize in ≤10 lines what you will reuse and what you will drop, and include that in your §12 questions so the owner can correct you.
3. Ask the owner the §12 questions. **No business code until answered.**
4. Create the skeleton (§3), `core/db/schema.sql` (§4), `config/*.yaml` templates, `app.yaml` for digest (§5), `Makefile` with a passing empty `make test`. Commit: `chore: repo skeleton`.
5. Phase 1 tasks 1–3, starting from the ported arXiv fetcher; `make run DRY=1` end-to-end before any LLM call.
6. Report after each phase per §11.
