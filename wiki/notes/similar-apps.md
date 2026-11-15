# Similar apps

Other personal agents, read against the house: what each one is, how it signs in to your accounts, what it costs, and what it means for us. Newest first. When the owner shares a link, the architect adds an entry.

*Started November 14, 2026, by the architect, from the products' own pages and documentation. Prices and features change often, so each entry says when it was read.*

## What they mean for the house

- **Sign-in is where the big vendors are ahead.** Grok Bot keeps your OAuth tokens on its own servers, fills saved passwords without the model ever seeing them, and hands you the screen for single sign-on, passkeys and CAPTCHAs. Superbot borrows the sessions already open in your browser. Both reach sites that have no API.
- **Both put a model with tools in front of strangers' text, with your logins in reach.** That is the lethal trifecta by design: private data, untrusted content and a way to act outside. Grok Bot's own security page says every one of your bots can use every login, and neither product documents a defense against prompt injection. The house made the opposite choice, its wall: the model that reads outside text holds no tools.
- **The house's own record says sign-in is not where it breaks.** Of about 500 scheduled runs since November 9, four failed on something like a sign-in. Most failures were the calendar's sources timing out. Sign-in costs the owner at setup and in reach, as with app passwords, consent screens and the school account, more than in upkeep.
- **Fetching and sign-in are a small part of the code.** They take about 1,250 of the pieces' 9,000 lines. Handing them to a vendor would shrink the house at its edges, while the reading, ranking, record and pages would stay.

## A separate account that collects

The owner's idea, November 14: replace the hand-built data pipelines with a separate, Grok-Bot-like account that signs in to the sources and talks to the home.

- **The direction is right.** Keeping collection apart from the home is the house's own decision that outside services are utilities, not homes. The module standard already allows it: a source can be an outside account, marked as outside.
- **The account should be a pipe, not a mind.** It signs in and hands over raw data, such as messages, events and files, through a door, and the house's tool-less reader reads it behind the wall. If an agent with tools reads first and sends the house its summaries, the wall has moved into a vendor's computer that nobody here can inspect. An injected email could then steer that agent while your logins are in reach.
- **Choose by how it signs in.** Best is an official API through a large vendor's verified sign-in, read-only. Next is a connector or integration service that holds the tokens and forwards raw items without thinking about them. Last is a browser agent in someone's cloud, kept for one-off jobs where no API exists and run as a draft the owner approves. As a standing pipeline it would also break the house's rule of official APIs only.
- **Try it first where sign-in hurts most.** The school Google Docs on the Board are the test. The school may block the house's own unverified Google sign-in but allow a large vendor's verified connector.
- **Check permanence before depending on it.** Grok Bot is in beta with no published price, and Superbot costs $20 to $200 a month. The questions are whether the terms let raw data come to your own server, and whether the house keeps running when the vendor changes course.

## Grok Bot

*xAI, announced August 11, 2026, in beta. Read November 14.*

- **What it is:** a team of agents that run around the clock on a computer of their own in xAI's cloud. "Bots share a computer of their own in the cloud, so jobs do not stall when you step away." A chief-of-staff bot can direct specialist bots, and they come back to you for approvals.
- **How it signs in:** three ways. Apps connect by OAuth, and "OAuth tokens are held on Cursor's connector backend, and the Bot invokes tools without receiving them." Websites are signed in on the cloud computer's browser from a vault, a password manager such as 1Password, or a secure form, "filled in without the Bot seeing them." For single sign-on, passkeys, CAPTCHAs and card checks, it hands you the screen for that one step. It can read one-time codes from a connected Gmail or Outlook, and sessions persist, so you usually sign in once.
- **Where your data sits:** each user gets a dedicated Firecracker virtual machine, in the United States. "Within one user, every Bot shares that computer," with its cookies, files and command-line credentials, and a workload that needs separate credentials needs a separate user.
- **What it leaves open:** the security page gives no guidance on prompt injection, no retention periods, and no word on training use. Audit logs and enforced approvals are Enterprise features.
- **What it costs:** it comes with SuperGrok, SuperGrok Plus and Heavy, and with Cursor's Pro, Pro+, Ultra and Teams plans, with a usage allowance of its own. The page gives no price. It is built with Cursor: its connectors run on Cursor's backend and Cursor's documentation points to xAI's.
- **Against the house:** it is the house turned inside out. The machine, the logins and the memory are theirs, and the hands are always on. It is strongest exactly where the house is weakest: signing in to anything, including sites without an API.

## Superbot

*EZO Labs Inc. Read November 14.*

- **What it is:** an agent that uses your computer while you watch from your phone, browses, makes images, video, music and 3D models, and runs scheduled tasks. Apps for macOS, Windows, Linux, iPhone and Android, and a browser version. Its homepage title reads "Unrestricted AI, fast and private by default."
- **How it signs in:** a small Helper program on your computer pairs it to your account. It "works the sites you are signed into, using sessions the Helper reads from your own browsers," once you allow it, and "It never types into a password field." The Helper also lends your own Claude, ChatGPT, Gemini or Grok subscription to the agent, and calls through your own subscription cost no credits.
- **Where your data sits:** computer control is local, with Off, Ask and Always, and new installs start at Ask. Phone tasks run on a cloud copy of your project, cloud automations keep running when your computer is off, and synced or imported chats are stored on Superbot's servers.
- **What it leaves open:** the documentation does not state how long data is kept or whether it trains models. Grok's summary on X called it local-first, which is half true: the hands are local, but the schedules and the memory are partly theirs.
- **What it costs:** Free at $0 with 10,000 credits and 5 hours a month of cloud computer, Plus at $20, Pro at $100 and Max at $200 a month. Its own model costs $1 per million tokens in and $5 out.
- **Against the house:** reusing the browser sessions you already have is a clever answer to sign-in, but it gives one agent every site you are logged into. Whether each provider allows its subscription to be lent to a third-party app is worth checking before relying on it.

## Seen before

Compared in an earlier chat, before this page existed:

- **OpenClaw**, open source. It runs on your own hardware, reaches you through Discord, Slack, Telegram and WhatsApp, and keeps state and credentials on your machine. It is the closest in spirit to the house, with more hands.
- **LifeOS**, Daniel Miessler's personal AI system, formerly Personal AI Infrastructure. It runs inside a coding harness, with Claude Code as the most tested, much as this house's agents do.
- **Dogsheep**, "Tools for personal analytics using SQLite and Datasette," from Simon Willison's projects. It pulls personal data into SQLite, the same move as the house's record.

## Sources

- [Introducing Grok Bot, xAI](https://x.ai/news/introducing-grok-bot)
- [Grok Bot: use the computer and apps, xAI docs](https://docs.x.ai/grok-bot/computer-and-apps)
- [Grok Bot security FAQ, xAI docs](https://docs.x.ai/grok-bot/security-faq)
- [superbot, homepage](https://superbot.gg/)
- [superbot FAQ](https://superbot.gg/faq)
- [superbot docs](https://superbot.gg/docs)
- [superbot pricing](https://superbot.gg/pricing)
- [OpenClaw on GitHub](https://github.com/openclaw/openclaw)
- [LifeOS on GitHub](https://github.com/danielmiessler/Personal_AI_Infrastructure)
- [Dogsheep](https://dogsheep.github.io/)
- [The lethal trifecta for AI agents, Simon Willison, June 2025](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
