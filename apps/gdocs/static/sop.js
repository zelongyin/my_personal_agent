/* The SOP pages: search, the Recent row, "changed" dots, the section sheet and Refresh.
   Everything degrades: with no script the index still lists every tool as a link and each tool page still reads. */
(function () {
  "use strict";
  var root = document.body.dataset.root || "";

  /* ---- Recent: the last few tools opened, on this device only ---- */
  var KEY = "pa.sop.recent", MAX = 6;
  function recent() {
    try { var v = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(v) ? v.slice(0, MAX) : []; }
    catch (e) { return []; }
  }
  function remember(slug, title) {
    try {
      var list = recent().filter(function (x) { return x && x.s !== slug; });
      list.unshift({ s: slug, t: title });
      localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX)));
    } catch (e) { /* a full or blocked store costs the page nothing */ }
  }

  var body = document.querySelector(".sop-body");
  if (body) remember(body.dataset.part, body.dataset.title);

  var row = document.getElementById("sop-recent-row");
  if (row) {
    var list = recent(), doc = document.body.dataset.tab || "sop";
    list.forEach(function (x) {
      var a = document.createElement("a");
      a.className = "sop-tool";
      a.href = root + doc + "-" + x.s + ".html";
      a.textContent = x.t;
      row.appendChild(a);
    });
    if (list.length) document.getElementById("sop-recent").hidden = false;
  }

  /* ---- "changed" dots: a part whose text moved in the last week ---- */
  var week = Date.now() - 7 * 864e5;
  Array.prototype.forEach.call(document.querySelectorAll(".chg[data-on]"), function (el) {
    var t = Date.parse(el.dataset.on + "T00:00:00");
    if (t && t >= week) { el.classList.add("on"); el.setAttribute("title", "Changed " + el.dataset.on); }
  });

  /* ---- Search over tool names and their text ---- */
  var q = document.getElementById("sop-q"), hits = document.getElementById("sop-hits"),
      all = document.getElementById("sop-all"), rec = document.getElementById("sop-recent"), idx = [];
  try { idx = JSON.parse((document.getElementById("sop-index") || {}).textContent || "[]"); } catch (e) { idx = []; }

  function search() {
    var s = (q.value || "").trim().toLowerCase();
    var on = s.length > 1;
    hits.hidden = !on;
    all.hidden = on;
    if (rec) rec.hidden = on || !recent().length;
    if (!on) return;
    var words = s.split(/\s+/);
    var found = idx.filter(function (p) {
      return words.every(function (w) { return p.t.toLowerCase().indexOf(w) >= 0 || p.x.indexOf(w) >= 0; });
    }).sort(function (a, b) {                       // a hit in the tool's name beats one buried in its text
      var an = a.t.toLowerCase().indexOf(words[0]) >= 0, bn = b.t.toLowerCase().indexOf(words[0]) >= 0;
      return an === bn ? a.t.localeCompare(b.t) : (an ? -1 : 1);
    });
    hits.textContent = "";
    if (!found.length) {
      var li = document.createElement("li");
      li.className = "sop-none";
      li.textContent = "Nothing matches “" + s + "”.";
      hits.appendChild(li);
      return;
    }
    var doc = document.body.dataset.tab || "sop";
    found.slice(0, 40).forEach(function (p) {
      var li = document.createElement("li"), a = document.createElement("a");
      a.href = root + doc + "-" + p.s + ".html";
      a.innerHTML = "";
      var nm = document.createElement("span"); nm.className = "nm"; nm.textContent = p.t;
      var sec = document.createElement("span"); sec.className = "in"; sec.textContent = p.g;
      a.appendChild(nm); a.appendChild(sec);
      var at = p.x.indexOf(words[0]);
      if (at >= 0 && p.t.toLowerCase().indexOf(words[0]) < 0) {
        var ctx = document.createElement("span");
        ctx.className = "ctx";
        ctx.textContent = "…" + p.x.slice(Math.max(0, at - 40), at + 80).replace(/\s+/g, " ") + "…";
        a.appendChild(ctx);
      }
      li.appendChild(a);
      hits.appendChild(li);
    });
  }
  if (q && hits && all) {
    q.addEventListener("input", search);
    q.addEventListener("search", search);
  }

  /* ---- The section sheet on a tool page ---- */
  var pick = document.getElementById("sop-pick"), sheet = document.getElementById("sop-sheet"),
      close = document.getElementById("sop-close");
  function shut() { if (sheet && sheet.open) sheet.close(); if (pick) pick.setAttribute("aria-expanded", "false"); }
  if (pick && sheet) {
    pick.addEventListener("click", function () {
      if (sheet.open) return shut();
      if (sheet.showModal) sheet.showModal(); else sheet.setAttribute("open", "");
      pick.setAttribute("aria-expanded", "true");
      var on = sheet.querySelector(".sop-tool.on");
      if (on && on.scrollIntoView) on.scrollIntoView({ block: "center" });
    });
    if (close) close.addEventListener("click", shut);
    sheet.addEventListener("close", shut);
    sheet.addEventListener("click", function (e) { if (e.target === sheet) shut(); });
  }

  /* ---- Refresh: ask the house to copy the document again ---- */
  var btn = document.getElementById("sop-refresh"), said = document.getElementById("sop-said");
  function say(text, bad) {
    if (!said) return;
    said.textContent = text;
    said.hidden = !text;
    said.classList.toggle("bad", !!bad);
  }
  if (btn) {
    btn.addEventListener("click", function () {
      btn.disabled = true;
      say("Copying from Google Docs. This takes about a minute.");
      fetch(root + "api/gdocs/" + btn.dataset.slug + "/refresh", {
        method: "POST", headers: { "Content-Type": "application/json" }
      }).then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, j: j }; });
      }).then(function (o) {
        if (!o.ok) { say(o.j.detail || "The copy could not be started.", true); btn.disabled = false; return; }
        if (o.j.state === "running") { say("Already copying. The page reloads when it is done."); }
        poll(0);
      }).catch(function () { say("The house did not answer.", true); btn.disabled = false; });
    });
  }
  function poll(n) {
    if (n > 40) { say("Still copying. Reload in a minute.", true); btn.disabled = false; return; }
    setTimeout(function () {
      fetch(root + "api/gdocs/" + btn.dataset.slug + "/refresh", { method: "GET" })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (j.state === "running") return poll(n + 1);
          if (j.error) { say(j.error, true); btn.disabled = false; return; }
          location.reload();
        })
        .catch(function () { poll(n + 1); });
    }, 3000);
  }
})();
