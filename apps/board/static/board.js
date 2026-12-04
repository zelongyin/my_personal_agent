// Home card slot: Briefing by default; Board when there is no briefing, when the briefing was cleared for the day, or on
// request; Ideas (the agents' suggestions, answered here through api/suggestions) on request.
(function () {
  var sw = document.getElementById("bb-switch"), board = document.getElementById("board"), ideas = document.getElementById("ideas"), brief = document.getElementById("brief");
  if (!sw || !board || !ideas) return;
  var root = document.body.dataset.root || "", api = root + "api/";
  var list = document.getElementById("board-list"), empty = document.getElementById("board-empty"), count = document.getElementById("bb-count");
  var ilist = document.getElementById("ideas-list"), iempty = document.getElementById("ideas-empty"), icount = document.getElementById("ideas-count");
  var items = [], sugg = [], hasBrief = false, choice = null;
  var fine = matchMedia("(hover: hover) and (pointer: fine)").matches;  // a keyboard and mouse: show the Ctrl+Enter hint
  var page = document.body.dataset.tab === "board";  // Dev → Board (board.html): both lists, no switch
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function cleared() { return brief && brief.dataset.day && ls("brief-cleared") === brief.dataset.day; }
  function act() { return document.documentElement.classList.contains("pa-active"); }  // active mode: the chat lives on the lab
  function show(which) {
    if (page) {
      sw.hidden = true; sw.style.display = "none"; board.hidden = false; ideas.hidden = false;  // .bb-switch's display:flex beats [hidden]
      ["board", "ideas"].forEach(function (c) { if (sigs[c] !== undefined) ls("pa.seen." + c, sigs[c]); });
      return;
    }
    if (which === "brief" && (act() || !(hasBrief && !cleared()))) which = "board";
    if (brief && !act()) brief.hidden = which !== "brief";
    var ab = sw.querySelector('button[data-card="brief"]'); if (ab) ab.hidden = act();
    board.hidden = which !== "board";
    ideas.hidden = which !== "ideas";
    sw.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x.dataset.card === which)); });
    Object.keys(sigs).forEach(star);
  }
  // a star on a pill when its card changed since this device last had it open: a new briefing or agent reply, a board
  // item or reply, an idea awaiting an answer. Opening the card clears it.
  var sigs = {};
  function star(card) {
    var btn = sw.querySelector('button[data-card="' + card + '"]'), sig = sigs[card];
    if (!btn || sig === undefined) return;
    var open = (btn.getAttribute("aria-pressed") === "true" && !sw.hidden) || (page && card !== "brief");  // on Dev → Board both are open
    if (open) ls("pa.seen." + card, sig);
    var fresh = !open && sig !== "" && ls("pa.seen." + card) !== sig, el = btn.querySelector(".star");
    if (fresh && !el) btn.insertAdjacentHTML("afterbegin", '<span class="star" aria-hidden="true">★</span><span class="vh">New: </span>');
    if (!fresh && el) { el.remove(); var vh = btn.querySelector(".vh"); if (vh) vh.remove(); }
  }
  function signed(card, sig) { sigs[card] = sig; star(card); }
  // what this device had seen when the page opened: items not in it get a dot, so the star points at something
  var seen0 = { board: ls("pa.seen.board") || "", ideas: ls("pa.seen.ideas") || "" };
  function isNew(card, entry) { return seen0[card] !== "" && seen0[card].split("|").indexOf(entry) < 0; }
  function dot(card, entry) { return isNew(card, entry) ? '<span class="bi-new" aria-hidden="true">●</span><span class="vh">changed: </span>' : ""; }
  function pick() { show(choice || (hasBrief && !cleared() ? "brief" : "board")); }
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function code(s) { return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>"); }
  function since(d) { return d ? '<span class="since">since ' + esc(d.slice(5).replace("-", "/")) + '</span>' : ""; }
  // a reply that set an agent to work locks the item until it changes, so it is clear the work is underway; Unlock
  // (this device) or deleting the reply opens it again
  function lockOf(it) {
    var reps = it.replies || [], r = reps[reps.length - 1];
    if (!r && it.by === "owner") r = { now: it.route !== "queue", work: it.route === "queue", on: it.since, at: it.at };  // a ticket you raised, not answered yet
    if (!r || r.by || !(r.now || r.work) || ls("pa.unlock." + it.id) === String(reps.length)) return null;  // an agent's answer ends the lock
    return r;
  }
  function lockLine(it) {
    var r = lockOf(it);
    if (!r) return "";
    var when = (r.on ? r.on.slice(5).replace("-", "/") : "") + (r.at ? " " + r.at : "");
    return '<p class="bi-lock ' + (r.now ? "now" : "queue") + '">' + (r.now ? "⚡ The agent is on it" : "⏳ Queued for the next build round" + (r.inbox_id ? " (request #" + esc(r.inbox_id) + ")" : "")) +
      (when ? '<span class="bi-on"> · since ' + esc(when) + "</span>" : "") + ' <button type="button" class="lnk bi-unlock">Unlock</button></p>';
  }
  // each item shows as its title; opened, its details, the owner's replies, and a box to reply or add it to the agents' work
  function render() {
    // items that wait on the owner first, then the agents' (owner, 2026-11-14); each group keeps the file's order
    var ordered = items.filter(function (it) { return it.who === "owner"; }).concat(items.filter(function (it) { return it.who !== "owner"; }));
    list.innerHTML = ordered.map(function (it) {
      var reps = (it.replies || []).map(function (r, n) {  // a ticket thread: the owner's replies and the agents' answers
        var when = esc((r.on || "").slice(5).replace("-", "/")) + (r.at ? " " + esc(r.at) : "");
        if (r.by) return '<li data-n="' + n + '" class="ag"><div class="bi-rh"><b>' + esc(r.by) + '</b> <span class="bi-on">' + when + '</span></div><div class="bi-rt">' + code(r.text) + '</div></li>';
        return '<li data-n="' + n + '" class="me"><div class="bi-rh"><b>You</b> <span class="bi-on">' + when + '</span>' +
          (r.work ? ' <span class="bi-work">⏳ queued' + (r.inbox_id ? " #" + esc(r.inbox_id) : "") + '</span>' : r.now ? ' <span class="bi-work now">⚡ sent now</span>' : "") +
          ' <button type="button" class="bi-del" aria-label="Delete this reply">Delete</button></div><div class="bi-rt">' + esc(r.text) + '</div></li>';
      }).join("");
      var who = it.by === "owner" ? '<span class="who mine" title="A ticket you raised">you → ' + esc(it.role || "agent") + "</span>" : '<span class="who ' + esc(it.who) + '">' + esc(it.who) + "</span>";
      return '<li data-id="' + esc(it.id) + '"><details class="bi"><summary>' + who +
        '<span class="bi-title">' + dot("board", it.id + ":" + it.title + ":" + (it.replies || []).length) + code(it.title || it.text) + (lockOf(it) ? (lockOf(it).now ? ' <span class="bi-st" title="The agent is on it">⚡</span>' : ' <span class="bi-st" title="Queued for the build round">⏳</span>') : "") + (it.replies && it.replies.length ? ' <span class="bi-n">' + it.replies.length + '</span>' : "") + '</span></summary>' +
        '<div class="bi-body"><p class="bi-text">' + code(it.text) + since(it.since) + '</p>' +
        (it.note ? '<p class="note">' + code(it.note) + '</p>' : "") +
        ((it.commands || []).length ? '<ol class="bi-cmds">' + it.commands.map(function (c) {
          return '<li>' + (c.why ? '<span class="bi-why">' + esc(c.why) + (c.optional ? ' <i>(optional)</i>' : "") + '</span>' : "") +
            '<code>' + esc(c.run) + '</code>' +
            '<button type="button" class="bi-copy" data-run="' + esc(c.run) + '">Copy</button></li>';
        }).join("") + '</ol>' : "") +
        (reps ? '<ol class="bi-replies">' + reps + '</ol>' : "") +
        '<form class="rv bi-form"><textarea class="grow" rows="2" data-enter="newline" maxlength="2000" placeholder="Reply or feedback" aria-label="Reply to this item"></textarea>' +
        '<button type="submit" data-r="now" title="Send to the agent now: it starts on it in its session">⚡ Reply now</button>' +
        '<button type="submit" data-r="queue" title="Add to the queued requests: the next build round takes it">⏳ Queue</button></form>' +
        lockLine(it) +
        '<p class="bi-hint small muted">Enter starts a new line' + (fine ? "; Ctrl+Enter or ⌘+Enter sends" : "") + '.</p>' +
        '<p class="bi-msg small muted" aria-live="polite"></p></div></details></li>';
    }).join("");
    list.querySelectorAll(".bi-lock").forEach(function (p) {
      var form = p.parentElement.querySelector(".bi-form"), r = lockOf(items.filter(function (x) { return x.id === p.closest("li[data-id]").dataset.id; })[0] || {});
      if (!form || !r) return;
      form.classList.add("locked");
      form.querySelectorAll("textarea,button").forEach(function (x) { x.disabled = true; });
      var chosen = form.querySelector('button[data-r="' + (r.now ? "now" : "queue") + '"]'); if (chosen) chosen.setAttribute("aria-pressed", "true");
    });
    empty.hidden = items.length > 0;
    count.textContent = items.length ? "(" + items.length + ")" : "";
    signed("board", items.map(function (it) { return it.id + ":" + it.title + ":" + (it.replies || []).length; }).join("|"));
  }
  // copy a command to the clipboard; falls back to selecting it when the browser refuses
  board.addEventListener("click", function (e) {
    var b = e.target.closest(".bi-copy"); if (!b) return;
    e.preventDefault();
    var run = b.dataset.run, done = function (ok) { b.textContent = ok ? "Copied" : "Select it"; setTimeout(function () { b.textContent = "Copy"; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(run).then(function () { done(true); }, function () { done(false); });
    else { try { var r = document.createRange(); r.selectNodeContents(b.previousElementSibling); var sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); done(true); } catch (x) { done(false); } }
  });

  // take back a reply: removed from the file; if it went to the agents' work and no round has taken it yet, withdrawn there too
  board.addEventListener("click", function (e) {
    var b = e.target.closest(".bi-del"); if (!b) return;
    e.preventDefault();
    var li = b.closest("li[data-id]"), rep = b.closest("li[data-n]"), msg = li.querySelector(".bi-msg");
    if (!confirm("Delete this reply?")) return;
    b.disabled = true;
    fetch(api + "board/" + encodeURIComponent(li.dataset.id) + "/replies/" + rep.dataset.n, { method: "DELETE" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (it) {
        items = items.map(function (x) { return x.id === it.id ? it : x; }); render();
        var open = list.querySelector('li[data-id="' + it.id + '"] details'); if (open) open.open = true;
        var m = list.querySelector('li[data-id="' + it.id + '"] .bi-msg');
        if (m) m.textContent = it.withdrawn === "inbox" ? "Reply deleted, and taken out of the agents’ work." :
          it.withdrawn === "built" ? "Reply deleted. It was already in a build round, so that round keeps it." : "Reply deleted.";
      })
      .catch(function () { b.disabled = false; msg.textContent = "Couldn’t delete. Try again."; });
  });

  board.addEventListener("click", function (e) {
    var u = e.target.closest(".bi-unlock"); if (!u) return;
    var li = u.closest("li[data-id]"), it = items.filter(function (x) { return x.id === li.dataset.id; })[0];
    if (!it) return;
    ls("pa.unlock." + it.id, String((it.replies || []).length)); render();
    var d = list.querySelector('li[data-id="' + it.id + '"] details'); if (d) d.open = true;
  });
  board.addEventListener("submit", function (e) {
    var form = e.target.closest(".bi-form"), li = e.target.closest("li[data-id]");
    if (!form || !li) return;
    e.preventDefault();
    var inp = form.querySelector("textarea"), route = (e.submitter && e.submitter.dataset.r) || "now", work = route === "queue", msg = li.querySelector(".bi-msg");
    var text = inp.value.trim();
    if (!text) { msg.textContent = work ? "Say what the agents should do." : "Write a reply first."; inp.focus(); return; }
    form.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    fetch(api + "board/" + encodeURIComponent(li.dataset.id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text, route: route }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (it) {
        items = items.map(function (x) { return x.id === it.id ? it : x; }); render();
        var open = list.querySelector('li[data-id="' + it.id + '"] details'); if (open) open.open = true;
        var m = list.querySelector('li[data-id="' + it.id + '"] .bi-msg'); if (m) m.textContent = work ? "Queued: the next build round takes it." : (it.notified && it.notified.delivered ? "Sent: the agent has it now." : "Saved. The agent’s session isn’t open, so it reads this at its next task.");
      })
      .catch(function () { form.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); msg.textContent = "Couldn’t save. Try again."; });
  });
  // each idea shows as its title with Yes/No (or the verdict) at the right of that line; opened, the full text, the note,
  // the feedback box or the reply, and Reopen
  // a yes carries what became of it (it.build, from the inbox and the rounds): built and deployed ones, and noes, fold
  // into Done under the list, so the card holds only what is open or on its way
  var VERDICT = { deployed: "built", ready: "ready", building: "building", failed: "failed" };
  function finished(it) { return it.status === "no" || !!(it.build && it.build.done); }
  function renderIdeas() {
    var live = sugg.filter(function (it) { return !finished(it); }), done = sugg.filter(finished);
    ilist.innerHTML = live.map(ideaHtml).join("");
    var dwrap = document.getElementById("ideas-done");
    if (dwrap) {
      document.getElementById("ideas-done-list").innerHTML = done.map(ideaHtml).join("");
      document.getElementById("ideas-done-count").textContent = "(" + done.length + ")";
      dwrap.hidden = !done.length;
    }
    iempty.hidden = live.length > 0;
    var open = sugg.filter(function (s) { return s.status === "open"; }).length;
    icount.textContent = open ? "(" + open + ")" : "";
    signed("ideas", sugg.filter(function (s) { return s.status === "open"; }).map(function (s) { return s.id; }).join("|"));
  }
  function ideaHtml(it) {
      var open = it.status === "open", b = it.build || null, v = (b && VERDICT[b.stage]) || it.status;
      var act = open
        ? '<span class="bi-act"><button type="button" data-v="yes">Yes</button><button type="button" data-v="no">No</button></span>'
        : '<span class="bi-act"><span class="verdict ' + esc(v) + '">' + esc(v) + '</span></span>';
      // open: a feedback box (Send keeps the note without a verdict; Yes/No take it along); answered: the note and Reopen
      var more = open
        ? (it.reply ? '<p class="note">Your note: ' + esc(it.reply) + '</p>' : "") +
          '<form class="rv bi-fb"><textarea class="grow" rows="1" data-enter="newline" maxlength="2000" placeholder="' + (it.reply ? "change your note" : "feedback (optional)") + '" aria-label="Feedback">' + esc(it.reply || "") + '</textarea>' +
          '<button type="submit" class="lnk">Send</button></form>'
        : '<div class="rv">' + (it.reply ? '<span class="reply">' + esc(it.reply) + '</span>' : '<span class="reply muted">no feedback</span>') +
          '<button type="button" class="lnk" data-v="open">Reopen</button></div>';
      return '<li data-id="' + esc(it.id) + '"><details class="bi"><summary><span class="who">' + esc(it.who) + '</span>' +
        '<span class="bi-title">' + (open ? dot("ideas", it.id) : "") + code(it.title || it.text) +
        (b ? '<span class="bi-build">' + esc(b.label) + '</span>' : "") + '</span>' + act + '</summary>' +
        '<div class="bi-body"><p class="bi-text">' + code(it.text) + since(it.since) + '</p>' +
        (it.note ? '<p class="note">' + code(it.note) + '</p>' : "") +
        ((it.commands || []).length ? '<ol class="bi-cmds">' + it.commands.map(function (c) {
          return '<li>' + (c.why ? '<span class="bi-why">' + esc(c.why) + (c.optional ? ' <i>(optional)</i>' : "") + '</span>' : "") +
            '<code>' + esc(c.run) + '</code>' +
            '<button type="button" class="bi-copy" data-run="' + esc(c.run) + '">Copy</button></li>';
        }).join("") + '</ol>' : "") + more + '</div></details></li>';
  }
  function answer(li, status) {
    var inp = li.querySelector(".bi-fb textarea"), body = { status: status, reply: inp ? inp.value.trim() : "" };
    li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    fetch(api + "suggestions/" + encodeURIComponent(li.dataset.id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (it) {
        var wasOpen = !!li.querySelector("details[open]");
        sugg = sugg.map(function (s) { return s.id === it.id ? it : s; }); renderIdeas();
        var d = ilist.querySelector('li[data-id="' + it.id + '"] details'); if (d && wasOpen) d.open = true;  // an answer or Reopen keeps the item unfolded
      })
      .catch(function () { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); });
  }
  ideas.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-v]"), li = e.target.closest("li[data-id]");
    if (!b || !li) return;
    e.preventDefault();  // a Yes/No inside the summary line must not fold or unfold the item
    answer(li, b.dataset.v);
  });
  ideas.addEventListener("submit", function (e) {  // Enter or Send in the feedback box: the note is kept, the idea stays open
    var f = e.target.closest(".bi-fb"), li = e.target.closest("li[data-id]");
    if (!f || !li) return;
    e.preventDefault();
    if (!f.querySelector("textarea").value.trim()) return;
    answer(li, "open");
  });
  sw.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-card]");
    if (!b) return;
    choice = b.dataset.card;
    if (choice === "brief" && cleared()) { ls("brief-cleared", ""); }   // asking for the briefing again un-clears it
    show(choice);
  });
  // briefing.js tells us when a briefing is on the page (and its day); the Clear button lives on the briefing card
  document.addEventListener("pa:brief", function (e) { hasBrief = !!(e.detail && e.detail.day); pick(); });
  document.addEventListener("pa:brief-clear", function () { choice = null; pick(); });
  document.addEventListener("pa:agent", function (e) { signed("brief", (e.detail && e.detail.sig) || ""); });
  document.addEventListener("pa:active", function () { choice = null; pick(); });  // briefing.js switched active mode
  // the live board (replies included) comes from the API; the build's board.json is the fallback
  function loadBoard() {
    return fetch(api + "board", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { if (!j || !Array.isArray(j.items)) throw new Error("no items"); return j; })
      .catch(function () { return fetch(root + "board.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { items: [] }; }); })
      .then(function (j) { items = j.items || []; render(); sw.hidden = false; pick(); })
      .catch(function () { render(); sw.hidden = false; pick(); });
  }
  loadBoard();
  // the live list (answers included) comes from the API; the build's suggestions.json is the fallback
  fetch(api + "suggestions", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (j) { if (!j || !Array.isArray(j.items)) throw new Error("no items"); return j; })
    .catch(function () { return fetch(root + "suggestions.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { items: [] }; }); })
    .then(function (j) { sugg = j.items || []; renderIdeas(); }).catch(function () { renderIdeas(); });
  if (window.paBriefing && window.paBriefing.get()) { hasBrief = true; pick(); }
  window.paBoard = { items: function () { return items; }, ideas: function () { return sugg; }, show: show, reload: loadBoard };
  var nb = document.getElementById("bb-new");  // a ticket of your own, from the sheet feed.js keeps (Home only)
  if (nb && window.paRaise) { nb.hidden = false; nb.addEventListener("click", function () { window.paRaise.open("ticket"); }); }
})();
