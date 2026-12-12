// The owl's draft cards for the chat sheet (core/web/shell, app.js; owner 2026-12-12: the header chat becomes the main
// way in, so drafts are confirmed there too). A copy of the cards in apps/briefing/static/briefing.js, which Home's chat
// still uses, until the two chats are one (step 3 of the plan); keep the copies in step until then.
(function () {
  var root = document.body.dataset.root || "", api = root + "api/", logEl = null;
  var active = true, brief = {};  // the sheet always talks to the owl's (active) chat
  // the status line Home's chat has: here a failure shows as a small line in the sheet
  var cnote = {}; Object.defineProperty(cnote, "textContent", { set: function (v) {
    if (!v || !logEl) return; var n = document.createElement("li"); n.className = "note"; n.textContent = v; logEl.appendChild(n); } });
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
  window.paDraftCards = {
    draw: function (container, m) { logEl = container; pendingCards(m); },            // drafts kept with a message
    fromReply: function (container, j) {                                               // drafts in a fresh answer
      logEl = container;
      if (j.draft) draftCard(j.draft);
      eventKinds(j).forEach(function (k) { eventCard(j[k], null, k); });
      if (j.mail_rule_draft) mailRuleCard(j.mail_rule_draft);
      if (j.reminder_draft) reminderCard(j.reminder_draft);
      if (j.calendar_rule_draft) calRuleCard(j.calendar_rule_draft);
      if (j.todo_draft) todoCard(j.todo_draft);
    }
  };
})();
