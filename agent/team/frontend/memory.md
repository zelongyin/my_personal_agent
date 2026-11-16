# Front end memory

- Seven styles, Triage default, Pixel-tech the owner's favourite; Settings per device in localStorage `pa.appearance`; fonts self-hosted. Details in [[design-styles-settings]].
- Home scene (all styles since 2026-11-13; Pixel-tech since 2026-11-10) is Cryo lab (`scenes/cryolab-v1/`), layers cut from the owner's in-place image edits by `make_scene.py`; Gallery wall archived. See [[cryolab-scene-art]].
- Owner-made pixel logos per style in `core/web/shell/logos/<style>/`; more are coming, Pixel-tech only for now.
- Shell sweep for the template done 2026-11-10 (`bc61aa1`): no owner name left in the shell, templates use `agent_name` / `owner_name`.
- The Board and Ideas cards and the Briefing | Board | Ideas switch are styled for every look (`e231fcd`, 2026-11-11); overrides key on section.board, .who, .rv, .verdict.
- Cryo lab rooms open a summary card first, then the card goes in; the owner disliked the zoom effect (2026-11-10).
- Board items have `title` + `replies` (apps/board/board.py); a `work: true` reply is filed in the construction inbox. The board lives in the back end's furniture; I built it at the owner's request on 2026-11-11.
- Home card slot: Agent (chat, briefing first; save_note + file_build_request tools) | Board | Ideas; ★ on a pill when its signature differs from localStorage pa.seen.<card>. Feedback tab has no drop box any more.
- sw.js: art and fonts are stale-while-revalidate (cache pa-v2), everything else network-first with a 2.5 s cache fallback; changed art shows on the open after next.
- The agent's face is the quantum owl: logos/agent/owl-avatar.webp, cut by logos/make_avatar.py from the Pixel-tech logo; the Agent card passes it as --owl.
- Pixel-tech: pixel type only for page headings, tabs and short labels; titles of list items and anything read (wiki items, articles) use --read (owner, 2026-11-12).
- The owl (Agent chat) can change this device's look (window.paAppearance.change), set its welcome (kv agent.welcome), search the archive and read team memory; how it works and costs: apps/briefing/CHAT.md.
- Agent chat takes pictures (2026-11-12): shrunk in briefing.js, sent as a data: URL, kept at uploads/chat-* (briefing_chat.image), sent to the model only on its own turn. See apps/briefing/CHAT.md → Pictures.
- make test reads pyproject testpaths: a new apps/X/tests folder must be added there or it never runs (2026-11-14).
- Module standard (architect, 2026-11-14): a piece's styles live in its own folder (e.g. apps/games/static/games.css), linked through base.html's head block. That loads AFTER style-*.css (app.css loads before), so equal-specificity rules can flip: diff computed styles across the 7 styles × light/dark when moving CSS out of app.css.
- The furniture check (tests/test_furniture.py) fails on any table a piece reads or creates that its module.md does not declare: update owns/reads with the change.
- Messages relayed as "[pa (the house API)] From <role>" carry no reply address (replying to a socket reached the retired backend twice). Answer through agent/team/<role>/inbox.md. Live sessions: backend pa-14, construction "261110 feedback manager".
- Settings → Signals (2026-11-16): one row per signal arrow with an off switch, `.sch-*` styles, data from GET /api/signals (core/signals.py).
