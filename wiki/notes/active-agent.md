# Active agent (beta): the experiment

The owl stops waiting to be asked. When new information reaches the house it looks, and when something deserves it, it says one short thing on Home, over the lab. This page keeps the owner's brief as written, the agent's summary of the plan as built, and a log of what we learn. Switch it on or off in Settings → Agent (beta).

## The owner's brief (2026-11-14, verbatim)

> Active agent mode -
>
> I would like to test the idea of a beta version agent (can turn this on/off), which talks to the user more actively, suggest things, and increase automation.
>
> The current agent only send messages once a day about the briefing, however, the information is being gathered more frequently throughout the day, and I'd like the agent do more live updates.
>
> First, move the agent's chat box transparent and move it up so that it covers the home page scene (background visible through the transparent background). Then hide the welcome sentence, and instead, make the agent say something, once in a while. Like when there's an event from the mailbox, there could be more background context (for the user to learn) or summary of the event based on the email.
>
> The requirement is 1) this is ought to be small pieces of information & frequent, and should be based on the user's data (outside world data included). 2) it should be time sensitive so as to trace the new occurring information 3) it should not be exhaustive (in terms of context length into the LLM) to save tokens as it may be involved frequently. So in some sense this looks like random thought process of the agent into new data in the user's record. 4) it should not be repetitive, so the exact same topics generated previously should not be generated again, unless something changed materially on that topic (or with new pieces of information coming in)
>
> So this might be a test on prompt engineering and the ability to manage context & extract high value information on a recurrent schedule.
>
> Note the setting for the agent in this case is active (meaning it's not passively waiting for questions), opinionated (it's trying its best to make recommendations or state its opinions, not AI-like defensive summary), and talkative (always like to share new facts and angles).
>
> Make this mode possible to roll back without influencing the current states of the agent.
>
> Set it to trigger whenever new information comes in, after which the agent outputs a small piece, and let the agent decide if the topics are sufficiently explored. If not (like a lot of events or digest articles coming), it may decide to switch gears and do follow ups after a few minutes (or immediately), until fully explored (or capped at 5 pieces per update)
>
> Allow human to ask follow up questions and interact like the old way. More than one agent's output messages can be stacked in the chat box, but each messages are strongly recommended to be short and contain only the critical information. Example:
>
> Bad: Hi, this is a new summary from the magic owl. On Nov 32 th you have a new P-farm seminar named "how to make electrons and photons dance disco", held by professor Jon Smith. Abstract: xxxxx. To attend zoom, go to [a long link], ....
>
> Good: Hello there Jon Smith is giving a seminar next Friday. Topics is electrons and photons dancing disco stuff. I learned a bit about the research background if you'd like to know.
>
> [User will follow up and ask question]
>
> Allow the agent to STOP RESPONDING on very brief no-follow up user messages like ("ok sounds good"). Option to react with an emoji like 👍.
>
> Give the user an option to refresh (all current chat will be recorded) and blank out the chat.
>
> PS: this is an aggressive experiment and the prompt is long - save it somewhere in the dev pages so I can come back and review. You can add an agent summary for this experiment planning document and refine later on. I just wanted to keep track of my thought process.

## The plan as built (agent's summary, 2026-11-14)

**In one line.** A new piece of furniture, `apps/active`, watches the owner's data for anything new or changed, explores each batch of news a step at a time, and posts at most five short, opinionated pieces per batch into a see-through chat on the Home scene. Follow-ups go to the old chat's model, tools and drafts.

| The brief asks | How it is done |
|---|---|
| On/off, roll back without touching the agent | One switch (Settings → Agent, beta). Its own tables (`active_*`); the Agent chat's table is never written. Off brings back the old card exactly as it was. |
| Chat box transparent, over the scene | In active mode the chat card moves onto the lab: glass bubbles stacked from the bottom, the scene showing through, the input at the foot of the scene. The welcome line is hidden. |
| Small, frequent, from the owner's data | One line per new item: mail (with the triage's priority and summary), calendar events (new, moved, or starting within 75 minutes), to-dos due today, the digest's picks, big watchlist moves, the morning briefing. |
| Time-sensitive | It looks every time a run finishes (mail every 30 minutes, calendar every 15, digest, markets) and every 5 minutes on the clock. "Starting soon" ranks above everything. |
| Not exhaustive in context | A step sees one data page of at most 16 lines (the rest only counted), a compact taste file, the last 8 chat messages and the topics already raised. It opens at most two items in full when one line is not enough. |
| Not repetitive | Every item is shown once; it comes back only when its fingerprint changes (an event moved). Each piece has a topic key; a topic already raised is refused unless the model names what changed, and a piece too close in words to a recent one is dropped. |
| Decides when a topic is explored | Each step ends with now, later (2 to 10 minutes) or done. At most 5 pieces and 8 model calls per batch. |
| Follow-ups like the old way | The Agent chat's own model and tools answer, with this chat as the conversation and what the pieces rested on as data; build requests and calendar drafts work as before. |
| Stop responding to "ok sounds good" | A plain acknowledgement gets a 👍 on it and no model call. After an offer ("…if you'd like the background") even "ok" is answered. The model can also choose to react instead of replying. |
| Refresh | Refresh blanks the chat; every message is kept (History), and the owl still remembers what it said. |

**The prompt.** `apps/active/prompts/think.v1.md`: who the owl is, the owner's taste (compacted from `profile.md`), what a message is (two short sentences, an opinion, a hook), the owner's good and bad examples, what deserves a message, never twice, and how a step works. The answer is JSON, checked by the house before anything is posted. The model sees fetched content, so it has no tools.

**Where it runs.** A thread inside the private API (pa-api), idle while the mode is off; nothing new for systemd. Quiet hours 00:30 to 06:30: news waits for the morning.

**Caps.** 5 pieces per batch, 30 a day, $0.30 a day for thinking and $0.30 for answers (`apps/active/app.yaml`). Every call is in Settings → Agent → Lab notebook and in the Spend panel.

## First trial (2026-11-14, on a copy of the database)

At 03:00 the owl looked at Friday's 76 new items, stayed quiet and chose to look again in 30 to 150 minutes: fair at that hour, though six forced looks cost 14¢ (the loop itself never looks during quiet hours). Pretending it was 08:10, it said four things and stopped by itself:

1. "Uli moved your wet-bench flexcorr training to Thu Nov 19, 9:30–11:30 at SNF and wants you to confirm. I'd reply today so you don't lose the slot."
2. "Paper worth your bench time: a TLS-loss reduction trick for superconducting circuits using solid neon, squarely materials and loss. I'd read it first this weekend, before the gatemon one."
3. "Monday at 9:00 Chunyang Ding defends a fluxonium PhD. I'd go, it's squarely your qubit work and defense talks are usually the cleanest overview of a group's best results."
4. "Another one for the weekend pile: noise-protected superconducting qudits built from higher-harmonic Josephson junctions…" (too long; the word limit is now 35)

Cost: the first look of a batch about 2.6¢, the next ones about 1¢ while the prompt is cached. "ok sounds good" got a 👍 for nothing; "what's the trick with the solid neon?" was answered by the chat model for 4.6¢ (the first question of a day writes the day's material to the cache).

## Trial: Opus 5.5 vs Sonnet 5.5 (2026-11-14 to 11-17)

The owner's go: "an opus + sonnet comparison makes sense, can use 3 days and see if that matters", with a $3 budget and a word when it gets close.

- **How.** Every look goes to both models with the same page at the same moment, and so does every question the owner asks. Opus speaks in the chat (the owner: "display the opus result by default so I'll feel"); Sonnet's answer is judged by the same guards and kept beside it in the database, so both models' histories are complete and every pair saw exactly the same thing. Settings → Agent → "Opus vs Sonnet" shows each model's numbers, every pair, and both answers to each question.
- **Until** Tue Nov 17, 06:30 (Saturday, Sunday and Monday; the weekend will be light on mail and arXiv, Monday heavier). A push to the phone says it is over, and the owner asks the back end for the review. Opus 5.5 goes on speaking alone until the owner picks.
- **Money.** $3 for everything the active agent spends from the start (both models and the answers); a push to the phone at $2.40, and at $3 the owl stops until the budget is raised (`compare.budget_usd` in `apps/active/app.yaml`). While the trial runs the daily caps are $1.00 for thinking and $0.60 for answers (two models each), back to $0.30 each after.
- **First pair** (a copy of the database, Saturday 08:10): Opus: "Uli moved your wet-bench flexcorr training to Thu Nov 19, 9:30–11:30 at SNF and wants a confirmation. Your calendar looks clear then, so I'd reply today." (2.6¢). Sonnet: "Uli moved your wet-bench flexcorr training to Thursday Nov 19, 9:30 to 11:30 at the SNF wet bench. I'd confirm the new slot with her today, so it doesn't slip." (1.3¢). Opus's "your calendar looks clear then" is not on its page, which covers only three days ahead: a small invented fact. The prompt stays as it is during the trial, so both models are judged on the same one.
- **A first follow-up by Opus** (a copy, 9¢ as the day's first question): asked about the solid-neon trick, it corrected the earlier Sonnet answer in the preview, which had claimed temperature and power dependence the abstract does not give.

## Feedback and memory (2026-11-14)

- **Rating.** Tap any of the owl's messages on Home: 👍, 👎, a comment, or Share. The latest ten ratings, comments included, go into every look.
- **Memory doc.** The owner's standing wishes ("don't send me this kind of thing", "keep them shorter") live in the owl's memory doc. The owl reads it on every look (prompt think.v2), and the answering model sees it too. Telling the owl in the chat adds a line, with no extra model call (it writes `[remember: …]` in its answer); each change is posted in the chat, and Settings → Agent → "The owl's memory" lists, adds and removes them. At most 30 lines.
- **Fewer messages.** At most 8 a day and 3 per batch of news; batches that speak are at least 45 minutes apart unless something is urgent (an event starting soon, mail of priority 8 or more); a finished batch lets the rest of its items go. The step tells the owl how many it has left today.

### Plan: keeping feedback small as it grows (to discuss)

Three tiers, each smaller and longer-lived than the one before:

1. **Ratings** (raw): every 👍/👎 and comment, kept for good. Only the ten latest not yet folded reach the owl.
2. **Memory doc** (rules): one plain line per standing wish, at most 30, in the cached part of the prompt (about 600 tokens).
3. **Skills** (playbooks): a short paragraph per kind of news, for example "Seminars: speaker and date first; say go or skip by how close it is to QEC or superconducting hardware; skip department colloquia". Each is only sent when that kind is on the page, so the prompt stays small as skills grow.

A **distilling step** folds tier 1 into tiers 2 and 3. It runs when 15 ratings are waiting, or weekly on Sunday evening beside the diary. It is one model call (about 2 to 4¢, Sonnet) that reads the doc, the skills and the waiting ratings, and proposes edits: add, merge, sharpen or drop rules, and write or update a skill. Edits are checked before they apply and posted in the chat like any change, so they can be undone, and the ratings it used are marked folded. Only the owner's own material is distilled, never fetched content. The same machinery could later do the Board's `taste-distill` for `profile.md`.

**Decided (owner, 2026-11-14), and built.** Each time 15 ratings are waiting, automatically ("the memory updates is supposed to be automatic"). Changes take effect without approval and show as a small system line in the chat, not a bubble. One skill per kind of news (seminars, papers, news, markets, mail, calendar, to-do), holding the heavier, categorized detail that does not need reading every time, plus a short **summary**: the high-level picture the owl's recommendations rest on, read on every look. The memory update runs on Claude Opus 5.5 at medium effort (about 4 to 5¢ an update; `distill:` in `apps/active/app.yaml`), prompt `distill.v1`; the owl's looks read the summary and rules on every step and only the skills for the kinds on the page (prompt think.v3).

**Rollback.** Nothing is overwritten. The owner's ratings are appended: a changed rating is a new row, and the old one stays. Every change to the memory is a new version: a rewritten wish or skill retires the old version, which stays on record with the update that retired it. A removed wish can be restored, and the newest automatic update can be undone in Settings → Agent → "The owl's memory": its versions are retired, the ones it replaced come back, and its ratings wait for the next update. All of this lives in the house database, which has no copy off the droplet yet (Board: `backup-house`).

## To review and decide

- **Model.** Decided by the trial above (Opus 5.5 or Sonnet 5.5; Haiku 5.5 was ruled out as too generic for opinions).
- **Duplicates.** Seminars mailed to the owner also land on the "From the agent" calendar, so a step can see both. In the trial its own notes said "Lukin colloquium Tue 15:30 (e6/e7 duplicate), mention Sunday or Monday", so it copes; dropping the copy would save tokens.
- **Your reactions as feedback.** A 👍 or 👎 on a piece could teach it what is worth saying, the way votes teach the Reader.
- **Background knowledge.** Today it comes from the model's own knowledge. Looking things up would need an official API.
- **Pushes.** Nothing is pushed to the phone. Only very time-sensitive pieces would be candidates.

## Log

- 2026-11-14: built and tested on a copy (prompt think.v1); off until the owner switches it on.
- 2026-11-14: the owner switched it on. Opus vs Sonnet trial set up for three days, $3 budget, a push at $2.40.
- 2026-11-14: the owner asked to show Opus by default and keep both models' histories; Sonnet now runs aside for every look and every question; a push when the trial ends. The test conversation was put in the chat as a preview (kept out of the owl's memory).
- 2026-11-14 midday: ratings with comments, the memory doc (chat-editable), prompt think.v2 (memory, ratings, the day's count) for both models; at most 8 a day, 3 per batch, batches 45 minutes apart unless urgent; past chats open in the chat and can be shared. Morning so far: 11 pieces from 15 looks, two of them repeats of the preview, which the owl could not see by design.
- 2026-11-14 afternoon: automatic memory updates every 15 ratings (summary, rules, skills), versioned with undo; ratings append-only; system lines small and bubble-free; prompt think.v3 for both trial models.
- 2026-11-14 late afternoon: what each look and question sends trimmed, and every call keeps a trace (what it saw, its reasoning summary, its answer). A question with a lookup went from ~10¢ to 5.9¢ on Opus, a one-item look from 2.35¢ to ~1.85¢. Worked example with the numbers: "Active agent: trimming what it reads (a worked example)".
- 2026-11-14 evening, day 1 of the trial: 15 looks by each model, no errors, no invalid answers, no repeats refused; every Sonnet answer is stored beside its Opus call (15 look pairs, 5 answer pairs). Same speak-or-stay-quiet decision in 12 of 15; Opus spoke 11 times, Sonnet would have spoken 12; both about 31 words a message; 1.65¢ against 0.83¢ a look. Spent $1.17 of $3 (27¢ of it my tests). Quiet since 10:00: the cap of 8, set at noon after 11 had been said, closed four batches without a model call; items a closed batch drops do not come back the next day, so the failed Anthropic payment mail was never raised.
- 2026-11-16 00:17, day 2 of the trial: the owl can draft mail rules (set, list, remove; each saved only with the owner's tap), at the owner's go ("Now - I need to test tmrw"; construction's f2b9773). Both models get the same three tools, about 555 tokens more per question call (≈0.2¢ on Opus, half on Sonnet), so compare question costs before and after this point with that in mind. A rule the kept-aside model would have drafted is noted on its call ("would also have drafted: mail_rule").
- 2026-11-16 02:00, day 3 of the trial: two owner requests built by construction (73a6080). The morning briefing now reaches the owl's chat by the signal `briefing.written`, as a message from model `briefing`; it is neither trial model, so the review leaves those messages and their ratings out. A "No cap today" switch lifts the owl's dollar caps until local midnight, including the trial's $3 stop; the 8 pieces a day still apply. Spend so far: $2.26 of $3, of it $0.63 for 11 questions overnight, the owner's tests of mail rules.
- 2026-11-17 evening, the trial's numbers (Sat 11:00 to Tue 06:30), at the owner's question. Looks: 40 pairs, the same speak-or-stay-quiet call in 31; Opus spoke 16 times, Sonnet would have spoken 21, both about 31 words. On the same pages Sonnet put IonQ's fall first five times on Monday morning, Opus once (Sonnet never saw its own earlier messages, so this is how each weighed the page, not a count of repeats). Opus alone flagged a reservation clash and a bond-market risk; Sonnet alone would have said a call was an hour away, which Opus missed. Answers: 17 pairs, much the same content; Sonnet asked more often about an unclear date. Cost: Opus $2.06, Sonnet $0.98; Opus alone ran 39¢ from 06:30 to 17:00 on Tue. Ratings: five, all on Opus (four 👍, one note), so they cannot compare the two. The Agent chat under the briefing stays on Sonnet, its own setting.
- 2026-11-17 evening: the full write-up with side-by-side examples is the note "Owl trial report: Opus 5.5 against Sonnet 5.5".
