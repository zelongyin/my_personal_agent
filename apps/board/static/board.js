// Home card slot: Briefing by default; Board when there is no briefing, when the briefing was cleared for the day, or on request.
(function () {
  var sw = document.getElementById("bb-switch"), board = document.getElementById("board"), brief = document.getElementById("brief");
  if (!sw || !board) return;
  var root = document.body.dataset.root || "", list = document.getElementById("board-list"), empty = document.getElementById("board-empty"), count = document.getElementById("bb-count");
  var today = new Date().toISOString().slice(0, 10), items = [], hasBrief = false, choice = null;
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function cleared() { return brief && brief.dataset.day && ls("brief-cleared") === brief.dataset.day; }
  function show(which) {
    var b = which === "brief" && hasBrief && !cleared();
    if (brief) brief.hidden = !b;
    board.hidden = b;
    sw.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String((x.dataset.card === "brief") === b)); });
  }
  function pick() { show(choice || (hasBrief && !cleared() ? "brief" : "board")); }
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function code(s) { return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>"); }
  function render() {
    list.innerHTML = items.map(function (it) {
      return '<li><span class="who ' + esc(it.who) + '">' + esc(it.who) + '</span><span>' + code(it.text) +
        (it.since ? '<span class="since">since ' + esc(it.since.slice(5).replace("-", "/")) + '</span>' : "") +
        (it.note ? '<span class="note">' + code(it.note) + '</span>' : "") + '</span></li>';
    }).join("");
    empty.hidden = items.length > 0;
    count.textContent = items.length ? "(" + items.length + ")" : "";
  }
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
  if (window.paBriefing && window.paBriefing.get()) { hasBrief = true; pick(); }
  window.paBoard = { items: function () { return items; }, show: show };
})();
