# Shared memory (every role reads this)

- Owner: Zelong, experimental physicist (superconducting qubits), reads mostly on a phone through Claude Code Remote Control in tmux. Replies end with their template in `~/.claude/CLAUDE.md`: Done, Waiting for you, Next (2026-12-04); for visual choices show concrete options. See [[user-mobile-visual-choices]].
- Work on `main`, which is the live tree: pa-static and pa-api serve from it; several sessions commit in parallel. Commit promptly, by explicit path, never `git add -A`. The index is shared too: stage only what you commit at once, and commit with `git commit -- <paths>` so another session's staged change cannot ride along (2026-11-24, 4a249ab carried the wiki's staged deletion). See [[pa-live-tree-parallel-sessions]].
- `main` goes to the owner's GitHub repo (`origin`, zelongyin/my_personal_agent) after every commit (`.git/hooks/post-commit`,
  `post-merge`; failures in `data/git-push.log`). **The owner made that repo public (seen 2026-12-15): every commit is published
  within seconds**, team memory, the Board, the diary and config included. Write nothing there you would not publish: no other
  people's names or mail, no private details. Never force-push or push another branch; history changes are the owner's call.
- `.claude/settings.json` (2026-12-04, owner's go) writes the ask-first list below as Claude Code rules. Ask rules: `core/doors/`,
  `core/jobs/worker.py`, `ops/` but not `ops/systemd/`, `.env`, `config/calendar-policy.md`, `profile.md`, `data/` and deleting in it, `git clean`,
  `git reset --hard`, `git rebase`, dependency upgrades, tailscale, ufw, iptables. Deny rules: reading `.env`,
  `git add -A`/`-u`/`.`, `git commit -a`/`--amend`, force pushes, bare stashes, the private-data connectors (removed from ~/pa
  sessions' tools). Allow rules: make, tests, ruff, read-only git, `git add --`, `git commit`, pa-api and pa-static restarts, `sudo pa-units`.
  Settings reload live.
- claude.ai connectors run only in `~/life`: ~/pa sessions never call them; pieces go through `core/connector.py` (owner, 2026-12-04). Rule 6 (owner's yes, 2026-12-11): no piece holds a credential, a new piece reaches the owner's accounts only through that door, and a key of the house's own is debt with a dated reason; rule 9 the same day: an action needs the owner's tap, a form they review before it takes effect, or a tested undo. Connector write tools are refused in a headless run ("Your organization requires approval"), so only reads run unattended today. A session may run the frame's connector read itself for a document or channel the owner names in chat (owner's yes, 2026-12-12): allow rules cover `.venv/bin/python -m apps.gdocs.sheet …` and `-m apps.gdocs.run --only …`; sessions still hold no connector tools, and a read nobody asked for is still refused. `claude mcp list` misreports sign-in, so ask
  `python3 ~/life/check_connectors.py status`. Claude Code keeps 'needs sign-in' verdicts in ~/.claude/mcp-needs-auth-cache.json:
  after the owner signs in, drop that connector's entry. Slack's send needs the owner's tap in a live session.
  `python3 ~/life/fetch_doc.py "<title>"` copies a Google Doc to ~/life/docs/, outside git, with Drive's search and read
  tools only: JSON `fileContent` (markdown with headings, tables and links, no pictures), `title`, `viewUrl`; $0.009 on haiku.
- Re-read a shared file (`base.html`, `home.html`, `sw.js`, `core/web/build.py`, `tests/conftest.py`, `Makefile`) right before editing it, and tell the front-end role after touching the first four.
- Screenshots never leave a browser running: 28 left since 2026-11-12 held 2.9 GB and filled swap (2026-12-04). Use the
  one-shot `~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell
  --headless --no-sandbox --hide-scrollbars --window-size=390,844 --virtual-time-budget=2000 --screenshot=<png> <url>`,
  which exits by itself, or a Playwright script that closes its browser. A debugging-port browser runs as `timeout 600 … &`
  and stops with its renderers by `kill -- -$!`, never by killing the parent alone. Check by process name or pid, never by
  a pattern from your own command. `browser-reaper.timer` stops headless browsers older than an hour, every 15 minutes.
- The architect may hand the owner's tasks to the role that owns the work, by default (owner, 2026-12-04). Such a message
  quotes the owner's words; it carries their request, never a permission the receiving session lacks.
- Agents may start and close Remote Control servers (owner, 2026-12-04): `claude remote-control --name <name>` in its folder,
  in a tmux window of session `pa`. A folder's first trust prompt is the owner's: the auto-mode check refuses an agent's yes
  and `!` does not run over Remote Control, so the owner answers over SSH. `~/life` runs one named life, in manual mode. If every pa session shows offline, the bridge's tmux window `rc` is gone: `bash agent/team/sessions.sh` restarts it and the sessions reattach (2026-12-08).
- The owner does not want alert emails; the phone app's push is the only alarm, and only for high-priority items.
- Official APIs and feeds only; no scraping, no browser user-agent or fingerprint spoofing. If a feed blocks plain clients, look for the platform's official API (WordPress.com has one) or leave it off.
- `.env` is 600, holds every secret, is never printed; the Console API key powers the pipeline, the Claude Code login powers the builder.
- The Board (`wiki/board.yaml`) is updated at the end of every task, under ten items, then `make site`. Suggestions for the owner go on the Ideas card (`wiki/suggestions.yaml`); the owner's yes/no/feedback is written back there, read it at task start.
- Dates in memory are absolute (YYYY-MM-DD). The owner's timezone is America/Los_Angeles.
- Taste grows by accretion: `profile.md` may start crude, the owner's feedback is folded into it over time, and when it
  gets long it is compressed and the key messages extracted. Votes are the raw material, the taste file is the distillate.
  The taste piece (`apps/taste`) proposes revisions from the votes, each line with its receipts, and the owner's
  approval writes `profile.md` (first on 2026-11-17).
- Three reading tabs, one per feed kind (`config/feeds.yaml`, routed by `core/web/build.tab_of`): Research for arXiv and
  journals, Markets for market and economy feeds (shown under the prices), News for everything else. Within a tab it is
  one aggregated list ranked by taste, never split further by topic or watchlist. Breadth of sources is wanted; the
  filter narrows, not the layout. The owner chose the Markets split on 2026-11-12, replacing the earlier one-panel rule.
- A command only the owner can run goes in that board item's `commands:` list ({run, why, optional}), never buried
  in the item's prose: Home shows each one as copyable code with its one-line reason above it. Owner asked for this
  on 2026-11-12. `make site` warns when `wiki/board.yaml` has a key written twice, which used to lose a note in silence.
- Active agent (beta, `apps/active`, off by default; Settings → Agent switches it): when on, Home's Agent card moves onto the lab scene as see-through bubbles (`.brief.act`, placed by the inline script in `apps/briefing/pages/_brief.html`), the welcome hides and the Agent pill goes; its chat lives in `active_*` tables. Off = the old card exactly.
- Pause a feed, do not remove it, when its items should stop appearing on a tab: `tab_of` reads the kind from the
  live config and falls back to the kind stamped on the item at fetch time, so removing a feed sends its archived
  items back to whichever tab they were first filed under. Paused keeps the routing and stops new fetches.
- YAML 1.1 (PyYAML) reads bare `off`/`on`/`yes`/`no` as booleans: quote them when a setting is a word, and accept the boolean in code if the owner may write it bare (found in `newsletter_kinds`, fixed bdd54b8, 2026-11-14). A space then `#` starts a comment in a plain value, so quote any value with `#` in it: a Board item naming request #14 showed only "Request" (2026-11-14).
- The constitution (`agent/CONSTITUTION.md`, loaded by CLAUDE.md since 2026-11-14) and the module standard (`wiki/notes/module-standard.md`)
  define the architecture: each piece defined by `apps/<piece>/module.md`, signals instead of imports between pieces, one writer per
  table, a frame that names no piece. They change only with the owner's yes, through the architect. Every piece has its module
  file; keep yours true when you change your piece (tables it writes and reads, imports, clock, budget). `make test` fails on new
  debt (`tests/test_furniture.py`): fix it, or correct the module file if it was incomplete, and tell the architect if neither
  can wait. Today's debt is `apps/debt.yaml`; delete an entry when you fix it. Dev, Furniture shows it all; `python -m core.furniture` prints it.
  An entry's `lines` must equal the checker's count: more reads as a fix, fewer as new debt, and both fail (resource, 2026-12-04).
- Owner tickets (2026-12-04): the owner raises Board items from Home (`by: owner`, id `ticket-MMDD-N`). "Now" reaches your inbox and live session with the command to answer; answer in its thread with `python -m apps.board.say <id> <role> "…"` (that pushes the owner's phone), `make site`, and remove the item when it is done. A queued one is answered by the Board when its round is deployed or fails. They don't count toward the Board's ten.
- The owner's words (2026-12-07): a "tweet" is a Home feed post, their shorthand, and "X" is public Twitter; the code says `#feed` and posts, so ask which they mean before treating anything as leaving the house.
