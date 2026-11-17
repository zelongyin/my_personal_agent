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
  // Trends: plain counts from the house (no model). One bar per day from the first day with feedback, a row per week.
  var statsEl = document.getElementById("fbk-stats"), trendSub = document.getElementById("fbk-trend-sub");
  var STATE = { live: "in use now", done: "acted on", past: "used before", waiting: "waiting", none: "nothing reads it yet", off: "taken back or ended" };
  function md(iso) { var d = new Date(iso + "T12:00:00"); return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }); }
  function bars(per) {
    var start = per.findIndex(function (d) { return d.n > 0; });
    if (start < 0) return "";
    per = per.slice(Math.max(0, Math.min(start, per.length - 7)));
    var W = 300, H = 92, top = 12, base = 74, max = Math.max.apply(null, per.map(function (d) { return d.n; })) || 1;
    var step = W / per.length, bw = Math.max(2, step - 2), out = "";
    per.forEach(function (d, i) {
      var h = d.n ? Math.max(2, (base - top) * d.n / max) : 0, x = i * step + 1, y = base - h, r = Math.min(4, bw / 2, h);
      var label = md(d.day) + ": " + d.n + " piece" + (d.n === 1 ? "" : "s");
      out += '<g data-label="' + esc(label) + '"><rect class="hit" x="' + (i * step) + '" y="0" width="' + step + '" height="' + H + '"></rect>';
      if (h) out += '<path class="bar" d="M' + x + "," + base + "V" + (y + r) + "Q" + x + "," + y + " " + (x + r) + "," + y + "H" + (x + bw - r) +
        "Q" + (x + bw) + "," + y + " " + (x + bw) + "," + (y + r) + "V" + base + 'Z"></path>';
      out += "<title>" + esc(label) + "</title></g>";
    });
    return '<svg class="chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Feedback per day; the weekly table below has the numbers">' +
      '<line class="axis" x1="0" x2="' + W + '" y1="' + base + '" y2="' + base + '"></line>' + out +
      '<text x="0" y="9">' + max + ' a day at most</text><text x="0" y="' + (H - 2) + '">' + esc(md(per[0].day)) + "</text>" +
      '<text x="' + W + '" y="' + (H - 2) + '" text-anchor="end">' + esc(md(per[per.length - 1].day)) + "</text></svg>";
  }
  function renderStats(st) {
    if (!st || !statsEl) return;
    trendSub.textContent = st.total + " pieces · " + st.up + " 👍 · " + st.down + " 👎";
    var share = st.total ? Math.round(100 * st.used / st.total) : 0;
    statsEl.innerHTML = '<div class="tiles"><div class="tile"><b>' + st.total + "</b><span>pieces of feedback</span></div>" +
      '<div class="tile"><b>' + share + "%</b><span>used or acted on</span></div>" +
      '<div class="tile"><b>' + st.up + " : " + st.down + "</b><span>👍 to 👎</span></div></div>" +
      bars(st.per_day) + '<p class="readout" aria-live="polite">Tap a bar for its day.</p>' +
      '<table class="wk"><thead><tr><th>Week of</th><th>Pieces</th><th>👍</th><th>👎</th><th>In your words</th></tr></thead><tbody>' +
      st.weeks.map(function (w) { return "<tr><td>" + esc(md(w.week)) + "</td><td>" + w.n + "</td><td>" + w.up + "</td><td>" + w.down + "</td><td>" + w.words + "</td></tr>"; }).join("") +
      "</tbody></table>" +
      '<div class="oc">' + Object.keys(STATE).filter(function (k) { return st.outcomes[k]; }).map(function (k) {
        return '<span class="tg ' + k + '">' + st.outcomes[k] + " " + STATE[k] + "</span>"; }).join("") + "</div>";
  }
  if (statsEl) statsEl.addEventListener("pointerover", show);
  if (statsEl) statsEl.addEventListener("click", show);
  function show(e) {
    var g = e.target.closest && e.target.closest("g[data-label]"); if (!g) return;
    statsEl.querySelectorAll(".bar.on").forEach(function (b) { b.classList.remove("on"); });
    var b = g.querySelector(".bar"); if (b) b.classList.add("on");
    statsEl.querySelector(".readout").textContent = g.dataset.label;
  }
  function render() {
    var j = data, total = 0, html = "";
    renderStats(j.stats);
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
  // search: your own words of the last year (api/feedback/search); an empty box brings the days back
  var sq = document.createElement("input"); sq.type = "search"; sq.placeholder = "Search what you said (e.g. EBPG)"; sq.setAttribute("aria-label", "Search your feedback");
  sq.className = "fbk-q"; sq.style.cssText = "width:100%;box-sizing:border-box;min-height:2.3rem;margin:0 0 .6rem;padding:0 .7rem;border:1px solid var(--line);border-radius:.6rem;background:var(--bg);color:var(--fg);font:16px var(--ui)";
  chipsEl.parentNode.insertBefore(sq, chipsEl);
  var timer = null;
  sq.addEventListener("input", function () {
    clearTimeout(timer);
    var q = sq.value.trim();
    if (!q) { chipsEl.hidden = false; if (data) render(); return; }
    timer = setTimeout(function () {
      fetch(api + "feedback/search?q=" + encodeURIComponent(q), { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (j) {
          if (sq.value.trim() !== q) return;
          chipsEl.hidden = true;
          daysEl.innerHTML = '<p class="small muted">' + (j.n ? j.n + " found in the last year" + (j.n > j.entries.length ? ", newest " + j.entries.length + " shown" : "") : "Nothing you said holds “" + esc(q) + "”.") + "</p>" +
            j.entries.map(function (e) { return '<p class="small muted" style="margin:.6rem 0 .1rem">' + esc(md(e.day)) + "</p>" + entry(e); }).join("");
        })
        .catch(function (e) { daysEl.innerHTML = '<p class="small muted">Search failed (' + esc(e.message) + ").</p>"; });
    }, 250);
  });
  load();
})();
