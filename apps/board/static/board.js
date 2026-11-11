// Home card slot: Briefing by default; Board when there is no briefing, when the briefing was cleared for the day, or on
// request; Ideas (the agents' suggestions, answered here through api/suggestions) on request.
(function () {
  var sw = document.getElementById("bb-switch"), board = document.getElementById("board"), ideas = document.getElementById("ideas"), brief = document.getElementById("brief");
  if (!sw || !board || !ideas) return;
  var root = document.body.dataset.root || "", api = root + "api/";
  var list = document.getElementById("board-list"), empty = document.getElementById("board-empty"), count = document.getElementById("bb-count");
  var ilist = document.getElementById("ideas-list"), iempty = document.getElementById("ideas-empty"), icount = document.getElementById("ideas-count");
  var items = [], sugg = [], hasBrief = false, choice = null;
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function cleared() { return brief && brief.dataset.day && ls("brief-cleared") === brief.dataset.day; }
  function show(which) {
    if (which === "brief" && !(hasBrief && !cleared())) which = "board";
    if (brief) brief.hidden = which !== "brief";
    board.hidden = which !== "board";
    ideas.hidden = which !== "ideas";
    sw.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x.dataset.card === which)); });
  }
  function pick() { show(choice || (hasBrief && !cleared() ? "brief" : "board")); }
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function code(s) { return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>"); }
  function since(d) { return d ? '<span class="since">since ' + esc(d.slice(5).replace("-", "/")) + '</span>' : ""; }
  function render() {
    list.innerHTML = items.map(function (it) {
      return '<li><span class="who ' + esc(it.who) + '">' + esc(it.who) + '</span><span>' + code(it.text) + since(it.since) +
        (it.note ? '<span class="note">' + code(it.note) + '</span>' : "") + '</span></li>';
    }).join("");
    empty.hidden = items.length > 0;
    count.textContent = items.length ? "(" + items.length + ")" : "";
  }
  function renderIdeas() {
    ilist.innerHTML = sugg.map(function (it) {
      var rv = it.status === "open"
        ? '<div class="rv"><button type="button" data-v="yes">Yes</button><button type="button" data-v="no">No</button>' +
          '<input type="text" maxlength="2000" placeholder="feedback (optional)" aria-label="Feedback"></div>'
        : '<div class="rv"><span class="verdict ' + esc(it.status) + '">' + esc(it.status) + '</span>' +
          (it.reply ? '<span class="reply">' + esc(it.reply) + '</span>' : "") +
          '<button type="button" class="lnk" data-v="open">Reopen</button></div>';
      return '<li data-id="' + esc(it.id) + '"><span class="who">' + esc(it.who) + '</span><span>' + code(it.text) + since(it.since) +
        (it.note ? '<span class="note">' + code(it.note) + '</span>' : "") + rv + '</span></li>';
    }).join("");
    iempty.hidden = sugg.length > 0;
    var open = sugg.filter(function (s) { return s.status === "open"; }).length;
    icount.textContent = open ? "(" + open + ")" : "";
  }
  ideas.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-v]"), li = e.target.closest("li[data-id]");
    if (!b || !li) return;
    var inp = li.querySelector("input"), body = { status: b.dataset.v, reply: inp ? inp.value.trim() : "" };
    li.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
    fetch(api + "suggestions/" + encodeURIComponent(li.dataset.id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (it) { sugg = sugg.map(function (s) { return s.id === it.id ? it : s; }); renderIdeas(); })
      .catch(function () { li.querySelectorAll("button").forEach(function (x) { x.disabled = false; }); });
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
  fetch(root + "board.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { items: [] }; })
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
