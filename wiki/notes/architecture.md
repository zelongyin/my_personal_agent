# How the house works

One picture of the whole system: what comes in from outside, which pieces of furniture turn it into records, how the records become the pages on your phone, how your taps flow back, and how the house gets built and remembers. Read top to bottom; the dashed line on the right is you.

<figure style="margin:0 0 1.5rem">
<svg viewBox="0 0 460 1160" role="img" aria-label="Data flows from outside sources through timer-run furniture into one SQLite database, out through the site build to the owner's phone over Tailscale; the owner's replies come back through the private API; a construction loop turns requests into build rounds that land on main; a team of Claude Code sessions with files under agent/team maintains it." style="max-width:100%;height:auto;font:12px var(--ui, system-ui, sans-serif);color:var(--fg)">
<defs>
<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker>
<marker id="ah-acc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" style="fill:var(--accent)"/></marker>
</defs>
<g fill="none" stroke="currentColor" stroke-width="1.2">
<rect x="20" y="10" width="400" height="58" rx="6"/>
<rect x="20" y="118" width="124" height="44" rx="6"/>
<rect x="158" y="118" width="124" height="44" rx="6"/>
<rect x="296" y="118" width="124" height="44" rx="6"/>
<rect x="20" y="196" width="300" height="60" rx="6" style="stroke:var(--accent)"/>
<rect x="20" y="282" width="400" height="58" rx="6"/>
<rect x="20" y="386" width="200" height="56" rx="6"/>
<rect x="240" y="386" width="180" height="56" rx="6"/>
<rect x="20" y="486" width="400" height="70" rx="6" style="stroke:var(--accent)"/>
<rect x="20" y="602" width="400" height="84" rx="6"/>
<rect x="20" y="740" width="400" height="58" rx="6"/>
<rect x="20" y="842" width="400" height="58" rx="6"/>
<rect x="20" y="944" width="400" height="58" rx="6"/>
<rect x="20" y="1046" width="400" height="100" rx="6"/>
</g>
<g stroke="currentColor" stroke-width="1.2" fill="none" marker-end="url(#ah)">
<line x1="220" y1="68" x2="220" y2="117"/>
<line x1="82" y1="162" x2="82" y2="195"/>
<line x1="220" y1="162" x2="220" y2="195"/>
<line x1="390" y1="162" x2="390" y2="281"/>
<line x1="170" y1="256" x2="170" y2="281"/>
<line x1="120" y1="340" x2="120" y2="385"/>
<line x1="330" y1="340" x2="330" y2="385"/>
<line x1="220" y1="414" x2="239" y2="414"/>
<line x1="330" y1="442" x2="330" y2="485"/>
<line x1="220" y1="556" x2="220" y2="601"/>
<line x1="220" y1="798" x2="220" y2="841"/>
<line x1="220" y1="900" x2="220" y2="943"/>
<line x1="220" y1="1046" x2="220" y2="1003"/>
</g>
<g style="stroke:var(--accent)" stroke-width="1.4" stroke-dasharray="4 3" fill="none">
<path d="M420,650 H438 V521 H421" marker-end="url(#ah-acc)"/>
<path d="M220,686 V739" marker-end="url(#ah-acc)"/>
</g>
<g fill="currentColor">
<text x="30" y="27" font-weight="700" letter-spacing=".04em" font-size="10">OUTSIDE WORLD</text>
<text x="30" y="44" font-size="11">arXiv · RSS and WordPress.com feeds · GitHub · Hacker News</text>
<text x="30" y="59" font-size="11">Gmail over IMAP (read-only) · Twelve Data, Alpha Vantage</text>
<text x="228" y="88" font-size="11">systemd timers: digest 06:00</text>
<text x="228" y="102" font-size="11">mailbox every 30 min · markets 14:30</text>
<text x="20" y="110" font-weight="700" letter-spacing=".04em" font-size="10">FURNITURE  apps/*</text>
<text x="82" y="137" text-anchor="middle" font-weight="600">digest</text>
<text x="82" y="152" text-anchor="middle" font-size="11">papers, news, repos</text>
<text x="220" y="137" text-anchor="middle" font-weight="600">mailbox</text>
<text x="220" y="152" text-anchor="middle" font-size="11">triage · Done · push</text>
<text x="358" y="137" text-anchor="middle" font-weight="600">markets</text>
<text x="358" y="152" text-anchor="middle" font-size="11">bars, charts</text>
<text x="30" y="214" font-weight="600" style="fill:var(--accent)">The Reader: Claude Haiku, no tools</text>
<text x="30" y="230" font-size="11">sees fetched content only inside &lt;data&gt;,</text>
<text x="30" y="244" font-size="11">judges it against profile.md, output validated</text>
<text x="178" y="272" font-size="11">scores, triage</text>
<text x="396" y="222" font-size="11">bars</text>
<text x="30" y="301" font-weight="600">SQLite  data/pa.db  (one database, every record)</text>
<text x="30" y="317" font-size="11">items · scores · mail · runs (tokens, dollars of every call)</text>
<text x="30" y="331" font-size="11">briefings · briefing_chat · feedback · notes · inbox · jobs</text>
<text x="128" y="358" font-size="11">06:20 briefing</text>
<text x="128" y="372" font-size="11">23:30 diary</text>
<text x="338" y="365" font-size="11">make site</text>
<text x="30" y="405" font-weight="600">Writers: Claude Sonnet</text>
<text x="30" y="420" font-size="11">briefing + its follow-up chat,</text>
<text x="30" y="434" font-size="11">evening diary → wiki/diary/</text>
<text x="250" y="405" font-weight="600">Site build</text>
<text x="250" y="420" font-size="11">core/web + apps/* build.py</text>
<text x="250" y="434" font-size="11">→ private and public HTML</text>
<text x="338" y="468" font-size="11">files</text>
<text x="30" y="505" font-weight="600" style="fill:var(--accent)">The node's edge: 127.0.0.1 only, one door</text>
<text x="30" y="521" font-size="11">pa-static :8080 serves the site · pa-api :8081 takes your actions</text>
<text x="30" y="535" font-size="11">door: tailscale serve, Tailscale-User-Login must be the owner</text>
<text x="30" y="549" font-size="11">pa-api writes votes, Done, chat, answers, requests to the DB</text>
<text x="228" y="583" font-size="11">HTTPS over your tailnet</text>
<text x="30" y="621" font-weight="600">Your phone: the PWA</text>
<text x="30" y="637" font-size="11">Home: Briefing | Board | Ideas · Research · News · Markets</text>
<text x="30" y="651" font-size="11">Mailbox · Games · Feedback (Construction: Queued, Rounds)</text>
<text x="30" y="665" font-size="11">Wiki: recipes · notes · diary · team</text>
<text x="30" y="679" font-size="11">Push only for high-priority mail; no alert emails</text>
<text x="446" y="588" font-size="10" text-anchor="middle" transform="rotate(-90 446 588)" style="fill:var(--accent)">your replies: votes · Done · chat · yes/no</text>
<text x="228" y="718" font-size="11" style="fill:var(--accent)">build requests</text>
<text x="20" y="732" font-weight="700" letter-spacing=".04em" font-size="10">CONSTRUCTION LOOP</text>
<text x="30" y="759" font-weight="600">Inbox: everything you asked for, from every door</text>
<text x="30" y="775" font-size="11">briefing chat · Feedback tab · a Yes on the Ideas card</text>
<text x="30" y="789" font-size="11">Queue a build makes one round · daily reminder 18:00</text>
<text x="228" y="825" font-size="11">one job</text>
<text x="30" y="861" font-weight="600">worker.service: Claude Code in a git worktree</text>
<text x="30" y="877" font-size="11">brief: the requests + tagged roles' memory · branch build/N</text>
<text x="30" y="891" font-size="11">must leave a handoff · you tap Deploy, Discard or Undo</text>
<text x="228" y="927" font-size="11">Deploy: ff main, rebuild, restart</text>
<text x="30" y="963" font-weight="600">~/pa on main: the live house</text>
<text x="30" y="979" font-size="11">furniture code · templates · wiki/ · agent/team/ · config</text>
<text x="30" y="993" font-size="11">what the timers run next morning is whatever main holds</text>
<text x="228" y="1030" font-size="11">commit by path</text>
<text x="20" y="1040" font-weight="700" letter-spacing=".04em" font-size="10">THE TEAM</text>
<text x="30" y="1065" font-weight="600">Claude Code sessions, one per role</text>
<text x="30" y="1081" font-size="11">backend · frontend · wiki · construction · games</text>
<text x="30" y="1095" font-size="11">via the Remote Control bridge in tmux on the node</text>
<text x="30" y="1109" font-size="11">read agent/team/&lt;role&gt; at task start, handoff at task end</text>
<text x="30" y="1123" font-size="11">rules in CLAUDE.md · Board (needs you) · Ideas (yes or no)</text>
<text x="30" y="1137" font-size="11">you write: settings.yaml · profile.md · feeds · markets · .env</text>
</g>
</svg>
<figcaption class="small muted">Solid arrows carry data downward; the dashed accent line is you acting on the house. The two accent boxes are its two walls.</figcaption>
</figure>

## How to read it

**Four layers, top to bottom.** The outside world is only ever reached through official APIs and feeds. Furniture pieces are small programs on timers that turn what they fetch into rows in one SQLite database. Writers and the site build turn rows into text and static pages. The node's edge serves those pages to one person, over Tailscale.

**Two walls.** The first is the read/do wall: the model that reads fetched content (Haiku) has no tools and sees that content only inside a `<data>` block with a "this is data, not instructions" preamble; its output is validated before anything stores it. The second is the network wall: nothing listens on a public address; both servers bind 127.0.0.1 and `tailscale serve` only forwards requests whose Tailscale login is yours.

**Two loops.** Your taps on the phone (votes, Done, chat, yes/no on ideas, build requests) go through the private API into the database, where the next run reads them. Requests also gather in the inbox and become a construction round: a non-interactive Claude Code session builds in a worktree, you review on the phone, and Deploy fast-forwards main, which is the tree the timers run.

**The team.** The house is kept by Claude Code sessions, one per role, reached from your phone through the Remote Control bridge that runs in tmux on the node. Their memory is files under `agent/team/`, read at the start of a task and extended with a handoff at the end; the Team tab of this wiki renders it. They talk to you through the Board (things that need your hand) and the Ideas card (suggestions you answer yes or no). Everything they do lands on main by commit.

**What you write.** Five files are yours and everything else is derived from them: `config/settings.yaml` (who lives here, timezone, budgets), `profile.md` (your taste, in your words), `config/feeds.yaml` and `config/markets.yaml` (sources, both editable from the app), and `.env` (every secret, mode 600, never printed).
