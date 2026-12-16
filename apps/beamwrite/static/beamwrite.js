/* Beamwrite (apps/beamwrite): the list, and one write in four steps that does the lab sheet's sums as you type.
   Every field saves itself a moment after you stop typing. The sums mirror fields.py `calc` (tests hold that one to
   the sheet's own values): center = (TL + BR) / 2, width = |TL - BR|, delta = corner SEM - corner optical, and each
   mark's expected SEM position = its optical position + delta. */
(function () {
  var root = document.body.dataset.root || "", api = root + "api/beamwrite/writes";
  var S = JSON.parse(document.getElementById("bw-schema").textContent), MARKS = S.marks;
  var list = document.getElementById("bw-list"), edit = document.getElementById("bw-edit"), bar = document.getElementById("bw-bar");
  var steps = document.getElementById("bw-steps"), head = document.getElementById("bw-head"), said = document.getElementById("bw-said");
  var from = document.getElementById("bw-from"), crumb = document.getElementById("bw-crumb"), title = document.getElementById("bw-title");
  var cur = null, pending = {}, timer = 0, inputs = {}, outs = {};
  var recal = true, recalBtn = null;  // on by default (owner, 2026-12-12): the yellow hints follow the marks found  // Recalibrate: hints for the marks still to find come from the ones found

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
  function pos(v) { var x = n(v); return x == null ? String(v == null ? "" : v).trim() : r3(x); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  /* ---- the list ---- */
  function showList() {
    cur = null; edit.hidden = true; list.hidden = false; bar.hidden = false; crumb.hidden = false; title.hidden = false;
    fetch(api).then(j).then(function (d) {
      list.textContent = "";
      if (!d.writes.length) { list.append(el("li", "empty", "No writes yet. Tap New.")); return; }
      d.writes.forEach(function (w) {
        var li = el("li"), a = el("a"); a.href = "beamwrite.html?id=" + w.id;
        a.append(el("span", "bw-day", w.day || "—"), el("span", "bw-pat", w.pattern || "(no pattern)"),
          el("span", "bw-meta", [w.people, w.ebpg && "EBPG " + w.ebpg, [w.holder, w.quadrant].filter(Boolean).join(" ")].filter(Boolean).join(" · ")));
        a.onclick = function (ev) { ev.preventDefault(); open(w.id, true); };
        // copy this run into a new write dated today (owner, 2026-12-12: choose which past run to start from)
        var cp = el("button", "bw-cp", "Copy"); cp.type = "button"; cp.setAttribute("aria-label", "Copy " + (w.pattern || "this write") + " into a new write");
        cp.onclick = function () { create(w.id); };
        li.append(a, cp); list.append(li);
      });
    }).catch(function (e) { say("The log did not load: " + e.message, true); });
  }

  /* ---- one write ---- */
  // how many of the two columns a field takes
  var SPAN = { notes: 2 };  // two columns (owner, 2026-12-12)
  function control(f, val) {
    if (f.kind === "choice" || f.kind === "yesno") {
      var opts = f.kind === "yesno" ? ["Yes", "No"] : f.choices, seg = el("span", "bw-seg");
      seg.setAttribute("role", "group"); seg.setAttribute("aria-label", f.label);
      opts.forEach(function (o) {
        var b = el("button", "bw-o", o); b.type = "button"; b.setAttribute("aria-pressed", String(val === o));
        b.onclick = function () {
          var on = b.getAttribute("aria-pressed") !== "true";
          seg.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", "false"); });
          b.setAttribute("aria-pressed", String(on)); change(f.key, on ? o : "");
        };
        seg.append(b);
      });
      inputs[f.key] = { seg: seg, get value() { var p = seg.querySelector("[aria-pressed=true]"); return p ? p.textContent : ""; } };
      return seg;
    }
    var inp = el(f.key === "notes" ? "textarea" : "input");  // notes wrap and grow as you type (owner, 2026-12-16)
    if (f.key === "notes") { inp.rows = 2; var grow = function () { inp.style.height = "auto"; inp.style.height = inp.scrollHeight + 2 + "px"; };
      inp.addEventListener("input", grow); requestAnimationFrame(grow); } else
    inp.type = f.kind === "date" ? "date" : f.kind === "time" ? "time" : "text";
    if (f.kind === "num") { inp.inputMode = "decimal"; inp.autocomplete = "off"; }
    var coord = !!f.pos;  // a stage position, in mm: always shown as xxx.xxx (owner, 2026-12-12); cview marks are not
    inp.value = coord ? pos(val) : val || ""; inp.name = f.key; inp.setAttribute("aria-label", f.label);
    inp.addEventListener("input", function () { change(f.key, inp.value); });
    if (f.eg) { inp.placeholder = f.eg; inp.classList.add("eg"); }  // an example of what goes here
    if (coord) inp.addEventListener("blur", function () { var v = pos(inp.value); if (v !== inp.value) { inp.value = v; change(f.key, v); } });
    inputs[f.key] = inp;
    if (f.kind === "time") {  // a Now button beside each time (owner, 2026-12-16)
      var tw = el("span", "bw-tw"), now = el("button", "bw-now", "Now"); now.type = "button";
      now.setAttribute("aria-label", f.label + ": now");
      now.onclick = function () { var d = new Date(); inp.value = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2); change(f.key, inp.value); };
      tw.append(inp, now); return tw;
    }
    return inp;
  }
  // Holder and Quadrant as one pick from the tool's holder list (owner, 2026-12-16); both are still kept as before
  function holderPick(w) {
    var wrap = el("label", "bw-f bw-holder"), sel = el("select", "bw-sel"), H = S.holders || [];
    var h0 = w.fields.holder || "", q0 = w.fields.quadrant || "", hit = -1;
    sel.append(new Option("—", ""));
    var groups = {};
    H.forEach(function (r, i) {
      var g = r[2] === '3"' ? '3" chip holders' : "Wafer, mask and stage";
      if (!groups[g]) { groups[g] = el("optgroup"); groups[g].label = g; }
      groups[g].append(new Option(r[0] + " · " + r[1], String(i)));
      if (r[3] === h0 && r[4] === q0) hit = i;
    });
    sel.append(groups['3" chip holders'], groups["Wafer, mask and stage"]);
    if (hit < 0 && (h0 || q0)) sel.append(new Option([h0, q0].filter(Boolean).join(" ") + " (as typed)", "x"));
    sel.value = hit >= 0 ? String(hit) : (h0 || q0) ? "x" : "";
    sel.addEventListener("change", function () {
      if (sel.value === "x") return;
      var r = H[+sel.value] || [0, "", "", "", ""]; change("holder", r[3]); change("quadrant", r[4]);
    });
    wrap.append(el("span", "bw-l", "Holder"), sel);
    return wrap;
  }
  function field(f, val) {
    var wrap = el(f.kind === "choice" || f.kind === "yesno" ? "div" : "label", "bw-f bw-" + f.kind);
    wrap.style.gridColumn = "span " + (SPAN[f.key] || 1);
    wrap.append(el("span", "bw-l", f.label + (f.unit ? " (" + f.unit + ")" : "")), control(f, val));
    return wrap;
  }
  function outCell(key) { var o = el("output", "bw-v", "—"); outs[key] = o; return o; }

  function draw(w) {
    cur = w; inputs = {}; outs = {}; steps.textContent = "";
    head.textContent = (w.fields.pattern || "New write") + " · " + (w.fields.date || w.day || "");
    from.hidden = !w.copied_label; from.textContent = w.copied_label ? "Copied from " + w.copied_label : "";
    S.steps.forEach(function (s, i) {
      var d = el("details", "bw-step"), sum = el("summary"), byKey = {}; d.dataset.step = s.key;
      sum.append(el("span", "bw-n", String(i + 1)), el("span", "bw-t", s.title), el("span", "bw-c"));
      d.append(sum);
      s.fields.forEach(function (f) { byKey[f.key] = f; });
      var into = d;  // where the next fields go: the step, or one of its parts
      function part(title, about) {  // a labelled box inside a step (owner, 2026-12-12: unaligned vs aligned write)
        var b = el("section", "bw-part"), h = el("h3", "bw-pt", title); h.append(el("span", "bw-pa", about)); b.append(h); d.append(b); into = b;
      }
      function put(keys) {
        var g = el("div", "bw-grid");
        keys.forEach(function (k) { if (k === "quadrant") return; g.append(k === "holder" ? holderPick(w) : field(byKey[k], w.fields[k])); });
        into.append(g); return g;
      }
      // one line per point: its name, then x and y; a computed line shows the sums in the same columns
      function pts(title, rows, extra) {
        var t = el("div", "bw-pts"), y = el("span", "bw-ph" + (extra ? " bw-phx" : ""), "y");
        if (extra) y.append(extra);  // a control on this line sits at its right end
        t.append(el("span", "bw-ph", title), el("span", "bw-ph", "x"), y);
        rows.forEach(function (r) {
          t.append(el("span", "bw-pl" + (r.length === 2 ? " res" : ""), r[0]));
          if (r.length === 3) t.append(control(byKey[r[1]], w.fields[r[1]]), control(byKey[r[2]], w.fields[r[2]]));
          else t.append(outCell(r[1] + "_x"), outCell(r[1] + "_y"));
        });
        into.append(t);
      }
      function marks(prefix) { return MARKS.map(function (m) { var k = prefix + m.toLowerCase(); return [m + " mark", k + "_x", k + "_y"]; }); }
      if (s.key === "optical") {
        part("Unaligned write", "chip corners → center, size");
        pts("Chip", [["TL", "tl_x", "tl_y"], ["BR", "br_x", "br_y"], ["Center", "center"], ["Width", "width"]]);
        part("Aligned write", "chip corner + marks");
        put(["corner"]);
        pts("Optical", [["Corner", "corner_x", "corner_y"]].concat(marks("m")));
        into = d; put(["pumping", "transferred"]);  // the chip goes in now (owner, 2026-12-12)
      } else if (s.key === "pattern") {
        // the pattern's settings, laid out like the owner's own notes (2026-12-12)
        var top = put(["config", "file"]); top.lastChild.style.gridColumn = "1 / -1";
        // the marks and the global marker belong to the aligned write (owner, 2026-12-12)
        part("Aligned write", "marks in pattern file (µm)");
        put(["cvtl", "cvtr", "cvbl", "cvbr"]);  // laid out as on the chip: TL | TR over BL | BR (owner, 2026-12-12)
        put(["mark_type"]).firstChild.style.gridColumn = "1 / -1";  // a long name: the full row
        into = d;
        put(["current_pa", "bss_nm", "dose", "dac_mhz"]);
        var cj = put(["cjob"]); cj.firstChild.style.gridColumn = "1 / -1";
        d.append(el("p", "bw-sub", "Job"));
        put(["chip_size", "layout"]);
      } else if (s.key === "sem") {
        part("Aligned write", "corner in SEM → marks");  // everything from here on (owner, 2026-12-12)
        pts("SEM", [["Corner", "corner_sem_x", "corner_sem_y"], ["Δ", "delta"]]);
        pts("Go to", MARKS.map(function (m) { return [m + " mark", "a" + m.toLowerCase()]; }), el("span", "bw-src", "from corner Δ"));
        recalBtn = el("button", "bw-recal", "Recalibrate"); recalBtn.type = "button";
        recalBtn.setAttribute("aria-pressed", String(recal));
        recalBtn.title = "Yellow hints: from the marks found (on) or from the corner (off)";
        recalBtn.onclick = function () { recal = !recal; recalBtn.setAttribute("aria-pressed", String(recal)); sums(); };
        pts("Found", marks("s"), recalBtn);
      } else if (s.key === "write") {
        var g = put(["start", "end"]), dur = el("div", "bw-f");
        dur.append(el("span", "bw-l", "Duration"), outCell("duration")); g.append(dur); put(["notes"]);
      } else {
        // the rarely set ones fold into Advanced at the end of Setup, closed (owner, 2026-12-12)
        var ADV = ["tilt", "grid_nm", "mainfield_nm", "subfield_nm", "fill"];
        put(s.fields.map(function (f) { return f.key; }).filter(function (k) { return ADV.indexOf(k) < 0; }));
        if (s.key === "setup") {
          var adv = el("details", "bw-adv"), as = el("summary", "", "Advanced");
          var have = ADV.filter(function (k) { return w.fields[k]; }).length;
          as.append(el("span", "bw-c", have ? have + " of " + ADV.length : ""));
          adv.append(as); d.append(adv); into = adv; put(ADV); into = d;
        }
      }
      steps.append(d);
    });
    sums();
    // every step open (owner, 2026-12-12); a tap on a step's title folds it
    Array.prototype.forEach.call(steps.children, function (d) { d.open = true; });
    var want = new URLSearchParams(location.search).get("step"), at = want && steps.querySelector('[data-step="' + want + '"]');
    if (at) at.scrollIntoView();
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
      });
      // Recalibrate (owner, 2026-12-12): once a mark is found in the SEM, the others are expected at their optical
      // position plus that mark's offset (found - optical); with several found, their mean. Otherwise from the corner.
      var offs = MARKS.map(function (m) { var k = m.toLowerCase(), f = n(val("s" + k + "_" + a)), o = n(val("m" + k + "_" + a));
        return f != null && o != null ? f - o : null; }).filter(function (x) { return x != null; });
      c["recal_" + a] = recal && offs.length ? offs.reduce(function (x, y) { return x + y; }, 0) / offs.length : null;
      MARKS.forEach(function (m) {
        var k = m.toLowerCase(), o = n(val("m" + k + "_" + a)), inp = inputs["s" + k + "_" + a], r = c["recal_" + a];
        var est = r != null && o != null ? o + r : c["a" + k + "_" + a];
        if (inp) inp.placeholder = est != null ? "≈ " + r3(est) : "";
      });
    });
    if (recalBtn) {  // say what the hints are based on
      var found = MARKS.filter(function (m) { var k = m.toLowerCase(); return n(val("s" + k + "_x")) != null && n(val("m" + k + "_x")) != null; });
      recalBtn.textContent = recal && found.length ? "≈ from " + found.join(", ") : "≈ from corner";
    }
    Object.keys(outs).forEach(function (k) {
      outs[k].textContent = k === "duration" ? mins(val("start"), val("end")) : c[k] == null ? "—" : r3(c[k]);
    });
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
      list.hidden = true; bar.hidden = true; crumb.hidden = true; title.hidden = true; edit.hidden = false; say("");
      if (push) history.pushState({ id: id }, "", "beamwrite.html?id=" + id);
      draw(w); window.scrollTo(0, 0);
    }).catch(function (e) { say("That write did not open: " + e.message, true); showList(); });
  }
  function create(from) {  // from: a write's id to copy, or nothing for a blank one
    post(api, from ? { copy_from: from } : {}).then(function (w) {
      history.pushState({ id: w.id }, "", "beamwrite.html?id=" + w.id);
      list.hidden = true; bar.hidden = true; crumb.hidden = true; title.hidden = true; edit.hidden = false; draw(w); say(from ? "Copied the setup into a new write, dated today." : "");
    }).catch(function (e) { say("Not made: " + e.message, true); });
  }
  document.getElementById("bw-new").onclick = function () { create(); };
  document.getElementById("bw-dup").onclick = function () { if (cur) create(cur.id); };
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
