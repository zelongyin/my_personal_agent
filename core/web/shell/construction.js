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
    var rsub = document.getElementById("con-rounds-sub");
    var state = null, unpicked = {}, skipFeedback = false, openRounds = {};
    // what the next round will take, from the ticks; the button says so
    function picked() {
      if (!state) return { ids: [], feedback: false, n: 0 };
      var ids = state.requests.filter(function (r) { return !(r.id in unpicked); }).map(function (r) { return r.id; });
      var fb = !skipFeedback && (state.votes.length + state.notes.length) > 0;
      var n = ids.length + (fb ? 1 : 0), all = ids.length === state.requests.length && (fb || !(state.votes.length + state.notes.length));
      build.disabled = !n;
      build.textContent = !n ? "Queue a build" : all ? "Queue a build" : "Queue a build with " + ids.length + " of " + state.requests.length + " request" + (state.requests.length === 1 ? "" : "s") + (fb ? " and the votes" : "");
      return { ids: ids, feedback: fb, n: n, all: all };
    }

    function when(ts) {
      var d = new Date(ts);
      return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) + " " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    }
    function render(j) {
      state = j;
      var n = j.count || 0, parts = [];
      if (j.requests.length) parts.push(j.requests.length + " request" + (j.requests.length === 1 ? "" : "s"));
      if (j.votes.length) parts.push(j.votes.length + " vote" + (j.votes.length === 1 ? "" : "s") + " with notes");
      if (j.notes.length) parts.push(j.notes.length + " note" + (j.notes.length === 1 ? "" : "s"));
      count.textContent = n ? parts.join(" · ") + " waiting" : "Nothing waiting";
      var html = "";
      // a tick per request (kept while the page is open; new requests come ticked), one for the votes and notes together
      j.requests.forEach(function (r) {
        var on = !(r.id in unpicked);
        html += '<div class="tl" data-id="' + r.id + '"><label class="t pick"><input type="checkbox" data-pick="' + r.id + '"' + (on ? " checked" : "") +
          ' aria-label="Take request #' + r.id + ' in the next round"><span><b>#' + r.id + " " + esc(SRC[r.source] || r.source) + "</b>, " + esc(when(r.created_at)) + "</span></label>" +
          '<button class="del" type="button" data-act="dismiss">Dismiss</button><p class="clamp" title="Tap to show all">' + esc(r.text) + "</p>" +
          (r.summary ? '<p class="sum">' + esc(r.summary) + "</p>" : "") + "</div>";
      });
      var nf = j.votes.length + j.notes.length;
      if (nf) html += '<div class="tl"><label class="t pick"><input type="checkbox" data-pick="feedback"' + (skipFeedback ? "" : " checked") +
        '><span><b>Votes and notes</b>, ' + nf + " waiting</span></label><p class=\"sum\">Taste signals for the builder; untick to leave them for a later round.</p></div>";
      j.votes.forEach(function (v) {
        var k = v.verdict > 0 ? "✓" : v.verdict < 0 ? "✕" : "·";
        html += '<div class="tl"><span class="t">vote, ' + esc(when(v.created_at)) + '</span><span class="k">' + k + "</span><p>" + esc(v.title) + " — " + esc(v.note) + "</p></div>";
      });
      j.notes.forEach(function (nn) {
        html += '<div class="tl"><span class="t">note, ' + esc(when(nn.created_at)) + "</span><p>" + esc(nn.text || nn.url) + "</p></div>";
      });
      list.innerHTML = html;
      picked();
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
        if (r.restarted_as) label = "failed, restarted as #" + r.restarted_as;
        // each round folds on its own, closed by default; one opened stays open while the page is open
        html += '<details class="rd" data-id="' + r.id + '"' + (openRounds[r.id] ? " open" : "") + '><summary><b>Build #' + r.id + "</b><span class=\"st " + cls + '">' + esc(label) + "</span>" +
          "<span>" + esc(when(r.created_at)) + (r.cost_label ? " · " + esc(r.cost_label) : r.cost_usd ? " · $" + Number(r.cost_usd).toFixed(2) : "") + (r.files && r.files.length ? " · " + r.files.length + " file" + (r.files.length === 1 ? "" : "s") : "") + "</span></summary><div class=\"rb\">";
        if (r.restart_of) html += '<p class="small muted" style="margin:0 0 .35rem">Restart of build #' + r.restart_of +
          (r.seeded && r.seeded.commits && r.seeded.commits.length ? (r.seeded.ok ? ", carrying its " + r.seeded.commits.length + " finished commit" + (r.seeded.commits.length === 1 ? "" : "s") : "; its commits did not apply to today’s code and were redone") : "") + ".</p>";
        if (r.summary) html += '<p class="sum">' + esc(r.summary) + "</p>";
        else if (r.status === "failed" && !r.error) html += '<p class="sum">The builder stopped before it wrote a summary.</p>';
        if (r.log) html += '<details><summary>Builder’s raw log</summary><pre>' + esc(r.log) + "</pre></details>";
        if (r.error) html += '<p class="err">' + esc(r.error) + "</p>";
        if (r.requests && r.requests.length) {
          html += '<ul class="rq">' + r.requests.map(function (q) {
            var t = "<span><b>#" + q.id + "</b> " + esc(q.text) + (q.waiting ? ' <i class="muted">(back in the queue)</i>' : "") + "</span>" +
              (q.can_requeue ? ' <button type="button" class="del" data-requeue="' + q.id + '">Back to the queue</button>' : "");
            return "<li>" + (r.can_restart ? '<label class="pick"><input type="checkbox" data-rq="' + q.id + '" checked>' + t + "</label>" : t) + "</li>";
          }).join("") + "</ul>";
        }
        if (r.can_restart) {
          if (r.n_feedback) html += '<label class="pick" style="margin-top:.35rem"><input type="checkbox" data-rq="feedback" checked><span>Also its ' + r.n_feedback + " votes and notes</span></label>";
          if (r.commits && r.commits.length) html += '<p class="small muted" style="margin:.4rem 0 0">Restart carries over its finished commits: ' + r.commits.map(esc).join("; ") + ". Its unfinished, uncommitted work is not kept.</p>";
          html += '<p class="small muted" style="margin:.3rem 0 0">Untick a request to send it back to the queue instead.</p>';
        }
        if (r.deploy) html += '<p class="small muted" style="margin:.3rem 0 0">Deployed ' + esc(when(r.deploy.at)) + (r.deploy.api_restarted ? ", API restarted" : "") + "</p>";
        if (r.undo) html += '<p class="small muted" style="margin:.3rem 0 0">Undone ' + esc(when(r.undo.at)) + "</p>";
        if (r.diffstat) html += '<details><summary>Changes</summary><pre>' + esc(r.diffstat) + '</pre><p><a href="#" data-act="diff">Show the full diff</a></p><pre class="full" hidden></pre></details>';
        if (r.verify && !r.verify.ok) html += '<details><summary>Test output</summary><pre>' + esc(r.verify.tail) + "</pre></details>";
        var acts = "";
        if (r.can_deploy) acts += '<button type="button" class="go" data-act="deploy">Deploy</button>';
        if (r.can_restart) acts += '<button type="button" class="go" data-act="restart">Restart</button>';
        if (r.can_discard) acts += '<button type="button" data-act="discard">Discard</button>';
        if (r.can_undo) acts += '<button type="button" data-act="undo">Undo</button>';
        if (acts) html += '<div class="ra">' + acts + '<span class="small muted rmsg" aria-live="polite"></span></div>';
        html += "</div></details>";
      });
      roundsList.innerHTML = html;
    }
    roundsList.addEventListener("toggle", function (e) {
      var d = e.target; if (!d.matches || !d.matches("details.rd")) return;
      if (d.open) openRounds[d.dataset.id] = 1; else delete openRounds[d.dataset.id];
    }, true);
    var CONFIRM = {
      deploy: "Deploy this build to the live house? main moves forward, the site is rebuilt, and the API restarts if its code changed.",
      discard: "Discard this build? The branch is deleted; the diff stays on disk.",
      undo: "Undo this deployed build? Its commits are reverted on main and the site rebuilt.",
      restart: "Run this build again as a new round, with the ticked requests and its finished commits? Unticked requests go back to the queue."
    };
    roundsList.addEventListener("click", function (e) {  // a request this round took but did not build goes back to the queue
      var rq = e.target.closest("button[data-requeue]"); if (!rq) return;
      e.preventDefault(); e.stopPropagation();
      if (!confirm("Put request #" + rq.dataset.requeue + " back in the queue, to tick for a later round?")) return;
      rq.disabled = true;
      fetch(api + "construction/request/" + rq.dataset.requeue + "/requeue", { method: "POST" })
        .then(function (r) { if (!r.ok) throw new Error(r.status); load(); })
        .catch(function (err) { rq.disabled = false; status.textContent = "Not put back: " + err.message; });
    }, true);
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
      if (msg) msg.textContent = act === "deploy" ? "Deploying…" : act === "undo" ? "Reverting…" : act === "restart" ? "Queuing the restart…" : "Discarding…";
      var body = null;
      if (act === "restart") {
        var fb = rd.querySelector('input[data-rq="feedback"]');
        body = JSON.stringify({ inbox_ids: Array.prototype.map.call(rd.querySelectorAll("input[data-rq]:checked:not([data-rq=feedback])"), function (c) { return +c.dataset.rq; }),
          include_feedback: fb ? fb.checked : true });
      }
      fetch(api + "construction/rounds/" + id + "/" + act, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: body } : { method: "POST" })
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
    // long requests show three lines; a tap on the text shows all of it, another tap folds it again
    document.addEventListener("click", function (e) {
      var c = e.target.closest && e.target.closest(".con p.clamp"); if (!c) return;
      c.classList.toggle("open");
    });
    list.addEventListener("change", function (e) {
      var c = e.target.closest("input[data-pick]"); if (!c) return;
      if (c.dataset.pick === "feedback") skipFeedback = !c.checked;
      else if (c.checked) delete unpicked[c.dataset.pick]; else unpicked[c.dataset.pick] = 1;
      picked();
    });
    list.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-act=dismiss]"); if (!b) return;
      var row = b.closest(".tl");
      if (!confirm("Take this request out of the next round?")) return;
      fetch(api + "construction/request/" + row.dataset.id, { method: "DELETE" }).then(load);
    });
    build.addEventListener("click", function () {
      var pk = picked();
      if (!state || !pk.n) return;
      var what = pk.all ? "everything waiting (" + state.count + ")" : (pk.ids.length ? "request" + (pk.ids.length === 1 ? " " : "s ") + pk.ids.map(function (i) { return "#" + i; }).join(", ") : "no requests") + (pk.feedback ? ", with the votes and notes" : ", without the votes and notes");
      if (!confirm("Queue one build round with " + what + "? The rest keeps waiting.")) return;
      build.disabled = true; status.textContent = "Queuing…";
      fetch(api + "construction/build", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(pk.all ? {} : { inbox_ids: pk.ids, include_feedback: pk.feedback }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (x) {
          if (!x.ok) throw new Error((x.j && x.j.detail) || "failed");
          status.textContent = "Queued build round #" + x.j.job_id + ". The resident picks it up next; you will hear when it is ready to review.";
          load();
        })
        .catch(function (e) { status.textContent = "Could not queue (" + e.message + ")"; build.disabled = false; });
    });
    // The two boxes (Construction, Rounds) fold; the fold is remembered on this device, like the other shell toggles.
    var PKEY = "pa.construction.panels";
    function panels() { try { return JSON.parse(localStorage.getItem(PKEY)) || {}; } catch (e) { return {}; } }
    document.querySelectorAll("section.con > details[data-panel]").forEach(function (d) {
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
