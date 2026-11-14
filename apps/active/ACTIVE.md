# Active agent (beta)

The owl volunteers short pieces on the owner's new data, in a see-through chat on the Home scene. The owner's brief,
the plan and the trial log are on the Dev page `wiki/notes/active-agent.md`; this file is the engineering reference.

## Pieces
- `store.py`: the switch (kv `active.enabled`), the chat (`active_messages`), what was seen (`active_seen`), topics
  raised (`active_topics`), batches of news (`active_updates`), every model call (`active_calls`).
- `sources.py`: one line per new or changed item (mail, events, starting soon, to-dos due, digest picks, big watchlist
  moves, the briefing), each with a stable key and a fingerprint of the fields that matter.
- `think.py` + `prompts/think.v1.md`: one step. Tool-less model, structured JSON output, pydantic, then the house's
  guards: word limit, a topic already raised needs `changed`, word overlap with recent pieces, refs must be on the page.
- `loop.py`: a thread in pa-api (`core/web/serve.py`). Looks when a run finished or every `clock_minutes`; steps an
  open update when due; quiet hours, daily caps, holds while the owner is writing. `PA_ACTIVE_LOOP=0` keeps it off.
- `reply.py`: the owner's messages. Acknowledgements get 👍 with no model call (unless the owl just offered more);
  anything else goes to the Agent chat's engine (`apps/briefing/chat.py`, not modified) with this chat as the
  conversation and the pieces' sources in `<pieces>`.
- UI: `apps/briefing/pages/_brief.html` (styles under `.brief.act`, the early placement script),
  `apps/briefing/static/briefing.js` (the `active` branch), `apps/board/static/board.js` (the Agent pill hides),
  Settings → Agent (beta) in `core/web/shell/settings.html`.
- `compare.py`: a dated two-model trial (`compare:` in app.yaml). Each look and each follow-up goes to both models; the
  `speaker` is shown, the other is kept as kind `shadow` / `reply_shadow` with `pair_id`. Its own budget (push at `warn_at`,
  stop at `budget_usd`), its own daily caps, and one push when the period ends. Messages with model `preview` are shown
  but never part of the owl's memory.
- Feedback and memory: `active_ratings` (append-only; the latest per message counts; the waiting ones, up to 10, go into
  each step as `<feedback>`). `active_memory` holds versioned rows: rules (≤30), skills (one live per kind of news, sent
  only when that kind is on the page) and the summary (always sent). The answering model adds or drops rules with
  `[remember: …]` / `[forget: …]` (no extra call). `distill.py`: at 15 waiting ratings one call folds them into summary,
  rules and skills (`active_distills`, `active_distill_inputs`); the newest update can be undone; ratings never change.
  House lines (role house) render as small system text (`li.note`), not bubbles. (`active_feedback` is the first,
  overwrite-on-rerate table, no longer used.)
- API: `GET /api/active`, `POST /api/active/{mode,say,refresh,file,look,feedback}`, `GET /api/active/{history,log,compare}`,
  `GET/POST /api/active/memory`, `DELETE /api/active/memory/{id}`, `POST /api/active/memory/{id}/restore`,
  `POST /api/active/memory/undo/{run}`.

## By hand
`python -m apps.active.run --show` prints what a step would see now (no model call); `--once` takes one real step
(the mode is switched on for that step only); `--dry --once` uses the mock model.

## Rolling back
Switch it off: the old card returns and nothing else changes. To remove it entirely, revert the commits; the `active_*`
tables are separate and may stay.
