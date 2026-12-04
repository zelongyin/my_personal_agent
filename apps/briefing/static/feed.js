// Home feed (beta, wiki/notes/home-feed.md): the owl's posts as cards; a tap opens a post's thread in a sheet. Reads
// api/active/feed and api/active/posts/<id>; comments, asks and actions post to the same place, and the owl answers in
// the thread. A push opens index.html#post-<id>, which opens that post. Cards the owl drafts in a thread (a calendar
// entry, a reminder, a mail rule) are drawn by briefing.js's own card code (window.paCards).
(function () {
  var feed = document.getElementById("feed"), list = document.getElementById("feed-list"), dlg = document.getElementById("post-dlg");
  if (!feed || !list || !dlg) return;
  var root = document.body.dataset.root || "", api = root + "api/", html = document.documentElement;
  var $ = function (id) { return document.getElementById(id); };
  var empty = $("feed-empty"), st = $("feed-st"), thread = $("pd-thread"), form = $("pd-form"), q = $("pd-q"), pst = $("pd-st");
  var current = null, posts = [], poller = null, first = true;
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ago(iso) {
    var t = new Date(String(iso || "").replace(" ", "T") + (/Z$|[+-]\d\d:?\d\d$/.test(iso || "") ? "" : "Z")), m = Math.round((Date.now() - t) / 60000);
    return isNaN(m) ? "" : m < 1 ? "now" : m < 60 ? m + "m" : m < 1440 ? Math.round(m / 60) + "h" : Math.round(m / 1440) + "d";
  }
  function kind(p) { return p.pinned ? "Morning briefing" : (p.sources && p.sources[0] ? p.sources[0].label : "The owl"); }
  function spark(c, tall) {  // a price line for a market post: the closes of the last weeks, green up, red down
    if (!c || !c.closes || c.closes.length < 2) return "";
    var v = c.closes, lo = Math.min.apply(null, v), hi = Math.max.apply(null, v), w = 100, h = tall ? 30 : 20, d = "";
    v.forEach(function (x, i) { d += (i ? "L" : "M") + (i * w / (v.length - 1)).toFixed(1) + " " + (h - 2 - (hi === lo ? h / 2 : (x - lo) / (hi - lo) * (h - 4))).toFixed(1); });
    var down = v[v.length - 1] < v[0];
    return '<svg class="spark' + (down ? " down" : "") + '" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none" role="img" aria-label="' +
      esc(c.symbol + " over " + v.length + " days, " + (down ? "down" : "up")) + '"><path d="' + d + '"/></svg>';
  }
  function verdict(p) { return (p.feedback && p.feedback.verdict) || 0; }
  function card(p, seen) {
    var li = document.createElement("li");
    li.className = "post" + (p.pinned ? " pinned" : "") + (p.id > seen && !p.pinned ? " unseen" : "");
    li.dataset.id = p.id;
    li.innerHTML = '<button type="button" class="post-open">' +
      (p.pic ? '<img class="post-pic" loading="lazy" referrerpolicy="no-referrer" alt="" src="' + esc(p.pic) + '">' : "") +
      '<span class="post-kind">' + esc(kind(p)) + "</span>" +
      '<b class="post-h">' + esc(p.headline) + (p.pushed ? '<span class="bell" title="Also sent to your phone" aria-label="Also sent to your phone">🔔</span>' : "") + "</b>" +
      spark(p.chart) +
      '<span class="post-t">' + esc(p.teaser || p.text) + "</span>" +
      '<span class="post-meta"><span>' + esc(ago(p.active_at || p.created_at)) + "</span>" +
      (p.comments ? "<span>💬 " + p.comments + "</span>" : "") + (verdict(p) > 0 ? "<span>👍</span>" : verdict(p) < 0 ? "<span>👎</span>" : "") +
      (p.cleared ? "<span>🔕 quiet</span>" : "") + "</span></button>" +
      '<div class="post-quick"><button type="button" data-q="1" aria-pressed="' + (verdict(p) > 0) + '" aria-label="Useful">👍</button>' +
      '<button type="button" data-q="-1" aria-pressed="' + (verdict(p) < 0) + '" aria-label="Not useful">👎</button>' +
      '<button type="button" data-q="talk" aria-label="Comment">💬</button></div>';
    var img = li.querySelector(".post-pic"); if (img) img.addEventListener("error", function () { img.remove(); });
    return li;
  }
  function render(ps) {
    posts = ps || [];
    var seen = +(ls("pa.feed.seen") || 0);
    list.innerHTML = "";
    posts.forEach(function (p) { list.appendChild(card(p, seen)); });
    empty.hidden = posts.length > 0;
    var fresh = posts.filter(function (p) { return p.id > seen && !p.pinned; }).length;
    st.textContent = fresh ? fresh + " new" : "";
    setTimeout(function () { if (!document.hidden) ls("pa.feed.seen", String(Math.max.apply(null, [seen].concat(posts.map(function (p) { return p.id; }))))); }, 4000);
  }
  function load() {
    return fetch(api + "active/feed", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j) return;
      var was = ls("pa.feed") === "1";
      html.classList.toggle("pa-feed", !!j.on); ls("pa.feed", j.on ? "1" : "0");
      if (!j.on) return;
      if ((first || !was) && window.paChat) window.paChat.hide(true);  // the feed takes Home; the chat waits behind its button
      first = false;
      render(j.posts);
      var m = /^#post-(\d+)$/.exec(location.hash); if (m && (!current || current.id !== +m[1])) open(+m[1]);
    }).catch(function () {});
  }
  // ---- the thread ----------------------------------------------------------------------------------------------
  function bubble(m) {
    var li = document.createElement("li"), who = m.role === "owner" ? "me" : m.role === "house" ? "note" : "ai";
    li.className = who; li.textContent = m.text;
    if (who === "ai") {
      var by = document.createElement("span"); by.className = "by";
      by.textContent = m.role === "agent" ? "🦉 news on this · " + ago(m.created_at) : "🦉 " + (/opus/.test(m.model || "") ? "Opus" : /sonnet/.test(m.model || "") ? "Sonnet" : "owl") + " · " + ago(m.created_at);
      li.appendChild(by);
    }
    if (who === "me" && m.reaction) { var r = document.createElement("span"); r.className = "by"; r.textContent = "🦉 " + m.reaction; li.appendChild(r); }
    return li;
  }
  function draw(p) {
    current = p;
    var pic = $("pd-pic");
    if (p.pic) { pic.src = p.pic; pic.referrerPolicy = "no-referrer"; pic.hidden = false; pic.onerror = function () { pic.hidden = true; }; } else pic.hidden = true;
    $("pd-kind").textContent = kind(p);
    $("pd-h").textContent = p.headline + (p.pushed ? " 🔔" : "");
    $("pd-text").textContent = p.text;
    $("pd-chart").innerHTML = spark(p.chart, true);
    $("pd-src").innerHTML = (p.sources || []).map(function (s) {
      return s.url ? '<a href="' + esc(s.url) + '"' + (/^https?:/.test(s.url) ? ' target="_blank" rel="noopener noreferrer"' : "") + ">" + esc(s.label + (s.title ? ": " + s.title : "")) + "</a>" : "<span>" + esc(s.label) + "</span>";
    }).join("");
    var v = verdict(p);
    $("pd-acts").querySelector('[data-a="up"]').setAttribute("aria-pressed", String(v > 0));
    $("pd-acts").querySelector('[data-a="down"]').setAttribute("aria-pressed", String(v < 0));
    $("pd-acts").querySelector('[data-a="less"]').disabled = !!p.cleared;
    $("pd-asks").innerHTML = (p.asks || []).map(function (a) { return '<button type="button" data-ask="' + esc(a) + '">' + esc(a) + "</button>"; }).join("");
    thread.innerHTML = "";
    (p.thread || []).forEach(function (m) { thread.appendChild(bubble(m)); if (m.drafts && window.paCards) window.paCards.draw(thread, m); });
  }
  function open(id) {
    pst.textContent = "";
    if (!dlg.open) { try { dlg.showModal(); } catch (e) { dlg.setAttribute("open", ""); } }
    $("pd-h").textContent = "Opening…"; $("pd-text").textContent = ""; thread.innerHTML = "";
    history.replaceState(null, "", "#post-" + id);
    return fetch(api + "active/posts/" + id, { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(draw).catch(function () { $("pd-h").textContent = "This post is gone."; });
  }
  function close() { if (dlg.open) dlg.close(); current = null; if (/^#post-/.test(location.hash)) history.replaceState(null, "", location.pathname + location.search); load(); }
  function rate(id, v) {
    var cur = id === (current && current.id) ? verdict(current) : verdict(posts.find(function (p) { return p.id === id; }) || {});
    return fetch(api + "active/feedback", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message_id: id, verdict: cur === v ? 0 : v, note: "" }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function comment(text) {
    if (!current || !text.trim()) return;
    var id = current.id;
    thread.appendChild(bubble({ role: "owner", text: text }));
    var w = document.createElement("li"); w.className = "ai wait"; w.textContent = "The owl is thinking…"; thread.appendChild(w);
    w.scrollIntoView({ behavior: "smooth", block: "nearest" });
    form.querySelector("button").disabled = true;
    fetch(api + "active/posts/" + id + "/comment", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        if (!x.ok) throw new Error((x.j && typeof x.j.detail === "string" && x.j.detail) || "failed");
        if (x.j.settings && window.paAppearance) window.paAppearance.change(x.j.settings);
        if (x.j.post && current && current.id === id) { draw(x.j.post); thread.lastElementChild && thread.lastElementChild.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
      })
      .catch(function (e) { w.className = "note"; w.textContent = "Not answered: " + e.message; q.value = q.value || text; })
      .then(function () { form.querySelector("button").disabled = false; });
  }
  function act(body) {
    if (!current) return;
    var id = current.id;
    return fetch(api + "active/posts/" + id + "/act", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) { if (!x.ok) throw new Error((x.j && typeof x.j.detail === "string" && x.j.detail) || "failed"); if (current && current.id === id) draw(x.j); })
      .catch(function (e) { pst.textContent = "Couldn’t do that: " + e.message; });
  }
  list.addEventListener("click", function (e) {
    var li = e.target.closest("li.post"); if (!li) return;
    var id = +li.dataset.id, qb = e.target.closest("button[data-q]");
    if (qb && qb.dataset.q !== "talk") { e.preventDefault(); rate(id, +qb.dataset.q).then(load).catch(function () {}); return; }
    open(id).then(function () { if (qb) q.focus(); });
  });
  $("pd-acts").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-a]"); if (!b || !current) return;
    var a = b.dataset.a;
    if (a === "up" || a === "down") { rate(current.id, a === "up" ? 1 : -1).then(function () { return open(current.id); }).catch(function () { pst.textContent = "Couldn’t save that."; }); return; }
    if (a === "remind") { var m = $("pd-menu"); m.hidden = !m.hidden; b.setAttribute("aria-expanded", String(!m.hidden)); return; }
    if (a === "less") { act({ action: "less" }); return; }
    if (a === "listen") {
      if (!window.paVoice || !window.paVoice.ok) { pst.textContent = "This phone cannot speak."; return; }
      if (b.getAttribute("aria-pressed") === "true") { window.paVoice.stop(); return; }
      b.setAttribute("aria-pressed", "true");
      window.paVoice.speak(current.headline + ". " + current.text, { onend: function () { b.setAttribute("aria-pressed", "false"); } });
      return;
    }
    if (a === "share") {
      var t = current.headline + "\n\n" + current.text;
      if (navigator.share) navigator.share({ title: current.headline, text: t }).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(t).then(function () { pst.textContent = "Copied."; });
    }
  });
  $("pd-menu").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-when]"); if (!b) return;
    $("pd-menu").hidden = true; act({ action: "remind", when: b.dataset.when });
  });
  $("pd-asks").addEventListener("click", function (e) { var b = e.target.closest("button[data-ask]"); if (b) comment(b.dataset.ask); });
  form.addEventListener("submit", function (e) { e.preventDefault(); var t = q.value; q.value = ""; comment(t); });
  q.addEventListener("keydown", function (e) { if (window.paEnterSends ? window.paEnterSends(e) : (e.key === "Enter" && !e.shiftKey)) { e.preventDefault(); form.requestSubmit(); } });
  $("pd-x").addEventListener("click", close);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) close(); });
  dlg.addEventListener("cancel", function (e) { e.preventDefault(); close(); });
  addEventListener("hashchange", function () { var m = /^#post-(\d+)$/.exec(location.hash); if (m && html.classList.contains("pa-feed")) open(+m[1]); });
  document.addEventListener("visibilitychange", function () { if (!document.hidden && !dlg.open) load(); });
  load();
  poller = setInterval(function () { if (!document.hidden && !dlg.open && html.classList.contains("pa-feed")) load(); }, 60000);
})();
