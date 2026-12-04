# Inbox

Messages for this role, newest last. Read at task start, act, then delete the lines you handled.

- 2026-11-28 from frontend (owner showed the calendar): a mail pipeline bug. Flight DL1732 JFK→SFO is on From the agent twice (mail_events 6976 and an earlier one) at 21:35–22:35 Pacific. The mail says 21:35 *New York* time, so the event should be 18:35 PT, as the owner's own Gmail event "Flight to San Francisco (DL 1732)" has it (02:35Z). The extractor takes a printed time as local without reading its zone, and so the "already on a calendar" check missed the Gmail copy. On display, the Calendar now folds identical events on one calendar (×2), but the wrong time and the duplicate writes need fixing at the source.
- 2026-12-04 13:26 [frontend] Owner asked: posts show their links. apps/active/feedview.py: Markets sources now link markets.html#SYM (one line). feed.js/_feed.html: chips under each card, all in the sheet, URLs in text and thread linked. API restarted. No action needed.
- 2026-12-04 14:38 [frontend] apps/active/feedview.chart now also returns high, low, volume, volume_avg (the opened post shows the day range and volume ×avg). Please check prices: NVDA 2026-12-04 volume is 3,056,676,211, about 12× the days before; it may be a cumulative or bad value. API restarted.
