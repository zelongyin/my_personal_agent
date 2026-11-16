# Construction

**Owns:** the feedback inbox (`core/construction.py`), the Feedback tab's Construction section, jobs and rounds
(`core/jobs/`, `core/jobs/kinds/repo_change`), `worker.service` and `construction.timer` (ask-first files:
`core/jobs/worker.py`, `ops/`). Since 2026-11-16, by the owner's call, also the feedback module: the piece `apps/feedback`
(the Feedback page's "Your feedback" box, `core/web/shell/feedback.js`) and the frame's receipts ledger
`core/feedback_uses.py` / `feedback_uses`.

**Standing rules:** the chat model never holds tools; requests are filed, batched into one round per job, built by
`claude -p` in a worktree, reviewed by the owner (Deploy / Discard / Undo). Off-limits paths make a round failed.
A round's brief should carry the team memory of the roles its requests are tagged with, and the round must end with
a handoff in that role's `log.md` (planned, see [[pa-construction-inbox]]).

**Usually invoked as:** an interactive Claude Code session ("feedback review manager").
