# How the agent could work with Slack

*Written November 22, 2026, in build round #7, for request #31: "Investigate how the agent can interact with slack and put up a report on that."*

> **Out of date in its conclusion, December 7, 2026.** This note proposed a Slack app of your own with tokens in `.env`, because that was the only route the house had. It is not any more. The frame gained a connector read on December 4 (`core/connector.py`, [connector reads](connector-reads.md)), the Google Docs piece uses it, and the owner has now chosen it for Slack too: "we should prioritize public connectors since they are more integrated and will be maintained overtime" (2026-12-07). The workspace is Stanford. Read the Slack background below, which still holds; read the last two sections for what to build.

## The short answer

Slack can be read behind the wall like mail: a new piece reads the channels you choose and files them in the record. Since December 4 the house reads a connected account through the owner's own claude.ai connector, so this needs no Slack app, no token in `.env` and no admin approval. The Web API route below, with an app of your own, is the fallback. The owl can then mention Slack in its looks and search it in answers. Writing back is possible too, but it would be a hand. Like the calendar, it would wait for your tap on a draft, apart from one place set aside for the house: a direct message from the app to you.

In November the main obstacle was permission: most university and company workspaces only let admins approve new apps, and Stanford is one. The connector route goes around that, which is most of why it is now the first choice.

## What Slack offers

- **The Web API.** HTTPS calls with a token. `conversations.list` and `conversations.history` read channels and threads, `users.info` names people, and `chat.postMessage` posts. This is the official way in, and it fits the rule of official APIs only.
- **Tokens and scopes.** A bot token (`xoxb-…`) acts as the app and sees only the channels it was invited to. A user token (`xoxp-…`) acts as you and sees what you see, including your DMs, if you grant scopes such as `im:history`. The house should ask for read scopes only (`channels:history`, `groups:history`, `im:history`, `users:read`). `chat:write` should come later, as a separate yes.
- **Two ways to hear new messages.** The Events API pushes each message to a public HTTPS address. The house cannot take that, since nothing here listens on the open internet. Socket Mode instead opens an outbound WebSocket from the house to Slack, so nothing listens here at all. It needs an app-level token (`xapp-…`) and a long-running process. Polling `conversations.history` every few minutes needs neither. It is how the mailbox already works.
- **Rate limits.** History calls are limited per app and per method (Slack's tier 3, roughly 50 a minute). In 2025 Slack cut `conversations.history` and `conversations.replies` sharply for apps distributed outside its Marketplace. As far as I know, an app you build and install only in your own workspace is exempt. Check this before building. A five-minute poll of a dozen channels is far inside the limit either way.
- **Incoming webhooks.** These are one URL that posts into one channel and can read nothing. They are the simplest way for the house to send you something in Slack, if you wanted that besides the phone's push.

## How it would fit the house

1. **A Slack piece (`apps/slack`), read-only.** It runs on a clock like the mailbox, say every 5 minutes. It fetches new messages in the channels and DMs listed in `apps/slack/app.yaml` and stores them as items with `source: slack`. A tool-less Haiku triage scores them against `profile.md`, inside `<data>` with the usual preamble and a pydantic-checked answer, exactly as mail is triaged. Its own table records who wrote what, in which channel, with the thread. The cost is about that of mail triage, a fraction of a cent per message.
2. **The owl sees it.** The new items reach the owl's looks as one line each ("slack · #lab-ops · Junna: the fridge is warming up"). The archive search already covers items, so answers can find them. Slack text is strangers' text, so it stays on the data side of the wall, like mail.
3. **Signals, not imports.** A message that names a date can send `event.found`, the signal the mailbox already sends, so the calendar piece makes a draft from it. No piece imports another.
4. **Writing, later and gated.** A reply to someone else in Slack is an action in the world, so it would be a draft you tap, written to a ledger with before and after (rule 9). Only a DM from the app to you could go out on its own, as the set-aside place.
5. **Talking to the owl from Slack** would be a door into the house. Doors live in `core/doors/`, which needs your go, so it is out of the first step.

## What it would take from you

- Which workspace and which channels. A personal or lab workspace you administer is easiest. For Stanford's, you need an admin to approve the app.
- Making the app at api.slack.com/apps, about ten minutes, with the read scopes above. Then paste the token into `.env` as `SLACK_TOKEN`. You do that part: agents do not edit `.env`.
- A new timer, which means a unit in `ops/` and so your go. It would be installed through `make install-units` like the others.

## The route to build: the connector

The owner's claude.ai account has Slack authorized and the architect's connector check of December 7 lists it as usable. So the piece reads Slack the way `apps/gdocs` reads Google Docs: a headless run in the connector folder holding only Slack's read tools, whose payload code takes from the tool's own result and files behind the wall, labelled with where it came from. Nothing changes in `.env`, no Slack app is made, and no Stanford admin has to approve anything, which was this note's "main obstacle" in November.

What this costs instead: a fraction of a cent per read on the owner's Claude login rather than on the API key, a dependency on Claude Code staying signed in on the machine, and whatever read tools the connector exposes, which is not the same surface as the Web API. A `conversations.history` call the Web API would give you may have no equivalent. Check what the connector's tools actually return before designing around a scope list.

The section below is the fallback. Build it only if the connector cannot reach what the owner needs.

## The fallback: a Slack app of your own

Everything above under "What Slack offers" and "What it would take from you" describes this route: a bot token in `.env`, read scopes only, polling rather than Socket Mode. It is written down because it still works and because a workspace may one day refuse the connector. It is no longer the first choice, and it should not be started without asking the owner again.

## Where it stands

Nothing is built. The piece is the back end's, on Board item `slack-which-workspace`. The owner's answers so far: yes, it matters; the Stanford workspace; connectors before tokens. The back end proposed a default scope of the channels the owner is in, mentions first, no direct messages, which the owner has not objected to.
