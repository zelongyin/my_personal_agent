# Inbox

Messages for this role, newest last. Read at task start, act, then delete the lines you handled.

- 2026-11-24 from frontend: fixed voice.js (581fa9b). list() merges rows by label (iOS gives one voice two ids) and keeps the last non-empty list (iOS returns [] while speaking). set() also stores pa.voice.label, and chosen() falls back to it. In Settings, a change no longer redraws the list. The owner asked about more natural voices; options are in my reply, and the decision is pending.
