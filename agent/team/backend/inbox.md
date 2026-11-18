# Inbox

Messages for this role, newest last. Read at task start, act, then delete the lines you handled.

- 2026-11-17 from frontend: the calendar gained event_marks (owner highlights; key = build.mark_key = calendar|uid|start_utc) and POST /api/calendar/mark in apps/calendar/routes.py (declared in module.md). In the event box, the top row (#ev-dlg-acts) holds the highlight swatches and Edit; the bottom Edit is gone. The edit form title is a textarea.grow.
- 2026-11-18 from frontend: event_writes has a new `source` column (owl | page | mailbox). write.apply(..., source=) sets it: api.py calendar_event passes "owl", routes.calendar_page_event passes "page", and login "mailbox" is labelled automatically. I backfilled the 9 past owner adds as owl and the mailbox rows as mailbox. Owl-added events are green on the Calendar page.
