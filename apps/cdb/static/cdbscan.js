/* Find a chip from its QR sticker, on the CDB page.
   Two ways in, because one is not enough: the camera, where the browser can read a code itself
   (BarcodeDetector: Chrome and Android today, not Safari), and a box to type or paste into, which works
   everywhere. An iPhone's own Camera app reads the sticker and opens cdb's link; paste that link here and
   this lands on the chip's page in the house instead. */
(function () {
  "use strict";
  var root = document.body.dataset.root || "";
  var bar = document.querySelector(".ch-bar");
  if (!bar) return;
  if (!document.querySelector('link[data-cdbscan]')) {       // the control brings its own styles
    var sheet = document.createElement("link");
    sheet.rel = "stylesheet";
    sheet.href = root + "cdbscan.css";
    sheet.setAttribute("data-cdbscan", "1");
    document.head.appendChild(sheet);
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* Read cdb now. The timer sleeps 23:00 to 07:00, so a step recorded in the evening was not on the page
     until morning, which is how the owner's SEM note looked lost (2026-12-12). */
  var now = el("button", "ch-scan ch-now");
  now.type = "button";
  now.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>';
  now.appendChild(el("span", "vh", "Read cdb now"));
  now.title = "Read cdb now";
  bar.appendChild(now);
  now.addEventListener("click", function () {
    now.disabled = true;
    now.classList.add("spin");
    var msg = document.getElementById("ch-st");
    function tell(t) { if (msg) { msg.textContent = t; msg.hidden = !t; } }
    tell("Reading cdb\u2026 this takes a minute.");
    fetch(root + "api/cdb/read", { method: "POST" }).then(function (r) {
      if (!r.ok) throw new Error("no");
      var tries = 0;
      (function poll() {
        setTimeout(function () {
          fetch(root + "api/cdb/projects").then(function (x) { return x.json(); }).then(function (j) {
            if (j.state === "running" && ++tries < 60) return poll();
            if (j.error) { tell("The read failed: " + j.error); now.disabled = false; now.classList.remove("spin"); return; }
            location.reload();
          }).catch(function () { if (++tries < 60) poll(); });
        }, 3000);
      })();
    }).catch(function () {
      tell("Could not start a read.");
      now.disabled = false;
      now.classList.remove("spin");
    });
  });

  var open = el("button", "ch-scan");
  open.type = "button";
  open.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M4 9V5h4M20 9V5h-4M4 15v4h4M20 15v4h-4"/><path d="M8 8h3v3H8zM13 13h3v3h-3z"/></svg>';
  open.appendChild(el("span", "vh", "Find a chip by its QR sticker"));
  open.title = "Find a chip by its QR sticker";
  bar.appendChild(open);

  var dlg = el("dialog", "ch-dlg ch-scan-dlg");
  dlg.setAttribute("aria-label", "Find a chip by its sticker");
  var wrap = el("div", "ch-dlg-in");
  var top = el("div", "ch-dlg-top");
  top.appendChild(el("b", null, "Scan a sticker"));
  var x = el("button", null, "×");
  x.type = "button";
  x.setAttribute("aria-label", "Close");
  top.appendChild(x);
  wrap.appendChild(top);

  var video = el("video", "ch-cam");
  video.setAttribute("playsinline", "");
  video.muted = true;
  video.hidden = true;
  wrap.appendChild(video);

  var cam = el("button", "ch-more", "Use the camera");
  cam.type = "button";
  var lbl = el("label", "ch-fl");
  lbl.appendChild(document.createTextNode("Or the number on the sticker"));
  var box = el("input");
  box.id = "ch-code";
  box.placeholder = "098146, or the scanned link";
  box.setAttribute("enterkeyhint", "go");
  var vr = el("div", "ch-vr");
  var mic = el("button", "mic");
  mic.type = "button";
  mic.hidden = true;
  mic.dataset.listenFor = "ch-code";          // the owl's recogniser fills it in (apps/briefing listen.js)
  mic.setAttribute("aria-label", "Speak the number");
  mic.title = "Speak";
  mic.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/>' +
    '<path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/></svg>';
  vr.appendChild(box);
  vr.appendChild(mic);
  lbl.appendChild(vr);
  var say = el("p", "ch-say");
  say.setAttribute("role", "status");
  var hits = el("div", "ch-hits");
  var go = el("div", "ch-dlg-go");
  var find = el("button", "go", "Find it");
  find.type = "button";
  go.appendChild(find);
  [cam, lbl, say, hits, go].forEach(function (n) { wrap.appendChild(n); });
  dlg.appendChild(wrap);
  document.body.appendChild(dlg);

  var stream = null, timer = 0;
  function stopCam() {
    if (timer) { clearInterval(timer); timer = 0; }
    if (stream) { stream.getTracks().forEach(function (t) { t.stop(); }); stream = null; }
    video.hidden = true;
  }
  function note(t, bad) { say.textContent = t || ""; say.classList.toggle("bad", !!bad); }
  function shut() { stopCam(); if (dlg.open) dlg.close(); }

  open.addEventListener("click", function () {
    note("");
    hits.textContent = "";
    box.value = "";
    cam.hidden = !(window.BarcodeDetector && navigator.mediaDevices);
    if (cam.hidden) note("This browser cannot read a code from the camera. Scan with your phone's camera app and paste the link, or type the number.");
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
    if (window.paListen && window.paListen.scan) window.paListen.scan();
    box.focus();
  });
  x.addEventListener("click", shut);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) shut(); });
  dlg.addEventListener("close", stopCam);

  cam.addEventListener("click", function () {
    note("Point it at the sticker…");
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(function (s) {
      stream = s;
      video.srcObject = s;
      video.hidden = false;
      video.play();
      var det = new window.BarcodeDetector({ formats: ["qr_code"] });
      timer = setInterval(function () {
        det.detect(video).then(function (found) {
          if (found && found.length) { stopCam(); lookup(found[0].rawValue); }
        }).catch(function () { /* a frame it could not read */ });
      }, 400);
    }).catch(function () { note("The camera could not be opened.", true); });
  });

  function lookup(raw) {
    hits.textContent = "";
    note("Looking it up…");
    fetch(root + "api/cdb/sticker?code=" + encodeURIComponent(raw))
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (o) {
        if (!o.ok) return note((o.j && o.j.detail) || "cdb could not find it.", true);
        var j = o.j;
        if (!j.nodes.length) {
          note("Sticker " + j.display + " is not on anything in cdb yet.", true);
          var a = el("a", "ch-hit", "Put it on a chip in cdb ↗");
          a.href = j.cdb;
          a.target = "_blank";
          a.rel = "noopener";
          hits.appendChild(a);
          return;
        }
        if (j.nodes.length === 1 && j.nodes[0].page) { location.href = root + j.nodes[0].page; return; }
        note("Sticker " + j.display + " is on " + j.nodes.length + ":");
        j.nodes.forEach(function (n) {
          var a = el("a", "ch-hit", n.name + (n.page ? "" : "  (not in a project we read)"));
          a.href = n.page ? root + n.page : j.cdb;
          if (!n.page) { a.target = "_blank"; a.rel = "noopener"; }
          hits.appendChild(a);
        });
      })
      .catch(function () { note("The house did not answer.", true); });
  }

  find.addEventListener("click", function () { lookup(box.value); });
  box.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); lookup(box.value); } });
})();
