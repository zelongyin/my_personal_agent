# A home for a personal agent — concept note

> Status: agreed 2026-11-09. Becomes the preamble of BRIEF.md. The vocabulary here is canonical: use these words in code, directories, docs and chat.

## 1. One sentence

A **home** is a plain, self-hosted house (`~/pa`) in which a swappable **resident** agent lives, maintains the **furniture** (mini-apps such as `digest`) that its owner asked for, shows the results through **windows** (a PWA, public or private), and is spoken to through **doors** (website chatbox, Telegram, Slack, Claude Remote Control) that all lead to one **inbox**.

## 2. Why this frame, not "a digest tool" or "a chatbot"

- A digest tool is one piece of furniture. Useful, but the value compounds only if the second and third pieces cost almost nothing to add.
- A chatbot you already carry in your pocket; hosting another one is the least valuable thing a server can do.
- A **living agent** is different from both: one identity, one memory, initiative (it speaks first), and the ability to rearrange its own house on request. All four are cheap once the house is laid out right.

## 3. The vocabulary → the repo

| Word | Meaning | Where it lives |
|---|---|---|
| **home** | the house: files, SQLite, systemd timers, web shell, doors. Zero intelligence by design — it stands when the resident is asleep, replaced, or out of tokens. | `~/pa` (one git repo) |
| **resident** | the agent runtime that reads the inbox, runs jobs, edits the repo. Claude Code today; Hermes or another later. Swappable because it only ever talks to the house through the inbox, the jobs table and git. | `core/resident/` (adapter), runtime installed on host / in Docker |
| **furniture** | a mini-app the resident built or installed on request and now maintains. Declares its name, schedule, routes, prompts in `app.yaml`. Unit of "fork & tweak" later. | `apps/<name>/` — first: `apps/digest/` |
| **windows** | what the owner (and optionally the public) looks at. One web shell, two modes: private (buttons, chat, feedback) over Tailscale; public (read-only) via Caddy. | `core/web/`, output in `data/site/{private,public}/` |
| **doors** | channels. Each is an adapter that normalizes a message into the inbox and routes replies back. Adding a door is an adapter, not a feature. | `core/doors/{web,telegram,slack,...}.py` |
| **inbox** | one table of messages from the owner, whatever door they came through. The resident sees "a message from Zelong", never "a Telegram update". | `data/pa.sqlite: inbox` |
| **memory** | `profile.md` (taste), `feedback` (votes), `conversation` log, `runs`/`jobs` history. What makes Tuesday's agent know what Monday's learned. | `profile.md`, tables in `data/pa.sqlite` |
| **jobs** | anything the resident does with tools: `repo-change` (chatbox → edit the house), `explain-html`, `explain-video`. Caps on tokens, time, retries. Sandboxed in Docker when they touch fetched content. | `data/pa.sqlite: jobs`, `core/jobs/` |

## 4. What "living" means, concretely

1. **One identity, one memory** across every door. The same profile, the same conversation log, whether you typed in Telegram or the website.
2. **Initiative.** It speaks first: 06:00 digest, Sunday profile-rewrite proposal, "your render is done", "run failed, here's why". Initiative is always a scheduled or event-triggered job, never a free-running loop.
3. **Self-rearrangement.** "Add a room for GitHub releases" becomes a `repo-change` job: the resident works on a git worktree, runs tests, shows a diff and a summary; you tap Deploy or Discard. One commit per request; `/undo` is `git revert`.
4. **Accumulated state.** Feedback changes ranking; ranking changes what you see; what you see changes feedback. The house gets more yours every week.

## 5. Guardrails the frame implies

- **Event-driven, not always-on.** The resident wakes on a message, a timer, or a job and sleeps otherwise. No token-burning idle loop.
- **Grounded conversation.** Every inbox message is one of three things: a command on furniture, a question answered from `data/`, or a build request. Anything else gets a one-line "that's outside my house" and nothing more.
- **House ≠ resident.** Core pipeline (fetch → rank → render → notify) is plain Python + systemd and runs with no agent at all. The resident is forbidden from editing `core/doors/`, `core/jobs/worker`, and `ops/deploy` — the parts you'd need to fix it with.
- **Read/do wall (unchanged from BRIEF).** Readers that see fetched content have no tools. Residents with tools take instructions only from the owner's inbox. Fetched content is always `<data>`, never an instruction.
- **Two front doors, one public.** Caddy on :443 serving static public output is the only process that listens on the internet. Everything else is 127.0.0.1 behind `tailscale serve`, identity from `Tailscale-User-Login`.
- **Trust the owner, verify the owner.** Doors authenticate the owner (Tailscale identity, Telegram user-id allowlist, Slack user-id). An unauthenticated message never reaches the inbox.

## 6. What this changes in the BRIEF

- New preamble (this note, condensed).
- §3 tree → `core/` + `apps/digest/` + `ops/` + `data/`; BRIEF's `ingest/ rank/ site/` move under `apps/digest/`; `api/ jobs/ notify/` become `core/`.
- §2/§8: Caddy public static site as the single sanctioned public listener; two-mode build.
- New in core: `doors/`, `inbox` table, `conversation` table, `resident/` adapter.
- Phase 3 order: `repo-change` job first, then `explain-html`, then `explain-video`.
- Phases 1–2 are otherwise unchanged. Phone control in Phases 1–2 = Claude Code Remote Control in tmux.

## 7. Non-goals, restated for this frame

Multi-tenant homes; a general assistant; cross-home protocols (federation, `/feed.json` between homes) — the last one is a later afternoon's work *after* one home is lived in daily, and not a day before.
