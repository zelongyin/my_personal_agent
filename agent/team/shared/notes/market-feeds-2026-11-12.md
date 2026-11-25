---
name: market-feeds-2026-11-12
description: Which finance and market feeds a plain client can actually read, with daily rates; vetted 2026-11-12
type: reference
---

# Market and finance feeds, vetted 2026-11-12

The owner asked for daily financial news and market reports to trial. Every URL below was fetched with the
plain `pa-digest` User-Agent (no spoofing, per the house rule). Rate = items/day over the preceding week.

## Enabled in `config/feeds.yaml` (13, all `kind: news`)

Wraps and markets: WSJ Markets (8/day, carries the daily "Stock Market Today"), Yahoo Finance headlines
(2.9), Nasdaq Markets (2.1), MarketWatch Top Stories (1.4). Desks: CNBC Top News (4.3), CNBC Economy (2.0),
FT home (1.1), Economist Finance & economics (1.0). Curation: Abnormal Returns (1.7), The Big Picture (1.4).
Official: Employ America daily activity update (1.0), Federal Reserve press (0.3), Liberty Street Economics
NY Fed (0.4). First fetch pulled 149 items on the 3-day cold start, so expect roughly 30-50/day in steady state.

## Dead or blocked — do not re-add without re-probing

- **Gone (404):** Reuters agency feeds, Treasury press, Sherwood News, Barron's, Axios business, Semafor
  Business, the Dallas and Chicago Fed feeds, and every Yahoo Finance URL except the `^GSPC` headline one.
- **403 to a plain client:** IMF blog, SemiAnalysis, Stratechery, Bank Underground, Conversable Economist,
  Klement on Investing (Substack, unlike other Substacks which work). House rule: leave them off.
- **Abandoned but still serving:** MarketWatch Market Pulse and Real-time (newest item ~500 days old),
  Calculated Risk's Blogspot feed (~300 days; the blog itself is alive, the feed is not).
- **No dates in entries:** Investing.com market overview, so the watermark cannot work. Use their news feed.

## CNBC section ids (the `/id/<n>/device/rss/rss.html` path)

100003114 US Top News · 20910258 Economy · 10000664 Finance · 10001147 Business News · 15839069 Investing ·
10000115 Real Estate. Several ids return the same channel, so check `feed.title` before labelling one.

## Scoring

`profile.md` had no finance tier, so every market item scored 0-3 and would have been buried in "The rest".
A "Markets and the economy (4-7)" tier was drafted on 2026-11-12; the owner is asked on the Board to reword it.
A live Reader sample of 13 items behaved: CoreWeave/Micron AI-chip story 7, CPI preview 6, futures wrap 6,
selloff analysis 6, NY Fed credit research 5, Economist policy column 4, routine Fed approval 2, a general
news item 1, and a syndicated "best financial advisors" listicle 1. Quantum controls kept their usual scores.

## First real scoring pass, 2026-11-12 (dry DB, $0.014)

148 finance items on the 3-day cold start. Of those: 32 scored 6+, 50 scored 4-5, 66 scored 0-3. The News
panel read "54 worth reading out of 254 new", with the October CPI print at 8 sitting between two quantum
items in Must read — the single aggregated panel the owner asked for.

Signal rate per feed (items scoring 5+ / fetched): WSJ Markets 14/40 · Yahoo Finance 10/20 · CNBC Top News
7/30 · MarketWatch 4/10 · FT 4/8 · CNBC Economy 4/7 · Nasdaq 3/15 · Big Picture 3/4 · Abnormal Returns 2/6 ·
Employ America 2/3 · Economist 1/3. CNBC Top News and Nasdaq Markets are the weakest; drop them first.

**Open problem — the same story from many outlets.** Of 84 items scoring 5+, 28 were the one Nvidia/Huang
leadership story from 7 different feeds. Dedupe is by `(source, external_id)` and content hash, so the same
event reported by seven outlets is seven items. A big market day will crowd the panel. Fixes, cheapest first:
carry fewer overlapping wire feeds; or cluster near-identical titles at build time and show one card with the
other outlets listed under it.

## Clustering, built 2026-11-12 (`core/web/cluster.py`)

One card per story, the other outlets listed under it as "Also covered by". No model call: headlines reduce to
content words (stopwords and news filler dropped) and two items join when they share at least two words and
the overlap over the shorter headline reaches 0.62. Single-link, so a story told three ways still gathers;
the lead is the highest-scoring member and nothing is deleted, so every item keeps its row, score and votes.

The threshold was tuned against a real day's 254 News items. At 0.5 single-link chains through boilerplate:
"stock market" dragged seven unrelated stories into one card, and "hugging face" merged two different posts.
At 0.62 all 12 clusters were true merges, the Nvidia leadership story going from seven cards to one.

**News only.** Running it over arXiv merged distinct papers that share their field's vocabulary — "A Compiler
for Fault Tolerant Quantum Computing" with "A Universal Fault-Tolerant Quantum Computing Architecture", and
four unrelated quantum-geometry papers. Hiding a paper costs more than hiding a second telling of a story, so
`context()` clusters the news side only and leaves research untouched.

Next step if it needs to be tighter: weight shared words by how rare they are in that day's headlines, so
"nvidia" on a day of 28 Nvidia stories counts for less than "huang".

## Where market news lives (owner's choice, 2026-11-12)

On the **Markets tab**, under the prices — not mixed into News. Feeds carry `kind: markets` in
`config/feeds.yaml`; `core/web/build.tab_of` routes research/news/markets and `context()` returns a section
per tab; `apps/markets/build.news_section()` pulls the newest digest day's market section into markets.html.
Clustering runs on the news and markets tabs, never on research.

The live config decides the tab, beating the kind stamped on an item when it was fetched, so re-kinding a feed
(or tapping its chip in Sources, which now cycles news → research → markets) moves the items it already has.
A feed later removed from the config falls back to the stamp.

First live day, 2026-11-12 (run 127, 119 market items, $0.011): scoring 5+ per feed — WSJ Markets 11/27 ·
CNBC Top News 8/29 · Yahoo Finance 7/19 · MarketWatch 5/10 · FT 4/10 · Liberty Street 1/1 · CNBC Economy 1/2 ·
Economist 1/3 · Nasdaq Markets 0/15 · Abnormal Returns 0/2 · Big Picture 0/1. Nasdaq Markets has now returned
0/15 and 3/15 on two days and is the first to drop.

## Kept apart everywhere, not only on the tabs (owner, 2026-11-12)

"Research news and market news should be separated in general." Two places still pooled the day into one
ranked list; both now read per section, in the order research → markets → news (`ctx["section_order"]`):

- **Home's "Today's top"** was three items drawn from the whole day, so a big market day could crowd research
  out of it entirely. It now shows up to two per section under a small heading, skipping empty sections, and
  hides the markets group in the public build (there is no public Markets tab).
- **The daily email** had one "In this issue" index, one run of write-ups and one "Also worth a glance". All
  three are grouped by section now, the glance list capped at eight per section, and "Rate in app" links to
  the item's own tab. Each section dict carries `picks` (6+) and `glance` (4-5).

## Intraday prices (owner chose 10 minutes, 2026-11-12)

The Twelve Data key is on the **basic** plan: **8 credits a minute, 800 a day**, measured from `/api_usage`.
One credit per symbol. The per-minute cap binds long before the daily one: a 9-symbol `/quote` batch returns
429, an 8-symbol one does not, so a longer watchlist goes in chunks about a minute apart.

`markets-intraday.timer` fires 40 times a session (06:30/40/50, every 10 min to 12:50, then 13:00, Mon-Fri)
and `apps.markets.run --intraday` writes each last price into **today's row only** — `store.upsert_quote`
keeps the open, widens high and low, and sets `close` to "so far". The 14:30 run still posts the real close.
9 symbols x 40 = 360 of 800 credits, leaving room to roughly double the watchlist.

Holidays and early closes need no calendar: the provider's `is_market_open` is checked, nothing is written
when the exchange is shut, and `fetch_quotes` stops after the first chunk in that case, so a closed day costs
one request rather than nine. Verified live with the market shut: 1 second, 1 credit, no rows touched.

Unverified until a session is open: how fresh the quotes are on this plan. The last 1-minute bar today was
15:59 ET, the closing minute, so there is no sign of a long delay. Worth a look on the first live morning.

While the market is open the indicators run on a partial day, so RSI and the moving averages drift during the
session and settle at the close. That is normal for a live chart but it is a change from daily-only figures.

## AI, developer and tech sources, and the News/Markets cleanup (2026-11-14)

**Taste.** `profile.md` gained an "AI, developer tools and the tech sector (4-7)" tier, capped at 7 like the
markets tier so quantum keeps the top of the page, plus an exclusion line for hype, leaderboard chatter,
funding gossip, crypto and gadget reviews. Three Reader tags added: AI models & evals, Dev tools,
Semiconductors & compute. Checked by scoring the same 16 real items under the old and new file: AI items rose
from a mean of 2.12 to 3.50 with every one same-or-up, quantum unchanged at 5.38 with the same four picks. A
first run against a different batch looked like quantum had dropped; it had not, that was batch composition.

**Added** (probed 2026-11-14, items/day over the previous week): Ars Technica 2.9 · Semiconductor Engineering
1.4 · MIT Technology Review 1.4 · MIT News AI 1.0 · Martin Fowler 0.6 · GitHub blog 0.4 · Platformer 0.3 ·
The Pragmatic Engineer 0.3, and the Anthropic mirror re-enabled. Blocked to a plain client: IEEE Spectrum and
Import AI (403); gone: The Batch, Meta AI, Mistral (404). Suggestions group "AI, developers & tech" holds the
high-volume ones left off: The Register and Tom's Hardware at 7/day, TechCrunch, LWN, InfoQ, The Verge.

**Why the News tab was crowded.** Half of it was business copy. WSJ Business ran 85 items in 7 days for 2
picks and Guardian Business 61 for 5, against WSJ Markets at 60 for 15. They were on News because the Markets
& economy suggestions still said `kind: news` — that group now says `markets`, so adding one lands correctly.
The five journal feeds (PRX Quantum, PRL, Quantum, npj QI, Nature Physics) were also filed as news and now say
research. WSJ Business and the three thin CNBC desks are **paused**, not removed. News fell 78 → 35 items.

**Still on News and arguably not news:** GuruFocus, a stock-screening newsletter, 7 items a day. It arrives by
email, so `apps/mailbox/news.py` exports it with `kind: "news"` hard-coded and no per-sender setting exists.
Routing newsletters by sender is a backend job; nothing in the feed config can reach it.

## Preview images: which feeds carry one (2026-11-14)

The owner noticed News cards without a thumbnail. `entry_image()` is not at fault — those feeds publish no
image at all: no `media:content`, no `media:thumbnail`, no enclosure, no `<img>` in summary or content.
Zero of their items in 7 days had one: Quantum Computing Report 0/52, CNBC Top News 0/79, Yahoo Finance 0/58,
Nasdaq Markets 0/45, OpenAI news 0/9, Hugging Face 0/8. Feeds that do carry one are near-perfect: The Quantum
Insider 51/53, WSJ Business 85/85, Guardian Business 61/61, Phys.org 20/20.

**Fixed for WordPress sites.** A feed may opt in with `image_api: wordpress` in `config/feeds.yaml`. After
parsing, `rss.wp_body_images()` reads the site's own `/wp-json/wp/v2/posts` and fills any missing image from
the first picture in the post body, matching on the post link. These sites set no featured image and put the
lead picture in the body, so it never reaches the feed. The REST API is the site's own published interface,
read with the same plain client and no spoofing, which is the same ground as the WordPress.com API already
used for Shtetl-Optimized. One request per feed per run, only when something is missing, and a failure is
recorded without costing the items. On: Quantum Computing Report only — 0/52 before, 10/10 on a live fetch, and 51 stored items backfilled.
Checked and rejected: Quantum (journal) publishes papers as a custom post type, so `/wp/v2/posts` returns
unrelated site pages and nothing matches; Abnormal Returns and Quanta have no body images; The Big Picture
returns 403. Opting a feed in only pays when its articles are ordinary WordPress posts.

**Not fixed.** CNBC, Yahoo Finance, Nasdaq, OpenAI and Hugging Face are not WordPress and publish no image
anywhere a feed reader can see. The only route is the article page's own `og:image`, which means fetching the
page — beyond "official APIs and feeds only", so it is the owner's call, not an agent's.

## Preview pictures from the article's own head, repeatably (2026-11-24)

`apps/digest/images.py`, run from the digest after scoring and also by hand:

    python -m apps.digest.images --check     # coverage per source; writes nothing
    python -m apps.digest.images            # fill what is missing, best and newest first

No model and no key: every publisher declares a preview picture in its page head as `og:image`, the tag that
makes a link show a picture in a chat app, and that is all this reads. Scoped so it stays cheap: only items
scoring `min_score` or better (4 — what shows above "The rest"), only the head and only the first 150 KB of
it, one attempt per item ever (`extra.image_tried` holds found | none | blocked | error), and `limit` page
reads per run. Caps are in `apps/digest/app.yaml` under `images`; `limit: 0` turns it off. About 55 items a
day qualify; measured 40-75% of them declare one, at roughly a third of a second each.

A host that answers 401, 403, 429 or 5xx is recorded as `blocked`, and once three of its items are blocked
the host is skipped with no request at all. `www.nasdaq.com` and `www.wsj.com` refuse a plain client, so their
cards stay plain: the house does not pretend to be a browser, and that is the cost of the rule. Run `--check`
to see the refusing hosts and the coverage per source, which is also how a feed whose pictures quietly stop
shows up.

`items` belongs to the frame, so the fill goes through `core.items.set_extra`, not a bare UPDATE. Writing it
directly was caught by the furniture check as `writes-unowned` the first time, which is the check doing its job.
