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
  // each item shows as its title; opened, its details, the owner's replies, and a box to reply or add it to the agents' work
  function render() {
    // items that wait on the owner first, then the agents' (owner, 2026-11-14); each group keeps the file's order
    var ordered = items.filter(function (it) { return it.who === "owner"; }).concat(items.filter(function (it) { return it.who !== "owner"; }));
    list.innerHTML = ordered.map(function (it) {
      var reps = (it.replies || []).map(function (r, n) {
        return '<li data-n="' + n + '"><span class="bi-on">' + esc((r.on || "").slice(5).replace("-", "/")) + '</span> ' + esc(r.text) + (r.work ? ' <span class="bi-work">in the agents’ work</span>' : "") +
          ' <button type="button" class="bi-del" aria-label="Delete this reply">Delete</button></li>';
      }).join("");
      return '<li data-id="' + esc(it.id) + '"><details class="bi"><summary><span class="who ' + esc(it.who) + '">' + esc(it.who) + '</span>' +
        '<span class="bi-title">' + dot("board", it.id + ":" + it.title + ":" + (it.replies || []).length) + code(it.title || it.text) + (it.replies && it.replies.length ? ' <span class="bi-n">' + it.replies.length + '</span>' : "") + '</span></summary>' +
        '<div class="bi-body"><p class="bi-text">' + code(it.text) + since(it.since) + '</p>' +
        (it.note ? '<p class="note">' + code(it.note) + '</p>' : "") +
        ((it.commands || []).length ? '<ol class="bi-cmds">' + it.commands.map(function (c) {
          return '<li>' + (c.why ? '<span class="bi-why">' + esc(c.why) + (c.optional ? ' <i>(optional)</i>' : "") + '</span>' : "") +
            '<code>' + esc(c.run) + '</code>' +
            '<button type="button" class="bi-copy" data-run="' + esc(c.run) + '">Copy</button></li>';
        }).join("") + '</ol>' : "") +
        (reps ? '<ol class="bi-replies">' + reps + '</ol>' : "") +
        '<form class="rv bi-form"><textarea class="grow" rows="2" data-enter="newline" maxlength="2000" placeholder="Reply or feedback" aria-label="Reply to this item"></textarea>' +
        '<button type="submit" data-w="0">Reply</button><button type="submit" data-w="1">Add to agents’ work</button></form>' +
        '<p class="bi-hint small muted">Enter starts a new line' + (fine ? "; Ctrl+Enter or ⌘+Enter sends" : "") + '.</p>' +
        '<p class="bi-msg small muted" aria-live="polite"></p></div></details></li>';
    }).join("");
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

  board.addEventListener("submit", function (e) {
    var form = e.target.closest(".bi-form"), li = e.target.closest("li[data-id]");
    if (!form || !li) return;
    e.preventDefault();
    var inp = form.querySelector("textarea"), work = e.submitter && e.submitter.dataset.w === "1", msg = li.querySelector(".bi-msg");
    var text = inp.value.trim();
    if (!text) { msg.textContent = work ? "Say what the agents should do." : "Write a reply first."; inp.focus(); return; }
    form.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    fetch(api + "board/" + encodeURIComponent(li.dataset.id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text, work: work }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (it) {
        items = items.map(function (x) { return x.id === it.id ? it : x; }); render();
        var open = list.querySelector('li[data-id="' + it.id + '"] details'); if (open) open.open = true;
        var m = list.querySelector('li[data-id="' + it.id + '"] .bi-msg'); if (m) m.textContent = work ? "Saved, and added to the agents’ next build round." : "Reply saved.";
      })
      .catch(function () { form.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); msg.textContent = "Couldn’t save. Try again."; });
  });
  // each idea shows as its title with Yes/No (or the verdict) at the right of that line; opened, the full text, the note,
  // the feedback box or the reply, and Reopen
  function renderIdeas() {
    ilist.innerHTML = sugg.map(function (it) {
      var open = it.status === "open";
      var act = open
        ? '<span class="bi-act"><button type="button" data-v="yes">Yes</button><button type="button" data-v="no">No</button></span>'
        : '<span class="bi-act"><span class="verdict ' + esc(it.status) + '">' + esc(it.status) + '</span></span>';
      // open: a feedback box (Send keeps the note without a verdict; Yes/No take it along); answered: the note and Reopen
      var more = open
        ? (it.reply ? '<p class="note">Your note: ' + esc(it.reply) + '</p>' : "") +
          '<form class="rv bi-fb"><textarea class="grow" rows="1" data-enter="newline" maxlength="2000" placeholder="' + (it.reply ? "change your note" : "feedback (optional)") + '" aria-label="Feedback">' + esc(it.reply || "") + '</textarea>' +
          '<button type="submit" class="lnk">Send</button></form>'
        : '<div class="rv">' + (it.reply ? '<span class="reply">' + esc(it.reply) + '</span>' : '<span class="reply muted">no feedback</span>') +
          '<button type="button" class="lnk" data-v="open">Reopen</button></div>';
      return '<li data-id="' + esc(it.id) + '"><details class="bi"><summary><span class="who">' + esc(it.who) + '</span>' +
        '<span class="bi-title">' + (open ? dot("ideas", it.id) : "") + code(it.title || it.text) + '</span>' + act + '</summary>' +
        '<div class="bi-body"><p class="bi-text">' + code(it.text) + since(it.since) + '</p>' +
        (it.note ? '<p class="note">' + code(it.note) + '</p>' : "") +
        ((it.commands || []).length ? '<ol class="bi-cmds">' + it.commands.map(function (c) {
          return '<li>' + (c.why ? '<span class="bi-why">' + esc(c.why) + (c.optional ? ' <i>(optional)</i>' : "") + '</span>' : "") +
            '<code>' + esc(c.run) + '</code>' +
            '<button type="button" class="bi-copy" data-run="' + esc(c.run) + '">Copy</button></li>';
        }).join("") + '</ol>' : "") + more + '</div></details></li>';
    }).join("");
    iempty.hidden = sugg.length > 0;
    var open = sugg.filter(function (s) { return s.status === "open"; }).length;
    icount.textContent = open ? "(" + open + ")" : "";
    signed("ideas", sugg.filter(function (s) { return s.status === "open"; }).map(function (s) { return s.id; }).join("|"));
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
  fetch(api + "board", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (j) { if (!j || !Array.isArray(j.items)) throw new Error("no items"); return j; })
    .catch(function () { return fetch(root + "board.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { items: [] }; }); })
    .then(function (j) { items = j.items || []; render(); sw.hidden = false; pick(); })
    .catch(function () { render(); sw.hidden = false; pick(); });
  // the live list (answers included) comes from the API; the build's suggestions.json is the fallback
  fetch(api + "suggestions", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (j) { if (!j || !Array.isArray(j.items)) throw new Error("no items"); return j; })
    .catch(function () { return fetch(root + "suggestions.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { items: [] }; }); })
    .then(function (j) { sugg = j.items || []; renderIdeas(); }).catch(function () { renderIdeas(); });
  if (window.paBriefing && window.paBriefing.get()) { hasBrief = true; pick(); }
  window.paBoard = { items: function () { return items; }, ideas: function () { return sugg; }, show: show };
})();
