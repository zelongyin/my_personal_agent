// Construction: the feedback inbox and build rounds (core/construction.py, /api/construction/*).
// Feedback tab: what is waiting, file a request, dismiss one, queue a build. Settings tab: the reminder cadence.
(function () {
  var root = document.body.dataset.root || "", api = root + "api/";
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]; }); };
  var SRC = { "briefing-chat": "briefing", "feedback-tab": "feedback", "owner-chat": "chat", ideas: "ideas", web: "web", slack: "Slack", telegram: "Telegram" };
  var DAYS = { mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday" };

  function reminderText(r) {
    if (!r || r.reminder === "off") return "Reminder off";
    var t = r.reminder_time || "18:00";
    return (r.reminder === "weekly" ? DAYS[r.reminder_day] || r.reminder_day : "Every day") + " at " + t;
  }

  // ---- Feedback tab ------------------------------------------------------------------------------------------------
  var sec = document.getElementById("construction");
  if (sec) {
    var list = document.getElementById("con-list"), count = document.getElementById("con-count"), brief = document.getElementById("con-brief");
    var form = document.getElementById("con-form"), text = document.getElementById("con-text"), build = document.getElementById("con-build"), status = document.getElementById("con-status");
    var qsub = document.getElementById("con-queue-sub"), rsub = document.getElementById("con-rounds-sub");
    var state = null;

    function when(ts) {
      var d = new Date(ts);
      return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) + " " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
    }
    function render(j) {
      state = j;
      var n = j.count || 0, parts = [];
      if (j.requests.length) parts.push(j.requests.length + " request" + (j.requests.length === 1 ? "" : "s"));
      if (j.votes.length) parts.push(j.votes.length + " vote" + (j.votes.length === 1 ? "" : "s") + " with notes");
      if (j.notes.length) parts.push(j.notes.length + " note" + (j.notes.length === 1 ? "" : "s"));
      count.textContent = n ? n + " waiting" : "Nothing waiting";
      if (qsub) qsub.textContent = n ? parts.join(" · ") : "nothing waiting";
      var html = "";
      j.requests.forEach(function (r) {
        html += '<div class="tl" data-id="' + r.id + '"><span class="t"><b>' + esc(SRC[r.source] || r.source) + "</b>, " + esc(when(r.created_at)) + "</span>" +
          '<button class="del" type="button" data-act="dismiss">Dismiss</button><p>' + esc(r.text) + "</p>" +
          (r.summary ? '<p class="sum">' + esc(r.summary) + "</p>" : "") + "</div>";
      });
      j.votes.forEach(function (v) {
        var k = v.verdict > 0 ? "✓" : v.verdict < 0 ? "✕" : "·";
        html += '<div class="tl"><span class="t">vote, ' + esc(when(v.created_at)) + '</span><span class="k">' + k + "</span><p>" + esc(v.title) + " — " + esc(v.note) + "</p></div>";
      });
      j.notes.forEach(function (nn) {
        html += '<div class="tl"><span class="t">note, ' + esc(when(nn.created_at)) + "</span><p>" + esc(nn.text || nn.url) + "</p></div>";
      });
      list.innerHTML = html;
      build.disabled = !n;
      brief.textContent = j.brief || "";
      status.innerHTML = reminderText(j.reminder) + ' <a href="' + root + 'settings.html#con-reminder">change</a>';
      renderRounds(j.rounds || []);
    }
    // Rounds: what the builder did with each queued batch, and the owner's say on it (deploy, discard, undo).
    var roundsList = document.getElementById("con-rounds-list");
    var LABEL = { queued: "queued", running: "building…", awaiting_approval: "ready to review", done: "deployed", failed: "failed", discarded: "discarded", undone: "undone" };
    function renderRounds(rs) {
      var ready = rs.filter(function (r) { return r.status === "awaiting_approval"; }).length;
      var building = rs.filter(function (r) { return r.status === "running" || r.status === "queued"; }).length;
      if (rsub) rsub.textContent = !rs.length ? "none yet" : rs.length + " round" + (rs.length === 1 ? "" : "s") + (ready ? " · " + ready + " ready to review" : "") + (building ? " · " + building + " building" : "");
      if (!rs.length) { roundsList.innerHTML = '<p class="small muted">No rounds yet.</p>'; return; }
      var html = "";
      rs.forEach(function (r) {
        var cls = r.status === "awaiting_approval" ? "ready" : r.status === "done" && r.deploy ? "done" : r.status === "failed" ? "failed" : "";
        var label = LABEL[r.status] || r.status;
        if (r.status === "done" && !r.deploy) label = r.note || "no changes";
        html += '<div class="rd" data-id="' + r.id + '"><div class="rh"><b>Build #' + r.id + "</b><span class=\"st " + cls + '">' + esc(label) + "</span>" +
          "<span>" + esc(when(r.created_at)) + (r.cost_label ? " · " + esc(r.cost_label) : r.cost_usd ? " · $" + Number(r.cost_usd).toFixed(2) : "") + (r.files && r.files.length ? " · " + r.files.length + " file" + (r.files.length === 1 ? "" : "s") : "") + "</span></div>";
        if (r.summary) html += '<p class="sum">' + esc(r.summary) + "</p>";
        if (r.error) html += '<p class="err">' + esc(r.error) + "</p>";
        if (r.deploy) html += '<p class="small muted" style="margin:.3rem 0 0">Deployed ' + esc(when(r.deploy.at)) + (r.deploy.api_restarted ? ", API restarted" : "") + "</p>";
        if (r.undo) html += '<p class="small muted" style="margin:.3rem 0 0">Undone ' + esc(when(r.undo.at)) + "</p>";
        if (r.diffstat) html += '<details><summary>Changes</summary><pre>' + esc(r.diffstat) + '</pre><p><a href="#" data-act="diff">Show the full diff</a></p><pre class="full" hidden></pre></details>';
        if (r.verify && !r.verify.ok) html += '<details><summary>Test output</summary><pre>' + esc(r.verify.tail) + "</pre></details>";
        var acts = "";
        if (r.can_deploy) acts += '<button type="button" class="go" data-act="deploy">Deploy</button>';
        if (r.can_discard) acts += '<button type="button" data-act="discard">Discard</button>';
        if (r.can_undo) acts += '<button type="button" data-act="undo">Undo</button>';
        if (acts) html += '<div class="ra">' + acts + '<span class="small muted rmsg" aria-live="polite"></span></div>';
        html += "</div>";
      });
      roundsList.innerHTML = html;
    }
    var CONFIRM = {
      deploy: "Deploy this build to the live house? main moves forward, the site is rebuilt, and the API restarts if its code changed.",
      discard: "Discard this build? The branch is deleted; the diff stays on disk.",
      undo: "Undo this deployed build? Its commits are reverted on main and the site rebuilt."
    };
    roundsList.addEventListener("click", function (e) {
      var a = e.target.closest("[data-act]"); if (!a) return;
      var rd = a.closest(".rd"), id = rd.dataset.id, act = a.dataset.act;
      e.preventDefault();
      if (act === "diff") {
        var full = rd.querySelector("pre.full");
        fetch(api + "construction/rounds/" + id + "/diff").then(function (r) { return r.json(); })
          .then(function (j) { full.textContent = j.diff || "(empty)"; full.hidden = false; a.hidden = true; });
        return;
      }
      if (!confirm(CONFIRM[act])) return;
      var msg = rd.querySelector(".rmsg");
      rd.querySelectorAll("button").forEach(function (b) { b.disabled = true; });
      if (msg) msg.textContent = act === "deploy" ? "Deploying…" : act === "undo" ? "Reverting…" : "Discarding…";
      fetch(api + "construction/rounds/" + id + "/" + act, { method: "POST" })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && x.j.detail) || "failed");
          if (x.j.api_restarted) { if (msg) msg.textContent = "Deployed. The API is restarting; reloading in a moment…"; setTimeout(load, 4000); }
          else load();
        })
        .catch(function (e) { if (msg) msg.textContent = "Could not " + act + ": " + e.message; rd.querySelectorAll("button").forEach(function (b) { b.disabled = false; }); });
    });
    function load() {
      fetch(api + "construction", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(render).catch(function (e) { count.textContent = "Could not load (" + e.message + ")"; });
    }
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var q = text.value.trim(); if (!q) return;
      text.disabled = true;
      fetch(api + "construction/request", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: q }) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); text.value = ""; load(); })
        .catch(function (e) { status.textContent = "Could not file (" + e.message + ")"; })
        .then(function () { text.disabled = false; });
    });
    list.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act=dismiss]"); if (!b) return;
      var row = b.closest(".tl");
      if (!confirm("Take this request out of the next round?")) return;
      fetch(api + "construction/request/" + row.dataset.id, { method: "DELETE" }).then(load);
    });
    build.addEventListener("click", function () {
      if (!state || !state.count) return;
      if (!confirm("Queue one build round with everything waiting (" + state.count + ")? The coding agent gets the brief shown below.")) return;
      build.disabled = true; status.textContent = "Queuing…";
      fetch(api + "construction/build", { method: "POST" })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && x.j.detail) || "failed");
          status.textContent = "Queued build round #" + x.j.job_id + ". The resident picks it up next; you will hear when it is ready to review.";
          load();
        })
        .catch(function (e) { status.textContent = "Could not queue (" + e.message + ")"; build.disabled = false; });
    });
    // The two panels (Queued, Rounds) fold; the fold is remembered on this device, like the other shell toggles.
    var PKEY = "pa.construction.panels";
    function panels() { try { return JSON.parse(localStorage.getItem(PKEY)) || {}; } catch (e) { return {}; } }
    sec.querySelectorAll("details.cp").forEach(function (d) {
      if (panels()[d.dataset.panel] === false) d.open = false;
      d.addEventListener("toggle", function () {
        var s = panels(); s[d.dataset.panel] = d.open;
        try { localStorage.setItem(PKEY, JSON.stringify(s)); } catch (e) {}
      });
    });
    load();
    if (location.hash === "#construction") sec.scrollIntoView({ block: "start" });
  }

  // ---- Settings tab ------------------------------------------------------------------------------------------------
  var rem = document.getElementById("con-reminder");
  if (rem) {
    var rs = document.getElementById("rem-status"), rv = document.getElementById("rem-val"), days = document.getElementById("rem-days");
    function fill(r) {
      rem.querySelectorAll("input[type=radio]").forEach(function (i) { i.checked = r[i.name] === i.value; });
      rem.elements.reminder_time.value = r.reminder_time || "18:00";
      rem.elements.min_pending.value = r.min_pending || 1;
      days.style.display = r.reminder === "weekly" ? "" : "none";
      rv.textContent = reminderText(r);
    }
    function save() {
      var fd = new FormData(rem), body = {};
      ["reminder", "reminder_day", "reminder_time"].forEach(function (k) { if (fd.get(k)) body[k] = fd.get(k); });
      if (fd.get("min_pending")) body.min_pending = parseInt(fd.get("min_pending"), 10);
      rs.textContent = "saving…";
      fetch(api + "construction/reminder", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && x.j.detail) || "failed");
          fill(x.j.reminder); rs.textContent = "saved"; setTimeout(function () { rs.textContent = ""; }, 1500);
        })
        .catch(function (e) { rs.textContent = "not saved: " + e.message; });
    }
    fetch(api + "construction", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j) fill(j.reminder); }).catch(function () { rs.textContent = "Could not load. Are you on the tailnet?"; });
    rem.addEventListener("change", save);
    document.getElementById("rem-test").addEventListener("click", function () {
      rs.textContent = "sending…";
      fetch(api + "construction/reminder/test", { method: "POST" }).then(function (r) { return r.json(); })
        .then(function (j) { rs.textContent = j.delivered ? "sent to " + j.delivered + " device" + (j.delivered === 1 ? "" : "s") : "no device is subscribed to push yet"; })
        .catch(function () { rs.textContent = "could not send"; });
    });
    if (location.hash === "#con-reminder") rem.scrollIntoView({ block: "start" });
  }
})();
