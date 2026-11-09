# Doors

A door is a ~150-line adapter: it authenticates the owner, writes one `inbox` row, and routes replies back.
All doors are **outbound-only** (no inbound port): Slack via Socket Mode, Telegram via long-polling.
Phase 2 builds `base.py` (`Door` interface), `slack.py`, then `telegram.py`. Setup instructions below are for the owner.

## Slack (Socket Mode) — owner setup, ~10 min

1. Go to <https://api.slack.com/apps> → **Create New App** → *From scratch*. Name `pa`, pick your workspace.
2. **Socket Mode** (left menu) → enable. Create an app-level token with scope `connections:write`. Copy it (starts `xapp-`) → `.env` as `SLACK_APP_TOKEN`.
3. **OAuth & Permissions** → Bot Token Scopes: `chat:write`, `im:history`, `im:read`, `im:write`, `users:read`. Click **Install to Workspace**. Copy the bot token (`xoxb-`) → `.env` as `SLACK_BOT_TOKEN`.
4. **Event Subscriptions** → enable → *Subscribe to bot events*: `message.im`. Save.
5. **App Home** → *Messages Tab*: enable, tick "Allow users to send Slash commands and messages from the messages tab".
6. Your Slack user id: click your profile → ⋯ → **Copy member ID** (looks like `U0123ABCD`) → `config/settings.yaml` → `doors.slack_owner_ids: ["U0123ABCD"]`.
7. Tell the resident "slack is set up"; it will start the door and you DM the app.

## Telegram (long-polling) — owner setup, ~5 min

1. In Telegram, message **@BotFather** → `/newbot` → pick a name and a username ending in `bot`. Copy the token → `.env` as `TELEGRAM_BOT_TOKEN`.
2. Message **@userinfobot** → it replies with your numeric id → `config/settings.yaml` → `doors.telegram_owner_ids: [123456789]`.
3. Open your new bot and press **Start** once (bots can't message you first).
4. Tell the resident "telegram is set up".

Messages from anyone not in the owner-id list are dropped silently.

## Remote Control (already in use)

Claude Code Remote Control in tmux on the server. Not through the inbox: interactive sessions only, identity handled by the Claude account.

## Email via Gmail API (HTTPS) — owner setup, ~10 min

The droplet cannot reach SMTP ports (provider block), so the digest is sent through the Gmail API.

1. <https://console.cloud.google.com/projectcreate> → project name `pa` → Create (and select it).
2. **APIs & Services → Library** → search *Gmail API* → **Enable**.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform → *Branding*/*Audience*): app name `pa`, your Gmail as support email and developer contact. User type **External**. Save.
   Then under **Audience** set *Publishing status* to **In production** (no verification needed; you will click through one "unverified app" warning). This stops the refresh token expiring every 7 days.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → Application type **Desktop app**, name `pa`. Copy the **Client ID** and **Client secret** into `.env` as `GMAIL_CLIENT_ID` / `GMAIL_CLIENT_SECRET`.
5. On the server: `cd ~/pa && uv run python -m core.notify.gmail_oauth`. Open the printed URL, sign in as the sending Gmail, Allow (Advanced → Go to pa if warned). Copy the resulting `localhost` URL from the address bar and paste it into the script. It writes `GMAIL_REFRESH_TOKEN` into `.env`.
6. `uv run python -m core.notify.email test` sends a test message to `notify.email_to`.
