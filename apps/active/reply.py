"""The owner writes in the active chat: a plain acknowledgement gets a 👍 and no answer; anything else is answered the
old way, by the Agent chat's own model, tools and drafts (apps/briefing/chat.py), with this chat as the conversation
and what the owl's pieces rested on as data. Nothing is written to briefing_chat."""
from __future__ import annotations

import json
import re
import sqlite3

from core import construction
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

from . import store

# words that close a thread; "yes", "sure" and the like are left out because after an offer they mean "go on"
ACK_WORDS = (r"ok(?:ay)?|okey|k|kk|cool|nice|great|good|perfect|thanks?(?:\s+you)?|thank\s+u|thx|ty|got\s+it|sounds?\s+good|noted|"
             r"alright|all\s+right|will\s+do|roger|done|lol|haha|wow|awesome|fine|understood|makes\s+sense|good\s+to\s+know|"
             r"i\s+see|see\s+you|later|bye")
OFFER = re.compile(r"\?\s*$|if you(?:'d| would)? (?:like|want)|want me to|shall i|should i|i can |i could |happy to|curious|"
                   r"want the|like the background|let me know", re.I)
ACK_EMOJI = "👍🙏👌🙂😀😊❤️✅👏🎉🤝💯"
ACK = re.compile(rf"^(?:(?:{ACK_WORDS})|[{ACK_EMOJI}️])(?:[\s,.!~]+(?:(?:{ACK_WORDS})|[{ACK_EMOJI}️]))*[\s,.!~]*$", re.I)
EMOJI_ONLY = re.compile(r"^[\U0001F300-\U0001FAFF☀-➿️‍\s]{1,8}$")
ACTIVE_NOTE = (
    "Active mode (beta) is on. Here the assistant turns marked [unprompted] are short messages you volunteered when new "
    "data came in, and the owner is now talking to you about them. Keep the same voice: short (one to three sentences "
    "unless they ask for more), specific and opinionated: say what you think and what you would do. When they ask for "
    "background you offered, give it from what you know and from <pieces>. If their message needs no answer at all (an "
    "acknowledgement such as 'ok', 'thanks', 'sounds good'), reply with exactly one emoji, 👍, and nothing else.")


class ReplyError(Exception):
    """Something the owner should read: budget spent, nothing asked, the model gave no answer."""


def is_ack(text: str) -> bool:
    return bool(ACK.match((text or "").strip()))


def offered(conn: sqlite3.Connection) -> bool:
    """True when the owl's last message asked something or offered more, so even an "ok" may mean "go on"."""
    last = next((m for m in reversed(store.thread(conn, limit=6)) if m["role"] in ("agent", "reply")), None)
    return bool(last and OFFER.search(last["text"]))


def _material(conn: sqlite3.Connection, lookback_hours: int) -> str:
    """Today's briefing and material when there is one; otherwise the house's view of the day as it stands."""
    from apps.briefing import chat as bchat
    from apps.briefing import context

    day = context.local_day(store.tz())
    row = conn.execute("SELECT * FROM briefings WHERE day = ?", (day,)).fetchone()
    if row is not None:
        return bchat.material(conn, row, lookback_hours)
    data = context.assemble(conn, lookback_hours)[0]
    return ("<briefing>No briefing yet today.</briefing>\n\n" + bchat.house()
            + DATA_PREAMBLE.replace("to be scored", "the house holds today") + "\n\n<data>\n" + data + "\n</data>")


def _pieces(conn: sqlite3.Connection, msgs: list[dict]) -> str:
    """What the chat's pieces rested on: each piece's source lines and a short excerpt, as data."""
    rows = conn.execute("SELECT id, refs, update_id FROM active_messages WHERE role = 'agent' AND archived_at IS NULL"
                        " ORDER BY id DESC LIMIT 8").fetchall()
    out, budget = [], 5000
    for r in reversed(rows):
        u = store.get_update(conn, r["update_id"]) if r["update_id"] else None
        keys = json.loads(r["refs"] or "[]")
        for it in (u or {}).get("items", []):
            if it["key"] not in keys:
                continue
            text = f"- (message #{r['id']}) {it['line']}" + (f"\n  {it['detail'][:600]}" if it.get("detail") else "")
            if len(text) > budget:
                break
            budget -= len(text)
            out.append(text)
    if not out:
        return ""
    return ("\n\n" + DATA_PREAMBLE.replace("to be scored", "what your unprompted messages rested on")
            + "\n<pieces>\n" + "\n".join(out) + "\n</pieces>")


def _conversation(msgs: list[dict], tz) -> list[dict]:
    out: list[dict] = []
    for m in msgs:
        if m["role"] == "owner":
            out.append({"role": "user", "content": m["text"] + ("\n[a picture came with this message; it is not shown again]" if m.get("image") else "")})
        elif m["role"] == "agent":
            t = store.parse(m["created_at"])
            out.append({"role": "assistant", "content": f"[unprompted {t.astimezone(tz).strftime('%H:%M') if t else ''}] {m['text']}"})
        else:
            out.append({"role": "assistant", "content": m["text"]})
    if out and out[0]["role"] != "user":
        out.insert(0, {"role": "user", "content": "(Active mode is on: the owl's messages below came unprompted.)"})
    return out


def say(conn: sqlite3.Connection, text: str, *, login: str = "", appearance: dict | None = None,
        image: tuple[str, bytes] | None = None, dry: bool = False) -> dict:
    """The owner wrote `text` in the active chat. Returns the chat's state plus what the page should show."""
    from apps.briefing import chat as bchat
    from apps.briefing import context

    q = clean(text)[: bchat.MAX_QUESTION]
    if not q and image:
        q = "(a picture)"
    if not q:
        raise ReplyError("say something first")
    if not image and is_ack(q) and not offered(conn):  # nothing to answer: a thumbs-up, no model call
        mid = store.add_message(conn, "owner", q)
        store.set_reaction(conn, mid, "👍")
        store.record_call(conn, "reply", "react", message_id=mid, note="acknowledgement, no model call")
        return {**store.state(conn), "reaction": {"id": mid, "emoji": "👍"}}
    c, chat_cfg = store.cfg(), bchat.cfg()
    lim = store.sub(c, "limits")
    from . import compare
    if compare.budget(conn, c) == "over":
        raise ReplyError("the Opus vs Sonnet trial's budget is spent; raise compare.budget_usd in apps/active/app.yaml to go on")
    trial = compare.trial(c)
    model, other = compare.reply_arms(c, chat_cfg["model"])  # in a trial: the speaker answers, the other is kept aside
    cap = float((trial or {}).get("reply_cost_cap_usd_day") or lim.get("reply_cost_cap_usd_day", 0.3))
    if store.today(conn)["reply_usd"] >= cap:
        raise ReplyError(f"today's budget for answers (${cap:.2f}) is spent; the owl keeps posting until its own cap")
    tz = store.tz()
    hist = store.thread(conn)[-int(store.sub(c, "reply").get("thread", 16)):]
    prompt = load_prompt(bchat.PROMPT_FILE)
    device = ("<device>\nThis device's current look: " + ", ".join(f"{k}={(appearance or {}).get(k, '') or '(default)'}" for k in bchat.APPEARANCE_KEYS)
              + "\nYour welcome line is hidden in active mode.\n</device>\n\n" + ACTIVE_NOTE + _pieces(conn, hist))
    system = [{"type": "text", "text": prompt.render(profile=context.profile_text())},
              {"type": "text", "text": _material(conn, chat_cfg["lookback_hours"]), "cache_control": {"type": "ephemeral"}},
              {"type": "text", "text": device}]
    messages = _conversation(hist, tz)
    path = bchat.save_image(*image) if image else None
    if image:
        import base64
        messages.append({"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": image[0], "data": base64.b64encode(image[1]).decode()}},
            {"type": "text", "text": q}]})
    else:
        messages.append({"role": "user", "content": q})
    try:
        r = bchat.make_chat(dry, model, chat_cfg["effort"]).reply(system, messages, conn)
    except bchat.ChatError as e:
        raise ReplyError(str(e)) from e
    mid = store.add_message(conn, "owner", q, image=path)
    meter = dict(model=r.model, tokens_in=r.tokens_in, tokens_out=r.tokens_out, cost_usd=r.cost_usd)
    out: dict = {"reply": None, "reaction": None}
    if EMOJI_ONLY.match(r.text or "") and not (r.request or r.event or r.note or r.settings):
        store.set_reaction(conn, mid, r.text.strip())
        lid = store.record_call(conn, "reply", "react", message_id=mid, note="the model chose to react", said=r.text.strip(), prompt=q, **meter)
        out["reaction"] = {"id": mid, "emoji": r.text.strip()}
    else:
        rid = store.add_message(conn, "reply", r.text, **meter)
        lid = store.record_call(conn, "reply", "reply", message_id=rid, said=r.text, prompt=q, **meter)
        out["reply"] = r.text
    if other:  # the other model answers the very same question, in the background; kept, never shown
        path_db = conn.execute("PRAGMA database_list").fetchone()["file"]
        compare.shadow_reply(path_db, system, messages, other, chat_cfg["effort"], lid, dry=dry, inline=dry)
    saved = None
    if r.note:
        ntext, url = r.note
        if r.keep_picture and path:
            saved = conn.execute("INSERT INTO notes(kind, text, file_path, mime, door) VALUES ('image', ?, ?, ?, 'chat')",
                                 (ntext or None, path, image[0])).lastrowid
        else:
            saved = conn.execute("INSERT INTO notes(kind, text, url, door) VALUES (?,?,?,?)",
                                 ("link" if url else "text", ntext or None, url or None, "chat")).lastrowid
        conn.commit()
    if r.welcome is not None:
        from core.db import kv_set
        kv_set(conn, "agent.welcome", r.welcome)
    draft = {"question": q, "summary": r.request, "test_steps": r.test_steps} if r.request else None
    return {**store.state(conn), **out, "cost_usd": round(r.cost_usd, 4), "draft": draft, "note_saved": saved,
            "settings": r.settings, "event_draft": bchat.event_draft(r.event, conn)}


def file_draft(conn: sqlite3.Connection, login: str, question: str, summary: str, test_steps: str = "") -> dict:
    """The owner tapped File it on a build request drafted in the active chat."""
    question, summary, test_steps = clean(question)[:2000], clean(summary)[:1500], clean(test_steps)[:600]
    if not question or not summary:
        raise ReplyError("nothing to file")
    thread = [{"role": "owner" if m["role"] == "owner" else "agent", "text": m["text"]} for m in store.thread(conn)[-6:]]
    filed = construction.file_request(conn, login, question, source="active-chat",
                                      context={"summary": summary, "test_steps": test_steps, "confirmed": True, "thread": thread})
    store.add_message(conn, "house", f"Filed for the next build round (request #{filed}).")
    return {**store.state(conn), "request_filed": filed}


def note_event(conn: sqlite3.Connection, out: dict) -> int | None:
    """After the owner confirmed a calendar write from the active chat: a line saying what is now on the calendar (and
    its ref, so a later "move it" edits that event). Mirrors the Agent chat's own note."""
    row = conn.execute("SELECT id FROM events WHERE href = ? ORDER BY id DESC LIMIT 1", (out.get("id") or "",)).fetchone()
    ref = row["id"] if row else None
    if out.get("action") == "delete":
        store.add_message(conn, "house", f"Deleted from the owner's {out.get('calendar')} calendar: “{out.get('title') or 'event'}”, {out.get('date')}.")
        return None
    when = "all day" if out.get("all_day") else f"{out.get('start')}–{out.get('end')}"
    if out.get("end_date"):
        when += f" through {out['end_date']}"
    verb = {"edit": "Changed"}.get(out.get("action"), "Added")
    store.add_message(conn, "house", f"{verb} on the owner's {out.get('calendar')} calendar: “{out.get('title') or 'event'}”, {out.get('date')} {when}"
                      + (f" (event #{ref}; to change it, edit #{ref})." if ref else "."))
    return ref
