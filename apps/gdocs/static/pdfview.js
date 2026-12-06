// The PDF viewer inside the app (owner, 2026-12-06: "there's no way to quit when viewing the pdf"). A home-screen app on
// an iPhone has no back button, so a PDF opened full screen could not be left. A link to a kept PDF (files/...pdf) now
// opens here, over the page: a bar with Close, the name, the page and zoom, and the pages drawn by PDF.js (vendored and
// pinned, vendor/pdfjs-4.10.38). Close, Escape, or the phone's back gesture returns to the SOP where it was.
(function () {
  var V = "vendor/pdfjs-4.10.38/", root = document.currentScript ? document.currentScript.src.replace(/pdfview\.js[^/]*$/, "") : "";
  var lib = null, dlg = null, doc = null, zoom = 1, url = "", name = "", seen = null, task = 0, y = 0;
  function pdfjs() {
    if (!lib) lib = import(root + V + "pdf.min.mjs").then(function (m) { m.GlobalWorkerOptions.workerSrc = root + V + "pdf.worker.min.mjs"; return m; });
    return lib;
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function build() {
    dlg = el("dialog", "pdfv"); dlg.setAttribute("aria-label", "PDF");
    var bar = el("div", "pdfv-bar"), x = el("button", "pdfv-x", "✕"), t = el("b", "pdfv-t"), pg = el("span", "pdfv-pg"),
      minus = el("button", "pdfv-z", "−"), plus = el("button", "pdfv-z", "+"), share = el("button", "pdfv-s");
    x.type = minus.type = plus.type = share.type = "button";
    x.setAttribute("aria-label", "Close"); minus.setAttribute("aria-label", "Zoom out"); plus.setAttribute("aria-label", "Zoom in");
    share.setAttribute("aria-label", "Share or save"); share.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3M7.5 7.5 12 3l4.5 4.5"/><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>';
    bar.append(x, t, pg, minus, plus, share);
    var body = el("div", "pdfv-body"), st = el("p", "pdfv-st");
    body.append(st); dlg.append(bar, body); document.body.appendChild(dlg);
    x.addEventListener("click", function () { close(true); });
    minus.addEventListener("click", function () { setZoom(zoom / 1.25); });
    plus.addEventListener("click", function () { setZoom(zoom * 1.25); });
    share.addEventListener("click", function () {
      fetch(url).then(function (r) { return r.blob(); }).then(function (b) {
        var f = new File([b], name + ".pdf", { type: "application/pdf" });
        if (navigator.canShare && navigator.canShare({ files: [f] })) return navigator.share({ files: [f], title: name });
        var a = el("a"); a.href = URL.createObjectURL(b); a.download = name + ".pdf"; a.click();
      }).catch(function () {});
    });
    dlg.addEventListener("cancel", function (e) { e.preventDefault(); close(true); });
    window.addEventListener("popstate", function () { if (dlg.open) close(false); });
    body.addEventListener("scroll", function () {  // the page shown at the top of the view
      var cs = body.querySelectorAll("canvas"), top = body.scrollTop + 60, n = 1;
      cs.forEach(function (c, i) { if (c.offsetTop <= top) n = i + 1; });
      pg.textContent = doc ? n + " / " + doc.numPages : "";
    }, { passive: true });
  }
  function render() {
    var body = dlg.querySelector(".pdfv-body"), me = ++task, w = Math.min(body.clientWidth - 16, 900) * zoom, dpr = Math.min(window.devicePixelRatio || 1, 3);
    body.querySelectorAll("canvas").forEach(function (c) { c.remove(); });
    if (seen) seen.disconnect();
    seen = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting && !e.target.dataset.done) draw(e.target); });
    }, { root: body, rootMargin: "100% 0px" });
    var chain = Promise.resolve();
    for (var i = 1; i <= doc.numPages; i++) (function (n) {
      chain = chain.then(function () { return doc.getPage(n); }).then(function (p) {
        if (me !== task) return;
        var vp = p.getViewport({ scale: 1 }), s = w / vp.width, c = el("canvas");
        c.width = Math.floor(vp.width * s * dpr); c.height = Math.floor(vp.height * s * dpr);
        c.style.width = Math.floor(vp.width * s) + "px"; c.style.height = Math.floor(vp.height * s) + "px";
        c._page = p; c._scale = s * dpr; c.setAttribute("aria-label", "Page " + n); body.appendChild(c); seen.observe(c);
      });
    })(i);
    return chain.then(function () { dlg.querySelector(".pdfv-pg").textContent = "1 / " + doc.numPages; });
  }
  function draw(c) {
    c.dataset.done = "1";
    c._page.render({ canvasContext: c.getContext("2d"), viewport: c._page.getViewport({ scale: c._scale }) });
  }
  function setZoom(z) {
    z = Math.max(0.6, Math.min(4, z)); if (Math.abs(z - zoom) < 0.01 || !doc) return;
    var body = dlg.querySelector(".pdfv-body"), at = body.scrollTop / Math.max(1, body.scrollHeight);
    zoom = z; render().then(function () { body.scrollTop = at * body.scrollHeight; });
  }
  function open(href, title) {
    if (!dlg) build();
    url = href; name = title || decodeURIComponent(href.split("/").pop()).replace(/\.pdf$/i, ""); zoom = 1; doc = null;
    dlg.querySelector(".pdfv-t").textContent = name; dlg.querySelector(".pdfv-pg").textContent = "";
    var st = dlg.querySelector(".pdfv-st"); st.textContent = "Opening…"; st.hidden = false;
    dlg.querySelectorAll("canvas").forEach(function (c) { c.remove(); });
    y = window.scrollY; dlg.showModal(); document.documentElement.classList.add("pdfv-on");
    history.pushState({ pdfv: 1 }, "");
    pdfjs().then(function (m) { return m.getDocument({ url: href, isEvalSupported: false }).promise; })
      .then(function (d) { doc = d; st.hidden = true; return render(); })
      .catch(function () { st.textContent = "This PDF could not be shown here. The share button can save it to Files."; });
  }
  function close(back) {
    if (!dlg || !dlg.open) return;
    dlg.close(); document.documentElement.classList.remove("pdfv-on"); task++;
    if (seen) seen.disconnect();
    if (doc) { doc.destroy(); doc = null; }
    if (back && history.state && history.state.pdfv) history.back();
    window.scrollTo(0, y); setTimeout(function () { window.scrollTo(0, y); }, 50);  // the SOP where it was
  }
  // a Drive link that has a copy here asks which to open (owner, 2026-12-06): the copy, in the viewer, or Drive
  var pick = null;
  function choose(a) {
    if (!pick) {
      pick = el("dialog", "pdfc"); pick.setAttribute("aria-label", "Open");
      pick.innerHTML = '<div class="pdfc-box"><p class="pdfc-h"></p>' +
        '<button type="button" class="pdfc-local"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 16.5h4"/></svg><span>Open the copy here<small>Kept in the house, no sign-in</small></span></button>' +
        '<button type="button" class="pdfc-drive"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg><span>Open in Google Drive<small>The original, may ask you to sign in</small></span></button></div>' +
        '<button type="button" class="pdfc-no">Cancel</button>';
      document.body.appendChild(pick);
      pick.addEventListener("click", function (e) { if (e.target === pick || e.target.closest(".pdfc-no")) pick.close(); });
    }
    var local = new URL(a.dataset.local, location.href).href, label = (a.textContent || "").replace(/\s*-\s*Google Drive\s*$/i, "").trim();
    pick.querySelector(".pdfc-h").textContent = label || "This file";
    pick.querySelector(".pdfc-local").onclick = function () { pick.close(); open(local, label.replace(/\.pdf$/i, "")); };
    pick.querySelector(".pdfc-drive").onclick = function () { pick.close(); window.open(a.href, "_blank", "noopener"); };
    pick.showModal();
  }
  document.addEventListener("click", function (e) {
    var d = e.target.closest("a[data-local]");
    if (d && !e.metaKey && !e.ctrlKey) { e.preventDefault(); choose(d); return; }
    var a = e.target.closest('a[href$=".pdf"]'); if (!a || e.metaKey || e.ctrlKey) return;
    if (!/(^|\/)files\//.test(a.getAttribute("href"))) return;  // only the copies kept in the house
    e.preventDefault();
    var dd = a.closest("details"); if (dd) dd.open = false;
    var b = a.querySelector(".fn b");
    open(a.href, b ? b.textContent : "");
  });
})();
