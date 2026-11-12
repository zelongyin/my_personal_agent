# Front end handoffs (newest last)

## 2026-11-11 — Ideas card answers styled per look
- **Read:** agent/team/shared/memory.md, agent/team/frontend/memory.md, agent/team/frontend/charter.md (log.md had no earlier handoffs).
- **Did:** gave the Ideas card's Yes / No buttons, feedback field and yes/no verdict each look's touch (Pixel-tech pixel buttons and tags, Swiss underlined text, Contents small caps, Instrument corners, Focus soft chips); checked all seven looks at 390 px with sample ideas.
- **Why:** the back end added Ideas beside Briefing and Board; it reuses section.board, the answer controls were neutral.
- **Open:** a live market chart on the Cryo lab monitor needs a small data feed into Home's build. Earlier work this period (no handoff was written then): Cryo lab scene `0521fd1`, summary cards and newspaper `b4d24a7`, board looks `e231fcd`, agent_name in the shell `bc61aa1`.
- **Owner said:** liked the Cryo lab; asked for summary cards instead of the zoom and a more newspaper-like stand (done 2026-11-10).

## 2026-11-11 Ideas card styled per look
- Did: per-look rules for the Ideas card's answer row (`.rv` buttons and field, `.verdict` pills) in Pixel-tech, Swiss, Contents, Instrument and Focus; checked all seven looks, light and dark, at 390 px with sample ideas. sw.js is network-first, so no cache bump was needed.
- Why: the back end added the Ideas pill beside Briefing and Board and asked for the per-style touch.
- Open: the live market chart on the lab monitor still needs a small price feed into Home.
- Owner said (2026-11-10): the scene's zoom looked sketchy, so rooms now open a summary card; the newspaper stand had to read as a newspaper (print added).
- Memory check: read agent/team/shared/memory.md, frontend/charter.md, frontend/memory.md; log.md was empty. Nothing stale; the charter is right. Added four lines to memory.md (card slot styling, scene cards, owl/briefing contract, how to ask for new art).

## 2026-11-11 Board items: titles that open into details, replies, add to the agents' work
- Did: board items show a short title (`title:` in wiki/board.yaml, else derived from the sentence); tapping opens the text, note, past replies and a reply box with Reply / Add to agents' work. New apps/board/board.py (load, title_of, reply written back under `replies:`), GET/POST /api/board, board.js reads the live board from the API; CLAUDE.md board rule now asks for titles and for reading replies. Tests in apps/board and tests/test_api.py.
- Why: owner asked for a title-only board where each item can be opened, replied to and sent into the agents' work.
- Open: "agents' work" means the construction inbox (next build round), same as a Yes on an idea; say if the owner meant something else.
- Owner said (2026-11-11): each item just a title; click for details, reply with feedback, add to the agent's work routine.
- Memory check: read shared/memory.md, frontend/memory.md and log.md at the start; nothing stale.
