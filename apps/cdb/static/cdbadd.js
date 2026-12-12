/* The "+" that adds a fab entry to cdb from a Lab page.
   The owner fills the form; their Save is the action. Code puts cdb's own template values in the boxes, so no
   model touches it, and the form posts exactly the fields it showed. One submission key per opening, so a
   double tap makes one entry. */
(function () {
  "use strict";
  var root = document.body.dataset.root || "";
  var btn = document.getElementById("ch-add"), dlg = document.getElementById("ch-form");
  if (!btn || !dlg) return;
  var node = document.getElementById("ch-node"), kind = document.getElementById("ch-kind"),
      tpl = document.getElementById("ch-tpl"), type = document.getElementById("ch-type"),
      date = document.getElementById("ch-date"), rows = document.getElementById("ch-fields"),
      notes = document.getElementById("ch-notes"), planned = document.getElementById("ch-planned"),
      say = document.getElementById("ch-say"), save = document.getElementById("ch-save");
  var templates = [], key = "";

  function newKey() {
    var a = new Uint8Array(16);
    (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : a.forEach(function (_, i) { a[i] = Math.random() * 256; });
    return Array.prototype.map.call(a, function (b) { return ("0" + (b & 255).toString(16)).slice(-2); }).join("");
  }

  function field(name, value) {
    var row = document.createElement("div");
    row.className = "ch-fr";
    var n = document.createElement("input"), v = document.createElement("input"), x = document.createElement("button");
    n.placeholder = "field"; n.className = "k"; n.value = name || "";
    v.placeholder = "value"; v.className = "v"; v.value = value == null ? "" : String(value);
    x.type = "button"; x.className = "rm"; x.textContent = "×"; x.setAttribute("aria-label", "Remove this field");
    x.addEventListener("click", function () { row.remove(); });
    row.appendChild(n); row.appendChild(v); row.appendChild(x);
    rows.appendChild(row);
    return row;
  }

  function note(text, bad) {
    say.textContent = text || "";
    say.classList.toggle("bad", !!bad);
  }

  function fillFrom(t) {
    rows.textContent = "";
    if (!t) { field("", ""); return; }
    type.value = t.type || "";
    kind.value = t.kind === "char" ? "char" : "edge";
    var f = t.fields || {}, any = false;
    Object.keys(f).forEach(function (k) { field(k, f[k]); any = true; });
    if (!any) field("", "");
    note(t.notes ? "From “" + t.name + "”. Its notes: " + t.notes.slice(0, 120) : "From “" + t.name + "”. Edit anything.");
  }

  function loadTemplates() {
    fetch(root + "api/cdb/templates").then(function (r) { return r.ok ? r.json() : { templates: [] }; })
      .then(function (j) {
        templates = j.templates || [];
        templates.forEach(function (t, i) {
          var o = document.createElement("option");
          o.value = String(i);
          o.textContent = t.name + (t.uses ? " · used " + t.uses + "×" : "");
          tpl.appendChild(o);
        });
        if (!templates.length) tpl.options[0].textContent = "Blank (cdb has no templates yet)";
      })
      .catch(function () { tpl.options[0].textContent = "Blank (could not reach cdb)"; });
  }

  btn.addEventListener("click", function () {
    key = newKey();
    note("");
    save.disabled = false;
    if (!rows.children.length) field("", "");
    if (!tpl.dataset.loaded) { tpl.dataset.loaded = "1"; loadTemplates(); }
    if (btn.dataset.node && node.value !== btn.dataset.node) node.value = btn.dataset.node;
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
  });
  function shut() { if (dlg.open) dlg.close(); }
  document.getElementById("ch-x").addEventListener("click", shut);
  document.getElementById("ch-cancel").addEventListener("click", shut);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) shut(); });
  document.getElementById("ch-more").addEventListener("click", function () { field("", ""); });
  tpl.addEventListener("change", function () {
    fillFrom(tpl.value === "" ? null : templates[Number(tpl.value)]);
  });

  save.addEventListener("click", function () {
    if (!node.value) return note("Pick a chip.", true);
    if (!/^[a-z][a-z0-9_]*$/.test(type.value || "")) return note("Type is lowercase words joined by _, like resist_spin.", true);
    var fields = {}, bad = "";
    Array.prototype.forEach.call(rows.querySelectorAll(".ch-fr"), function (r) {
      var k = r.querySelector(".k").value.trim(), v = r.querySelector(".v").value.trim();
      if (!k && !v) return;
      if (!k) { bad = "A value with no field name."; return; }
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
        template: tpl.value === "" ? "" : (templates[Number(tpl.value)] || {}).id || "",
        planned: !!planned.checked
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
