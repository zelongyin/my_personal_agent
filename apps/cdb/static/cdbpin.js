/* Pin a fab run to the top of the Chips page (owner, 2026-12-12).
   The pin sits inside the row's own box and changes nothing about its size: it is laid over the top-right
   corner, which the row already leaves clear. Pinned rows move to a group above everything else.
   Where the pins live: the record, through /api/cdb/pins, so the phone and the laptop agree. The page
   reorders itself on load, so nothing waits for the hourly rebuild. */
(function () {
  "use strict";
  var root = document.body.dataset.root || "";
  if (!document.querySelector(".ch-row")) return;
  if (!document.querySelector("link[data-cdbpin]")) {
    var sheet = document.createElement("link");
    sheet.rel = "stylesheet";
    sheet.href = root + "cdbpin.css";
    sheet.setAttribute("data-cdbpin", "1");
    document.head.appendChild(sheet);
  }

  var pins = [];

  function idOf(row) {
    var m = (row.getAttribute("href") || "").match(/chip-(n-[0-9a-z]+)\.html/);
    return m ? m[1] : "";
  }

  function button(row) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "ch-pin";
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
      '<path d="M9 3h6l-1 6 3 3v2H7v-2l3-3z"/><path d="M12 14v7"/></svg>';
    b.addEventListener("click", function (e) {
      e.preventDefault();                       // the row is a link; the pin is not part of following it
      e.stopPropagation();
      toggle(row, b);
    });
    return b;
  }

  function mark(row, on) {
    var b = row.querySelector(".ch-pin");
    if (!b) return;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", on ? "true" : "false");
    b.setAttribute("aria-label", on ? "Unpin this run" : "Pin this run to the top");
    b.title = b.getAttribute("aria-label");
  }

  /* Pinned rows are moved, not copied, so a run never shows twice. */
  function lay() {
    document.querySelectorAll(".ch-proj:not([hidden])").forEach(function (proj) {
      var box = proj.querySelector(".ch-pinned");
      if (!box) {
        box = document.createElement("ol");
        box.className = "ch-list ch-pinned";
        var head = document.createElement("h2");
        head.className = "ch-h ch-pinned-h";
        head.textContent = "Pinned";
        proj.insertBefore(head, proj.firstChild);
        proj.insertBefore(box, head.nextSibling);
      }
      pins.slice().reverse().forEach(function (id) {
        var row = proj.querySelector('.ch-row[href$="chip-' + id + '.html"]');
        if (row && row.parentNode !== box) box.insertBefore(row.closest("li"), box.firstChild);
      });
      Array.prototype.slice.call(box.children).forEach(function (li) {   // one that was just unpinned
        var row = li.querySelector(".ch-row");
        if (row && pins.indexOf(idOf(row)) < 0) {
          var home = proj.querySelector(".ch-list:not(.ch-pinned)");
          if (home) home.insertBefore(li, home.firstChild);
        }
      });
      var any = box.children.length > 0;
      box.hidden = !any;
      proj.querySelector(".ch-pinned-h").hidden = !any;
    });
    document.querySelectorAll(".ch-row").forEach(function (row) { mark(row, pins.indexOf(idOf(row)) >= 0); });
  }

  function toggle(row, b) {
    var id = idOf(row);
    if (!id) return;
    var on = pins.indexOf(id) < 0;
    b.disabled = true;
    fetch(root + "api/cdb/pins/" + id, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ on: on })
    }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        b.disabled = false;
        if (!j) return;
        pins = j.pins || [];
        lay();
      })
      .catch(function () { b.disabled = false; });
  }

  document.querySelectorAll(".ch-row").forEach(function (row) { row.appendChild(button(row)); });
  fetch(root + "api/cdb/pins").then(function (r) { return r.ok ? r.json() : { pins: [] }; })
    .then(function (j) { pins = j.pins || []; lay(); })
    .catch(function () { lay(); });
})();
