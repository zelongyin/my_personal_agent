// Feedback page: every piece of feedback the owner gave, by day, each with where it went (apps/feedback, GET
// api/feedback/all). Days fold; today and yesterday open. Chips show one kind. Notes can still be deleted.
(function () {
  var box = document.getElementById("fbk"); if (!box) return;
  var root = document.body.dataset.root || "", api = root + "api/";
  var daysEl = document.getElementById("fbk-days"), countEl = document.getElementById("fbk-count"), chipsEl = document.getElementById("fbk-chips");
  var more = document.getElementById("fbk-more"), readersEl = document.getElementById("fbk-readers-list"), profEl = document.getElementById("fbk-profile");
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]; }); };
  var KIND = { vote: "Vote", done: "Done", event: "Event", rating: "Owl rating", reply: "Board reply", answer: "Idea answer",
               request: "Request", rule: "Mail rule", note: "Note" };
  var PLURAL = { vote: "votes", done: "Done marks", event: "events", rating: "owl ratings", reply: "Board replies",
                 answer: "Idea answers", request: "requests", rule: "mail rules", note: "notes" };
  var data = null, only = "", days = 30, opened = {};

  function hm(iso) { var d = new Date(iso); return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }); }
  function verdict(e) {
    if (e.verdict === 1) return '<span class="fv" aria-label="useful">👍</span>';
    if (e.verdict === -1) return '<span class="fv" aria-label="not useful">👎</span>';
    return "";
  }
  function entry(e) {
    var tags = (e.tags || []).map(function (t) { return '<span class="tg ' + esc(t.state) + '"' + (t.title ? ' title="' + esc(t.title) + '"' : "") + ">" + esc(t.text) + "</span>"; }).join("");
    return '<div class="fe" data-kind="' + esc(e.kind) + '" data-id="' + esc(e.id) + '"><div class="fh">' + verdict(e) + "<b>" + esc(KIND[e.kind] || e.kind) + "</b>" +
      "<span>" + esc(e.where) + " · " + esc(hm(e.at)) + "</span>" + (e.kind === "note" ? '<button class="del" type="button">Delete</button>' : "") + "</div>" +
      (e.text ? '<p class="ft">' + esc(e.text) + "</p>" : "") + (e.subject ? '<p class="fs">' + esc(e.subject) + "</p>" : "") +
      '<div class="tags">' + tags + "</div></div>";
  }
  function summary(c) {
    return Object.keys(c).sort(function (a, b) { return c[b] - c[a]; }).map(function (k) { return c[k] + " " + (c[k] === 1 ? (KIND[k] || k).toLowerCase() : PLURAL[k] || k); }).join(" · ");
  }
  function render() {
    var j = data, total = 0, html = "";
    Object.keys(j.counts || {}).forEach(function (k) { total += j.counts[k]; });
    countEl.textContent = total ? total + " in " + j.since_days + " days" : "Nothing yet";
    chipsEl.innerHTML = ['<button type="button" data-k=""' + (only ? "" : ' aria-pressed="true"') + ">All</button>"].concat(
      Object.keys(j.counts || {}).map(function (k) { return '<button type="button" data-k="' + k + '"' + (only === k ? ' aria-pressed="true"' : "") + ">" + esc(PLURAL[k] || k) + " " + j.counts[k] + "</button>"; })).join("");
    (j.days || []).forEach(function (d, i) {
      var es = d.entries.filter(function (e) { return !only || e.kind === only; });
      if (!es.length) return;
      var open = d.day in opened ? opened[d.day] : i < 2;
      html += '<details class="fd" data-day="' + d.day + '"' + (open ? " open" : "") + "><summary><span>" + esc(d.label) + "</span><small>" + esc(summary(d.counts)) + "</small></summary>" +
        es.map(entry).join("") + "</details>";
    });
    daysEl.innerHTML = html || '<p class="small muted">Nothing of this kind.</p>';
    readersEl.innerHTML = (j.readers || []).length ? j.readers.map(function (r) { return "<li>The " + esc(r.reader) + ", last read " + esc(r.last) + "</li>"; }).join("")
      : "<li>No reader has left a receipt yet; they do at their next run.</li>";
    profEl.textContent = j.profile || "";
    more.textContent = days < 90 ? "Show 90 days" : days < 365 ? "Show a year" : "";
  }
  function load() {
    fetch(api + "feedback/all?days=" + days, { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { data = j; render(); })
      .catch(function (e) { countEl.textContent = "Could not load (" + e.message + ")"; });
  }
  chipsEl.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-k]"); if (!b) return;
    only = b.dataset.k; render();
  });
  daysEl.addEventListener("toggle", function (e) {
    var d = e.target; if (d.matches && d.matches("details.fd")) opened[d.dataset.day] = d.open;
  }, true);
  daysEl.addEventListener("click", function (e) {
    var b = e.target.closest(".del"); if (!b) return;
    if (!confirm("Delete this note?")) return;
    fetch(api + "notes/" + b.closest(".fe").dataset.id, { method: "DELETE" }).then(load);
  });
  more.addEventListener("click", function (e) { e.preventDefault(); days = days < 90 ? 90 : 365; load(); });
  load();
})();
