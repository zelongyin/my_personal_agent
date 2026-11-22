# How the agent could work with Slack

*Written November 22, 2026, in build round #7, for request #31: "Investigate how the agent can interact with slack and put up a report on that." Nothing here is built. It is written from Slack's published developer documentation as I know it, so check the parts marked "check" against api.slack.com before building. A decision from you is on the Board.*

## The short answer

Slack can be reached the way the house already reaches Gmail. You make a small Slack app of your own, install it in your workspace, and paste its token into `.env`. A new piece reads the channels and direct messages you choose, through Slack's official Web API, and files them behind the wall like mail. The owl can then mention Slack in its looks and search it in answers. Writing back is possible too, but it would be a hand. Like the calendar, it would wait for your tap on a draft, apart from one place set aside for the house: a direct message from the app to you.

The main obstacle is permission, not code. Most university and company workspaces only let admins approve new apps. So the first question is which workspace you mean and whether you may install an app there.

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

## The Claude connector is a different thing

Claude apps (claude.ai, Claude Code) have their own Slack connector, which you can authorize in claude.ai's connector settings. It lets a Claude session search and post in Slack while you talk to it. It is a utility, not the house. Nothing it reads lands in the house's record, and it is not behind the house's wall. It is handy for one-off questions, but it is not what this note proposes.

## My recommendation

Start with step 1 alone: a read-only piece that polls a few channels you pick, in a workspace where you may install an app. Watch a week of what the owl makes of it, then decide on writing. If the workspace does not allow apps, Slack lets you forward a message to email, which already reaches the house through Gmail. Slack's own email notifications for mentions and DMs do the same. That costs nothing to try today.
