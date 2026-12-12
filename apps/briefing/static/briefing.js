// The Agent card on Home: a chat whose first message is the morning briefing (briefing.json), read aloud on "Listen" or
// when the brand is tapped. Below it the owner asks questions, keeps notes and pictures, or asks for changes (api/brief/chat).
(function () {
  var box = document.getElementById("brief");
  if (!box) return;
  var root = document.body.dataset.root || "";
  var headline = document.getElementById("brief-headline"), text = document.getElementById("brief-text");
  var dayEl = document.getElementById("brief-day"), btn = document.getElementById("brief-listen"), note = document.getElementById("brief-note");
  var brief = null, utter = null, brand = document.querySelector(".brand");
  var canSpeak = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  var api = root + "api/", chatBox = document.getElementById("brief-chat"), logEl = document.getElementById("brief-log");
  var form = document.getElementById("brief-form"), qEl = document.getElementById("brief-q"), sendBtn = document.getElementById("brief-send"), cnote = document.getElementById("brief-chat-note");

  function pickVoice() {
    var vs = speechSynthesis.getVoices().filter(function (v) { return /^en(-|_)?(US|GB)?/i.test(v.lang); });
    var pref = ["Samantha", "Ava", "Allison", "Google US English", "Microsoft Aria", "Daniel", "Karen"];
    for (var i = 0; i < pref.length; i++) { var v = vs.find(function (x) { return x.name.indexOf(pref[i]) === 0; }); if (v) return v; }
    return vs[0] || null;
  }
  function stop() { if (window.paVoice) paVoice.stop(); else if (canSpeak) speechSynthesis.cancel(); box.classList.remove("speaking"); btn.textContent = "Listen"; }
  function speak() {
    if (!brief || !canSpeak) { note.textContent = canSpeak ? "" : "This browser cannot speak."; return; }
    if (box.classList.contains("speaking")) { stop(); return; }
    if (window.paVoice) {  // the voice picked in Settings, Agent (voice.js)
      box.classList.add("speaking"); btn.textContent = "Stop";
      paVoice.speak(brief.headline + ". " + brief.text, { onend: function () { box.classList.remove("speaking"); btn.textContent = "Listen"; } });
      return;
    }
    utter = new SpeechSynthesisUtterance(brief.headline + ". " + brief.text);
    var v = pickVoice(); if (v) utter.voice = v;
    utter.rate = 1.0; utter.pitch = 1.0;
    utter.onend = stop; utter.onerror = stop;
    box.classList.add("speaking"); btn.textContent = "Stop";
    speechSynthesis.speak(utter);
  }
  function show(b) {
    brief = b;
    var d = new Date(b.day + "T12:00:00");
    dayEl.textContent = "Briefing for " + d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
    headline.textContent = b.headline; text.textContent = b.text;
    box.dataset.day = b.day;
    if (msgEl) msgEl.classList.add("has");
    fold(ls("brief-folded") === b.day);   // New folded it earlier today on this device
    box.hidden = false;
    if (!canSpeak) btn.hidden = true;
    loadChat();
    document.dispatchEvent(new CustomEvent("pa:brief", { detail: { day: b.day } }));  // board.js decides which card shows
    if (brand) { brand.title = "Tap to hear today’s briefing"; brand.setAttribute("aria-label", (brand.textContent || "").trim() + ". Tap to hear today’s briefing"); }
  }
  fetch(root + "briefing.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (b) { if (b && b.text) show(b); }).catch(function () {});
  btn.addEventListener("click", speak);
  // Clear or New takes today's briefing out of the chat on this device (the briefing stays in the database; earlier ones
  // are read in the Wiki's History). "Today's briefing" in the foot brings it back.
  var msgEl = document.getElementById("brief-msg");
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function fold(on) {
    if (msgEl) msgEl.classList.toggle("folded", !!on);
    if (on) stop();
    var back = cnote && cnote.querySelector(".bq-back"); if (back) back.hidden = !on;
  }
  document.getElementById("brief").addEventListener("click", function (e) {
    var a = e.target.closest("a[data-act=unfold]");
    if (!a) return;
    e.preventDefault(); fold(false); ls("brief-folded", "");
  });
  var clearBtn = document.getElementById("brief-clear");
  if (clearBtn) clearBtn.addEventListener("click", function () {   // take today's briefing out of the chat; the chat stays
    if (!brief) return;
    fold(true); ls("brief-folded", brief.day);
  });
  // Tapping the agent's name on Home shows the briefing and reads it (elsewhere the tap still refreshes the page).
  if (brand) brand.addEventListener("click", function (e) {
    if (!brief) return;
    e.preventDefault(); e.stopImmediatePropagation();
    box.scrollIntoView({ behavior: "smooth", block: "start" });
    speak();
  }, true);
  // The agent figure in the Home scene (scenes/gallery-v1, [data-k="agent"]) also speaks; the scene keeps its own animation.
  document.addEventListener("click", function (e) {
    var f = e.target.closest && e.target.closest('.g1-frame[data-k="agent"]');
    if (!f || !brief) return;
    speak();
  }, true);
  // Follow-up thread: GET/POST/DELETE api/brief/chat (apps/briefing/chat.py). Same model and material as the briefing.
  function bubble(cls, t, img) {
    var li = document.createElement("li"); li.className = cls; li.textContent = t;
    if (img) { var im = document.createElement("img"); im.className = "bq-shot"; im.alt = "Your picture"; im.src = img; li.insertBefore(im, li.firstChild); }
    logEl.appendChild(li); return li;
  }
  // When each message was said (request #34): a "Today" / "Yesterday" / "Fri, Nov 20" line where the day changes, and
  // the time on each message.
  var lastDay = null;
  function dayKey(d) { return d.getFullYear() + "-" + d.getMonth() + "-" + d.getDate(); }
  function dayLabel(d) {
    var t = new Date(), y = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 1);
    if (dayKey(d) === dayKey(t)) return "Today";
    if (dayKey(d) === dayKey(y)) return "Yesterday";
    return d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric", year: d.getFullYear() === t.getFullYear() ? undefined : "numeric" });
  }
  function dayRule(iso) {
    var d = iso ? new Date(iso) : new Date();
    if (isNaN(d) || (dayKey(d) === lastDay && logEl.querySelector("li.bq-day"))) return;  // a redraw took the lines away: start again
    lastDay = dayKey(d);
    var li = document.createElement("li"); li.className = "bq-day"; li.setAttribute("role", "separator");
    li.textContent = dayLabel(d); logEl.appendChild(li);
  }
  function stamp(li, iso) {
    var d = iso ? new Date(iso) : new Date();
    if (isNaN(d) || li.querySelector(".bq-t")) return;
    var t = document.createElement("span"); t.className = "bq-t";
    t.textContent = d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
    t.title = dayLabel(d) + ", " + t.textContent; li.appendChild(t);
  }
  function bubbleAt(cls, text, img, iso) { dayRule(iso); var li = bubble(cls, text, img); if (cls !== "note") stamp(li, iso); return li; }
  function foot(j) {
    var parts = [];
    parts.push('<a href="#" data-act="history">History</a>');
    parts.push('<a href="' + root + 'dev/history/briefings/index.html">Earlier briefings</a>');
    var q = "Here is my agent’s briefing for " + brief.day + ":\n\n" + brief.headline + "\n\n" + brief.text + "\n\nMy question: ";
    parts.push('<a href="https://claude.ai/new?q=' + encodeURIComponent(q) + '" target="_blank" rel="noopener">Continue in Claude</a>');
    if (j.spent_usd) parts.push("$" + Number(j.spent_usd).toFixed(2) + " today");
    cnote.innerHTML = parts.join(" · ") + '<span class="bq-back"' + (msgEl && msgEl.classList.contains("folded") ? "" : " hidden") +
      '> · <a href="#" data-act="unfold">Today’s briefing</a></span>';
  }
  function signal(j) {  // board.js marks the Agent pill when something new arrived since it was last open
    var n = (j && j.turns ? j.turns : []).filter(function (t) { return t.role !== "owner"; }).length;
    document.dispatchEvent(new CustomEvent("pa:agent", { detail: { sig: (brief ? brief.day : "") + "/" + n } }));
  }
  function renderChat(j) {
    Array.prototype.slice.call(logEl.children).forEach(function (li) { if (li.id !== "brief-msg" && li.id !== "brief-welcome") li.remove(); });  // the owl's welcome and the briefing stay first
    var wel = document.getElementById("brief-welcome"); if (wel && j.welcome) wel.textContent = j.welcome;
    lastDay = null;
    (j.turns || []).forEach(function (t) {  // a line the house wrote (a save, a round's progress) is a small note, not the owl's bubble
      bubbleAt(t.role === "owner" ? "me" : t.model === "house" ? "note" : "ai", t.image && t.text === "(a picture)" ? "" : t.text, t.image ? root + t.image : null, t.created_at); });
    foot(j); signal(j);
  }
  function loadChat() {
    if (active) { loadActive(); return; }
    if (!chatBox || !brief) return;
    fetch(api + "brief/chat?day=" + encodeURIComponent(brief.day), { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (!j) { signal(null); return; } renderChat(j); }).catch(function () { signal(null); });
  }
  if (form) form.addEventListener("submit", function (e) {
    e.preventDefault();
    var q = qEl.value.trim(), img = shot;
    if ((!q && !img) || sendBtn.disabled || (!brief && !active)) return;
    stop();
    bubbleAt("me", q, img);  // now
    var w = bubble("ai wait", img ? "Looking…" : "Thinking…");
    qEl.value = ""; if (window.paFit) window.paFit(qEl); sendBtn.disabled = true; attach(null);
    w.scrollIntoView({ behavior: "smooth", block: "nearest" });
    if (active) { sayActive(q, img, w); return; }
    fetch(api + "brief/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ day: brief.day, text: q, image: img, appearance: window.paAppearance ? window.paAppearance.current() : null }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        if (x.ok) {
          w.className = "ai"; w.textContent = x.j.reply; stamp(w); foot(x.j); signal(x.j);
          var wel = document.getElementById("brief-welcome"); if (wel && x.j.welcome) wel.textContent = x.j.welcome;  // the owl may have changed its welcome
          if (x.j.settings && window.paAppearance) window.paAppearance.change(x.j.settings);  // or this device's look
          if (x.j.draft) draftCard(x.j.draft);  // a build request to confirm
          eventKinds(x.j).forEach(function (k) { eventCard(x.j[k], null, k); });  // calendar changes to confirm, a card each
          if (x.j.mail_rule_draft) mailRuleCard(x.j.mail_rule_draft);  // a mail rule to confirm
          if (x.j.reminder_draft) reminderCard(x.j.reminder_draft);  // a reminder to book
          if (x.j.calendar_rule_draft) calRuleCard(x.j.calendar_rule_draft);  // a calendar filter rule to confirm
          if (x.j.todo_draft) todoCard(x.j.todo_draft);  // a to-do item to add
        }
        else { w.className = "ai err"; w.textContent = (x.j && typeof x.j.detail === "string" && x.j.detail) || "Something went wrong."; qEl.value = q; attach(img); }
      })
      .catch(function () { w.className = "ai err"; w.textContent = "No connection to the house."; qEl.value = q; attach(img); })
      .then(function () { sendBtn.disabled = false; w.scrollIntoView({ behavior: "smooth", block: "nearest" }); });
  });
  // a draft kept with an owl message (active chat): shown again on every redraw until a tap answers it, then cleared
  function draftDone(mid, kind, saved) { if (mid) fetch(api + "active/drafts/" + mid + "/" + kind + (saved ? "?saved=1" : ""), { method: "POST" }).catch(function () {}); }
  function pendingCards(m) {
    var d = m.drafts; if (!d) return;
    if (d.draft) draftCard(d.draft, m.id);
    eventKinds(d).forEach(function (k) { eventCard(d[k], m.id, k); });
    if (d.mail_rule_draft) mailRuleCard(d.mail_rule_draft, m.id);
    if (d.reminder_draft) reminderCard(d.reminder_draft, m.id);
    if (d.calendar_rule_draft) calRuleCard(d.calendar_rule_draft, m.id);
    if (d.todo_draft) todoCard(d.todo_draft, m.id);
  }
  // an error answer in words: a string detail as is, a list (a request the route refused) as its field and reason.
  // Before 2026-12-10 a list showed as "[object Object]", so the owner could not say what failed (request #45)
  function detail(j) {
    var d = j && j.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d[0]) return (d[0].loc && d[0].loc.length ? d[0].loc[d[0].loc.length - 1] + ": " : "") + (d[0].msg || "refused");
    return "failed";
  }
  // a to-do change the owl drafted (requests #43, #46): an add, a tick, an untick, an edit or a removal, written by the
  // list's own route (POST api/todo, the To-do page's write) only when the owner taps; a change names the line as the
  // draft read it, so a list changed since answers 409 and nothing is written. The owl's chat then gets a house line.
  function todoCard(d, mid) {
    var li = document.createElement("li"); li.className = "ai draft";
    if (d.error) { li.className = "ai err"; li.textContent = "Couldn’t draft that to-do: " + d.error; logEl.appendChild(li); return; }
    var act = d.action || "add";
    var L = { add: ["To-do", "Add", "Added", "A new line on your to-do list."],
              done: ["Tick off a to-do", "Tick it", "Ticked", "Marked done on your to-do list."],
              undone: ["Untick a to-do", "Untick", "Unticked", "Back to open on your to-do list."],
              edit: ["Change a to-do", "Save change", "Changed", ""],
              remove: ["Remove a to-do", "Remove", "Removed", "Taken off your to-do list."] }[act] || ["To-do", "OK", "Done", ""];
    li.innerHTML = '<b class="bq-dh"></b><p class="bq-ds"></p><p class="bq-dt"></p>' +
      '<div class="ba"><button type="button" class="toggle" data-act="ok"></button>' +
      '<button type="button" class="toggle" data-act="drop">Not now</button></div>';
    li.querySelector(".bq-dh").textContent = L[0];
    li.querySelector("button[data-act=ok]").textContent = L[1];
    var dt = act === "edit" ? [d.text ? "Now reads: " + d.text + "." : "", d.clear_due ? "No due day." : d.when ? "Due " + d.when + "." : ""].join(" ").trim()
      : act === "add" ? (d.when ? "Due " + d.when + ". " : "") + L[3] : L[3];
    li.querySelector(".bq-ds").textContent = act === "add" ? d.text : d.title + (d.was_due ? " (due " + d.was_due + ")" : "");
    li.querySelector(".bq-dt").textContent = dt;
    logEl.appendChild(li);
    var body = act === "add" ? { action: "add", text: d.text, due: d.due || null }
      : act === "remove" ? { action: "remove", line: d.line, expect: d.expect }
      : act === "edit" ? { action: "edit", line: d.line, expect: d.expect, text: d.text || null, due: d.clear_due ? "" : (d.due || null) }
      : { action: "toggle", line: d.line, expect: d.expect, done: act === "done" };
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Nothing changed.</span>'; draftDone(mid, "todo_draft"); return; }
      fetch(api + "todo", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; }); })
        .then(function (x) {
          if (x.status === 409) throw new Error("the list changed since this was drafted; ask again");
          if (!x.ok) throw new Error(detail(x.j));
          draftDone(mid, "todo_draft", true);
          li.querySelector(".ba").innerHTML = '<span class="small muted">' + L[2] + '. <a href="' + root + 'work-todo.html">See the to-do list</a></span>';
        })
        .catch(function (err) {  // said on the card itself, where the tap was
          li.querySelectorAll("button").forEach(function (x) { x.disabled = false; });
          var er = li.querySelector(".bq-err");
          if (!er) { er = document.createElement("p"); er.className = "bq-err small"; er.setAttribute("role", "alert"); li.appendChild(er); }
          er.textContent = "⚠ Not saved: " + err.message;
        });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  // a change to one of the owner's calendar filter rules (config/calendar-policy.md): the rule now and as it would read;
  // the calendar writes the file, and saves it in git as the owner's change, only when they tap Save (request #38)
  function calRuleCard(d, mid) {
    var li = document.createElement("li"); li.className = "ai draft";
    if (d.error) { li.className = "ai err"; li.textContent = "Couldn’t draft that calendar rule: " + d.error; logEl.appendChild(li); return; }
    var L = d.action === "edit" ? ["Change calendar rule " + d.ref, "Save change", "Keep it as is", "Changed"]
      : d.action === "remove" ? ["Remove calendar rule " + d.ref, "Remove", "Keep it", "Removed"] : ["New calendar rule " + d.ref, "Save", "Not now", "Saved"];
    li.innerHTML = '<b class="bq-dh">' + L[0] + '</b>' + (d.before ? '<p class="bq-ds"><span>Now:</span> </p>' : "") +
      (d.after ? '<p class="bq-dt"><span>' + (d.before ? "After:" : "Rule:") + '</span> </p>' : "") +
      '<div class="ba"><button type="button" class="toggle" data-act="ok">' + L[1] + '</button>' +
      '<button type="button" class="toggle" data-act="drop">' + L[2] + '</button></div>';
    if (d.before) li.querySelector(".bq-ds").appendChild(document.createTextNode(d.before));
    if (d.after) li.querySelector(".bq-dt").appendChild(document.createTextNode(d.after));
    logEl.appendChild(li);
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Nothing changed.</span>'; draftDone(mid, "calendar_rule_draft"); return; }
      fetch(api + "calendar/rules", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: d.action, ref: d.action === "add" ? 0 : d.ref, text: d.after || "", before: d.before || "" }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && (typeof x.j.detail === "string" ? x.j.detail : Array.isArray(x.j.detail) && x.j.detail[0] && x.j.detail[0].msg)) || "failed");
          draftDone(mid, "calendar_rule_draft");
          li.querySelector(".ba").innerHTML = '<span class="small muted">' + L[3] + ". The calendar re-ranks its events at its next sync, within 15 minutes; Undo is in Dev, History, Changes.</span>";
        })
        .catch(function (err) { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); cnote.textContent = "Not saved: " + err.message; });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  // one answer may draft several events: event_draft, event_draft_2 … (apps/briefing/chat.event_drafts)
  function eventKinds(o) { return Object.keys(o || {}).filter(function (k) { return /^event_draft(_\d)?$/.test(k) && o[k]; }).sort(); }
  // a calendar change the owl drafted: written to the owner's Google calendar only when they tap the button
  function eventCard(d, mid, kind) {
    kind = kind || "event_draft";
    var li = document.createElement("li"); li.className = "ai draft";
    if (d.error) { li.className = "ai err"; li.textContent = "Couldn’t draft that: " + d.error; logEl.appendChild(li); return; }
    function fmt(s) { return new Date(s + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" }); }
    var day = d.date ? fmt(d.date) : "", last = d.end_date && d.end_date !== d.date ? fmt(d.end_date) : "";
    var when = !day ? "" : last ? (d.all_day ? day + " – " + last + ", all day" : day + " " + d.start + " – " + last + " " + d.end)
      : d.all_day ? day + ", all day" : day + ", " + d.start + "–" + d.end;
    var L = { add: ["New event", "Add to calendar", "Not now", "Added"], edit: ["Change event", "Save change", "Not now", "Changed"],
              "delete": ["Delete event", "Delete", "Keep it", "Deleted"] }[d.action] || ["Event", "OK", "Not now", "Done"];
    li.innerHTML = '<b class="bq-dh">' + L[0] + '</b><p class="bq-ds"></p><p class="bq-dt"></p>' +
      '<div class="ba"><button type="button" class="toggle" data-act="ok">' + L[1] + '</button>' +
      '<button type="button" class="toggle" data-act="drop">' + L[2] + '</button></div>';
    li.querySelector(".bq-ds").textContent = (d.title || d.was || "(same title)") + (d.location ? " · " + d.location : "");
    li.querySelector(".bq-dt").textContent = when + (d.action !== "edit" ? " · " + (d.calendar || "Gmail") : "");
    logEl.appendChild(li);
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Nothing written.</span>'; draftDone(mid, kind); return; }
      fetch(api + "calendar/event", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(d) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error(detail(x.j));
          draftDone(mid, kind);
          li.querySelector(".ba").innerHTML = '<span class="small muted">' + L[3] + (d.action === "delete" ? " from " : " on ") + x.j.calendar + '. <a href="' + root + 'work-calendar.html">See the calendar</a></span>';
        })
        .catch(function (err) {  // said on the card itself, where the tap was (owner, 2026-12-04: "no reaction")
          li.querySelectorAll("button").forEach(function (x) { x.disabled = false; });
          var er = li.querySelector(".bq-err");
          if (!er) { er = document.createElement("p"); er.className = "bq-err small"; er.setAttribute("role", "alert"); li.appendChild(er); }
          er.textContent = "⚠ Not saved: " + err.message; cnote.textContent = "";
        });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  // a mail rule the owl drafted: saved by the mailbox (POST api/mail/rules) only when the owner taps Save; a removal
  // likewise waits for Remove (DELETE api/mail/rules/<id>)
  // a reminder the owl drafted: booked by the reminders piece (POST api/active/reminders) only when the owner taps Save,
  // taken off (DELETE) only on Remove. In the Agent chat the house line is written on the tap (api/brief/chat/reminder-noted);
  // the owl's chat gets its line from the reminders route itself.
  function reminderCard(d, mid) {
    var li = document.createElement("li"); li.className = "ai draft";
    if (d.error) { li.className = "ai err"; li.textContent = "Couldn’t draft that reminder: " + d.error; logEl.appendChild(li); return; }
    var add = d.action !== "remove", L = add ? ["Reminder", "Save", "Not now", "Booked"] : ["Take off a reminder", "Remove", "Keep it", "Taken off"];
    li.innerHTML = '<b class="bq-dh">' + L[0] + '</b><p class="bq-ds"></p><p class="bq-dt"></p>' +
      '<div class="ba"><button type="button" class="toggle" data-act="ok">' + L[1] + '</button>' +
      '<button type="button" class="toggle" data-act="drop">' + L[2] + '</button></div>';
    li.querySelector(".bq-ds").textContent = (add ? "Remind you " : "#" + d.ref + ", ") + d.when + ": " + d.text;
    li.querySelector(".bq-dt").textContent = add ? "A notification on your phone at that time, once." : "It would not be sent.";
    logEl.appendChild(li);
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Nothing booked.</span>'; draftDone(mid, "reminder_draft"); return; }
      var req = add ? fetch(api + "active/reminders", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ at: d.at, text: d.text, source: active ? "owl" : "chat" }) })
        : fetch(api + "active/reminders/" + d.ref, { method: "DELETE" });
      req.then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && (typeof x.j.detail === "string" ? x.j.detail : Array.isArray(x.j.detail) && x.j.detail[0] && x.j.detail[0].msg)) || "failed");
          draftDone(mid, "reminder_draft");
          var id = add ? x.j.id : d.ref;
          if (!active && id) fetch(api + "brief/chat/reminder-noted", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: id, removed: !add }) }).catch(function () {});
          li.querySelector(".ba").innerHTML = '<span class="small muted">' + L[3] + (add ? " for " + (x.j.when || d.when) : "") + ". It is listed under Settings, Notifications.</span>";
        })
        .catch(function (err) { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); cnote.textContent = (add ? "Not booked: " : "Not taken off: ") + err.message; });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  function mailRuleCard(d, mid) {
    var li = document.createElement("li"); li.className = "ai draft";
    if (d.error) { li.className = "ai err"; li.textContent = "Couldn’t draft that rule: " + d.error; logEl.appendChild(li); return; }
    function fmt(s) { return s ? new Date(s + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" }) : "no end"; }
    var add = d.action !== "remove", edit = d.action === "edit",
      L = edit ? ["Change mail rule #" + d.ref, "Save change", "Keep it as is", "Changed"] : add ? ["Mail rule", "Save", "Not now", "Saved"] : ["Stop a mail rule", "Remove", "Keep it", "Removed"];
    li.innerHTML = '<b class="bq-dh">' + L[0] + '</b><p class="bq-ds"></p><p class="bq-dt"></p>' +
      '<div class="ba"><button type="button" class="toggle" data-act="ok">' + L[1] + '</button>' +
      '<button type="button" class="toggle" data-act="drop">' + L[2] + '</button></div>';
    var lvl = { high: "High", normal: "Normal", low: "Low" }[add ? d.priority : d.level] || "";
    li.querySelector(".bq-ds").textContent = (edit && d.was ? "Was “" + d.was.match + "”; now mail" : "Mail") + " whose sender, address, list or subject contains “" + d.match + "”";
    li.querySelector(".bq-dt").textContent = (add ? lvl + " priority · push " + (d.push ? "on" : "off") + " · until " + fmt(d.until)
      + (d.default_until ? " (a week, as no end was given)" : d.capped ? " (90 days at most)" : "") + ". For mail that arrives from now on." : "#" + d.ref + " · " + lvl + " priority · until " + fmt(d.until));
    logEl.appendChild(li);
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Nothing changed.</span>'; draftDone(mid, "mail_rule_draft"); return; }
      var req = add ? fetch(api + "mail/rules" + (edit ? "/" + d.ref : ""), { method: edit ? "PUT" : "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ match: d.match, priority: d.priority, until: d.until, push: d.push, note: d.note, source: d.source || "owl" }) })
        : fetch(api + "mail/rules/" + d.ref, { method: "DELETE" });
      req.then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && (typeof x.j.detail === "string" ? x.j.detail : Array.isArray(x.j.detail) && x.j.detail[0] && x.j.detail[0].msg)) || "failed");
          draftDone(mid, "mail_rule_draft");
          li.querySelector(".ba").innerHTML = '<span class="small muted">' + (add ? L[3] + (x.j && x.j.id ? " as #" + x.j.id : "") + ", on until " + fmt(d.until) + "." : L[3] + ".") + "</span>";
        })
        .catch(function (err) { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); cnote.textContent = (add ? "Not saved: " : "Not removed: ") + err.message; });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  // a build request the owl drafted: its summary and test steps, filed only when the owner taps File it
  function draftCard(d, mid) {
    var li = document.createElement("li"); li.className = "ai draft";
    li.innerHTML = '<b class="bq-dh">Build request</b><p class="bq-ds"></p>' + (d.test_steps ? '<p class="bq-dt"><span>Check:</span> </p>' : "") +
      '<div class="ba"><button type="button" class="toggle" data-act="file">File it</button><button type="button" class="toggle" data-act="now" title="File it and start a build round for it right away">Build now</button><button type="button" class="toggle" data-act="drop">Not now</button></div>';
    li.querySelector(".bq-ds").textContent = d.summary;
    if (d.test_steps) li.querySelector(".bq-dt").appendChild(document.createTextNode(d.test_steps));
    logEl.appendChild(li);
    li.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act]");
      if (!b) return;
      li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
      if (b.dataset.act === "drop") { li.querySelector(".ba").innerHTML = '<span class="small muted">Not filed.</span>'; draftDone(mid, "draft"); return; }
      fetch(api + (active ? "active/file" : "brief/chat/file"), { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ day: active ? undefined : brief.day, question: d.question, summary: d.summary, test_steps: d.test_steps || "", now: b.dataset.act === "now" }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && x.j.detail) || "failed");
          draftDone(mid, "draft");
          li.querySelector(".ba").innerHTML = '<span class="small muted">Filed as request #' + x.j.request_filed +
            (x.j.round ? ", building now as round #" + x.j.round + "." : " for the next build round.") + "</span>";
        })
        .catch(function (err) { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); cnote.textContent = "Couldn’t file it: " + err.message; });
    });
    li.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  // a picture rides along with the next message: shrunk here (long edge 1568 px, JPEG) so the owl can read it cheaply
  var pic = document.getElementById("brief-pic"), att = document.getElementById("brief-att"), shot = null;
  function attach(url) {
    shot = url;
    if (!att) return;
    att.hidden = !url;
    if (!url) qEl.placeholder = "Message the owl…";
    document.getElementById("brief-att-img").src = url || "";
  }
  var attX = document.getElementById("brief-att-x");
  if (attX) attX.addEventListener("click", function () { attach(null); qEl.focus({ preventScroll: true }); });
  function shrink(file) {
    return new Promise(function (ok, bad) {
      var url = URL.createObjectURL(file), im = new Image();
      im.onload = function () {
        var k = Math.min(1, 1568 / Math.max(im.naturalWidth, im.naturalHeight));
        var c = document.createElement("canvas");
        c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k);
        var g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url); ok(c.toDataURL("image/jpeg", 0.85));
      };
      im.onerror = function () { URL.revokeObjectURL(url); bad(new Error("unreadable")); };
      im.src = url;
    });
  }
  if (pic) pic.addEventListener("change", function () {
    var file = pic.files && pic.files[0];
    pic.value = "";
    if (!file) return;
    shrink(file).then(function (d) { attach(d); qEl.placeholder = "Ask about the picture…"; qEl.focus({ preventScroll: true }); })
      .catch(function () { cnote.textContent = "Couldn’t read that picture."; });
  });
  // New: put this conversation away (kept in History) and start fresh under the briefing
  var newBtn = document.getElementById("brief-new"), hist = document.getElementById("brief-hist");
  if (newBtn) newBtn.addEventListener("click", function () {
    if (!brief || newBtn.disabled) return;
    stop(); newBtn.disabled = true;
    fetch(api + "brief/chat/new?day=" + encodeURIComponent(brief.day), { method: "POST" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { renderChat(j); fold(true); ls("brief-folded", brief.day); if (hist && !hist.hidden) showHistory(); qEl.focus({ preventScroll: true }); })
      .catch(function () { cnote.textContent = "Couldn’t start a new conversation."; })
      .then(function () { newBtn.disabled = false; });
  });
  function showHistory() {
    fetch(api + (active ? "active/history" : "brief/chat/history"), { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { threads: [] }; })
      .then(function (j) {
        var th = j.threads || [];
        if (active) { pastList = th; hist.innerHTML = th.length ? th.map(function (t, i) {   // active mode: each opens in the chat itself
          var first = (t.turns.find(function (x) { return x.role === "owner"; }) || t.turns[0] || { text: "" }).text;
          var when = new Date(t.ended).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
          return '<button type="button" class="act-past" data-i="' + i + '"><b>' + esc(when) + '</b> ' + esc(first.length > 70 ? first.slice(0, 68) + "…" : first) + '</button>';
        }).join("") : '<p class="muted">No earlier conversations yet. New keeps the current one here.</p>';
          hist.hidden = false; box.classList.add("hist-open"); return; }
        hist.innerHTML = th.length ? th.map(function (t) {
          var first = (t.turns.find(function (x) { return x.role === "owner"; }) || t.turns[0] || { text: "" }).text;
          var when = new Date(t.ended).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
          return '<details><summary>' + esc(when) + ' · ' + esc(first.length > 60 ? first.slice(0, 58) + "…" : first) + '</summary>' +
            t.turns.map(function (x) { return '<p><span class="who">' + (x.role === "owner" ? "You" : "Agent") + ':</span> ' + esc(x.text) + '</p>'; }).join("") + '</details>';
        }).join("") : '<p class="muted">No earlier conversations yet. ' + (active ? "New keeps the current one here." : "Every one is kept here: the day’s own once a new briefing arrives, and this one as soon as you tap New.") + '</p>';
        hist.hidden = false;
        box.classList.toggle("hist-open", active);
      });
  }
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  if (cnote) cnote.addEventListener("click", function (e) {
    var u = e.target.closest("a[data-act=uncap]");
    if (u) {  // the owl's dollar caps lifted for the rest of today, or put back (apps/active/routes.py)
      e.preventDefault();
      var on = u.dataset.on === "1";
      if (on && !confirm("Let the owl spend past its daily caps for the rest of today? Its limit of thoughts a day still holds, and the caps return at midnight.")) return;
      fetch(api + "active/uncap", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ on: on }) })
        .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j) renderActive(j); }).catch(function () {});
      return;
    }
    var a = e.target.closest("a[data-act=history]");
    if (!a) return;
    e.preventDefault();
    if (hist.hidden) showHistory(); else hist.hidden = true;
    box.classList.toggle("hist-open", active && !hist.hidden);
  });
  // ---- Active mode (beta, apps/active): the owl's own short pieces, stacked on the Home scene -------------------------
  // GET/POST api/active*. Off (the default) leaves everything above exactly as it was; on, this chat replaces the
  // Agent card: the card sits on the lab (see _brief.html), the welcome hides, and follow-ups go to api/active/say.
  var active = document.documentElement.classList.contains("pa-active"), lastId = 0, slot = document.getElementById("brief-home");
  var bar = document.getElementById("act-st"), owl = null, poller = null;
  var eye = document.getElementById("act-eye");
  function place(on) {   // onto the lab when it is shown, back to the card slot otherwise (the show/hide button goes along)
    var sc = document.querySelector(".c1");
    if (on && sc && getComputedStyle(sc).display !== "none") { if (box.parentNode !== sc) sc.appendChild(box); if (eye && eye.parentNode !== sc) sc.appendChild(eye); }
    else { if (slot && box.previousElementSibling !== slot) slot.after(box); if (eye && slot) box.after(eye); }
  }
  function hideChat(hide) {   // the button at the lab's top right; remembered on this device
    box.classList.toggle("act-hidden", hide);
    try { localStorage.setItem("pa.active.hidden", hide ? "1" : "0"); } catch (e) { /* private mode */ }
    if (!eye) return;
    eye.setAttribute("aria-pressed", hide ? "true" : "false");
    eye.setAttribute("aria-label", hide ? "Show the chat" : "Hide the chat"); eye.title = eye.getAttribute("aria-label");
    if (!hide) { eye.classList.remove("has-new"); scrollEnd(); }
  }
  if (eye) eye.addEventListener("click", function () { hideChat(!box.classList.contains("act-hidden")); });
  function setActive(on) {
    if (on === active) return;
    active = on; lastId = 0;
    try { localStorage.setItem("pa.active", on ? "1" : "0"); } catch (e) { /* private mode */ }
    document.documentElement.classList.toggle("pa-active", on);
    box.classList.toggle("act", on); box.classList.remove("hist-open"); if (hist) hist.hidden = true;
    if (!on) box.classList.remove("act-hidden");
    place(on);
    if (on) box.hidden = false; else if (!brief) box.hidden = true;
    document.dispatchEvent(new CustomEvent("pa:active", { detail: { on: on } }));
    loadChat();
    if (on) startPoll(); else stopPoll();
  }
  function talk() {   // the owl in the lab moves its beak a moment when it has something new
    owl = owl || document.querySelector('.c1 [data-k="owl"]');
    if (!owl || owl.classList.contains("talking")) return;
    owl.classList.add("talking"); setTimeout(function () { if (!box.classList.contains("speaking")) owl.classList.remove("talking"); }, 1800);
  }
  function activeBubble(m, fresh, past) {
    var li;
    if (m.role === "owner") {
      li = bubbleAt("me", m.image && m.text === "(a picture)" ? "" : m.text, m.image ? root + m.image : null, m.created_at);
      if (m.reaction) li.dataset.react = m.reaction;
    } else if (m.role === "house" && m.model === "push") {   // a copy of a push sent to the phone (request #35): marked, with its time
      li = bubbleAt("note", m.text, null, m.created_at);
      li.classList.add("push");
      var tag = document.createElement("span"); tag.className = "bq-push"; tag.textContent = "🔔 Notification · ";
      li.insertBefore(tag, li.firstChild); stamp(li, m.created_at);
    } else if (m.role === "house") {   // a system line (memory noted, trial notices): small text, no bubble
      li = bubbleAt("note", m.text, null, m.created_at);
    } else {
      li = bubbleAt("ai", m.text, null, m.created_at);
      if ((m.role === "agent" || m.role === "reply") && !past) { li.classList.add("rate"); li.dataset.mid = m.id; }
      if (m.role === "reply" && m.model) {  // which model answered, and in Auto that the house chose it (route.py)
        var by = document.createElement("span"), r = m.route || "";
        by.className = "bq-by"; by.textContent = modelName(m.model) + (/^Auto/.test(r) ? " · Auto" : /^Redo/.test(r) ? " · redo" : "");
        li.appendChild(by);
      }
      li._model = m.model || ""; li._route = m.route || "";
      li._fb = m.feedback || null; badge(li, li._fb);
      if (m.role === "agent") clearedMark(li, !!m.cleared);
    }
    li._text = m.text; li._role = m.role; li._at = m.created_at;
    li.dataset.id = m.id;
    if (fresh) li.classList.add("fresh");
    return li;
  }
  function modelName(m) { return /opus/.test(m) ? "Opus" : /sonnet/.test(m) ? "Sonnet" : /haiku/.test(m) ? "Haiku" : m; }
  function badge(li, fb) {   // 👍 / 👎 / 💬 on the bubble, and the owner's comment under its text
    li.querySelectorAll(".bq-fbn").forEach(function (x) { x.remove(); });
    if (!fb || (!fb.verdict && !fb.note)) { delete li.dataset.fbi; return; }
    li.dataset.fbi = fb.verdict > 0 ? "👍" : fb.verdict < 0 ? "👎" : "💬";
    if (fb.note) { var n = document.createElement("span"); n.className = "bq-fbn"; n.textContent = "Your note: " + fb.note; li.appendChild(n); }
  }
  function clearedMark(li, on) {   // "Cleared" under an owl message whose topic the owner cleared (api/active/cleared)
    li._cleared = on;
    li.querySelectorAll(".bq-clr").forEach(function (x) { x.remove(); });
    if (on) { var n = document.createElement("span"); n.className = "bq-fbn bq-clr"; n.textContent = "✓ Cleared: quiet on this unless it changes"; li.appendChild(n); }
  }
  function share(text, title) {   // the phone's share sheet; copied when the browser has none
    if (navigator.share) { navigator.share({ title: title || "From the owl", text: text }).catch(function () {}); return; }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { cnote.textContent = "Copied, ready to paste."; });
  }
  function rateRow(li) {   // tap an owl message: 👍 👎, a comment, share
    var was = li.nextElementSibling && li.nextElementSibling.classList.contains("fb-row");
    logEl.querySelectorAll("li.fb-row").forEach(function (x) { x.remove(); });
    if (was) return;
    var fb = li._fb || { verdict: 0, note: "" }, row = document.createElement("li");
    row.className = "fb-row";
    // one line of icons (owner, 2026-12-12: "this region looks crowded ... pop out boxes for long context or for me to
    // type"): the comment and the model's note open in a small box instead of sitting in the row
    var why = li._role === "reply" && li._route ? modelName(li._model) + ": " + li._route.replace(/^Auto: /, "Auto chose it for ") : "";
    row.innerHTML = '<button type="button" data-v="1" aria-label="Useful" title="Useful">👍</button><button type="button" data-v="-1" aria-label="Not useful" title="Not useful">👎</button>' +
      '<button type="button" data-v="note" aria-label="Comment for the owl" title="Comment">💬</button>' +
      (window.paVoice && paVoice.ok ? '<button type="button" data-v="listen" aria-label="Listen to this message" title="Listen">🔊</button>' : "") +
      '<button type="button" data-v="share" aria-label="Share this message" title="Share">↗</button>' +
      (li._role === "agent" ? '<button type="button" data-v="clear" title="' + (li._cleared ? "Not cleared" : "Cleared: stop bringing it up") + '">' + (li._cleared ? "↺" : "✓") + '</button>' : "") +
      (li._role === "reply" && /sonnet/.test(li._model) ? '<button type="button" data-v="redo" title="Redo with Opus">↻ Opus</button>' : "") +
      (why ? '<button type="button" data-v="why" aria-label="Why this model" title="Why this model">ⓘ</button>' : "");
    var inp = { value: fb.note || "" };   // the comment, typed in the box (fbBox) and sent with the rating
    row.querySelectorAll("button[data-v]").forEach(function (b) { if (b.dataset.v === String(fb.verdict)) b.setAttribute("aria-pressed", "true"); });
    function fbBox(kind) {
      var d = document.createElement("dialog"); d.className = "fb-dlg";
      d.innerHTML = kind === "why"
        ? '<p class="fb-why"></p><div class="fb-go"><button type="button" data-x="close">Close</button></div>'
        : '<textarea class="grow" rows="3" maxlength="500" placeholder="Comment for the owl…" aria-label="Comment on this message"></textarea>' +
          '<div class="fb-go"><button type="button" data-x="close">Cancel</button><button type="button" data-x="save">Save</button></div>';
      (row.closest("dialog") || document.body).appendChild(d);
      if (kind === "why") d.querySelector(".fb-why").textContent = why;
      var ta = d.querySelector("textarea"); if (ta) ta.value = inp.value;
      d.addEventListener("click", function (e) {
        var x = e.target.closest("[data-x]"); if (e.target === d || (x && x.dataset.x === "close")) { d.close(); return; }
        if (x && x.dataset.x === "save") { inp.value = ta.value; d.close(); send(fb.verdict || 0); }
      });
      d.addEventListener("close", function () { d.remove(); });
      d.showModal(); if (ta) setTimeout(function () { ta.focus(); }, 30);
    }
    li.after(row);
    function send(v) {
      fetch(api + "active/feedback", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message_id: Number(li.dataset.mid), verdict: v, note: inp.value.trim() }) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (j) { li._fb = j.message.feedback || null; badge(li, li._fb); row.remove(); })
        .catch(function () { cnote.textContent = "Couldn’t save that rating."; });
    }
    row.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-v]");
      if (!b) return;
      e.stopPropagation();
      if (b.dataset.v === "share") { share(li._text); return; }
      if (b.dataset.v === "redo") {  // the same question again on Opus; the new answer goes below this one
        b.disabled = true; b.textContent = "Asking Opus…";
        fetch(api + "active/redo", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message_id: Number(li.dataset.mid) }) })
          .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
          .then(function (x) { if (!x.ok) throw new Error((x.j && x.j.detail) || "failed"); row.remove(); renderActive(x.j); })
          .catch(function (err) { b.disabled = false; b.textContent = "↻ Opus"; cnote.textContent = "Couldn’t redo: " + err.message; });
        return;
      }
      if (b.dataset.v === "listen") {  // the owl reads this message in the voice picked in Settings, Agent
        if (b.getAttribute("aria-pressed") === "true") { paVoice.stop(); return; }
        b.setAttribute("aria-pressed", "true");
        paVoice.speak(li._text, { onend: function () { b.setAttribute("aria-pressed", "false"); } });
        return;
      }
      if (b.dataset.v === "clear") {   // the owner: this is cleared, stop bringing it up unless something really changes
        fetch(api + "active/cleared", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message_id: Number(li.dataset.mid), on: !li._cleared }) })
          .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
          .then(function (j) { row.remove(); renderActive(j); })
          .catch(function () { cnote.textContent = "Couldn’t mark that cleared."; });
        return;
      }
      if (b.dataset.v === "note") { fbBox("note"); return; }
      if (b.dataset.v === "why") { fbBox("why"); return; }
      var v = Number(b.dataset.v);
      send(fb.verdict === v ? 0 : v);   // the same thumb again takes it back
    });
    row.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  logEl.addEventListener("click", function (e) {
    if (!active || viewing) return;
    var li = e.target.closest("li.rate");
    if (!li || e.target.closest("a,button,input")) return;
    rateRow(li);
  });
  // a past chat, shown as it looked, read-only, with Share (for passing it on) and Back
  var viewing = null, pastList = [];
  function openPast(t) {
    viewing = t; box.classList.add("past"); box.classList.remove("hist-open"); if (hist) hist.hidden = true;
    Array.prototype.slice.call(logEl.children).forEach(function (li) { if (li.id !== "brief-msg" && li.id !== "brief-welcome") li.remove(); });
    var when = new Date(t.ended).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    bubble("note", "A past chat, put away " + when + ".");
    (t.messages || []).forEach(function (m) { activeBubble(m, false, true); });
    if (bar) bar.textContent = "Past chat";
    logEl.scrollTop = 0;
  }
  function transcript(t) {
    var who = { agent: "Owl", reply: "Owl", owner: "Me", house: "Note" };
    return (t.messages || []).filter(function (m) { return !m.preview || m.role !== "house"; }).map(function (m) {
      return who[m.role] + ": " + m.text + (m.reaction ? " [" + m.reaction + "]" : "");
    }).join("\n\n");
  }
  if (hist) hist.addEventListener("click", function (e) {
    var b = e.target.closest("button.act-past");
    if (b && pastList[Number(b.dataset.i)]) openPast(pastList[Number(b.dataset.i)]);
  });
  var shareBtn = document.getElementById("act-share"), backBtn = document.getElementById("act-back");
  if (shareBtn) shareBtn.addEventListener("click", function () {
    if (!viewing) return;
    share(transcript(viewing), "Chat with the owl, " + new Date(viewing.ended).toLocaleDateString(undefined, { month: "short", day: "numeric" }));
  });
  if (backBtn) backBtn.addEventListener("click", function () { viewing = null; box.classList.remove("past"); loadActive(); });
  var pick = document.getElementById("act-pick");
  if (pick) pick.addEventListener("change", function () {  // Auto, Opus or Sonnet for the answers (api/active/answer-model)
    var v = pick.value; pick.disabled = true;
    fetch(api + "active/answer-model", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: v }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { renderActive(j); })
      .catch(function () { cnote.textContent = "Couldn’t change the model."; })
      .then(function () { pick.disabled = false; });
  });
  function activeFoot(j) {
    if (pick && j.answer_labels) Array.prototype.forEach.call(pick.options, function (o) { if (j.answer_labels[o.value]) o.textContent = j.answer_labels[o.value]; });  // Sonnet 5.5 · medium
    if (pick && j.answer_model) pick.value = j.answer_model;
    var t = j.today || {}, usd = (t.think_usd || 0) + (t.reply_usd || 0);
    cnote.innerHTML = '<a href="#" data-act="history">History</a>' + (usd ? " · $" + usd.toFixed(2) + " today" : "") +
      (j.uncapped ? ' · no cap today (<a href="#" data-act="uncap" data-on="0">caps back on</a>)' : ' · <a href="#" data-act="uncap" data-on="1">No cap today</a>');
    if (bar) bar.textContent = j.thinking ? "Thinking it over…" : (t.pieces ? t.pieces + " thought" + (t.pieces === 1 ? "" : "s") + " today" : "Listening for news");
  }
  function scrollEnd() { logEl.scrollTop = logEl.scrollHeight; }
  function renderActive(j) {
    Array.prototype.slice.call(logEl.children).forEach(function (li) { if (li.id !== "brief-msg" && li.id !== "brief-welcome") li.remove(); });
    (j.messages || []).forEach(function (m) { activeBubble(m, false); pendingCards(m); lastId = Math.max(lastId, m.id); });
    activeFoot(j); scrollEnd();
  }
  function loadActive() {
    fetch(api + "active", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (!j) return; if (!j.enabled) { setActive(false); return; } renderActive(j); }).catch(function () {});
  }
  function poll() {
    if (!active || document.hidden || viewing) return;
    fetch(api + "active?after=" + lastId, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j) return;
        if (!j.enabled) { setActive(false); return; }
        var said = false, aloud = [];
        (j.messages || []).forEach(function (m) {
          if (m.id <= lastId || logEl.querySelector('li[data-id="' + m.id + '"]')) return;
          activeBubble(m, true); pendingCards(m); lastId = Math.max(lastId, m.id); said = said || m.role === "agent";
          if (m.role === "agent" || (m.role === "house" && /^⏰/.test(m.text || ""))) aloud.push(m.text);  // new thoughts and reminders
        });
        // read aloud while the app is open, when this device asked for it (Settings, Agent, Speaking voice)
        if (aloud.length && window.paVoice && paVoice.auto() && !paVoice.speaking()) paVoice.speak(aloud.join(". "));
        activeFoot(j);
        if (said) { scrollEnd(); talk(); if (eye && box.classList.contains("act-hidden")) eye.classList.add("has-new"); }  // a dot while hidden
      }).catch(function () {});
  }
  function startPoll() { if (!poller) poller = setInterval(poll, 40000); }
  function stopPoll() { if (poller) { clearInterval(poller); poller = null; } }
  document.addEventListener("visibilitychange", function () { if (!document.hidden) poll(); });
  function sayActive(q, img, w) {
    fetch(api + "active/say", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: q, image: img, appearance: window.paAppearance ? window.paAppearance.current() : null }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        if (!x.ok) { w.className = "ai err"; w.textContent = (x.j && typeof x.j.detail === "string" && x.j.detail) || "Something went wrong."; qEl.value = q; attach(img);
          document.dispatchEvent(new CustomEvent("pa:reply", { detail: { text: "", error: w.textContent } })); return; }
        renderActive(x.j);
        document.dispatchEvent(new CustomEvent("pa:reply", { detail: { text: x.j.reply || "" } }));  // the talk mode reads it aloud (listen.js)
        if (x.j.settings && window.paAppearance) window.paAppearance.change(x.j.settings);
        eventKinds(x.j).forEach(function (k) { if (x.j[k].error) eventCard(x.j[k]); });  // the kept drafts came with the messages
        if (x.j.mail_rule_draft && x.j.mail_rule_draft.error) mailRuleCard(x.j.mail_rule_draft);
        if (x.j.reminder_draft && x.j.reminder_draft.error) reminderCard(x.j.reminder_draft);
        if (x.j.calendar_rule_draft && x.j.calendar_rule_draft.error) calRuleCard(x.j.calendar_rule_draft);
        if (x.j.todo_draft && x.j.todo_draft.error) todoCard(x.j.todo_draft);
        scrollEnd();
      })
      .catch(function () { w.className = "ai err"; w.textContent = "No connection to the house."; qEl.value = q; attach(img);
        document.dispatchEvent(new CustomEvent("pa:reply", { detail: { text: "", error: "No connection to the house." } })); })
      .then(function () { sendBtn.disabled = false; });
  }
  var refreshBtn = document.getElementById("act-refresh");
  if (refreshBtn) refreshBtn.addEventListener("click", function () {   // blank the chat; it is kept in History
    if (!active || refreshBtn.disabled) return;
    refreshBtn.disabled = true;
    fetch(api + "active/refresh", { method: "POST" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { box.classList.remove("hist-open"); if (hist) hist.hidden = true; lastId = 0; renderActive(j); })
      .catch(function () { cnote.textContent = "Couldn’t refresh."; })
      .then(function () { refreshBtn.disabled = false; });
  });
  if (headline) headline.addEventListener("click", function () { if (active && msgEl) { msgEl.classList.toggle("open"); } });
  // is the mode on? (the API is the truth; this device's memory only placed the card before the first paint)
  fetch(api + "active", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) {
      if (!j) return;
      if (j.enabled !== active) setActive(!!j.enabled);
      else if (active) { renderActive(j); startPoll(); }
    }).catch(function () {});
  // For the scene's bubble: today's briefing, if any.
  window.paBriefing = { get: function () { return brief; }, speak: speak, stop: stop, speaking: function () { return canSpeak && speechSynthesis.speaking; } };
  // for the Home feed (feed.js): the owl's drafted cards drawn into a post's thread with the chat's own card code, and
  // the chat put behind its button when the feed takes Home
  window.paCards = { draw: function (container, m) { var keep = logEl; logEl = container; try { pendingCards(m); } finally { logEl = keep; } } };
  window.paChat = { hide: function (h) { if (eye) hideChat(h); } };
  if (canSpeak) speechSynthesis.onvoiceschanged = function () {};
})();
