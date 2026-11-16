"""Mailbox pipeline: IMAP fetch → store → Reader triage → newsletters to News → alerts → build page.

    python -m apps.mailbox.run            # scheduled every 30 min (ops/systemd/mailbox.timer)
    python -m apps.mailbox.run --dry      # mock triage, isolated db/site, no alerts
    python -m apps.mailbox.run --no-fetch # re-triage / rebuild only
"""
from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
from pathlib import Path

import httpx

from core import db, runs, schedules
from core.config import secret
from core.items import utcnow

from . import events, imap, news, rules, store, triage
from .build import build, cfg

APP = "mailbox"
IMAP_CONNECT = None  # tests inject a fake (user, password) -> connection-like object


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def fetch(conn: sqlite3.Connection, c: dict, account: str, password: str, log=log) -> list[int]:
    folder = c.get("folder", "INBOX")
    m = (IMAP_CONNECT or imap.connect)(account, password)
    try:
        # the last uid we hold for this folder; if UIDVALIDITY changed, start again with the cold-start window
        uidvalidity = None
        typ, data = m.select(f'"{folder}"', readonly=True)
        if typ == "OK":
            uidvalidity = int((m.response("UIDVALIDITY")[1] or [b"0"])[0] or 0)
        last = store.last_uid(conn, account, folder, uidvalidity)
        uidvalidity, mails = imap.fetch_new(m, folder, last, int(c.get("cold_start_days", 3)), int(c.get("max_per_run", 200)), log=log)
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass
    new_ids = store.save(conn, account, folder, mails)
    log(f"  imap: {len(mails)} fetched, {len(new_ids)} new (after uid {last or '-'})")
    return new_ids


def alert(conn: sqlite3.Connection, c: dict, dry: bool, log=log) -> int:
    """Newly triaged messages at or above alert_threshold, or matched by an owner's rule that asks for a push: push to
    the installed app once each (and email only if alert_email)."""
    thr = int(c.get("alert_threshold", 8))
    rows = conn.execute("SELECT m.item_id, m.from_name, m.from_addr, m.summary, m.priority, i.title, i.url, i.published_at FROM mail m JOIN items i ON i.id=m.item_id"
                        " WHERE m.status='open' AND m.alerted_at IS NULL AND (m.priority >= ? OR m.rule_push = 1) ORDER BY m.priority DESC", (thr,)).fetchall()
    if not rows:
        return 0
    all_ids = [r["item_id"] for r in rows]
    rows = store.collapse([dict(r) for r in rows])  # four identical "Security alert" mails → one line, one push
    lines = [f"[{r['priority'] if r['priority'] is not None else '–'}] {r['from_name'] or r['from_addr']} — {r['title']}" + (f" (×{r['copies']})" if r["copies"] > 1 else "")
             + f"\n    {r['summary']}\n    {r['url']}" for r in rows]
    text = f"{len(rows)} key message(s) in Gmail:\n\n" + "\n\n".join(lines) + "\n\nMailbox tab: see the private site."
    if not dry:
        from core.notify import push

        for r in rows:
            copies = f" (×{r['copies']})" if r["copies"] > 1 else ""
            ok, failed = push.send(conn, f"⚡ {r['from_name'] or r['from_addr']}: {r['title'][:80]}{copies}", (r["summary"] or "")[:180],
                                   url=f"mailbox.html#m{r['item_id']}", tag=f"mail-{r['item_id']}", log=log)
            if ok or failed:
                log(f"  push: {r['title'][:40]!r} → {ok} delivered, {failed} failed")
    if not dry and c.get("alert_email", False):
        from core.notify.email import send_alert

        try:
            log("  alert: " + send_alert(f"⚡ mail · {len(rows)} key message{'s' if len(rows) > 1 else ''}", text, name="mail-alert"))
        except Exception as e:  # noqa: BLE001
            log(f"  alert failed: {e}")
            return 0
    conn.execute(f"UPDATE mail SET alerted_at=? WHERE item_id IN ({','.join('?' * len(all_ids))})",
                 (utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), *all_ids))
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--db", default=None)
    ap.add_argument("--site", default=None)
    args = ap.parse_args(argv)
    db_path = args.db or ("data/pa-dry.sqlite" if args.dry else None)
    site = Path(args.site) if args.site else (Path("data/site-dry") if args.dry else None)
    conn = db.connect(db_path)
    db.init(conn)
    c = cfg()
    if not args.dry and not schedules.enabled("mailbox"):
        log("mailbox: paused in Settings; nothing run")
        return 0
    run_id = runs.start(conn, APP, "dry" if args.dry else "daily")
    errors: list[str] = []
    n_new, cost, tok_in, tok_out = 0, 0.0, 0, 0
    log(f"mailbox run {run_id}{' (dry)' if args.dry else ''}")
    try:
        account, password = secret("GMAIL_ADDRESS"), secret("GMAIL_APP_PASSWORD")
        if not args.no_fetch:
            if not account or not password:
                errors.append("GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set in .env")
            else:
                try:
                    n_new = len(fetch(conn, c, account, password, log=log))
                except Exception as e:  # noqa: BLE001
                    errors.append(f"imap: {type(e).__name__}: {e}")
                    log(f"  imap FAILED: {e}")
        ids = store.untriaged_ids(conn)
        if ids:
            reader = triage.make_triage(args.dry, conn)  # the owner's Done marks and mail votes ride along as examples
            _, version = triage.system_prompt(conn)
            res = reader.triage(triage.inputs_for(conn, ids))
            store.apply_triage(conn, run_id, res.rows, res.model, version)
            n_ruled = rules.stamp(conn, ids)  # the owner's rules: their priority for what they match, and a push even if the Reader failed
            if n_ruled:
                log(f"  rules: {n_ruled} message(s) matched the owner's mail rules")
            cost, tok_in, tok_out = res.cost_usd, res.tokens_in, res.tokens_out
            log(f"  triage: {len(res.rows)} of {len(ids)} with {res.model}, ${cost:.4f}" + (f"; {res.n_invalid} invalid, {res.n_missing} missing" if res.n_invalid or res.n_missing else ""))
            errors += [f"triage: {e}" for e in res.errors]
        try:  # dated events the triage found in mail → the owner's "From the agent" calendar
            n_ev, ev_errors = events.to_calendar(conn, c, args.dry, site_root=site, log=log)
            errors += ev_errors
            if n_ev:
                log(f"  events: {n_ev} added to the calendar")
        except Exception as e:  # noqa: BLE001
            errors.append(f"events: {type(e).__name__}: {e}")
            log(f"  events FAILED: {e}")
        if c.get("news_from_newsletters", True):
            with httpx.Client(headers={"User-Agent": "pa-mailbox/0.1 (+newsletter links)"}) as client:
                n_news = news.export(conn, int(c.get("news_max_links", 20)), client=None if args.dry else client, log=log,
                                     kinds=c.get("newsletter_kinds") or {})
            if n_news:
                log(f"  news: {n_news} article links queued for the digest")
            moved = news.restamp(conn, c.get("newsletter_kinds") or {})
            if moved:
                log(f"  news: {moved} earlier links re-filed by newsletter_kinds")
        n_alert = alert(conn, c, args.dry, log=log)
        if n_alert:
            log(f"  alert: {n_alert} key message(s)")
        build(conn, site_root=site, log=log)
        status = "ok" if not errors else ("partial" if n_new or ids else "failed")
        runs.finish(conn, run_id, status=status, n_new=n_new, cost_usd=cost, tokens_in=tok_in, tokens_out=tok_out, error=" | ".join(errors) or None)
        log(f"mailbox run {run_id} {status}: {n_new} new" + (f" — {' | '.join(errors)}" if errors else ""))
        return 0 if status != "failed" else 1
    except Exception as e:  # noqa: BLE001
        runs.finish(conn, run_id, status="failed", error=f"{type(e).__name__}: {e}")
        log(f"mailbox run {run_id} FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
