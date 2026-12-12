/* Beam writes (apps/beamwrite): the list, and one write in four steps that does the lab sheet's sums as you type.
   Every field saves itself a moment after you stop typing. The sums mirror fields.py `calc` (tests hold that one to
   the sheet's own values): center = (TL + BR) / 2, width = |TL - BR|, delta = corner SEM - corner optical, and each
   mark's expected SEM position = its optical position + delta. */
(function () {
  var root = document.body.dataset.root || "", api = root + "api/beamwrite/writes";
  var S = JSON.parse(document.getElementById("bw-schema").textContent), MARKS = S.marks;
  var list = document.getElementById("bw-list"), edit = document.getElementById("bw-edit"), bar = document.getElementById("bw-bar");
  var steps = document.getElementById("bw-steps"), head = document.getElementById("bw-head"), said = document.getElementById("bw-said");
  var from = document.getElementById("bw-from");
  var cur = null, pending = {}, timer = 0, inputs = {}, outs = {};

  function say(t, bad, undo) {
    said.textContent = t || ""; said.classList.toggle("bad", !!bad);
    if (undo) { var b = document.createElement("button"); b.type = "button"; b.className = "bw-undo"; b.textContent = "Undo"; b.onclick = undo; said.append(" ", b); }
  }
  function j(r) { return r.json().then(function (x) { if (!r.ok) throw new Error(typeof x.detail === "string" ? x.detail : "not saved"); return x; }); }
  function post(url, body) { return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) }).then(j); }
  function n(v) { var x = parseFloat(String(v == null ? "" : v).replace("−", "-")); return isFinite(x) ? x : null; }
  function r3(x) {  // three decimals, half away from zero, as the sheet shows them (fields.py _r)
    if (x == null) return "";
    var a = Math.round(+(Math.abs(x) * 1000).toPrecision(12)) / 1000;
    return (x < 0 && a ? "-" : "") + a.toFixed(3);
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  /* ---- the list ---- */
  function showList() {
    cur = null; edit.hidden = true; list.hidden = false; bar.hidden = false;
    fetch(api).then(j).then(function (d) {
      list.textContent = "";
      if (!d.writes.length) { list.append(el("li", "empty", "No writes yet. Tap New.")); return; }
      d.writes.forEach(function (w) {
        var li = el("li"), a = el("a"); a.href = "beamwrite.html?id=" + w.id;
        a.append(el("span", "bw-day", w.day || "—"), el("span", "bw-pat", w.pattern || "(no pattern)"),
          el("span", "bw-meta", [w.people, w.ebpg && "EBPG " + w.ebpg, [w.holder, w.quadrant].filter(Boolean).join(" ")].filter(Boolean).join(" · ")));
        a.onclick = function (ev) { ev.preventDefault(); open(w.id, true); };
        li.append(a); list.append(li);
      });
    }).catch(function (e) { say("The log did not load: " + e.message, true); });
  }

  /* ---- one write ---- */
  function field(f, val) {
    var wrap = el("label", "bw-f bw-" + f.kind), lab = el("span", "bw-l", f.label + (f.unit ? " (" + f.unit + ")" : "")), inp;
    wrap.append(lab);
    if (f.kind === "choice" || f.kind === "yesno") {
      var opts = f.kind === "yesno" ? ["Yes", "No"] : f.choices, seg = el("span", "bw-seg");
      wrap = el("div", "bw-f bw-" + f.kind); wrap.append(lab);
      opts.forEach(function (o) {
        var b = el("button", "bw-o", o); b.type = "button"; b.setAttribute("aria-pressed", String(val === o));
        b.onclick = function () {
          var on = b.getAttribute("aria-pressed") !== "true";
          seg.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", "false"); });
          b.setAttribute("aria-pressed", String(on)); change(f.key, on ? o : "");
        };
        seg.append(b);
      });
      wrap.append(seg); inputs[f.key] = { seg: seg, get value() { var p = seg.querySelector("[aria-pressed=true]"); return p ? p.textContent : ""; } };
      return wrap;
    }
    inp = el("input");
    inp.type = f.kind === "date" ? "date" : f.kind === "time" ? "time" : "text";
    if (f.kind === "num") { inp.inputMode = "decimal"; inp.autocomplete = "off"; }
    inp.value = val || ""; inp.name = f.key;
    inp.addEventListener("input", function () { change(f.key, inp.value); });
    inputs[f.key] = inp; wrap.append(inp);
    return wrap;
  }
  function out(key, label) { var p = el("p", "bw-out"); p.append(el("span", "bw-l", label), el("output")); outs[key] = p.lastChild; return p; }
  function grid(cls) { return el("div", "bw-grid " + (cls || "")); }

  function draw(w) {
    cur = w; inputs = {}; outs = {}; steps.textContent = "";
    head.textContent = (w.fields.pattern || "New write") + " · " + (w.fields.date || w.day || "");
    from.hidden = !w.copied_label; from.textContent = w.copied_label ? "Copied from " + w.copied_label : "";
    S.steps.forEach(function (s, i) {
      var d = el("details", "bw-step"), sum = el("summary"); d.dataset.step = s.key;
      sum.append(el("span", "bw-n", String(i + 1)), el("span", "bw-t", s.title), el("span", "bw-c"));
      d.append(sum);
      var g = grid(), byKey = {};
      s.fields.forEach(function (f) { byKey[f.key] = f; });
      function put(keys, cls) { var gg = grid(cls); keys.forEach(function (k) { gg.append(field(byKey[k], w.fields[k])); }); d.append(gg); }
      if (s.key === "optical") {
        put(["tl_x", "tl_y", "br_x", "br_y"], "two");
        var o1 = grid("two res"); o1.append(out("center", "Center x, y"), out("width", "Width x, y")); d.append(o1);
        put(["mark_type", "corner"]); put(["corner_x", "corner_y"], "two");
        d.append(el("p", "bw-sub", "Marks, optical"));
        put(MARKS.reduce(function (a, m) { return a.concat(["m" + m.toLowerCase() + "_x", "m" + m.toLowerCase() + "_y"]); }, []), "two");
      } else if (s.key === "sem") {
        put(["pumping", "transferred"], "two"); put(["corner_sem_x", "corner_sem_y"], "two");
        var o2 = grid("res"); o2.append(out("delta", "Δ = SEM − optical (x, y)")); d.append(o2);
        var go = el("div", "bw-go"); go.append(el("p", "bw-sub", "Go to (expected SEM position)"));
        MARKS.forEach(function (m) { go.append(out("a" + m.toLowerCase(), m + " mark")); }); d.append(go);
        d.append(el("p", "bw-sub", "Marks, found in SEM"));
        put(MARKS.reduce(function (a, m) { return a.concat(["s" + m.toLowerCase() + "_x", "s" + m.toLowerCase() + "_y"]); }, []), "two");
      } else if (s.key === "write") {
        put(["start", "end"], "two"); var o3 = grid("res"); o3.append(out("duration", "Duration")); d.append(o3); put(["notes"]);
      } else {
        s.fields.forEach(function (f) { g.append(field(f, w.fields[f.key])); }); d.append(g);
      }
      steps.append(d);
    });
    sums();
    // the step asked for in the link (?step=sem), else the first one still empty: where you are at the tool
    var want = new URLSearchParams(location.search).get("step");
    var first = Array.prototype.find.call(steps.children, function (d) { return want ? d.dataset.step === want : !d.dataset.done; }) || steps.lastChild;
    first.open = true;
  }

  function val(k) { var i = inputs[k]; return i ? i.value : ""; }
  function sums() {
    var c = {};
    ["x", "y"].forEach(function (a) {
      var tl = n(val("tl_" + a)), br = n(val("br_" + a)), co = n(val("corner_" + a)), se = n(val("corner_sem_" + a));
      c["center_" + a] = tl != null && br != null ? (tl + br) / 2 : null;
      c["width_" + a] = tl != null && br != null ? Math.abs(tl - br) : null;
      c["delta_" + a] = co != null && se != null ? se - co : null;
      MARKS.forEach(function (m) {
        var k = m.toLowerCase(), o = n(val("m" + k + "_" + a)), d = c["delta_" + a];
        c["a" + k + "_" + a] = o != null && d != null ? o + d : null;
        var hint = cur.hints["m" + k + "_" + a];  // where to look, from the write this was copied from
        if (inputs["m" + k + "_" + a]) inputs["m" + k + "_" + a].placeholder = hint != null && co != null ? "≈ " + r3(co + hint) : "";
        if (inputs["s" + k + "_" + a]) inputs["s" + k + "_" + a].placeholder = c["a" + k + "_" + a] != null ? "≈ " + r3(c["a" + k + "_" + a]) : "";
      });
    });
    function pair(k) { return c[k + "_x"] != null || c[k + "_y"] != null ? r3(c[k + "_x"]) + ", " + r3(c[k + "_y"]) : "—"; }
    if (outs.center) { outs.center.textContent = pair("center"); outs.width.textContent = pair("width"); }
    if (outs.delta) outs.delta.textContent = pair("delta");
    MARKS.forEach(function (m) { var o = outs["a" + m.toLowerCase()]; if (o) o.textContent = pair("a" + m.toLowerCase()); });
    if (outs.duration) outs.duration.textContent = mins(val("start"), val("end"));
    Array.prototype.forEach.call(steps.children, function (d) {
      var s = S.steps.find(function (x) { return x.key === d.dataset.step; });
      var have = s.fields.filter(function (f) { return val(f.key); }).length;
      d.querySelector(".bw-c").textContent = have ? have + " of " + s.fields.length : "";
      if (have) d.dataset.done = "1"; else delete d.dataset.done;
    });
  }
  function mins(a, b) {
    function t(s) { var m = /^(\d{1,2}):(\d{2})/.exec(s || ""); return m ? +m[1] * 60 + +m[2] : null; }
    var x = t(a), y = t(b); if (x == null || y == null) return "—";
    var d = (y - x + 1440) % 1440; return Math.floor(d / 60) + " h " + (d % 60) + " min";
  }

  function change(k, v) {
    pending[k] = v; sums(); say("Saving…");
    if (k === "pattern" || k === "date") head.textContent = (val("pattern") || "New write") + " · " + (val("date") || "");
    clearTimeout(timer); timer = setTimeout(flush, 700);
  }
  function flush() {
    if (!cur || !Object.keys(pending).length) return;
    var body = { fields: pending }, id = cur.id; pending = {};
    post(api + "/" + id, body).then(function (w) { if (cur && cur.id === id) { cur.hints = w.hints; say("Saved."); } })
      .catch(function (e) { Object.assign(pending, body.fields); say("Not saved: " + e.message, true); });
  }

  function open(id, push) {
    flush();
    fetch(api + "/" + id).then(j).then(function (w) {
      list.hidden = true; bar.hidden = true; edit.hidden = false; say("");
      if (push) history.pushState({ id: id }, "", "beamwrite.html?id=" + id);
      draw(w); window.scrollTo(0, 0);
    }).catch(function (e) { say("That write did not open: " + e.message, true); showList(); });
  }
  function create(copy) {
    post(api, copy ? { copy_from: "last" } : {}).then(function (w) {
      history.pushState({ id: w.id }, "", "beamwrite.html?id=" + w.id);
      list.hidden = true; bar.hidden = true; edit.hidden = false; draw(w); say(copy ? "Copied the setup of the last write." : "");
    }).catch(function (e) { say("Not made: " + e.message, true); });
  }
  document.getElementById("bw-new").onclick = function () { create(false); };
  document.getElementById("bw-copy").onclick = function () { create(true); };
  document.getElementById("bw-back").onclick = function (ev) { ev.preventDefault(); flush(); history.pushState({}, "", "beamwrite.html"); showList(); };
  document.getElementById("bw-del").onclick = function () {
    var id = cur && cur.id; if (!id) return;
    post(api + "/" + id + "/delete").then(function () {
      history.pushState({}, "", "beamwrite.html"); showList();
      say("Deleted.", false, function () { post(api + "/" + id + "/delete?undo=true").then(function () { open(id, true); }); });
    }).catch(function (e) { say("Not deleted: " + e.message, true); });
  };
  window.addEventListener("popstate", function () { var id = new URLSearchParams(location.search).get("id"); if (id) open(id, false); else showList(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden) flush(); });
  var start = new URLSearchParams(location.search).get("id");
  if (start) open(start, false); else showList();
})();
