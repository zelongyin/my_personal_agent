// Home feed (beta, wiki/notes/home-feed.md): the owl's posts as cards, newest first, over the lab like the chat (the
// buttons at the top right switch between the posts, the Board and the chat); a tap opens a post's thread in a sheet;
// Done folds a post away under the feed, where Undo brings it back. Reads
// api/active/feed and api/active/posts/<id>; comments, asks and actions post to the same place, and the owl answers in
// the thread. A push opens index.html#post-<id>, which opens that post. Cards the owl drafts in a thread (a calendar
// entry, a reminder, a mail rule) are drawn by briefing.js's own card code (window.paCards).
(function () {
  var feed = document.getElementById("feed"), list = document.getElementById("feed-list"), dlg = document.getElementById("post-dlg");
  if (!feed || !list || !dlg) return;
  var root = document.body.dataset.root || "", api = root + "api/", html = document.documentElement;
  var $ = function (id) { return document.getElementById(id); };
  var empty = $("feed-empty"), st = $("feed-st"), thread = $("pd-thread"), form = $("pd-form"), q = $("pd-q"), pst = $("pd-st");
  var current = null, posts = [], poller = null, first = true, fresh = 0;
  var scene = document.querySelector(".c1"), panelBtn = null, panelOn = false;
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ago(iso) {
    var t = new Date(String(iso || "").replace(" ", "T") + (/Z$|[+-]\d\d:?\d\d$/.test(iso || "") ? "" : "Z")), m = Math.round((Date.now() - t) / 60000);
    return isNaN(m) ? "" : m < 1 ? "now" : m < 60 ? m + "m" : m < 1440 ? Math.round(m / 60) + "h" : Math.round(m / 1440) + "d";
  }
  function kind(p) { return p.mine ? "You" : p.pinned ? "Morning briefing" : p.notice ? (p.notice_label || "Notifications") : (p.sources && p.sources[0] ? p.sources[0].label : "The owl"); }
  function newest(p) { return p.notice ? (p.last_id || p.id) : p.id; }  // a gathered post is new again when a notification joins it
  // A market post's price line (owner, 2026-12-04: "more compact, more professional, a few key specs"): the closes as a
  // line over a soft fill, a dashed line at the first close so the move reads at a glance, a dot on the last close, and
  // beside it the price, the day's move and the period's move. The opened post draws it taller, with its high, low and
  // dates, the day's range, volume when it is unusual, and a finger scrub.
  var gid = 0;
  function pct(a, b) { return b ? (a / b - 1) * 100 : 0; }
  function sgn(x, d) { return (x > 0 ? "▲ " : x < 0 ? "▼ " : "") + Math.abs(x).toFixed(d == null ? 1 : d) + "%"; }
  function num(x) { return x >= 1000 ? x.toLocaleString(undefined, { maximumFractionDigits: 0 }) : x >= 10 ? x.toFixed(2) : x.toPrecision(3); }
  function day(s) { var d = new Date(s + "T12:00:00"); return isNaN(d) ? s : d.toLocaleDateString(undefined, { month: "short", day: "numeric" }); }
  function geom(v, h) {
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v), pad = (hi - lo) * 0.08 || 1, w = 100;
    function y(x) { return h - (x - lo + pad) / (hi - lo + 2 * pad) * h; }
    var pts = v.map(function (x, i) { return [i * w / (v.length - 1), y(x)]; });
    return { lo: lo, hi: hi, y: y, pts: pts, d: pts.map(function (q, i) { return (i ? "L" : "M") + q[0].toFixed(2) + " " + q[1].toFixed(2); }).join("") };
  }
  function spark(c, tall) {
    if (!c || !c.closes || c.closes.length < 2) return "";
    var v = c.closes, n = v.length, last = v[n - 1], d1 = pct(last, v[n - 2]), dn = pct(last, v[0]);
    var h = tall ? 40 : 24, g = geom(v, h), id = "pa-sg" + (++gid), dir = dn < 0 ? "down" : "up", end = g.pts[n - 1];
    var svg = '<svg class="sp-svg" viewBox="0 0 100 ' + h + '" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="' + id +
      '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".26"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>' +
      '<path class="sp-area" fill="url(#' + id + ')" d="' + g.d + "L100 " + h + "L0 " + h + 'Z"/>' +
      '<line class="sp-base" x1="0" x2="100" y1="' + g.y(v[0]).toFixed(2) + '" y2="' + g.y(v[0]).toFixed(2) + '"/>' +
      '<path class="sp-line" d="' + g.d + '"/></svg>' +
      '<i class="sp-dot" style="left:100%;top:' + (end[1] / h * 100).toFixed(1) + '%"></i>';
    var label = c.symbol + " " + num(last) + ", " + (d1 < 0 ? "down " : "up ") + Math.abs(d1).toFixed(1) + "% on the day, " +
      (dn < 0 ? "down " : "up ") + Math.abs(dn).toFixed(1) + "% over " + n + " days";
    var span = c.dates && c.dates.length === n ? Math.round((new Date(c.dates[n - 1]) - new Date(c.dates[0])) / 864e5) : n;  // calendar days, not trading days
    var per = span >= 14 ? Math.round(span / 7) + "w" : span + "d";
    label = label.replace("over " + n + " days", "over " + per.replace("w", " weeks").replace("d", " days"));
    var specs = '<span class="sp-px">' + num(last) + "</span>" +
      '<span class="sp-ch ' + (d1 < 0 ? "down" : "up") + '">' + sgn(d1) + "</span>" +
      '<span class="sp-pd">' + per + " " + sgn(dn, 0).replace(/[▲▼] /, dn < 0 ? "−" : "+") + "</span>";
    if (!tall)  // the card's tile beside the text (owner, 2026-12-04: "less horizontally and more vertically"): price and move, the line, the period
      return '<span class="spk ' + dir + '" role="img" aria-label="' + esc(label) + '"><span class="sp-top"><span class="sp-px">' + num(last) + "</span>" +
        '<span class="sp-ch">' + sgn(d1).replace(" ", "") + '</span></span><span class="sp-plot">' + svg + '</span><span class="sp-pd">' + per + " " +
        sgn(dn, 0).replace(/[▲▼] /, dn < 0 ? "−" : "+") + "</span></span>";
    var vol = c.volume && c.volume_avg ? c.volume / c.volume_avg : 0, extra = [];
    if (c.high && c.low) extra.push("Day " + num(c.low) + "–" + num(c.high));
    if (vol >= 1.5 || (vol && vol <= 0.5)) extra.push("Vol " + vol.toFixed(1) + "× avg");
    return '<div class="spk tall ' + dir + '" role="img" aria-label="' + esc(label) + '"><div class="sp-head"><b class="sp-sym">' + esc(c.symbol) + "</b>" + specs + "</div>" +
      '<div class="sp-plot" data-closes="' + esc(v.join(",")) + '" data-dates="' + esc((c.dates || []).join(",")) + '" data-h="' + h + '">' + svg +
      '<span class="sp-hi" style="top:' + (g.y(g.hi) / h * 100).toFixed(1) + '%">' + num(g.hi) + '</span><span class="sp-lo" style="top:' + (g.y(g.lo) / h * 100).toFixed(1) + '%">' + num(g.lo) + "</span>" +
      '<i class="sp-cross" hidden></i><span class="sp-tip" hidden></span></div>' +
      '<div class="sp-foot"><span>' + esc(day(c.dates[0])) + "</span>" + (extra.length ? "<span>" + esc(extra.join(" · ")) + "</span>" : "") +
      "<span>" + esc(day(c.dates[n - 1])) + "</span></div></div>";
  }
  function scrub(box) {  // a finger or a pointer on the opened post's chart shows that day's close
    var plot = box.querySelector(".sp-plot[data-closes]"); if (!plot) return;
    var v = plot.dataset.closes.split(",").map(Number), ds = plot.dataset.dates.split(","), h = +plot.dataset.h, g = geom(v, h);
    var cross = plot.querySelector(".sp-cross"), tip = plot.querySelector(".sp-tip"), dot = plot.querySelector(".sp-dot");
    function at(e) {
      var r = plot.getBoundingClientRect(), i = Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (v.length - 1)), q = g.pts[i];
      cross.hidden = tip.hidden = false; cross.style.left = q[0] + "%"; dot.style.left = q[0] + "%"; dot.style.top = (q[1] / h * 100) + "%";
      tip.textContent = day(ds[i]) + " · " + num(v[i]) + " · " + sgn(pct(v[i], v[0]));
      tip.style.left = Math.min(Math.max(q[0], 18), 82) + "%";
    }
    function off() { cross.hidden = tip.hidden = true; var q = g.pts[v.length - 1]; dot.style.left = "100%"; dot.style.top = (q[1] / h * 100) + "%"; }
    plot.addEventListener("pointerdown", function (e) { plot.setPointerCapture && plot.setPointerCapture(e.pointerId); at(e); });
    plot.addEventListener("pointermove", function (e) { if (e.pointerType === "mouse" || e.buttons) at(e); });
    ["pointerup", "pointercancel", "pointerleave"].forEach(function (k) { plot.addEventListener(k, off); });
  }
  // A post's links (owner, 2026-12-04): each source as a small chip, an article by its site, a house page by its name
  function host(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } }
  function chip(s, full) {
    if (!s.url) return "";
    var out = /^https?:/.test(s.url), l = s.label || "", t;
    if (out) t = (/arxiv\.org/.test(s.url) ? "arXiv" : host(s.url)) + (full && s.title ? " · " + s.title : "");
    else if (/^Mail/.test(l)) t = "✉ " + (full ? l.replace(/^Mail · /, "") + (s.title ? ": " + s.title : "") : "Mail");
    else if (/^Markets · /.test(l)) t = "📈 " + l.slice(10);
    else t = ({ Calendar: "📅 ", "To-do": "☑ ", Briefing: "🦉 " }[l] || "") + l;
    return '<a class="lk' + (out ? " out" : "") + '" href="' + esc(s.url) + '"' + (out ? ' target="_blank" rel="noopener noreferrer"' : "") +
      (full && s.title ? "" : ' title="' + esc(l + (s.title ? ": " + s.title : "")) + '"') + ">" + esc(t) + (out ? '<i aria-hidden="true">↗</i>' : "") + "</a>";
  }
  function links(p, max) {
    var seen = {}, ss = (p.sources || []).filter(function (s) { return s.url && !seen[s.url] && (seen[s.url] = 1); });
    if (!ss.length) return "";
    var keep = max && ss.length > max ? max - 1 : ss.length, more = ss.length - keep;  // the +N chip takes the last place
    return ss.slice(0, keep).map(function (s) { return chip(s, !max); }).join("") +
      (more ? '<button type="button" class="lk more" data-q="open">+' + more + "</button>" : "");
  }
  // text with its web addresses made into links, built from text nodes so nothing in it runs as HTML
  function linked(el, text) {
    el.textContent = "";
    String(text || "").split(/(https?:\/\/[^\s<>"')\]]+)/).forEach(function (part, i) {
      if (i % 2) { var a = document.createElement("a"); a.href = part.replace(/[.,;:!?]+$/, ""); a.target = "_blank"; a.rel = "noopener noreferrer";
        a.textContent = host(a.href) || a.href; a.title = a.href; el.appendChild(a); if (a.href.length < part.length) el.appendChild(document.createTextNode(part.slice(a.href.length))); }
      else if (part) el.appendChild(document.createTextNode(part));
    });
  }
  function verdict(p) { return (p.feedback && p.feedback.verdict) || 0; }
  function card(p, seen) {
    var li = document.createElement("li");
    var sp = spark(p.chart);
    li.className = "post" + (sp ? " has-chart" : "") + (p.pinned ? " pinned" : "") + (p.mine ? " mine" : "") + (newest(p) > seen && !p.pinned && !p.mine ? " unseen" : "");
    li.dataset.id = p.id;
    // compact (owner, 2026-12-04): the age sits on the kind line, the links and the actions share the last row
    li.innerHTML = '<button type="button" class="post-open">' +
      // the picture in a frame that holds a blurred copy of it behind, so a logo or a tall picture can show whole (fit)
      (p.pic ? '<span class="post-pic" style="--pic:url(&quot;' + esc(p.pic) + '&quot;)"><img loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="" src="' + esc(p.pic) + '"></span>' : "") +
      '<span class="post-top"><span class="post-kind">' + esc(kind(p)) + '</span><span class="post-meta" data-at="' + esc(p.created_at) + '">' + esc(ago(p.created_at)) +
      (p.cleared ? " · 🔕" : "") + "</span></span>" +
      '<b class="post-h">' + esc(p.headline) + (p.pushed ? '<span class="bell" title="Also sent to your phone" aria-label="Also sent to your phone">🔔</span>' : "") + "</b>" +
      sp +
      '<span class="post-t">' + esc(p.teaser || p.text) + "</span></button>" +
      '<div class="post-quick"><span class="post-links">' + links(p, 2) + "</span>" +
      '<button type="button" data-q="1" aria-pressed="' + (verdict(p) > 0) + '" aria-label="Useful">👍</button>' +
      '<button type="button" data-q="-1" aria-pressed="' + (verdict(p) < 0) + '" aria-label="Not useful">👎</button>' +
      '<button type="button" data-q="talk" aria-label="Comment' + (p.comments ? ", " + p.comments + " so far" : "") + '">💬' + (p.comments ? "<small>" + p.comments + "</small>" : "") + "</button>" +
      '<button type="button" class="q-done" data-q="done" aria-label="Done: fold it away" title="Done: fold it away">✓</button></div>';
    var box = li.querySelector(".post-pic"), img = box && box.querySelector("img");
    if (img) {
      img.addEventListener("error", function () { box.remove(); });
      // a picture whose shape is far from the banner's (a site's logo card, a portrait) is shown whole, not cropped
      // (owner, 2026-12-07: the Yahoo logo was cut in half); a wide photo still fills the frame
      img.addEventListener("load", function () {
        var r = img.naturalWidth / Math.max(1, img.naturalHeight), R = box.clientWidth / Math.max(1, box.clientHeight);
        if (r < R * 0.85 || r > R * 1.5) box.classList.add("fit");
      });
    }
    return li;
  }
  // Cards are rebuilt only when what they show changed: a rebuild makes every picture load and decode again, which froze
  // the lab for a moment each time the posts opened or the app came back (owner, 2026-12-04). Otherwise only the ages move.
  // the cards _feed.html painted from this phone's last copy before any script ran stand, unless the posts changed
  var drawn = list.children.length ? (ls("pa.feed.sig") || "") : "";
  function sig(ps) {
    return JSON.stringify(ps.map(function (p) { return [p.id, p.headline, p.teaser || p.text, p.pic, p.comments, verdict(p), p.pushed, p.cleared, p.chart && p.chart.closes && p.chart.closes.length, (p.sources || []).length]; }));
  }
  function seenSoon() {  // seen once it has been in view a moment
    var seen = +(ls("pa.feed.seen") || 0);
    setTimeout(function () {
      if (document.hidden || (panelBtn && !panelOn)) return;
      ls("pa.feed.seen", String(Math.max.apply(null, [seen].concat(posts.map(newest)))));
    }, 4000);
  }
  function render(ps) {
    var s2 = sig(ps || []);
    if (s2 === drawn && list.children.length) {
      posts = ps || [];
      list.querySelectorAll(".post-meta[data-at]").forEach(function (m) { if (m.firstChild) m.firstChild.nodeValue = ago(m.dataset.at); });
      seenSoon();
      return;
    }
    drawn = s2;
    posts = ps || [];
    var seen = +(ls("pa.feed.seen") || 0);
    list.innerHTML = "";
    posts.forEach(function (p) { list.appendChild(card(p, seen)); });
    empty.hidden = posts.length > 0;
    // kept for the next open, painted by _feed.html as the page loads (the posts took a second, owner 2026-12-11)
    try { localStorage.setItem("pa.feed.html", list.innerHTML.replace(/ unseen/g, "")); localStorage.setItem("pa.feed.sig", s2); } catch (e) { /* full */ }
    fresh = posts.filter(function (p) { return newest(p) > seen && !p.pinned && !p.mine; }).length;
    st.textContent = fresh ? fresh + " new" : "";
    mark();
    seenSoon();
  }
  function renderDone(ds) {  // the posts marked done, folded under the feed, each with Undo
    ds = ds || [];
    $("feed-done").hidden = !ds.length; $("feed-done-s").textContent = "Done · " + ds.length;
    $("feed-done-list").innerHTML = ds.map(function (p) {
      return '<li data-id="' + p.id + '"><button type="button" class="fd-open">' + esc(p.headline) + "</button><small>" + esc(ago(p.done_at)) +
        '</small><button type="button" class="fd-undo" aria-label="Undo: back on the feed">Undo</button></li>';
    }).join("");
  }
  // ---- over the lab: one panel at a time (owner, 2026-12-04) -------------------------------------------------------
  function mark() { if (panelBtn) panelBtn.classList.toggle("has-new", !panelOn && fresh > 0); }
  function setPanel(on) {
    if (on) {  // the Board and the chat step aside first, so their own switches never see the posts open
      if (scene.classList.contains("board-open")) { var bb = scene.querySelector(".act-boardbtn"); if (bb) bb.click(); }
      if (window.paChat) window.paChat.hide(true);
    }
    panelOn = on; feed.hidden = !on; scene.classList.toggle("feed-open", on);
    panelBtn.setAttribute("aria-pressed", String(on)); panelBtn.setAttribute("aria-label", on ? "Hide the posts" : "Show the owl's posts");
    panelBtn.title = panelBtn.getAttribute("aria-label");
    if (on) { feed.scrollTop = 0; seenSoon(); }  // what shows now counts as seen; the cards stay as they are
    mark();
  }
  function setup() {  // in the owl's mode the posts move onto the lab, behind their own button beside the Board's and the chat's
    if (panelBtn || !scene || !html.classList.contains("pa-active")) return;
    var chat = scene.querySelector(":scope>.brief.act"); if (!chat) return;
    scene.appendChild(feed);
    panelBtn = scene.querySelector(":scope>.act-feedbtn");  // painted early by _feed.html, or made here
    if (!panelBtn) {
      panelBtn = document.createElement("button");
      panelBtn.type = "button"; panelBtn.className = "act-feedbtn"; panelBtn.setAttribute("aria-pressed", "false");
      panelBtn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="3.5" width="16" height="7" rx="1.6"/><rect x="4" y="13.5" width="16" height="7" rx="1.6"/><path d="M7.5 7h6M7.5 17h4"/></svg>';
      scene.appendChild(panelBtn);
    }
    panelBtn.addEventListener("click", function () { setPanel(!panelOn); });
    scene.addEventListener("click", function (e) {  // the Board's or the chat's button: the posts step aside for it
      if (panelOn && e.target.closest(".act-boardbtn, #act-eye")) setPanel(false);
    }, true);
    var aside = function () { if (panelOn && (!chat.classList.contains("act-hidden") || scene.classList.contains("board-open"))) setPanel(false); };
    new MutationObserver(aside).observe(chat, { attributes: true, attributeFilter: ["class"] });
    new MutationObserver(aside).observe(scene, { attributes: true, attributeFilter: ["class"] });
    feed.hidden = true;
  }
  var lastFeed = null;
  // A browser new to the owl's mode (the owner's first visit through agent.zelongyin.com, 2026-12-07): briefing.js
  // moves the chat into the lab only after its own fetch, often after the feed has loaded, so setup() found no lab yet
  // and the posts never showed. When the chat arrives (pa:active), the posts set up and open.
  document.addEventListener("pa:active", function (e) {
    if (!(e.detail && e.detail.on) || !lastFeed || !lastFeed.on || panelBtn) return;
    setTimeout(function () { setup(); if (panelBtn) setPanel(true); }, 0);
  });
  function show(j, cached) {  // the feed from the API, or this device's copy of the last one while the API answers
    lastFeed = j;
    var was = ls("pa.feed") === "1";
    if (!cached) { html.classList.toggle("pa-feed", !!j.on); ls("pa.feed", j.on ? "1" : "0"); }
    if (!j.on) { if (panelBtn && panelOn) setPanel(false); return; }
    setup();
    render(j.posts); renderDone(j.done);
    if (first || !was) {  // the feed takes Home; the Board and the chat wait behind their buttons
      if (panelBtn) setPanel(true); else if (window.paChat) window.paChat.hide(true);
    }
    first = false;
    var m = /^#post-(\d+)$/.exec(location.hash); if (m && (!current || current.id !== +m[1])) open(+m[1]);
  }
  (function warm() {  // the posts show at once from the last copy, and the API's answer replaces them if they changed
    if (ls("pa.feed") !== "1") return;
    try { var j = JSON.parse(ls("pa.feed.cache") || "null"); if (j && j.on && Array.isArray(j.posts)) show(j, true); } catch (e) { /* no copy */ }
  })();
  function load() {
    return fetch(api + "active/feed", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j) return;
      try { localStorage.setItem("pa.feed.cache", JSON.stringify(j)); } catch (e) { /* full or private */ }
      show(j, false);
    }).catch(function () {});
  }
  // ---- the thread ----------------------------------------------------------------------------------------------
  function bubble(m) {
    var li = document.createElement("li"), who = m.role === "owner" ? "me" : "ai";  // the house's own lines are chat too (owner, 2026-12-15)
    li.className = who + (m.role === "house" ? " house" : ""); linked(li, m.text);
    if (m.role === "house") { var hb = document.createElement("span"); hb.className = "by"; hb.textContent = "🏠 house" + (m.created_at ? " · " + ago(m.created_at) : ""); li.appendChild(hb); return li; }
    if (who === "ai") {
      var by = document.createElement("span"); by.className = "by";
      by.textContent = m.role === "agent" ? "🦉 news on this · " + ago(m.created_at) : "🦉 " + (/opus/.test(m.model || "") ? "Opus" : /sonnet/.test(m.model || "") ? "Sonnet" : "owl") + " · " + ago(m.created_at);
      li.appendChild(by);
    }
    if (who === "me") { var y = document.createElement("span"); y.className = "by"; y.textContent = "You" + (m.created_at ? " · " + ago(m.created_at) : ""); li.appendChild(y); }
    if (who === "me" && m.reaction) { var r = document.createElement("span"); r.className = "by"; r.textContent = "🦉 " + m.reaction; li.appendChild(r); }
    return li;
  }
  // a post reads as a conversation (owner, 2026-12-08: "same for the posts"): the post itself is the owl's first message,
  // its picture, chart and links inside the bubble, its actions a small row under it; the replies follow as bubbles
  (function () {
    var b = document.createElement("div"); b.className = "pd-post";
    ["pd-pic", "pd-h", "pd-text", "pd-chart", "pd-src"].forEach(function (id) { var e = $(id); if (e) b.appendChild(e); });
    var by = document.createElement("span"); by.className = "by"; by.id = "pd-by"; b.appendChild(by);
    var acts = $("pd-acts"); acts.parentNode.insertBefore(b, acts);
    [["remind", "⏰", "Remind me"], ["less", "🔕", "Less like this"]].forEach(function (x) {  // one compact row of icons
      var btn = acts.querySelector('[data-a="' + x[0] + '"]'); if (btn) { btn.textContent = x[1]; btn.title = x[2]; btn.setAttribute("aria-label", x[2]); }
    });
  })();
  function draw(p) {
    current = p;
    var pic = $("pd-pic");
    if (p.pic) { pic.decoding = "async"; pic.src = p.pic; pic.referrerPolicy = "no-referrer"; pic.hidden = false; pic.onerror = function () { pic.hidden = true; }; } else pic.hidden = true;
    $("pd-kind").textContent = kind(p);
    $("pd-by").textContent = (p.mine ? "You" : "🦉 owl") + " · " + ago(p.created_at);
    $("pd-h").textContent = p.headline + (p.pushed ? " 🔔" : "");
    linked($("pd-text"), p.text);
    $("pd-chart").innerHTML = spark(p.chart, true); scrub($("pd-chart"));
    $("pd-src").innerHTML = links(p, 0);
    var v = verdict(p);
    $("pd-acts").querySelector('[data-a="up"]').setAttribute("aria-pressed", String(v > 0));
    $("pd-acts").querySelector('[data-a="down"]').setAttribute("aria-pressed", String(v < 0));
    $("pd-acts").querySelector('[data-a="less"]').disabled = !!p.cleared;
    var db = $("pd-acts").querySelector('[data-a="done"]');
    db.textContent = p.done_at ? "↩ Not done" : "✓ Done"; db.setAttribute("aria-pressed", String(!!p.done_at));
    $("pd-asks").innerHTML = (p.asks || []).map(function (a) { return '<button type="button" data-ask="' + esc(a) + '">' + esc(a) + "</button>"; }).join("");
    thread.innerHTML = "";
    (p.thread || []).forEach(function (m) { thread.appendChild(bubble(m)); if (m.drafts && window.paCards) window.paCards.draw(thread, m); });
    ticket(p);
  }
  // A ticket's answer (owner, 2026-12-08: "make it look more like a real conversation"): the notice carries only a clipped
  // line, so the sheet reads the ticket from the Board (board.json) and shows it as a chat: your ticket and replies on
  // the right, each role's answers on the left with its name. The box below then replies on the ticket itself.
  var ROLES = { backend: "Back end", frontend: "Front end", wiki: "Wiki", construction: "Construction", resource: "Resource", architect: "Architect" };
  var boardAt = 0, boardItems = [];
  function board() {
    if (Date.now() - boardAt < 20000) return Promise.resolve(boardItems);
    return fetch(root + "board.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : { items: [] }; })
      .then(function (j) { boardAt = Date.now(); boardItems = j.items || []; return boardItems; }).catch(function () { return []; });
  }
  function hm(s) { return s ? String(s).slice(0, 5) : ""; }
  function md(s) { var d = new Date((s || "") + "T12:00:00"); return isNaN(d) ? (s || "") : d.toLocaleDateString(undefined, { month: "short", day: "numeric" }); }
  function chatLi(who, text, by) {
    var li = document.createElement("li"); li.className = who; linked(li, text);
    if (by) { var b = document.createElement("span"); b.className = "by"; b.textContent = by; li.appendChild(b); }
    return li;
  }
  function ticket(p) {
    dlg.classList.remove("pd-ticket"); q.placeholder = "Comment, or ask the owl…";
    if (!p.notice) return;
    var notes = (p.thread || []).filter(function (m) { return m.role === "house" && /answered:/.test(m.text || ""); });
    if (!notes.length) return;
    board().then(function (items) {
      if (!current || current.id !== p.id) return;
      var found = [];
      notes.forEach(function (m) { var it = items.find(function (x) { return x.title && (m.text || "").indexOf(x.title) >= 0; }); if (it && found.indexOf(it) < 0) found.push(it); });
      if (!found.length) return;
      thread.innerHTML = "";
      found.forEach(function (it, k) {
        if (found.length > 1) { var h = document.createElement("li"); h.className = "note"; h.textContent = it.title; thread.appendChild(h); }
        thread.appendChild(chatLi("me", it.text || it.title, "You · " + md(it.since) + (it.at ? " " + hm(it.at) : "")));
        (it.replies || []).forEach(function (r) {
          var mine = !r.by || r.by === "owner";
          thread.appendChild(chatLi(mine ? "me" : "ai", r.text, mine ? "You · " + hm(r.at) : "🛠 " + (ROLES[r.by] || r.by) + " · " + md(r.on) + " " + hm(r.at)));
        });
      });
      var last = found[found.length - 1];
      current.ticket = { id: last.id, role: last.role };
      dlg.classList.add("pd-ticket");
      $("pd-kind").textContent = "Ticket · " + (ROLES[last.role] || last.role || "the team");
      $("pd-h").textContent = found.length > 1 ? found.length + " tickets answered" : (last.title || "").replace(/^https?:\/\//, "").slice(0, 70);
      $("pd-text").textContent = "";
      q.placeholder = "Reply to " + (ROLES[last.role] || "the team") + "…";
    });
  }
  function ticketReply(text) {
    var tk = current.ticket;
    thread.appendChild(chatLi("me", text, "You · now"));
    var w = chatLi("note", "Sending to " + (ROLES[tk.role] || "the team") + "…"); thread.appendChild(w);
    w.scrollIntoView({ behavior: "smooth", block: "nearest" });
    form.querySelector("button").disabled = true;
    fetch(api + "board/" + encodeURIComponent(tk.id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text, route: "now" }) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.detail || r.status); return j; }); })
      .then(function (j) { boardAt = 0; w.textContent = j.notified && j.notified.delivered ? "Sent: " + (ROLES[tk.role] || "the team") + " has it now; the answer comes here." : "Saved on the ticket; " + (ROLES[tk.role] || "the team") + " picks it up next."; })
      .catch(function (e) { w.textContent = "Not sent: " + e.message; })
      .then(function () { form.querySelector("button").disabled = false; });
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
    if (!current || !current.id || !text.trim()) return;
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
  function done(id, on) {
    return fetch(api + "active/posts/" + id + "/done", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ done: on }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  var undoTimer = 0;
  function markDone(id) {  // the card fades, folds away under the feed, and an Undo waits at the top for a few seconds
    var li = list.querySelector('li.post[data-id="' + id + '"]'), p = posts.find(function (x) { return x.id === id; }) || {};
    if (li) li.classList.add("going");
    done(id, true).then(function () {
      var bar = $("feed-undo"); $("feed-undo-t").textContent = "Done: " + (p.headline || "the post"); bar.dataset.id = id; bar.hidden = false;
      clearTimeout(undoTimer); undoTimer = setTimeout(function () { bar.hidden = true; }, 8000);
      return load();
    }).catch(function () { if (li) li.classList.remove("going"); st.textContent = "Couldn’t mark that done."; });
  }
  $("feed-undo-b").addEventListener("click", function () { var bar = $("feed-undo"); bar.hidden = true; done(+bar.dataset.id, false).then(load).catch(function () {}); });
  $("feed-done-list").addEventListener("click", function (e) {
    var li = e.target.closest("li[data-id]"); if (!li) return;
    if (e.target.closest(".fd-undo")) { done(+li.dataset.id, false).then(load).catch(function () {}); return; }
    if (e.target.closest(".fd-open")) open(+li.dataset.id);
  });
  list.addEventListener("click", function (e) {
    var li = e.target.closest("li.post"); if (!li) return;
    if (e.target.closest("a.lk")) return;  // a link chip goes where it points
    var id = +li.dataset.id, qb = e.target.closest("button[data-q]");
    if (qb && qb.dataset.q === "open") { open(id); return; }
    if (qb && qb.dataset.q === "done") { e.preventDefault(); markDone(id); return; }
    if (qb && qb.dataset.q !== "talk") { e.preventDefault(); rate(id, +qb.dataset.q).then(load).catch(function () {}); return; }
    open(id).then(function () { if (qb) q.focus(); });
  });
  $("pd-acts").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-a]"); if (!b || !current || !current.id) return;
    var a = b.dataset.a;
    if (a === "up" || a === "down") { rate(current.id, a === "up" ? 1 : -1).then(function () { return open(current.id); }).catch(function () { pst.textContent = "Couldn’t save that."; }); return; }
    if (a === "remind") { var m = $("pd-menu"); m.hidden = !m.hidden; b.setAttribute("aria-expanded", String(!m.hidden)); return; }
    if (a === "less") { act({ action: "less" }); return; }
    if (a === "done") {
      var on = !current.done_at, id = current.id;
      done(id, on).then(function (p) { if (current && current.id === id) draw(p); pst.textContent = on ? "Done: it waits folded under the feed." : "Back on the feed."; })
        .catch(function () { pst.textContent = "Couldn’t save that."; });
      return;
    }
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
  form.addEventListener("submit", function (e) {
    e.preventDefault(); var t = q.value; q.value = "";
    if (current && current.ticket && t.trim()) ticketReply(t); else comment(t);
  });
  q.addEventListener("keydown", function (e) { if (window.paEnterSends ? window.paEnterSends(e) : (e.key === "Enter" && !e.shiftKey)) { e.preventDefault(); form.requestSubmit(); } });
  // ---- raise a post for the owl, or a ticket for the team (owner, 2026-12-04) -------------------------------------
  var rz = $("raise-dlg"), rzq = $("rz-q"), rzst = $("rz-st"), rzb = $("rz-send");
  var ROLE = { backend: "Back end", frontend: "Front end", wiki: "Wiki", resource: "Resource", construction: "Construction", architect: "the architect" };
  function rzKind() { var c = rz.querySelector('input[name="rz-k"]:checked'); return c ? c.value : "post"; }
  function rzMode() {
    var tk = rzKind() === "ticket";
    $("rz-tk").hidden = !tk; rzb.textContent = tk ? "Send the ticket" : "Post";
    rzq.placeholder = tk ? "What should the team build, fix or look into?" : "Ask the owl, or tell it what to look into…";
    $("rz-hint").textContent = tk ? "The role you pick works on it and answers in the ticket's thread on the Board, and your phone hears when it does."
      : "The owl answers in the post's thread with its tools, and drafts a calendar entry, reminder or mail rule for your tap when one helps.";
  }
  function raiseOpen(mode) {
    var r = rz.querySelector('input[name="rz-k"][value="' + (mode === "ticket" ? "ticket" : "post") + '"]'); if (r) r.checked = true;
    var last = ls("pa.raise.role"); if (last && ROLE[last]) $("rz-role").value = last;
    rzst.textContent = ""; rzMode();
    if (!rz.open) { try { rz.showModal(); } catch (e) { rz.setAttribute("open", ""); } }
    setTimeout(function () { rzq.focus(); }, 60);
  }
  window.paRaise = { open: raiseOpen };
  function sent(r) { return r.json().catch(function () { return {}; }).then(function (j) {
    if (!r.ok) throw new Error((j && typeof j.detail === "string" && j.detail) || "failed (" + r.status + ")"); return j; }); }
  function showBoard() { if (!scene || scene.classList.contains("board-open")) return; var bb = scene.querySelector(".act-boardbtn"); if (bb) bb.click(); }
  $("feed-new").addEventListener("click", function () { raiseOpen("post"); });
  rz.addEventListener("change", function (e) { if (e.target.name === "rz-k") rzMode(); });
  $("rz-x").addEventListener("click", function () { rz.close(); });
  rz.addEventListener("click", function (e) { if (e.target === rz) rz.close(); });
  $("rz-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var text = rzq.value.trim();
    if (!text) { rzst.textContent = "Say what you want first."; return; }
    rzb.disabled = true;
    if (rzKind() === "ticket") {
      var role = $("rz-role").value, route = $("rz-route").value;
      ls("pa.raise.role", role); rzst.textContent = "Sending…";
      fetch(api + "tickets", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text, role: role, route: route }) })
        .then(sent).then(function () {
          rzq.value = "";
          rzst.textContent = route === "queue" ? "Queued for the next build round." : "Sent to " + ROLE[role] + " ⚡ It answers in the ticket's thread.";
          if (window.paBoard && window.paBoard.reload) window.paBoard.reload();
          setTimeout(function () { if (rz.open) rz.close(); showBoard(); }, 1500);
        })
        .catch(function (er) { rzst.textContent = "Not sent: " + er.message; })
        .then(function () { rzb.disabled = false; });
      return;
    }
    // a post: it opens in its own thread at once, and the owl's answer follows there
    rz.close(); rzq.value = "";
    if (!dlg.open) { try { dlg.showModal(); } catch (er) { dlg.setAttribute("open", ""); } }
    draw({ id: 0, headline: text.split("\n")[0].slice(0, 90), text: text, mine: true, thread: [], sources: [] });
    var w = document.createElement("li"); w.className = "ai wait"; w.textContent = "The owl is on it…"; thread.appendChild(w);
    form.querySelector("button").disabled = true;
    fetch(api + "active/posts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text }) })
      .then(sent).then(function (p) { draw(p); history.replaceState(null, "", "#post-" + p.id); load(); })
      .catch(function (er) { w.className = "note"; w.textContent = "Not posted: " + er.message; rzq.value = text; })
      .then(function () { form.querySelector("button").disabled = false; rzb.disabled = false; });
  });
  $("pd-x").addEventListener("click", close);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) close(); });
  dlg.addEventListener("cancel", function (e) { e.preventDefault(); close(); });
  addEventListener("hashchange", function () { var m = /^#post-(\d+)$/.exec(location.hash); if (m && html.classList.contains("pa-feed")) open(+m[1]); });
  document.addEventListener("visibilitychange", function () { if (!document.hidden && !dlg.open) load(); });
  load();
  poller = setInterval(function () { if (!document.hidden && !dlg.open && html.classList.contains("pa-feed")) load(); }, 60000);
})();
