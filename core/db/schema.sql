-- pa: data model (BRIEF §4, ADDENDUM 01 §C). Applied by core/db/__init__.py; idempotent.
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
  version     INTEGER NOT NULL,
  applied_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- Furniture registry, built from apps/*/app.yaml.
CREATE TABLE IF NOT EXISTS apps (
  name        TEXT PRIMARY KEY,
  enabled     INTEGER NOT NULL DEFAULT 1,
  schedule    TEXT,
  last_run_id INTEGER
);

-- The archive: every fetched item, kept forever. Never delete rows.
CREATE TABLE IF NOT EXISTS items (
  id            INTEGER PRIMARY KEY,
  app           TEXT NOT NULL,
  source        TEXT NOT NULL,
  external_id   TEXT NOT NULL,
  url           TEXT NOT NULL,
  title         TEXT NOT NULL,
  abstract      TEXT,
  authors       TEXT,                -- JSON array
  published_at  TEXT,                -- ISO-8601 UTC
  fetched_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  content_hash  TEXT NOT NULL,
  raw           TEXT,                -- original payload, JSON
  UNIQUE (app, source, external_id)
);
CREATE INDEX IF NOT EXISTS items_published      ON items (published_at);
CREATE INDEX IF NOT EXISTS items_source_pub     ON items (source, published_at);
CREATE INDEX IF NOT EXISTS items_hash           ON items (content_hash);

-- Full-text search over the archive (FTS5, external content).
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
  title, abstract, content='items', content_rowid='id', tokenize='unicode61'
);
CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
  INSERT INTO items_fts(rowid, title, abstract) VALUES (new.id, new.title, new.abstract);
END;
CREATE TRIGGER IF NOT EXISTS items_au AFTER UPDATE OF title, abstract ON items BEGIN
  INSERT INTO items_fts(items_fts, rowid, title, abstract) VALUES ('delete', old.id, old.title, old.abstract);
  INSERT INTO items_fts(rowid, title, abstract) VALUES (new.id, new.title, new.abstract);
END;

-- Optional pre-filter (Phase 2.2). Unused until settings.rank.embeddings is true.
CREATE TABLE IF NOT EXISTS embeddings (
  item_id   INTEGER NOT NULL REFERENCES items(id),
  model     TEXT NOT NULL,
  vector    BLOB NOT NULL,
  PRIMARY KEY (item_id, model)
);

-- One pipeline run (scheduled, manual, rerank, dry).
CREATE TABLE IF NOT EXISTS runs (
  id           INTEGER PRIMARY KEY,
  app          TEXT NOT NULL,
  kind         TEXT NOT NULL DEFAULT 'daily',   -- daily | rerank | dry
  started_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  finished_at  TEXT,
  status       TEXT NOT NULL DEFAULT 'running', -- running | ok | partial | failed
  n_items      INTEGER NOT NULL DEFAULT 0,
  n_new        INTEGER NOT NULL DEFAULT 0,
  tokens_in    INTEGER NOT NULL DEFAULT 0,
  tokens_out   INTEGER NOT NULL DEFAULT 0,
  cost_usd     REAL    NOT NULL DEFAULT 0,
  error        TEXT,
  watermarks   TEXT,                              -- JSON: per-source "complete until"
  notified_at  TEXT                               -- when the daily email for this run went out
);
CREATE INDEX IF NOT EXISTS runs_app_started ON runs (app, started_at);

-- Scores are per run and never overwritten.
CREATE TABLE IF NOT EXISTS scores (
  id             INTEGER PRIMARY KEY,
  item_id        INTEGER NOT NULL REFERENCES items(id),
  run_id         INTEGER NOT NULL REFERENCES runs(id),
  score          INTEGER NOT NULL CHECK (score BETWEEN 0 AND 10),
  reason         TEXT,
  tags           TEXT,                -- JSON array
  forced         INTEGER NOT NULL DEFAULT 0,  -- matched an always-include rule
  model          TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  UNIQUE (item_id, run_id)
);
CREATE INDEX IF NOT EXISTS scores_run_score ON scores (run_id, score);

-- Owner's votes.
CREATE TABLE IF NOT EXISTS feedback (
  id          INTEGER PRIMARY KEY,
  item_id     INTEGER NOT NULL REFERENCES items(id),
  verdict     INTEGER NOT NULL CHECK (verdict IN (-1, 0, 1)),  -- -1 not useful, 0 skip, +1 useful
  note        TEXT,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS feedback_item ON feedback (item_id);  -- one current opinion per item

-- The resident's work.
CREATE TABLE IF NOT EXISTS jobs (
  id              INTEGER PRIMARY KEY,
  kind            TEXT NOT NULL,       -- repo-change | explain-html | explain-video | rerank | query
  app             TEXT,
  item_id         INTEGER REFERENCES items(id),
  payload         TEXT,                -- JSON
  status          TEXT NOT NULL DEFAULT 'queued',
                  -- queued | running | awaiting_approval | done | failed | discarded
  budget_tokens   INTEGER,
  budget_seconds  INTEGER,
  attempts        INTEGER NOT NULL DEFAULT 0,
  output_path     TEXT,
  cost_usd        REAL NOT NULL DEFAULT 0,
  error           TEXT,
  created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  started_at      TEXT,
  finished_at     TEXT
);
CREATE INDEX IF NOT EXISTS jobs_status ON jobs (status, created_at);

-- Every owner message, whatever door it came through.
CREATE TABLE IF NOT EXISTS inbox (
  id            INTEGER PRIMARY KEY,
  door          TEXT NOT NULL,         -- web | slack | telegram
  door_user_id  TEXT NOT NULL,
  text          TEXT NOT NULL,
  attachments   TEXT,                  -- JSON
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  handled_at    TEXT,
  job_id        INTEGER REFERENCES jobs(id)
);

-- The dialogue, across doors.
CREATE TABLE IF NOT EXISTS conversation (
  id          INTEGER PRIMARY KEY,
  inbox_id    INTEGER REFERENCES inbox(id),
  role        TEXT NOT NULL CHECK (role IN ('owner','resident','system')),
  text        TEXT NOT NULL,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- profile.md history; automatic rewrites need owner approval.
CREATE TABLE IF NOT EXISTS profile_versions (
  id          INTEGER PRIMARY KEY,
  content     TEXT NOT NULL,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  approved    INTEGER NOT NULL DEFAULT 0,
  note        TEXT
);

-- Per-source incremental-fetch state ("complete until" watermark).
CREATE TABLE IF NOT EXISTS source_state (
  app         TEXT NOT NULL,
  source      TEXT NOT NULL,
  watermark   TEXT,                 -- ISO-8601 UTC; everything published before it has been fetched
  last_ok_at  TEXT,
  last_error  TEXT,
  PRIMARY KEY (app, source)
);

-- Owner's dropped content: things they liked (text, links, images). Taste signal; private only.
CREATE TABLE IF NOT EXISTS notes (
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('text','link','image')),
  text        TEXT,
  url         TEXT,
  file_path   TEXT,                 -- relative to data/site/private/ (images)
  mime        TEXT,
  door        TEXT NOT NULL DEFAULT 'web',
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  deleted_at  TEXT
);
CREATE INDEX IF NOT EXISTS notes_created ON notes (created_at);

-- Daily OHLCV for the markets furniture. One row per (symbol, date); never deleted.
CREATE TABLE IF NOT EXISTS prices (
  symbol  TEXT NOT NULL,
  date    TEXT NOT NULL,              -- YYYY-MM-DD (exchange local)
  open    REAL, high REAL, low REAL, close REAL NOT NULL,
  volume  INTEGER,
  PRIMARY KEY (symbol, date)
);

-- Mailbox furniture (apps/mailbox): one row per fetched message, keyed to its items row (app='mailbox').
-- Bodies are private; never built into the public site.
CREATE TABLE IF NOT EXISTS mail (
  item_id      INTEGER PRIMARY KEY REFERENCES items(id),
  account      TEXT NOT NULL,                 -- gmail address the message was fetched from
  folder       TEXT NOT NULL DEFAULT 'INBOX',
  uidvalidity  INTEGER NOT NULL,
  uid          INTEGER NOT NULL,
  thread_id    TEXT,
  message_id   TEXT,
  from_addr    TEXT,
  from_name    TEXT,
  to_addrs     TEXT,                          -- JSON array
  list_id      TEXT,                          -- List-Id header when present (newsletters)
  labels       TEXT,                          -- JSON array of Gmail labels
  body_text    TEXT,
  body_html    TEXT,
  kind         TEXT,                          -- personal | work | action | newsletter | notification | promotion | other
  priority     INTEGER,                       -- 0-10 from the Reader
  summary      TEXT,                          -- one line from the Reader
  needs_reply  INTEGER NOT NULL DEFAULT 0,
  status       TEXT NOT NULL DEFAULT 'open',  -- open | done
  done_at      TEXT,
  alerted_at   TEXT,
  news_at      TEXT,                          -- when links were exported to the digest (newsletters)
  rules        TEXT,                          -- the owner's mail rules this message matched (JSON ids, apps/mailbox/rules.py)
  rule_push    INTEGER NOT NULL DEFAULT 0,    -- 1 when one of them asks for a push
  created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE (account, folder, uidvalidity, uid)
);
CREATE INDEX IF NOT EXISTS mail_status ON mail (status, priority);

-- Web Push subscriptions of the owner's installed app(s). One row per browser/device; dropped when the push
-- service says the subscription is gone (404/410).
CREATE TABLE IF NOT EXISTS push_subscriptions (
  id          INTEGER PRIMARY KEY,
  endpoint    TEXT NOT NULL UNIQUE,
  sub         TEXT NOT NULL,                 -- full PushSubscription JSON (endpoint, keys.p256dh, keys.auth)
  label       TEXT,                          -- user agent, for the Settings list
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  last_ok_at  TEXT,
  failures    INTEGER NOT NULL DEFAULT 0
);

-- Every push the house sent (core/notify/push.send), so past notifications can be looked back on (Settings, Notifications).
CREATE TABLE IF NOT EXISTS push_log (
  id          INTEGER PRIMARY KEY,
  title       TEXT NOT NULL,
  body        TEXT,
  url         TEXT,
  tag         TEXT,
  delivered   INTEGER NOT NULL DEFAULT 0,
  failed      INTEGER NOT NULL DEFAULT 0,
  at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- Morning briefing (apps/briefing): one paragraph per local day, written by a stronger model from everything
-- the house knows. Private only (it draws on mail).
CREATE TABLE IF NOT EXISTS briefings (
  day          TEXT PRIMARY KEY,              -- local date YYYY-MM-DD
  headline     TEXT NOT NULL,
  text         TEXT NOT NULL,
  model        TEXT,
  prompt_version TEXT,
  cost_usd     REAL NOT NULL DEFAULT 0,
  context      TEXT,                          -- JSON: what it was built from (counts + ids), for traceability
  data         TEXT,                          -- the material the writer saw, so follow-up questions read the same day
  created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- Follow-up conversation under a briefing (apps/briefing/chat.py): the owner asks, the agent answers from that day's
-- material. Turns are stored in pairs (owner, agent); cost is per agent turn and capped per day in app.yaml.
CREATE TABLE IF NOT EXISTS briefing_chat (
  id          INTEGER PRIMARY KEY,
  day         TEXT NOT NULL REFERENCES briefings(day),
  role        TEXT NOT NULL CHECK (role IN ('owner','agent')),
  text        TEXT NOT NULL,
  model       TEXT,
  cost_usd    REAL NOT NULL DEFAULT 0,
  tokens_in   INTEGER,
  tokens_out  INTEGER,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  archived_at TEXT,  -- set when the owner starts a new conversation; the old one is kept as history
  image       TEXT   -- a picture the owner sent with this turn (site-relative path under uploads/, private)
);
CREATE INDEX IF NOT EXISTS briefing_chat_day ON briefing_chat(day, id);

-- Calendar cache (apps/calendar): the fetched window of the owner's CalDAV calendars, replaced on every sync.
CREATE TABLE IF NOT EXISTS events (
  id            INTEGER PRIMARY KEY,
  calendar      TEXT NOT NULL,                  -- display name of the calendar
  uid           TEXT NOT NULL,
  recurrence_id TEXT NOT NULL DEFAULT '',       -- one row per expanded occurrence
  summary       TEXT, location TEXT, description TEXT, url TEXT, status TEXT,
  all_day       INTEGER NOT NULL DEFAULT 0,
  start_utc     TEXT NOT NULL,                  -- ISO UTC for timed events, YYYY-MM-DD for all-day
  end_utc       TEXT,                           -- exclusive
  href          TEXT, etag TEXT,
  priority      INTEGER,                       -- from the calendar policy (apps/calendar/policy.py); NULL = not ranked yet
  reason        TEXT,
  fetched_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(calendar, uid, recurrence_id)
);
CREATE INDEX IF NOT EXISTS events_start ON events(start_utc);

-- The policy's verdicts, one per (calendar, event, wording) and policy version, so each event costs one Reader call ever.
CREATE TABLE IF NOT EXISTS event_scores (
  id           INTEGER PRIMARY KEY,
  calendar     TEXT NOT NULL,
  uid          TEXT NOT NULL,
  summary_hash TEXT NOT NULL,
  priority     INTEGER NOT NULL,
  reason       TEXT,
  policy_hash  TEXT NOT NULL,
  model        TEXT,
  scored_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS event_scores_key ON event_scores(calendar, uid, policy_hash);

-- Every change the house made to the owner's calendars (apps/calendar/write.py): the record of its outward actions.
-- The owner's highlight on one event occurrence, shown on the Calendar page (owner, 2026-11-17: "highlight events that
-- require actions"). Kept here, not at Google, so it works on read-only calendars and survives every sync.
CREATE TABLE IF NOT EXISTS event_marks (
  key        TEXT PRIMARY KEY,                  -- calendar|uid|start_utc (build.mark_key)
  color      TEXT NOT NULL,                     -- red | amber | yellow | green | blue | violet | none (no colour, over a calendar default)
  summary    TEXT,
  at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- The owner's verdict on an event the mail pipeline put on the calendar (From the agent): was it worth adding?
-- One current row per event, collected as preference data for the mailbox's event finder (apps/mailbox/events.py).
CREATE TABLE IF NOT EXISTS event_feedback (
  google_id  TEXT PRIMARY KEY,                  -- events.href
  item_id    INTEGER,                           -- the mail it came from (mail_events.item_id), when known
  calendar   TEXT,
  summary    TEXT,
  verdict    INTEGER NOT NULL CHECK (verdict IN (-1, 0, 1)),  -- 1 good to add, -1 not for me, 0 a note only
  note       TEXT,
  at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS event_writes (
  id         INTEGER PRIMARY KEY,
  action     TEXT NOT NULL,                     -- add | edit
  calendar   TEXT NOT NULL,
  google_id  TEXT,                              -- the event's id at Google
  before     TEXT,                              -- JSON of the local row before an edit
  after      TEXT NOT NULL,                     -- JSON of what was written
  by_login   TEXT,
  at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  source     TEXT                               -- who drafted it: owl (the chat, confirmed by the owner), page (the Calendar page), mailbox
);

-- Small state the house keeps between runs (e.g. when the construction reminder last fired).
CREATE TABLE IF NOT EXISTS kv (
  key         TEXT PRIMARY KEY,
  value       TEXT,
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- Events the house copied from mail into the owner's "From mail" Google calendar (apps/mailbox/events.py): one row per
-- message handled, so a message is never written twice. google_id '' = nothing written (a past date, or a duplicate).
CREATE TABLE IF NOT EXISTS mail_events (
  item_id     INTEGER PRIMARY KEY REFERENCES mail(item_id),
  calendar    TEXT NOT NULL,
  google_id   TEXT NOT NULL DEFAULT '',
  event       TEXT NOT NULL,              -- the draft as written (JSON)
  note        TEXT,                       -- why nothing was written, when google_id is ''
  at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- The calendar's once-a-day pushes (apps/calendar/notify.py): one row per local day and kind, so a notice is never repeated.
CREATE TABLE IF NOT EXISTS calendar_notices (
  day         TEXT NOT NULL,
  kind        TEXT NOT NULL,                 -- evening
  text        TEXT,
  sent_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY (day, kind)
);

-- Active agent (beta, apps/active): the owl volunteers short pieces on new data. Its own tables only, so switching the
-- mode off (kv active.enabled) leaves the Agent chat (briefing_chat) exactly as it was. Private; never in the public build.
CREATE TABLE IF NOT EXISTS active_messages (          -- the stacked chat over the Home scene
  id          INTEGER PRIMARY KEY,
  role        TEXT NOT NULL,                 -- agent (a piece it volunteered) | owner | reply (its answer) | house (a record line)
  text        TEXT NOT NULL,
  topic       TEXT,                          -- active_topics.key, for pieces
  refs        TEXT,                          -- JSON list of source keys the piece rests on (mail:12, event:…)
  reaction    TEXT,                          -- an emoji put on this message (the owl's 👍 on an owner's "ok")
  update_id   INTEGER,
  image       TEXT,                          -- site-relative path of a picture the owner sent
  model       TEXT,
  tokens_in   INTEGER NOT NULL DEFAULT 0,
  tokens_out  INTEGER NOT NULL DEFAULT 0,
  cost_usd    REAL NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  archived_at TEXT,                          -- set by Refresh: kept, out of the chat
  drafts      TEXT,                          -- JSON {kind: draft} waiting for the owner's tap (event_draft, mail_rule_draft, draft)
  route       TEXT,                          -- for an answer: why this model answered (apps/active/route.py), shown under it
  headline    TEXT,                          -- a post's headline: the point in up to ten words (the Home feed, 2026-12-04)
  pic         TEXT,                          -- a post's picture: the preview image of the article it rests on
  asks        TEXT,                          -- JSON: up to two follow-ups the owner can tap under a post
  pushed_at   TEXT,                          -- when a post was also pushed to the phone (the feed shows a bell)
  parent_id   INTEGER,                       -- a comment in a post's thread: the post's id; NULL in the chat
  done_at     TEXT,                          -- the owner tapped Done: the post folds away on the feed, Undo clears it
  via         TEXT                           -- 'public': written through the public entrance (core/web/public.py); a message, never a yes
);
CREATE INDEX IF NOT EXISTS active_messages_live ON active_messages (archived_at, id);
CREATE TABLE IF NOT EXISTS active_topics (            -- what the owl has already raised, so it does not say it twice
  key         TEXT PRIMARY KEY,
  title       TEXT,
  gist        TEXT,                          -- the last thing it said on the topic
  refs        TEXT,                          -- JSON list of source keys
  n           INTEGER NOT NULL DEFAULT 1,    -- pieces on it
  first_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  last_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS active_seen (              -- every source item the owl was shown, with what it looked like
  key         TEXT PRIMARY KEY,              -- mail:<item>, event:<calendar>|<uid>|<rid>, item:<id>, px:<sym>:<date>, …
  fp          TEXT NOT NULL,                 -- fingerprint of the material fields; a change makes the item new again
  line        TEXT,                          -- the line it was shown as (so a change can say what it was)
  seen_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS active_updates (           -- one burst of new information, explored in up to N pieces
  id          INTEGER PRIMARY KEY,
  trigger     TEXT,                          -- which sources brought it
  items       TEXT NOT NULL DEFAULT '[]',    -- JSON [{key, ref, kind, line, detail}] shown in this update
  left        TEXT,                          -- JSON: the owl's notes on what is still worth a piece
  look        TEXT,                          -- JSON: refs it asked to read in full at the next step
  pieces      INTEGER NOT NULL DEFAULT 0,
  steps       INTEGER NOT NULL DEFAULT 0,
  status      TEXT NOT NULL DEFAULT 'open',  -- open | done
  next_at     TEXT,                          -- when the next step is due (UTC)
  end_note    TEXT,                          -- why it ended: done | cap | budget | steps | off
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS active_web (               -- every question the owl's answers sent to the web reader (request #37)
  id          INTEGER PRIMARY KEY,
  message     TEXT,                          -- the owner's message the answer was for
  question    TEXT NOT NULL,                 -- the question as sent, after code cleaned it
  answer      TEXT,
  sources     TEXT,                          -- JSON [{url, title}] from the API's citations and fetches, never model-typed
  searches    INTEGER NOT NULL DEFAULT 0,
  fetches     INTEGER NOT NULL DEFAULT 0,
  model       TEXT,
  tokens_in   INTEGER NOT NULL DEFAULT 0,
  tokens_out  INTEGER NOT NULL DEFAULT 0,
  cost_usd    REAL NOT NULL DEFAULT 0,
  outcome     TEXT,                          -- answered | refused (cap, empty) | error
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS active_calls (             -- every model call, for cost and for reviewing the experiment
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL,                 -- think | shadow (a trial's second model) | reply
  update_id   INTEGER,
  message_id  INTEGER,
  model       TEXT,
  prompt_version TEXT,
  outcome     TEXT,                          -- said | quiet | repeat | invalid | error | reply | react
  topic       TEXT,
  note        TEXT,                          -- the guard's reason, the error, or what it decided next
  tokens_in   INTEGER NOT NULL DEFAULT 0,
  tokens_cached INTEGER NOT NULL DEFAULT 0,
  tokens_out  INTEGER NOT NULL DEFAULT 0,
  cost_usd    REAL NOT NULL DEFAULT 0,
  said        TEXT,                          -- what the model wrote (posted or not); a trial's shadow keeps its would-be piece here
  pair_id     INTEGER,                       -- for kind shadow: the speaking call it was asked beside
  prompt      TEXT,                          -- what it was given: the step's data page, or the owner's question
  answer      TEXT,                          -- the model's whole answer as it came (the JSON of a look)
  thought     TEXT,                          -- a readable summary of its reasoning (thinking display "summarized")
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS active_feedback (          -- the owner's rating of one owl message, with an optional comment
  message_id  INTEGER PRIMARY KEY REFERENCES active_messages(id),
  verdict     INTEGER NOT NULL DEFAULT 0,    -- 1 useful, -1 not, 0 a comment only
  note        TEXT,
  model       TEXT,                          -- which model wrote the message (the trial can count ratings per model)
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  folded_at   TEXT                           -- set when a distilling step has folded it into active_memory (planned)
);
CREATE TABLE IF NOT EXISTS active_memory (            -- the owl's memory doc: what the owner wants volunteered, and how
  id          INTEGER PRIMARY KEY,
  text        TEXT NOT NULL,                 -- one rule, in plain words ("Skip department colloquia outside QEC")
  source      TEXT NOT NULL DEFAULT 'chat',  -- chat (the owner said it to the owl) | owner (typed in Settings) | distill (folded from feedback)
  origin      TEXT,                          -- the owner's message it came from
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  retired_at  TEXT,                          -- forgotten or replaced: kept for the record, no longer in the prompt
  kind        TEXT NOT NULL DEFAULT 'rule',  -- rule (one wish) | skill (a playbook for one kind of news) | summary (the short global memory)
  name        TEXT,                          -- the skill's kind of news (seminars, papers…), 'global' for the summary
  run_id      INTEGER,                       -- the memory update (active_distills) that wrote it; NULL when the owner or the chat did
  retired_by  INTEGER                        -- the memory update that retired it; undoing that update brings it back
);
CREATE TABLE IF NOT EXISTS active_ratings (           -- every rating the owner gives, appended, never changed: the latest per message counts
  id          INTEGER PRIMARY KEY,
  message_id  INTEGER NOT NULL REFERENCES active_messages(id),
  verdict     INTEGER NOT NULL DEFAULT 0,    -- 1 useful, -1 not, 0 a comment only; 0 with no comment takes the rating back
  note        TEXT,
  model       TEXT,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS active_ratings_msg ON active_ratings (message_id, id);
CREATE TABLE IF NOT EXISTS active_cleared (           -- topics the owner marked cleared: the owl stays quiet on them until something really changes
  id          INTEGER PRIMARY KEY,
  topic       TEXT NOT NULL,                 -- active_topics.key
  title       TEXT,
  gist        TEXT,                          -- what the owl had said when it was cleared
  lines       TEXT NOT NULL DEFAULT '[]',    -- JSON: the lines of the items it rested on, so the same alert again is known
  message_id  INTEGER,                       -- the owl's message the owner cleared
  source      TEXT NOT NULL DEFAULT 'button', -- button | chat
  cleared_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  lifted_at   TEXT,                          -- the owner took it back, or the owl raised a real change
  lifted_by   TEXT                           -- owner | change: <what changed>
);
CREATE TABLE IF NOT EXISTS active_distills (          -- each automatic memory update: what it read and changed, and whether it was undone
  id          INTEGER PRIMARY KEY,
  model       TEXT,
  n_ratings   INTEGER NOT NULL DEFAULT 0,
  note        TEXT,                          -- one line for the owner: what changed and why
  proposal    TEXT,                          -- the model's answer as it came (JSON)
  status      TEXT NOT NULL DEFAULT 'applied',  -- applied | undone | failed
  tokens_in   INTEGER NOT NULL DEFAULT 0,
  tokens_out  INTEGER NOT NULL DEFAULT 0,
  cost_usd    REAL NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  undone_at   TEXT
);
CREATE TABLE IF NOT EXISTS active_distill_inputs (    -- which ratings a memory update folded (they leave the waiting pile; undo returns them)
  run_id      INTEGER NOT NULL REFERENCES active_distills(id),
  rating_id   INTEGER NOT NULL REFERENCES active_ratings(id),
  PRIMARY KEY (run_id, rating_id)
);
CREATE TABLE IF NOT EXISTS mail_rules (               -- the owner's temporary mail rules (apps/mailbox/rules.py), set in the app or by the owl
  id          INTEGER PRIMARY KEY,
  match       TEXT NOT NULL,                 -- comma-separated terms; a rule applies when one appears in sender name, address, list or subject
  priority    INTEGER NOT NULL,              -- 0-10, the triage scale; it replaces the model's priority for the mail it matches
  push        INTEGER NOT NULL DEFAULT 0,    -- 1: each matching message is pushed once, even below alert_threshold
  until       TEXT NOT NULL,                 -- local date (YYYY-MM-DD), inclusive: the rule stops when that day ends
  note        TEXT,                          -- the owner's words
  source      TEXT NOT NULL DEFAULT 'app',   -- app | owl
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  removed_at  TEXT                           -- taken off by the owner: kept for the record
);

-- Receipts for the owner's feedback: which reader used which piece of it, first and last time. One row per (reader, kind,
-- ref), updated on every read, so a reader that runs every five minutes adds no rows. Written only through
-- core/feedback_uses.used (the frame's function, like the cost ledger); the feedback piece reads it to show where each went.
CREATE TABLE IF NOT EXISTS feedback_uses (
  reader     TEXT NOT NULL,    -- in the reader's own words: "mail triage", "paper scorer", "morning briefing", "build round #5"
  kind       TEXT NOT NULL,    -- vote | note | done | event | rating | request
  ref        TEXT NOT NULL,    -- the feedback's id in its own table
  first_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  last_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  uses       INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (reader, kind, ref)
);
CREATE INDEX IF NOT EXISTS feedback_uses_ref ON feedback_uses (kind, ref);

-- Signals (core/signals.py, module standard: Signals): one piece starts another by writing a row, never by calling
-- its code. Frame tables, written only through core/signals.py. Added 2026-11-16 (construction round #5).
CREATE TABLE IF NOT EXISTS signals (
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL,             -- a kind in core/signals.KINDS
  payload     TEXT NOT NULL,             -- JSON in the kind's shape
  sender      TEXT NOT NULL,             -- the piece that sent it
  origin      TEXT NOT NULL CHECK (origin IN ('owner','house','outside')),
  record      TEXT,                      -- the record it came from, e.g. mail:123
  key         TEXT NOT NULL,             -- the same key from the same sender is one signal: a retry never acts twice
  hop         INTEGER NOT NULL DEFAULT 0,
  dropped     INTEGER NOT NULL DEFAULT 0, -- past the hop cap: kept for the record, never delivered
  created_at  TEXT NOT NULL,
  UNIQUE (kind, sender, key)
);
CREATE INDEX IF NOT EXISTS signals_kind ON signals(kind, id);

CREATE TABLE IF NOT EXISTS signal_outcomes (
  signal_id   INTEGER NOT NULL REFERENCES signals(id),
  piece       TEXT NOT NULL,             -- the listener that handled it
  status      TEXT NOT NULL,             -- acted | skipped | refused | invalid
  note        TEXT,
  data        TEXT,                      -- JSON the receiver hands back (an id it wrote)
  at          TEXT NOT NULL,
  PRIMARY KEY (signal_id, piece)
);
CREATE TABLE IF NOT EXISTS active_reminders (         -- reminders the owner booked through the owl (apps/active/reminders.py)
  id          INTEGER PRIMARY KEY,
  at          TEXT NOT NULL,                 -- when to send it, UTC (YYYY-MM-DDTHH:MM:SSZ)
  text        TEXT NOT NULL,                 -- what to say, in the owner's words
  source      TEXT NOT NULL DEFAULT 'owl',   -- owl | chat | app: where the owner booked it (always with their tap)
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  sent_at     TEXT,                          -- when the loop sent it (claimed before the push, so it is sent once)
  delivered   INTEGER NOT NULL DEFAULT 0,    -- devices the push reached
  failed      INTEGER NOT NULL DEFAULT 0,
  message_id  INTEGER,                       -- the line it became in the owl's chat
  removed_at  TEXT                           -- taken off before its time; kept for the record
);
CREATE INDEX IF NOT EXISTS active_reminders_due ON active_reminders (sent_at, removed_at, at);
CREATE TABLE IF NOT EXISTS cdb_writes (               -- every entry the owner saved to cdb (apps/cdb), rule 9's ledger
  id          INTEGER PRIMARY KEY,
  key         TEXT NOT NULL UNIQUE,          -- the form's submission key, so a double tap makes one entry
  op          TEXT NOT NULL,                 -- create_edge | create_char
  node        TEXT NOT NULL,                 -- the cdb node the step is on
  node_name   TEXT NOT NULL DEFAULT '',      -- its name when sent, for reading the ledger later
  step_type   TEXT NOT NULL,                 -- the process or measurement type
  template    TEXT NOT NULL DEFAULT '',      -- the cdb process template it started from, if any
  sent        TEXT NOT NULL,                 -- JSON: exactly the arguments posted, which are the fields shown
  sent_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  status      TEXT NOT NULL DEFAULT 'sent',  -- sent | failed
  entry_id    TEXT NOT NULL DEFAULT '',      -- cdb's id for what it made
  in_review   INTEGER NOT NULL DEFAULT 1,    -- 1 when it waits in cdb's review queue (our token never skips it)
  answer      TEXT NOT NULL DEFAULT '',      -- JSON: what cdb answered, warnings included
  error       TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS cdb_writes_recent ON cdb_writes (sent_at DESC);

CREATE TABLE IF NOT EXISTS beam_writes (               -- the beam-write log (apps/beamwrite): one row per EBPG write
  id          INTEGER PRIMARY KEY,
  source_key  TEXT UNIQUE,                   -- sheet:<title>:<column> for a write brought in from the lab's sheet, else NULL
  origin      TEXT NOT NULL DEFAULT 'owner', -- owner | sheet (rule 8)
  day         TEXT NOT NULL DEFAULT '',      -- the write's date, YYYY-MM-DD, for the list's order
  fields      TEXT NOT NULL DEFAULT '{}',    -- JSON: the fields in apps/beamwrite/fields.py, as typed
  copied_from INTEGER,                       -- the write Copy last started from
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at  TEXT,
  deleted_at  TEXT                           -- set by Delete, cleared by Undo; never removed
);
CREATE INDEX IF NOT EXISTS beam_writes_day ON beam_writes (day DESC, id DESC);
