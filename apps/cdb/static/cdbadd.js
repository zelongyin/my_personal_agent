/* The "+" that adds a fab entry to cdb from a Lab page.
   The owner fills the form; their Save is the action. Code puts cdb's own template values in the boxes, so no
   model touches it, and the form posts exactly the fields it showed. One submission key per opening, so a
   double tap makes one entry. */
(function () {
  "use strict";
  var root = document.body.dataset.root || "";
  var me = document.currentScript || document.querySelector('script[src$="cdbadd.js"]');
  var here = { id: (me && me.dataset.node) || "", name: (me && me.dataset.name) || "" };

  /* The button and the form are built here rather than rendered into a page, so any Lab page can offer the
     "+" by loading this one file (owner, 2026-12-11: "can you make '+' available in overview too?"). The
     form needs script to work at all, so there is nothing to lose by not rendering it server-side. */
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  /* A 🎤 beside a box, driven by the owl's own recogniser (apps/briefing listen.js), which already handles
     this phone's quirks and runs the house's second pass over what it heard. We only mark the boxes; it
     hides the button where the browser cannot listen (owner, 2026-12-12). */
  var mics = 0;
  function withMic(control, id) {
    control.id = id;
    var row = el("div", "ch-vr");
    var b = el("button", "mic");
    b.type = "button";
    b.hidden = true;
    b.dataset.listenFor = id;
    b.setAttribute("aria-label", "Speak this");
    b.setAttribute("aria-pressed", "false");
    b.title = "Speak";
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/>' +
      '<path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/></svg>';
    row.appendChild(control);
    row.appendChild(b);
    mics++;
    return row;
  }
  function listenUp() {
    if (window.paListen && window.paListen.scan) window.paListen.scan();
  }

  function label(text, control) {
    var l = el("label", "ch-fl");
    l.appendChild(document.createTextNode(text));
    l.appendChild(control);
    return l;
  }
  function sel(id, options) {
    var s = el("select");
    s.id = id;
    (options || []).forEach(function (o) {
      var x = el("option", null, o[1]);
      x.value = o[0];
      s.appendChild(x);
    });
    return s;
  }

  if (!document.querySelector('link[data-cdbadd]')) {     // the widget brings its own styles
    var css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = root + "cdbadd.css";
    css.setAttribute("data-cdbadd", "1");
    document.head.appendChild(css);
  }

  var btn = el("button", "ch-add");
  btn.type = "button";
  btn.setAttribute("aria-haspopup", "dialog");
  btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>';
  btn.appendChild(el("span", "vh", "Add a fab entry"));

  var dlg = el("dialog", "ch-dlg");
  dlg.setAttribute("aria-label", "Add a fab entry");
  var form = el("form");
  form.method = "dialog";
  var top = el("div", "ch-dlg-top");
  top.appendChild(el("b", null, "Add an entry"));
  var xBtn = el("button", null, "\u00d7");
  xBtn.type = "button";
  xBtn.setAttribute("aria-label", "Close");
  top.appendChild(xBtn);
  form.appendChild(top);

  var node = sel("ch-node", []);
  node.required = true;
  var kind = sel("ch-kind", [["edge", "A process step"], ["char", "A measurement"]]);
  var type = sel("ch-type", [["", "Loading cdb's list\u2026"]]);
  type.required = true;
  var tpl = sel("ch-tpl", [["", "Blank"]]);
  var date = el("input");
  date.type = "date";
  var rows = el("div", "ch-fields");
  var cat = el("datalist");
  cat.id = "ch-cat";
  var more = el("button", "ch-more", "+ another field");
  more.type = "button";
  more.hidden = true;
  var notes = el("textarea");
  notes.rows = 2;
  var plannedBox = el("input");
  plannedBox.type = "checkbox";
  var planned = el("label", "ch-ck");
  planned.appendChild(plannedBox);
  planned.appendChild(document.createTextNode(" Planned, not done yet"));
  var say = el("p", "ch-say");
  say.setAttribute("role", "status");
  var go = el("div", "ch-dlg-go");
  var cancel = el("button", null, "Cancel");
  cancel.type = "button";
  var save = el("button", "go", "Save to cdb");
  save.type = "button";
  go.appendChild(cancel);
  go.appendChild(save);

  [label("Chip", node), label("What", kind), label("Operation", type), label("Start from a past one", tpl),
   label("Date", date), rows, cat, more, label("Notes", withMic(notes, "ch-notes")), planned, say, go,
   el("p", "ch-fine", "Saved entries wait in cdb's own review queue until you approve them there.")]
    .forEach(function (x) { form.appendChild(x); });
  dlg.appendChild(form);
  document.body.appendChild(btn);
  document.body.appendChild(dlg);

  var vocab = {}, starts = [], key = "", nodesLoaded = false, fieldSeq = 0;

  function newKey() {
    var a = new Uint8Array(16);
    (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : a.forEach(function (_, i) { a[i] = Math.random() * 256; });
    return Array.prototype.map.call(a, function (b) { return ("0" + (b & 255).toString(16)).slice(-2); }).join("");
  }

  function field(name, value, fixed) {
    var row = document.createElement("div");
    row.className = "ch-fr" + (fixed ? " fixed" : "");
    var n, v = document.createElement("input"), x = document.createElement("button");
    if (fixed) {                                   // a field cdb's own type declares: its name is not ours to change
      n = document.createElement("span");
      n.className = "k name";
      n.textContent = name;
    } else {
      n = document.createElement("input");
      n.className = "k";
      n.placeholder = "field";
      n.value = name || "";
    }
    v.placeholder = "value"; v.className = "v"; v.value = value == null ? "" : String(value);
    if (name === "location" || name === "tool") v.setAttribute("list", "ch-cat");
    row.appendChild(n);
    row.appendChild(withMic(v, "ch-v" + (++fieldSeq)));
    if (!fixed) {
      x.type = "button"; x.className = "rm"; x.textContent = "\u00d7";
      x.setAttribute("aria-label", "Remove this field");
      x.addEventListener("click", function () { row.remove(); });
      row.appendChild(x);
    }
    rows.appendChild(row);
    return row;
  }

  function fieldName(row) {
    var k = row.querySelector(".k");
    return (k.tagName === "SPAN" ? k.textContent : k.value).trim();
  }

  function note(text, bad) {
    say.textContent = text || "";
    say.classList.toggle("bad", !!bad);
  }

  function typeInfo(name) {
    var list = (vocab.types || {})[kind.value] || [];
    for (var i = 0; i < list.length; i++) if (list[i].type === name) return list[i];
    return null;
  }

  /* The rows for a type: one per field cdb says that type has, in cdb's order, values kept where they fit. */
  function layFields(values) {
    var info = typeInfo(type.value), had = values || {};
    rows.textContent = "";
    (info ? info.fields : []).forEach(function (f) { field(f, had[f], true); });
    Object.keys(had).forEach(function (k) {         // anything the example carried that this type does not declare
      if (!info || info.fields.indexOf(k) < 0) field(k, had[k], false);
    });
    more.hidden = !(info && info.open);
    if (info && info.open && !rows.children.length) field("", "");
    listenUp();
  }

  function fillType() {
    var list = (vocab.types || {})[kind.value] || [];
    type.textContent = "";
    var blank = document.createElement("option");
    blank.value = "";
    blank.textContent = list.length ? "Choose one" : "cdb listed none";
    type.appendChild(blank);
    list.forEach(function (t) {
      var o = document.createElement("option");
      o.value = t.type;
      o.textContent = t.type.replace(/_/g, " ");
      type.appendChild(o);
    });
    layFields(null);
  }

  /* Start from: cdb's saved templates first, then real steps it recorded lately. */
  function fillStarts() {
    tpl.textContent = "";
    starts = [];
    var blank = document.createElement("option");
    blank.value = ""; blank.textContent = "Blank";
    tpl.appendChild(blank);
    function group(label, list, what) {
      var matching = list.filter(function (t) { return (t.kind || "edge") === kind.value && (!type.value || t.type === type.value); });
      if (!matching.length) return;
      var g = document.createElement("optgroup");
      g.label = label;
      matching.slice(0, 40).forEach(function (t) {
        var o = document.createElement("option");
        o.value = String(starts.length);
        o.textContent = what === "tpl" ? t.name + (t.uses ? " \u00b7 used " + t.uses + "\u00d7" : "")
                                       : t.type.replace(/_/g, " ") + (t.date ? " \u00b7 " + t.date : "");
        starts.push({ what: what, t: t });
        g.appendChild(o);
      });
      tpl.appendChild(g);
    }
    group("cdb templates", vocab.templates || [], "tpl");
    group("Steps done lately", vocab.recent || [], "past");
    if (starts.length === 0) blank.textContent = type.value ? "Blank (cdb has no example of this one)" : "Blank";
  }

  function fillFrom(pick) {
    if (!pick) { layFields(null); return note(""); }
    var t = pick.t;
    if (t.type && t.type !== type.value) { type.value = t.type; }
    layFields(t.fields || {});
    note(pick.what === "tpl"
      ? "From the template \u201c" + t.name + "\u201d." + (t.notes ? " Its notes: " + t.notes.slice(0, 110) : "")
      : "Copied from a step on " + (t.date || "an earlier day") + ". Check every value.");
  }

  function loadVocab() {
    fetch(root + "api/cdb/form").then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j) throw new Error("no");
        vocab = j;
        (j.catalog || []).forEach(function (n) {
          var o = document.createElement("option");
          o.value = n;
          cat.appendChild(o);
        });
        if (!nodesLoaded) {
          nodesLoaded = true;
          node.textContent = "";
          (j.nodes || []).forEach(function (n) {
            var o = document.createElement("option");
            o.value = n.id;
            o.textContent = n.name;
            o.dataset.name = n.name;
            if (n.id === here.id) o.selected = true;
            node.appendChild(o);
          });
          if (!node.options.length) note("cdb listed no chips.", true);
        }
        fillType();
        fillStarts();
      })
      .catch(function () {
        type.textContent = "";
        var o = document.createElement("option");
        o.value = ""; o.textContent = "Could not reach cdb";
        type.appendChild(o);
        note("cdb did not answer, so there is no list to choose from.", true);
      });
  }

  btn.addEventListener("click", function () {
    key = newKey();
    note("");
    save.disabled = false;
    if (!date.value) {                              // today, in the owner's own day, not UTC
      var n = new Date();
      date.value = n.getFullYear() + "-" + ("0" + (n.getMonth() + 1)).slice(-2) + "-" + ("0" + n.getDate()).slice(-2);
    }
    if (!tpl.dataset.loaded) { tpl.dataset.loaded = "1"; loadVocab(); }
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
    listenUp();
  });
  function shut() { if (dlg.open) dlg.close(); }
  xBtn.addEventListener("click", shut);
  cancel.addEventListener("click", shut);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) shut(); });
  more.addEventListener("click", function () { field("", ""); listenUp(); });
  tpl.addEventListener("change", function () { fillFrom(tpl.value === "" ? null : starts[Number(tpl.value)]); });
  kind.addEventListener("change", function () { fillType(); fillStarts(); });
  type.addEventListener("change", function () { layFields(null); fillStarts(); });

  save.addEventListener("click", function () {
    if (!node.value) return note("Pick a chip.", true);
    if (!type.value) return note("Choose an operation.", true);
    var fields = {}, bad = "";
    Array.prototype.forEach.call(rows.querySelectorAll(".ch-fr"), function (r) {
      var k = fieldName(r), v = r.querySelector(".v").value.trim();
      if (!k && !v) return;
      if (!k) { bad = "A value with no field name."; return; }
      if (!v) return;                     // a field left empty is left out: cdb refuses "" for one it picks
      fields[k] = v;
    });
    if (bad) return note(bad, true);
    save.disabled = true;
    note("Saving to cdb…");
    var opt = node.selectedOptions[0];
    fetch(root + "api/cdb/entry", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        key: key, kind: kind.value, node: node.value, node_name: (opt && opt.dataset.name) || "",
        type: type.value, date: date.value || "", fields: fields, notes: notes.value || "",
        template: (function (p) { return p && p.what === "tpl" ? p.t.id || "" : ""; })(tpl.value === "" ? null : starts[Number(tpl.value)]),
        planned: !!plannedBox.checked
      })
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, j: j }; });
    }).then(function (o) {
      if (!o.ok) { note((o.j && o.j.detail) || "cdb refused it.", true); save.disabled = false; return; }
      var w = (o.j.warnings || []).join(" ");
      note("Saved. It waits in cdb's review queue." + (w ? " cdb said: " + w : ""));
      setTimeout(function () { shut(); location.reload(); }, 1600);
    }).catch(function () { note("The house did not answer.", true); save.disabled = false; });
  });
})();
