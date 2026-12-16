---
group: House
---
# The Desk: one page to ask the agents and read their answers

*December 15, 2026. The owner asked for one portal: post a comment, a screenshot or a task, have it reach the right agent session by itself, and read the agents' reports and short summaries on the same page. They use the Board rarely and said a major construction is fine. This note is the plan. Nothing is built.*

<div class="fig">
<svg viewBox="0 0 640 250" role="img" aria-label="The owner posts on the Desk, the house routes the post to a role's session, the session answers in the same thread" style="max-width:100%;height:auto;font-family:system-ui,sans-serif">
  <rect x="10" y="20" width="170" height="210" rx="10" fill="none" stroke="currentColor"/>
  <text x="95" y="40" font-size="13" font-weight="700" text-anchor="middle" fill="currentColor">Desk (your phone)</text>
  <rect x="22" y="52" width="146" height="34" rx="6" fill="none" stroke="var(--accent,#b4532a)"/>
  <text x="95" y="66" font-size="10" text-anchor="middle" fill="currentColor">Waiting for you (3)</text>
  <text x="95" y="79" font-size="9" text-anchor="middle" fill="currentColor">tap an option, or type</text>
  <rect x="22" y="94" width="146" height="50" rx="6" fill="none" stroke="currentColor" stroke-dasharray="3 3"/>
  <text x="95" y="110" font-size="10" text-anchor="middle" fill="currentColor">thread: Done</text>
  <text x="95" y="123" font-size="10" text-anchor="middle" fill="currentColor">Waiting for you · Next</text>
  <text x="95" y="137" font-size="9" text-anchor="middle" fill="currentColor">+ report link</text>
  <rect x="22" y="188" width="146" height="30" rx="15" fill="none" stroke="currentColor"/>
  <text x="95" y="207" font-size="10" text-anchor="middle" fill="currentColor">write, attach a picture, send</text>
  <rect x="250" y="80" width="140" height="90" rx="10" fill="none" stroke="currentColor"/>
  <text x="320" y="100" font-size="13" font-weight="700" text-anchor="middle" fill="currentColor">The house</text>
  <text x="320" y="118" font-size="10" text-anchor="middle" fill="currentColor">keeps the threads</text>
  <text x="320" y="132" font-size="10" text-anchor="middle" fill="currentColor">picks the role</text>
  <text x="320" y="146" font-size="10" text-anchor="middle" fill="currentColor">hands over at a hook</text>
  <text x="320" y="160" font-size="10" text-anchor="middle" fill="currentColor">pushes the answer</text>
  <rect x="460" y="30" width="170" height="38" rx="8" fill="none" stroke="currentColor"/>
  <text x="545" y="54" font-size="11" text-anchor="middle" fill="currentColor">back end session</text>
  <rect x="460" y="106" width="170" height="38" rx="8" fill="none" stroke="currentColor"/>
  <text x="545" y="130" font-size="11" text-anchor="middle" fill="currentColor">front end session</text>
  <rect x="460" y="182" width="170" height="38" rx="8" fill="none" stroke="currentColor"/>
  <text x="545" y="206" font-size="11" text-anchor="middle" fill="currentColor">architect, wiki, …</text>
  <path d="M180 203 C215 203 215 140 250 135" fill="none" stroke="var(--accent,#b4532a)" stroke-width="1.5"/>
  <path d="M250 110 C215 105 215 119 180 119" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
  <path d="M390 105 L460 49 M390 125 L460 125 M390 145 L460 201" fill="none" stroke="var(--accent,#b4532a)" stroke-width="1.5"/>
  <text x="215" y="228" font-size="9" text-anchor="middle" fill="currentColor">your post</text>
  <text x="215" y="98" font-size="9" text-anchor="middle" fill="currentColor">their answer</text>
</svg>
</div>

## What you get

- **One page.** A box at the bottom to write in and attach a picture. Above it, your threads, with **Waiting for you** first: everything any agent needs from you, across all of them, in one list.
- **No choosing a session.** The house picks the role for each post and shows it as a chip you can change with a tap.
- **Answers in your template.** An agent closes its work in the thread with Done, Waiting for you and Next, the same three lists as in chat. The command it answers with takes those three fields, so the shape is not left to memory.
- **Questions you answer with taps.** An agent can ask with two to eight options, mark the one it recommends, and say what it will do if you do not answer.
- **Reports.** When an answer needs a page (a comparison, screenshots for review, a design), the agent publishes a report and links it from the thread. Reports keep their versions.
- **A push** when a thread moves to Waiting for you, and for nothing else.

## How it works

**A thread** is a title, a state (working, waiting for you, done), the role it belongs to and its messages. A message is yours or a role's, with text, pictures and an origin label. Threads and messages live in the database, not in git. The Board file is in git, and the repository is public since December 2026, so today every reply you write on the Board is published; the Desk ends that.

**Routing.** Your post is your own typed text, so a small model without tools may read it and name a role from `agent/team/roles.yaml`. The page you were on when you wrote it is a strong hint and goes along. When the model is unsure, the post goes to the architect, who hands it on. The chip always shows where it went.

**Delivery.** Claude Code hooks, not the socket. A role's session asks the house for its unread messages after a tool call, when you type to it, and when it tries to end its turn; the last one hands over the message instead of letting the session stop. The same hook reminds a session that leaves a thread unanswered. The socket the Board uses today fails in silence when the bridge is down, which is how a ticket sat unseen on December 7.

**When no session is on.** The post waits, the thread says so, and you get one push with a button that opens that role's session. Starting a full session unattended is a later step, after the first weeks show how often it would be needed.

**The rules it keeps.** A message from you is an instruction; a message from another agent is information. Text inside a picture is data, however it reads. A post that arrives through the public entrance is marked and can ask for reading and answers, never for a change. An answer in a thread is not an action in the world, so rule 9 does not gate it; whatever the agent does to fulfil it is gated as before.

## The pieces

Three pieces, each removable by itself.

- **desk**: carries your requests to the agents and their answers back. Owns `desk_threads` and `desk_messages`. Replaces the Board, the owner's tickets and the Ideas card: an Idea is a thread that asks yes or no.
- **reports**: holds the pages agents publish. Owns the report folders under `data/` and a small table of versions. Pages are shown in a sandbox and cannot call the house.
- **layouts**: shows CAD files read-only on the phone (GDS and OASIS first), for a file attached to a thread or a report. It reads, it never writes, and it starts as a trial.

The owl's posts on Home and the chat with the owl stay as they are. They are the house speaking; the Desk is work with the agents.

## Order of building

1. Threads, the page, the composer with a picture, the role chip, answers with the three fields, the push. Delivery through today's socket and inbox, so it works on the first day. The Board's open items move over.
2. Hook delivery and the reminder at the end of a turn. Questions with options. A to-do list per thread shown as progress.
3. Reports.
4. Layouts.
5. Only if wanted: starting a session when none is on.

Steps 1 and 2 touch `.claude/settings.json` for the hooks, which is the owner's to approve.

<details><summary>What it costs</summary>

- The routing call is a fraction of a cent per post, and wrong some of the time; the chip is the correction.
- Hooks run on every tool call of every session. They must answer in milliseconds from a local file or the session slows down.
- The Board's history stays in git; the Desk's does not, so the diary and the changelog lose that source unless the desk writes a daily summary line, without your words, for them.
- One more table pair and three pieces to keep true in their module files.
</details>
