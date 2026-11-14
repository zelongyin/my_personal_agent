# Active agent: trimming what it reads (a worked example)

*14 November 2026. One edit to the active agent, logged as an example of finding where the tokens go and cutting them, with the numbers before and after. The experiment itself is on the page "Active agent (beta): the experiment".*

## Why

By early afternoon the active agent had cost 82¢ for the day: the owner's three questions 45¢, and the owl's 15 looks (each answered by two models, the Opus vs Sonnet trial) 37¢. The house's other furniture cost 9¢.

## What a look and a question send

A model call is billed by what it reads (input tokens) and what it writes (output, including any thinking). The looks run at effort **low**, the questions at **medium** (the Agent chat's setting), the memory updates at **medium**. Claude Opus 5.5 cannot turn thinking off; effort is its only dial.

### A look (the owl deciding whether to say something)

| Part | Before | After |
|---|---|---|
| Instructions and the compact taste file (the same on every look, cached for 5 minutes) | 2,277 tokens | 2,277 tokens |
| The chat so far | last 8 messages in full | last 5, each cut to 140 characters |
| Topics already raised | key, title and the whole message again | key and title |
| New items | one line each | one line each |
| The page for one new item, measured | 4,774 characters, 1,932 tokens | 2,471 characters, 1,110 tokens |
| Cost of that look on Opus 5.5 | 2.35¢ | about 1.85¢ |

The page lost 43%, but a look costs only about 22% less, because the instructions dominate and looks are usually more than 5 minutes apart, so the cache rarely saves anything. A follow-up within 5 minutes reads them from the cache for about 0.75¢.

### A question (the owner asking the owl something)

| Part, per model call | Before | Trim 1 | Trim 2 |
|---|---|---|---|
| The chat's 9 tools | 3,073 | 3,073 | 3,073 |
| The chat's prompt and taste file | 3,330 (full taste file) | 3,330 | 2,230 (compact) |
| The day's material: every pick, mail summary, calendar | about 17,000 | gone | gone |
| Today's briefing | in the material | 478 | 478 |
| Notes, memory, what the owl's messages rested on | 2,698 | 2,698 | 1,856 (shorter excerpts) |
| The conversation | 16 messages | 16 messages, 1,301 | 8 messages, 736 |
| Total per call | about 27,000 | about 10,900 | about 8,400 |

A question that needs a lookup (here, the calendar) makes a second call; trim 2 also moved the cache mark to the end of the context, so that second call reads all of it from the cache.

| The same question, measured | Opus 5.5 | Sonnet 5.5 |
|---|---|---|
| This morning, with the day's whole material (average of three questions) | about 10¢ | about 5¢ |
| Trim 1 | 8.2¢ | 4.2¢ |
| Trim 2 | 5.9¢ | 2.9¢ |

The rest is the tools (3,000 tokens a call) and the two calls a lookup needs. A question with no lookup costs about 4.5¢ on Opus.

## What a trace looks like now

Every look and answer now keeps what it was given, its whole answer and a summary of its reasoning (thinking display "summarized", billed the same as hidden thinking), in Settings → Agent → Lab notebook. Three test calls on live data, recorded as tests (nothing posted, nothing counted toward the day or the trial):

**A test look at low effort** (both models, 16 of the day's items on the page, the day's 8 messages already used up). Both stayed quiet. Neither kept any reasoning: at low effort they hardly think (Opus wrote 183 tokens, almost all of it the answer). Their notes for later held the news: Opus, "Anthropic auto-reload paused / $12.92 payment failed on Visa 0986: escalation of the credit warning, raise tomorrow if still relevant", plus Monday's clash between the Bogaerts seminar and the owner's Fab Ox-gen booking. Sonnet, "Daily message budget is used up. Only worth raising later: Anthropic auto-reload failed payment …; Atom Computing $100M Commerce award; Monday Ding fluxonium defense." Opus 2.7¢, Sonnet 1.3¢.

**The same look at medium effort** (Opus only). Its reasoning: "The daily budget is already used up: 11 of 8, with nothing left. The Anthropic payment failure is a real change, since auto-reload is paused, but with no budget left I'll stay quiet and just record it in my notes." 1.8¢, cheaper than the low-effort look because the instructions were still cached from it.

**A test question**, "What's on my calendar Monday, and is there anything I should skip?" Opus reasoned that it needed `list_events` for the next three days, looked them up, and answered: Monday is full (Ding's fluxonium defense 9–10, Fab Ox-gen 2–4, the Bogaerts photonics seminar 2–3, the AP483 seminar 4:30–5:30, dinner with Connie and Chunny at 6, the Plassys 100 nm Al run from 11 pm); skip Bogaerts, since it clashes with the fab slot and is furthest from the owner's work; keep Ding. Sonnet listed the same and gave the same advice. Opus 5.9¢, Sonnet 2.9¢.

## Before and after, as a process

Before: a look sent the instructions, the last 8 messages, the same 8 messages again as covered topics, and the new lines; a question sent the chat's prompt with the full taste file and the day's whole material, all written to the cache afresh because questions are rarely five minutes apart.

After: a look sends the instructions, a few short lines of the chat, the covered topics by title, and the new lines; a question sends the chat's prompt with the compact taste file, today's briefing, the owl's memory and the sources behind its recent messages, and looks up anything else with its tools. Both keep a trace of every call.

## What it costs now, and what would cut more

A typical day (8 messages from about 12 looks, and 3 questions): about 55¢ while the trial runs both models, about 37¢ on Opus alone, about 18¢ on Sonnet alone. The remaining levers: Sonnet for questions (half), spacing quiet looks as well as spoken ones (fewer looks), and shorter instructions for the looks.
