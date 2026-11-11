---
name: pa-phase1-status-2026-11-09
description: Where ~/pa stood on 2026-11-10 early morning — five furniture pieces live, all timers awaiting the owner's `make install-units`
metadata:
  type: project
---

As of 2026-11-10 ~04:00 PT: furniture live = digest, markets (Twelve Data, full history, MA charts, one panel), mailbox (Gmail IMAP read-only, Haiku triage, Done/feedback, Web Push for priority >= 8, newsletters → News), games (other session), briefing (Sonnet 5.5 paragraph on Home at 06:20, speech on brand tap, follow-up chat thread under the card via /api/brief/chat, capped $0.30/day, added 2026-11-10 at the owner's request). Owner rule: no alert emails, push only. Owner's MacBook has no SSH key on pa-node-1 yet (only the `zelong-home` key is authorized; password auth off; Tailscale SSH off) — asked them to send the Mac's ed25519 public key. `.env` holds all 13 secrets incl. GMAIL_APP_PASSWORD (new), TWELVEDATA_API_KEY, VAPID_PRIVATE_KEY. Still pending: owner runs `make install-units` (enables digest, markets 14:30, mailbox */30, briefing 06:20 timers); 2026-11-10 is day 1 of 3 for Phase 1 acceptance. A second Claude session ("front end", socket 10340) owns shell styles/Home scenes; re-read shell files before editing and message it after touching base.html/home.html/sw.js/build.py.

**Why:** owner decisions and cross-session ownership aren't visible in code.
**How to apply:** on resume, check `runs` for today's digest/mailbox/briefing, and whether the timers are installed (`systemctl list-timers`). See [[pa-live-tree-parallel-sessions]].
