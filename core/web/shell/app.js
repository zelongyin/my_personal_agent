// Reply boxes (<textarea class="grow">) take new lines: they grow with their text. On a computer Enter sends (a form)
// and Shift+Enter makes a new line; on a phone Enter is a new line and the button sends. paEnterSends(e) tells a box's
// own key handler whether this Enter should act. A box marked data-enter="newline" (longer notes, such as Board
// replies) keeps Enter for new lines everywhere and sends with Ctrl+Enter or ⌘+Enter.
(function () {
  const fine = matchMedia("(hover: hover) and (pointer: fine)");
  window.paEnterSends = (e) => {
    if (e.key !== "Enter" || e.isComposing) return false;
    if (e.target.dataset && e.target.dataset.enter === "newline") return e.ctrlKey || e.metaKey;
    return !e.shiftKey && (e.target.tagName !== "TEXTAREA" || fine.matches);
  };
  const fit = (t) => { t.style.height = "auto"; t.style.height = (t.scrollHeight + t.offsetHeight - t.clientHeight) + "px"; };
  window.paFit = fit;
  const isGrow = (t) => t && t.matches && t.matches("textarea.grow");
  document.addEventListener("input", (e) => { if (isGrow(e.target)) fit(e.target); });
  document.addEventListener("focusin", (e) => { if (isGrow(e.target)) fit(e.target); });
  document.addEventListener("keydown", (e) => {
    const t = e.target, f = isGrow(t) && t.closest("form");
    if (f && window.paEnterSends(e)) { e.preventDefault(); f.requestSubmit(); }
  });
  document.addEventListener("submit", (e) => setTimeout(() => { if (e.target.querySelectorAll) e.target.querySelectorAll("textarea.grow").forEach(fit); }, 0), true);
})();

// The public entrance (back end, 2026-12-07: https://agent.zelongyin.com, Cloudflare Access): pages and reads work, and
// only a few writes (the owl's chat, posts and comments, Board replies, tickets). There, html gets .pa-public so app.css
// hides the controls it refuses, and a write it would refuse is not sent: the page gets a 403 at once and a note says
// where to go. On the tailnet nothing changes. GET /api/entrance says which; the answer is kept for the tab's session.
(function () {
  let writes = null;
  const pat = (t) => new RegExp("^" + t.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{\}/g, "[A-Za-z0-9_-]{1,120}") + "$");
  function set(info) {
    const pub = info && info.entrance === "public";
    document.documentElement.classList.toggle("pa-public", pub);
    writes = pub ? (info.writes || []).map((w) => { const [m, path] = w.split(" "); return [m, pat(path)]; }) : null;
    window.paEntrance = { public: pub, writes: info && info.writes || null };
    try { sessionStorage.setItem("pa.entrance", JSON.stringify(info || {})); } catch (e) {}
    document.dispatchEvent(new CustomEvent("pa:entrance", { detail: window.paEntrance }));
  }
  try { const kept = JSON.parse(sessionStorage.getItem("pa.entrance") || "null"); if (kept) set(kept); } catch (e) {}
  const real = window.fetch.bind(window);
  fetch("/api/entrance", { cache: "no-store" }).then((r) => r.ok ? r.json() : null).then((j) => { if (j) set(j); }).catch(() => {});
  let noteAt = 0;
  function note() {
    if (Date.now() - noteAt < 4000) return; noteAt = Date.now();
    let n = document.getElementById("pa-pub-note");
    if (!n) { n = document.createElement("p"); n.id = "pa-pub-note"; n.setAttribute("role", "status"); document.body.appendChild(n); }
    n.textContent = "Not from the public entrance. Open the house on your tailnet, or ask in Claude Code, for this.";
    n.classList.add("on"); setTimeout(() => n.classList.remove("on"), 3800);
  }
  window.fetch = function (input, init) {
    if (writes) {
      const method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
      if (method !== "GET" && method !== "HEAD") {
        const path = new URL(typeof input === "string" ? input : input.url, location.href).pathname;
        if (path.includes("/api/") && !writes.some(([m, re]) => m === method && re.test(path.slice(path.indexOf("/api/"))))) {
          // the note only answers a tap: a page's own background writes (use counts, seen marks) are refused quietly (owner, 2026-12-11)
          const ua = navigator.userActivation;
          if (ua ? ua.isActive : !(init && init.keepalive)) note();
          return Promise.resolve(new Response(JSON.stringify({ detail: "Not from the public entrance; use the house on your tailnet." }),
            { status: 403, headers: { "Content-Type": "application/json", "X-PA-Entrance": "public" } }));
        }
      }
    }
    return real(input, init);
  };
})();

// Use counts for Dev, Furniture (core/phases.py): each page open tells the house which page it was, once, so every
// piece can be listed with how much it was used lately. Only the page's own address is sent, and only to the house.
(function () {
  try {
    const root = document.body.dataset.root || "";
    const base = new URL(root || "./", location.href).pathname;
    if (!location.pathname.startsWith(base) || !/^https?:$/.test(location.protocol)) return;
    fetch(root + "api/pieces/seen", { method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
      body: JSON.stringify({ path: "/" + location.pathname.slice(base.length) }) }).catch(function () {});
  } catch (e) { /* never in the page's way */ }
})();

// Text from mail or a calendar, shown as light markdown: paragraphs, bullets, numbered lists, quotes, rules, headings,
// **bold**, links (long ones shortened). Everything is escaped first; nothing in the text becomes markup on its own.
window.paRich = function (text) {
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const short = (u) => { try { const x = new URL(u); const p = (x.host + x.pathname).replace(/\/$/, ""); return p.length > 44 ? p.slice(0, 41) + "…" : p; } catch (e) { return u; } };
  const inline = (s) => esc(s)
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/(^|[^"=\/>])(https?:\/\/[^\s<]+[^\s<.,;:!?)\]"'])/g, (m, a, u) => a + '<a href="' + u + '" target="_blank" rel="noopener noreferrer">' + esc(short(u.replace(/&amp;/g, "&"))) + "</a>")
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  const out = []; let para = [], list = null, quote = [];
  const flush = () => {
    if (para.length) { out.push("<p>" + para.map(inline).join("<br>") + "</p>"); para = []; }
    if (list) { out.push("<" + list.tag + ">" + list.items.map((i) => "<li>" + inline(i) + "</li>").join("") + "</" + list.tag + ">"); list = null; }
    if (quote.length) { out.push("<blockquote>" + quote.map(inline).join("<br>") + "</blockquote>"); quote = []; }
  };
  String(text || "").replace(/\r/g, "").split("\n").forEach((l) => {
    let m;
    if (/^\s*(View image|Follow image link|Caption):/i.test(l)) return;
    if (/^\s*[*•·]\s*$/.test(l)) return;  // a lone bullet left by mail formatting
    if (!l.trim()) { flush(); return; }
    if (/^\s*([-*_=])\s*\1\s*\1[\s\-*_=]*$/.test(l)) { flush(); if (out[out.length - 1] !== "<hr>") out.push("<hr>"); return; }
    if ((m = l.match(/^\s*(#{1,6})\s+(.*)$/))) { flush(); out.push("<h4>" + inline(m[2]) + "</h4>"); return; }
    if ((m = l.match(/^\s*[-*•]\s+(.*)$/))) { if (para.length || quote.length || (list && list.tag !== "ul")) flush(); list = list || { tag: "ul", items: [] }; list.items.push(m[1]); return; }
    if ((m = l.match(/^\s*\d+[.)]\s+(.*)$/))) { if (para.length || quote.length || (list && list.tag !== "ol")) flush(); list = list || { tag: "ol", items: [] }; list.items.push(m[1]); return; }
    if ((m = l.match(/^\s*>\s?(.*)$/))) { if (para.length || list) flush(); quote.push(m[1]); return; }
    if (list || quote.length) flush();
    para.push(l);
  });
  flush();
  return out.join("");
};
// Private shell: feedback buttons -> POST api/feedback (served by core/web/api.py, Phase 1 task 6).
(function () {
  const root = document.body.dataset.root || "";
  const api = root + "api/";
  const flash = (el, cls) => { el.classList.add(cls); setTimeout(() => el.classList.remove(cls), 900); };
  async function save(card, verdict, note) {
    const body = { item_id: Number(card.dataset.id), verdict };
    if (note !== undefined) body.note = note;
    const r = await fetch(api + "feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }
  function paint(card, verdict, note) {
    card.dataset.verdict = String(verdict);
    card.querySelectorAll(".actions button[data-verdict]").forEach((b) => {
      const on = verdict !== 0 && Number(b.dataset.verdict) === verdict;
      b.classList.remove("on-up", "on-down");
      if (on) b.classList.add(verdict > 0 ? "on-up" : "on-down");
      b.setAttribute("aria-pressed", String(on));
    });
    const input = card.querySelector(".actions .note");
    if (input && note !== undefined && document.activeElement !== input) input.value = note || "";
  }
  document.querySelectorAll(".card[data-id]").forEach((card) => {
    const note = card.querySelector(".actions .note");
    card.querySelectorAll(".actions button[data-verdict]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const current = Number(card.dataset.verdict || 0);
        const verdict = current === Number(btn.dataset.verdict) ? 0 : Number(btn.dataset.verdict);
        try {
          const res = await save(card, verdict);           // note omitted: server keeps the stored comment
          paint(card, res.verdict, res.note);
        } catch (e) {
          btn.textContent = "offline"; setTimeout(() => (btn.textContent = btn.dataset.label), 1500);
        }
      });
    });
    if (note) {
      const commit = async () => {
        const text = note.value.trim();
        const current = Number(card.dataset.verdict || 0);
        if (text === (note.dataset.saved || "")) return;
        try {
          const res = await save(card, current, text);      // note alone is allowed (verdict stays, or 0 = note only)
          note.dataset.saved = res.note; paint(card, res.verdict, res.note); flash(note, "saved");
        } catch (e) { flash(note, "failed"); }
      };
      note.addEventListener("keydown", (e) => { if (window.paEnterSends(e)) { e.preventDefault(); note.blur(); } });
      note.addEventListener("blur", commit);
      note.addEventListener("change", commit);
    }
  });

  // Vote highlights come from the API, never from the built page (which goes stale after a vote).
  async function applyVotes() {
    const cards = document.querySelectorAll(".card[data-id]");
    if (!cards.length) return;
    try {
      const r = await fetch(api + "feedback", { cache: "no-store" });
      if (!r.ok) return;
      const votes = await r.json();
      cards.forEach((card) => {
        const fb = votes[card.dataset.id] || { verdict: 0, note: "" };
        paint(card, fb.verdict, fb.note);
        const input = card.querySelector(".actions .note");
        if (input) input.dataset.saved = fb.note || "";
      });
    } catch (e) {}
  }
  applyVotes();
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") applyVotes(); });
  // "The rest" starts collapsed; the button opens its section (it used to toggle its own row, which did nothing).
  document.querySelectorAll(".band-head .toggle").forEach((t) => t.addEventListener("click", () => {
    const open = t.closest("section").classList.toggle("open");
    t.setAttribute("aria-expanded", String(open)); t.textContent = open ? "Hide" : "Show";
  }));
  // Tabs that don't fit scroll sideways: keep the current one in view and fade the edge while more is hidden.
  const nav = document.querySelector("nav.tabs");
  const fitNav = () => { if (!nav) return; nav.classList.toggle("more", nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 1); nav.classList.toggle("more-l", nav.scrollLeft > 1); };
  if (nav) {
    const cur = nav.querySelector("[aria-current=page]");
    if (cur && nav.scrollWidth > nav.clientWidth + 1) nav.scrollLeft = cur.offsetLeft - (nav.clientWidth - cur.offsetWidth) / 2;
    fitNav(); nav.addEventListener("scroll", fitNav, { passive: true }); window.addEventListener("resize", fitNav);
  }
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

  // iOS home-screen apps keep the old page alive when reopened. When the app becomes visible,
  // ask the server for the current build id and reload if a newer site has been built.
  const mine = document.body.dataset.build || "";
  const inDays = location.pathname.includes("/days/");
  // a page that asks to be kept (meta pa-keep, such as an SOP open at the bench) is not reloaded under the reader
  const keep = !!document.querySelector('meta[name="pa-keep"]');
  const here = location.pathname + location.search;
  const keepSig = keep ? document.querySelector('meta[name="pa-keep"]').content : "";
  function reloadHere() {
    try { sessionStorage.setItem("pa.back", here); sessionStorage.setItem("pa.y", String(scrollY)); } catch (e) {}
    location.reload();
  }
  async function checkKept() {  // a kept page reloads only when its own content changed, whatever else was rebuilt
    try {
      const r = await fetch(location.pathname + location.search, { cache: "no-store" });
      if (!r.ok) return;
      const m = (await r.text()).match(/<meta name="pa-keep" content="([^"]*)"/);
      if (m && m[1] !== keepSig) reloadHere();
    } catch (e) {}
  }
  async function checkForNewBuild() {
    if (keep) return checkKept();
    try {
      const r = await fetch(root + "build.json?t=" + Date.now(), { cache: "no-store" });
      if (!r.ok) return;
      const { build_id } = await r.json();
      if (build_id && mine && build_id !== mine && !inDays) reloadHere();
    } catch (e) {}
  }
  // the page left last and where it was scrolled to, for base.html's resume after iOS reopens the app at Home
  function remember() {
    if (window.top !== window.self) return;  // Settings' style preview frame
    if (/(^|\/)(index\.html)?$/.test(location.pathname)) return;
    try { localStorage.setItem("pa.last", JSON.stringify({ p: here, h: location.hash, y: Math.round(scrollY), at: Date.now(), keep })); } catch (e) {}
  }
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") remember(); });
  window.addEventListener("pagehide", remember);
  (function backToPlace() {  // after a resume or a new-build reload, scroll to where the reader was
    let back = null, y = 0;
    try {
      back = sessionStorage.getItem("pa.back"); sessionStorage.removeItem("pa.back");
      y = +(sessionStorage.getItem("pa.y") || 0); sessionStorage.removeItem("pa.y");
      if (!y) { const pl = JSON.parse(localStorage.getItem("pa.last") || "null"); if (pl && pl.p === here) y = pl.y || 0; }
    } catch (e) {}
    if (back !== here || !y || location.hash) return;
    const go = () => window.scrollTo(0, y);
    if (document.readyState === "complete") setTimeout(go, 60); else window.addEventListener("load", () => setTimeout(go, 60), { once: true });
  })();
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") checkForNewBuild(); });
  window.addEventListener("pageshow", (e) => { if (e.persisted) checkForNewBuild(); });
  const brand = document.querySelector(".brand");
  if (brand) brand.addEventListener("click", (e) => { e.preventDefault(); location.href = root + "index.html?t=" + Date.now(); });
})();

// Feeds tab: Sources section (list, add, enable/disable, suggestions) and swipe between tabs.
(function () {
  const list = document.getElementById("src-list");
  const root = document.body.dataset.root || "";
  const api = root + "api/";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  if (list) {
    const sugg = document.getElementById("src-suggested");
    const form = document.getElementById("src-add");
    const status = document.getElementById("src-status");
    async function load() {
      try {
        const r = await fetch(api + "sources", { cache: "no-store" });
        if (!r.ok) throw new Error(r.status);
        const d = await r.json();
        // grouped by the tab the feed feeds, so it is obvious which ones are not News at all
        const row = (f) =>
          `<div class="src ${f.enabled ? "" : "off"}" data-url="${esc(f.url)}">` +
          `<div class="nm"><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.name)}</a> <button class="kind" data-act="kind" data-kind="${f.kind}">${f.kind}</button></div>` +
          `<div class="cnt">${f.today} today · ${f.total} all</div>` +
          `<div class="act"><button data-act="${f.enabled ? "off" : "on"}">${f.enabled ? "pause" : "resume"}</button><button data-act="rm">remove</button></div>` +
          `<div class="url">${esc(f.url)}</div></div>`;
        const WHERE = { news: "News · this tab", markets: "Markets · shown under the prices", research: "Research · with the arXiv papers" };
        list.innerHTML = Object.keys(WHERE).map((k) => {
          const g = d.rss.filter((f) => (f.kind || "news") === k);
          return g.length ? `<div class="sg-group">${esc(WHERE[k])} <span class="muted">${g.length}</span></div>` + g.map(row).join("") : "";
        }).join("") || '<p class="muted small">No feeds.</p>';
        sugg.innerHTML = d.suggested.map((g) => `<div class="sg-group">${esc(g.group)}</div>` + g.feeds.map((f) =>
          `<div class="src" data-url="${esc(f.url)}" data-name="${esc(f.name)}" data-kind="${esc(f.kind || "news")}"><div class="nm">${esc(f.name)} <span class="kind">${esc(f.kind || "news")}</span></div>` +
          `<div class="cnt"></div><div class="act"><button data-act="add">add</button></div><div class="why">${esc(f.why || "")}</div></div>`).join("")).join("")
          || '<p class="muted small">All suggestions added.</p>';
      } catch (e) { list.innerHTML = `<p class="muted small">Could not load sources (${esc(e.message)}).</p>`; }
    }
    document.getElementById("sources").addEventListener("click", async (ev) => {
      const b = ev.target.closest("button[data-act]"); if (!b) return;
      const row = b.closest(".src"); const url = row.dataset.url; b.disabled = true; b.textContent = "…";
      try {
        if (b.dataset.act === "add") await fetch(api + "sources/rss", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, name: row.dataset.name || "", kind: row.dataset.kind || "news" }) });
        else if (b.dataset.act === "kind") { const next = { news: "research", research: "markets", markets: "news" }[b.dataset.kind] || "news";
          await fetch(api + "sources/rss", { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, kind: next }) }); }
        else if (b.dataset.act === "rm") { if (!confirm("Remove this feed?")) { b.disabled = false; b.textContent = "remove"; return; } await fetch(api + "sources/rss?url=" + encodeURIComponent(url), { method: "DELETE" }); }
        else await fetch(api + "sources/rss", { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, enabled: b.dataset.act === "on" }) });
      } catch (e) {}
      load();
    });
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault(); const fd = new FormData(form); status.textContent = "checking feed…";
      try {
        const r = await fetch(api + "sources/rss", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: fd.get("url"), name: fd.get("name") || "", kind: fd.get("kind") || "news" }) });
        const d = await r.json(); if (!r.ok) throw new Error(d.detail || r.status);
        status.textContent = `added “${d.name}” (${d.entries} entries). It joins tomorrow's run.`; form.reset(); load();
      } catch (e) { status.textContent = "not added: " + e.message; }
    });
    load();
  }

})();

// Swipe between tabs like a phone app: the page follows the finger, then slides off and the next tab slides in from that
// side (base.html marks the arriving page). Not on inputs, the tab row, or anything that scrolls sideways itself.
(function () {
  const tabs = Array.from(document.querySelectorAll("nav.tabs a"));
  const idx = tabs.findIndex((a) => a.getAttribute("aria-current") === "page");
  const page = document.querySelector("main");
  if (tabs.length < 2 || idx < 0 || !page) return;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  [tabs[idx - 1], tabs[idx + 1]].forEach((a) => { if (a) { const l = document.createElement("link"); l.rel = "prefetch"; l.href = a.href; document.head.appendChild(l); } });
  function scrollsSideways(el) {
    for (; el && el !== document.body; el = el.parentElement) {
      if (el.matches("input, textarea, select, [data-noswipe], nav.tabs, .bq-form")) return true;
      const s = getComputedStyle(el);
      if (/(auto|scroll)/.test(s.overflowX) && el.scrollWidth > el.clientWidth + 2) return true;
    }
    return false;
  }
  let x0 = 0, y0 = 0, t0 = 0, dx = 0, mode = "";  // mode: "" (deciding), "x" (swiping), "no"
  document.addEventListener("touchstart", (e) => {
    if (e.touches.length !== 1) { mode = "no"; return; }
    const t = e.touches[0]; x0 = t.clientX; y0 = t.clientY; t0 = Date.now(); dx = 0;
    // no page swipe while a pop-out is open, such as the SOP's PDF viewer (owner, 2026-12-06)
    mode = scrollsSideways(e.target) || document.querySelector("dialog[open]") ? "no" : "";
  }, { passive: true });
  document.addEventListener("touchmove", (e) => {
    if (mode === "no") return;
    const t = e.touches[0], ddx = t.clientX - x0, ddy = t.clientY - y0;
    if (mode === "") {
      if (Math.abs(ddx) < 12 && Math.abs(ddy) < 12) return;
      mode = Math.abs(ddx) > Math.abs(ddy) * 1.4 ? "x" : "no";
      if (mode === "x") page.classList.add("swiping");
    }
    if (mode !== "x") return;
    const target = tabs[idx + (ddx < 0 ? 1 : -1)];
    dx = target ? ddx : ddx / 3;  // no tab that way: a little rubber band
    if (!still()) page.style.transform = `translateX(${dx}px)`;
  }, { passive: true });
  function settle(go) {
    page.classList.remove("swiping");
    if (!go) { page.style.transform = ""; return; }
    const target = tabs[idx + (dx < 0 ? 1 : -1)];
    try { sessionStorage.setItem("pa.swipe", dx < 0 ? "r" : "l"); } catch (e) {}
    if (still()) { location.href = target.href; return; }
    page.style.transform = `translateX(${dx < 0 ? -100 : 100}vw)`;
    page.style.opacity = "0";
    setTimeout(() => { location.href = target.href; }, 170);
  }
  document.addEventListener("touchend", (e) => {
    if (mode !== "x") return;
    mode = "";
    const t = e.changedTouches[0], ddx = t.clientX - x0, v = Math.abs(ddx) / Math.max(1, Date.now() - t0);
    const target = tabs[idx + (ddx < 0 ? 1 : -1)];
    settle(!!target && (Math.abs(ddx) > innerWidth * 0.28 || (v > 0.45 && Math.abs(ddx) > 40)));
  }, { passive: true });
  document.addEventListener("touchcancel", () => { if (mode === "x") settle(false); mode = ""; }, { passive: true });
  addEventListener("pageshow", () => { page.style.transform = ""; page.style.opacity = ""; page.classList.remove("swiping"); });  // back button: the page as it was
})();

// Markets tab: Edit mode on the stocks table. Each row gets ↑ ↓ (reorder) and ✕ (remove), the last line adds a ticker,
// and Done saves the order (PUT api/markets/watchlist/order) and reloads if anything changed.
(function () {
  const table = document.getElementById("mk-table"), btn = document.getElementById("mk-edit"); if (!table || !btn) return;
  const api = (document.body.dataset.root || "") + "api/";
  const form = document.getElementById("wl-add"), note = document.getElementById("mk-note"), status = document.getElementById("wl-status");
  const rows = () => Array.from(table.querySelectorAll(".mk-row[data-sym]"));
  let start = [], changed = false;
  function editing(on) {
    table.classList.toggle("editing", on); btn.textContent = on ? "Done" : "Edit"; btn.setAttribute("aria-pressed", String(on));
    form.hidden = note.hidden = !on;
    rows().forEach((r) => {
      let ed = r.querySelector(".mk-ed");
      if (on && !ed) r.insertAdjacentHTML("beforeend", '<span class="mk-ed"><button type="button" data-act="up" aria-label="Move up">↑</button>' +
        '<button type="button" data-act="down" aria-label="Move down">↓</button><button type="button" data-act="rm" aria-label="Remove">✕</button></span>');
      if (!on && ed) ed.remove();
    });
    if (on) { start = rows().map((r) => r.dataset.sym); changed = false; status.textContent = ""; }
  }
  btn.addEventListener("click", async () => {
    if (!table.classList.contains("editing")) { editing(true); return; }
    const order = rows().map((r) => r.dataset.sym);
    if (order.join() !== start.join()) {
      btn.disabled = true; status.textContent = "saving the order…";
      try { const r = await fetch(api + "markets/watchlist/order", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ symbols: order }) });
        if (!r.ok) throw new Error(r.status); changed = true; } catch (e) { status.textContent = "order not saved: " + e.message; btn.disabled = false; return; }
    }
    if (changed) { location.reload(); return; }
    editing(false);
  });
  // while editing, a tap on a row works its buttons instead of opening its chart
  table.addEventListener("click", async (e) => {
    if (!table.classList.contains("editing")) return;
    const row = e.target.closest(".mk-row[data-sym]"); if (!row) return;
    e.preventDefault(); e.stopPropagation();
    const b = e.target.closest("button[data-act]"); if (!b) return;
    if (b.dataset.act === "up" && row.previousElementSibling && row.previousElementSibling.dataset.sym) row.parentNode.insertBefore(row, row.previousElementSibling);
    else if (b.dataset.act === "down" && row.nextElementSibling && row.nextElementSibling.dataset.sym) row.parentNode.insertBefore(row.nextElementSibling, row);
    else if (b.dataset.act === "rm") {
      const sym = row.dataset.sym; if (!confirm("Remove " + sym + " from the watchlist?")) return;
      const r = await fetch(api + "markets/watchlist/" + encodeURIComponent(sym), { method: "DELETE" });
      if (r.ok) { row.remove(); start = start.filter((s) => s !== sym); changed = true; status.textContent = "removed " + sym; }
      else status.textContent = "not removed: " + r.status;
    }
  }, true);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault(); const fd = new FormData(form); status.textContent = "fetching history…";
    try {
      const r = await fetch(api + "markets/watchlist", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol: String(fd.get("symbol") || "").toUpperCase(), name: fd.get("name") || "" }) });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || r.status);
      // the new row appears at once (its last price and sparkline come with the rebuilt page after Done)
      const esc = (t) => String(t || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
      const sym = esc(d.symbol), name = esc(fd.get("name") || d.name || "");
      if (!table.querySelector('.mk-row[data-sym="' + sym + '"]')) form.insertAdjacentHTML("beforebegin",
        '<a class="mk-row" href="#' + sym + '" data-sym="' + sym + '"><span class="sym"><b>' + sym + '</b><small>' + name + '</small></span>' +
        '<span><span class="muted">' + (d.bars ? `${d.bars} days fetched` : "no data") + '</span></span><span></span><span></span><span></span><span class="sp"></span>' +
        '<span class="mk-ed"><button type="button" data-act="up" aria-label="Move up">↑</button><button type="button" data-act="down" aria-label="Move down">↓</button><button type="button" data-act="rm" aria-label="Remove">✕</button></span></a>');
      status.textContent = `added ${d.symbol}: ${d.bars} days to ${d.latest}. Prices show when you tap Done.`; form.reset(); form.symbol.focus(); changed = true;
    } catch (e) { status.textContent = "not added: " + e.message; }
  });
  if (!rows().length) editing(true);  // nothing yet: open straight on the add line
})();

// Markets: refresh now (one provider request per symbol).
(function () {
  const b = document.getElementById("mk-refresh"); if (!b) return;
  const st = document.getElementById("mk-refresh-status"), api = (document.body.dataset.root || "") + "api/";
  b.addEventListener("click", async () => {
    b.disabled = true; st.textContent = "fetching…";
    try {
      const r = await fetch(api + "markets/refresh", { method: "POST" }); const d = await r.json();
      if (!r.ok) throw new Error(d.detail || r.status);
      st.textContent = `${d.bars} new bars` + (d.errors.length ? `, ${d.errors.length} errors` : ""); setTimeout(() => location.reload(), 900);
    } catch (e) { st.textContent = "failed: " + e.message; b.disabled = false; }
  });
})();

// The device's look for anything outside the Settings tab that changes it (the owl in the Agent chat, apps/briefing):
// current() reads it, change({key: value}) applies and keeps it, change({reset: true}) restores the site's default.
window.paAppearance = (function () {
  const KEY = "pa.appearance", d = document.documentElement;
  const OFF = { accent: "", size: "m", density: "regular", theme: "auto", icon: "", font: "", scene: "", bubble: "" };
  const saved = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  function current() {
    const a = Object.assign({ style: d.dataset.style }, OFF);
    for (const k of Object.keys(OFF)) if (d.dataset[k]) a[k] = d.dataset[k];
    return a;
  }
  function apply(a) {
    for (const k of Object.keys(OFF)) { if (!a[k] || a[k] === OFF[k]) delete d.dataset[k]; else d.dataset[k] = a[k]; }
    if (a.style && a.style !== d.dataset.style) {
      d.dataset.style = a.style;
      const link = document.getElementById("style-css");
      if (link) link.href = link.getAttribute("href").replace(/style-[\w-]+\.css/, "style-" + a.style + ".css");
    }
    const suffix = (a.icon || (a.style === "pixel-tech" ? "pixel" : "xmon")) === "pixel" ? "-pixel" : "";
    document.querySelectorAll('link[rel="apple-touch-icon"], link[rel="icon"]').forEach((l) => {
      l.href = l.getAttribute("href").replace(/(apple-touch-icon|icon)(-pixel)?\.(png|svg)$/, (m, base, px, ext) => base + suffix + "." + ext);
    });
  }
  function change(patch) {
    if (!patch) return;
    if (patch.reset) { try { localStorage.removeItem(KEY); } catch (e) {} setTimeout(() => location.reload(), 900); return; }
    const a = Object.assign(current(), saved(), patch);
    try { localStorage.setItem(KEY, JSON.stringify(a)); } catch (e) {}
    if ("scene" in patch) { setTimeout(() => location.reload(), 900); return; }  // a scene is built into the page at load
    apply(a);
  }
  return { current, change };
})();

// Settings tab: appearance per device (style, accent, text size, spacing, light/dark), kept in localStorage.
// The inline script in base.html applies it before first paint on every page; this applies changes live.
(function () {
  const form = document.getElementById("appearance"); if (!form) return;
  const KEY = "pa.appearance", d = document.documentElement, st = document.getElementById("ap-status");
  const OFF = { accent: "", size: "m", density: "regular", theme: "auto", icon: "", font: "", scene: "", bubble: "" };
  const OWN = { triage: "#94500c", contents: "#1f4e9e", classic: "#7c3aed", instrument: "#7a5a00", swiss: "#d50000", focus: "#2f6b58", "pixel-tech": "#a4481a", cyber: "#19f0ff" };
  const def = JSON.parse(form.dataset.default || "{}");
  const saved = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  const current = () => Object.assign({}, OFF, def, saved());
  function apply(a) {
    for (const k of Object.keys(OFF)) { if (!a[k] || a[k] === OFF[k]) delete d.dataset[k]; else d.dataset[k] = a[k]; }
    if (a.style && a.style !== d.dataset.style) {
      d.dataset.style = a.style;
      const link = document.getElementById("style-css");
      if (link) link.href = link.getAttribute("href").replace(/style-[\w-]+\.css/, "style-" + a.style + ".css");
    }
    document.getElementById("sw-own").style.setProperty("--c", OWN[a.style] || OWN.triage);
    const suffix = (a.icon || (a.style === "pixel-tech" ? "pixel" : "xmon")) === "pixel" ? "-pixel" : "";  // home-screen and tab icon
    document.querySelectorAll('link[rel="apple-touch-icon"], link[rel="icon"]').forEach((l) => {
      l.href = l.getAttribute("href").replace(/(apple-touch-icon|icon)(-pixel)?\.(png|svg)$/, (m, base, px, ext) => base + suffix + "." + ext);
    });
  }
  function paint(a) {
    for (const [k, v] of Object.entries(a)) { const el = form.querySelector(`input[name="${k}"][value="${v}"]`); if (el) el.checked = true; }
    form.querySelectorAll("details").forEach((dt) => { if (dt.querySelector("input:checked")) dt.open = true; });  // an archived scene in use shows
    labels();
  }
  function labels() {  // the chosen style's one-line description, and the names behind the swatches and "A"s
    const st = form.querySelector('input[name="style"]:checked'), desc = document.getElementById("sty-desc");
    if (st && desc) desc.textContent = st.dataset.desc || "";
    form.querySelectorAll(".val[data-for]").forEach((v) => {
      const el = form.querySelector(`input[name="${v.dataset.for}"]:checked`); v.textContent = el ? el.getAttribute("aria-label") || "" : "";
    });
  }
  const a0 = current(); paint(a0); apply(a0);
  form.addEventListener("change", () => {
    const a = Object.fromEntries(new FormData(form).entries());
    apply(a); labels();
    try { localStorage.setItem(KEY, JSON.stringify(a)); st.textContent = "Saved on this device"; }
    catch (e) { st.textContent = "This browser won’t keep settings; they last until the page closes."; }
  });
  document.getElementById("ap-reset").addEventListener("click", () => {
    try { localStorage.removeItem(KEY); } catch (e) {}
    const a = Object.assign({}, OFF, def); paint(a); apply(a); st.textContent = "Back to the default";
  });
})();

// Bottom bar (sections): each button returns to the page last open in its section, like an iOS tab bar.
(function () {
  const bar = document.querySelector("nav.sections"); if (!bar) return;
  const root = document.body.dataset.root || "";
  const site = new URL(root || "./", location.href).pathname;           // the site's root path
  const here = location.pathname.startsWith(site) ? location.pathname.slice(site.length) : "";
  const cur = bar.querySelector("a[aria-current=page]");
  // a page belongs to a section when it sits in that section's folder (wiki/, dev/); the agent's pages sit anywhere else.
  // Pages that moved between sections (2026-11-11) would otherwise be remembered at a dead address, so the key changed too.
  const DEV_PAGES = ["feedback.html"];  // Dev pages that live outside dev/ (Feedback is Dev's first page; Board left 2026-12-07)
  // the key is bumped whenever pages move between sections, so a remembered page from before the move is dropped
  // (2026-12-04: recipes moved from Wiki to Lab, and the Wiki button kept opening a stub that forwards to Lab)
  const LAB_PAGES = /^(fridges|sop(-[^/]+)?|chips|chip-[^/]+)\.html$/;  // Lab pages that live outside lab/: Fridges, SOP, Chips
  const KEY = "pa.sect2.", owns = (sec, p) => sec === "agent" ? !/^(wiki|dev|lab)\//.test(p) && !DEV_PAGES.includes(p) && !LAB_PAGES.test(p)
    : sec === "dev" ? p.startsWith("dev/") || DEV_PAGES.includes(p) : sec === "lab" ? p.startsWith("lab/") || LAB_PAGES.test(p) : p.startsWith(sec + "/");
  if (cur && here && !here.includes("days/") && owns(cur.dataset.section, here)) { try { localStorage.setItem(KEY + cur.dataset.section, here); } catch (e) {} }
  bar.querySelectorAll("a[data-section]").forEach((a) => {
    if (a === cur) return;
    let last = null; try { last = localStorage.getItem(KEY + a.dataset.section); } catch (e) {}
    if (last && /^[\w./-]+\.html$/.test(last) && !last.includes("..") && owns(a.dataset.section, last)) a.href = root + last;
  });
  try { ["agent", "wiki", "dev", "lab"].forEach((s) => { localStorage.removeItem("pa.section." + s); localStorage.removeItem("pa.sect." + s); }); } catch (e) {}
})();

// Profile pictures (owner, 2026-11-16): which are set, from api/profile (remembered on this device for a fast first
// paint). They become --me-av / --agent-av on <html>, with has-me-av / has-agent-av, so the chat shows them; with no
// agent picture the owl stays.
(function () {
  const root = document.body.dataset.root || "", api = root + "api/";
  const abs = (p) => new URL(root + p, location.href).href;
  function apply(j) {
    const d = document.documentElement;
    [["owner", "me"], ["agent", "agent"]].forEach(([w, k]) => {
      if (j && j[w]) { d.style.setProperty("--" + k + "-av", 'url("' + abs(j[w]) + '")'); d.classList.add("has-" + k + "-av"); }
      else { d.style.removeProperty("--" + k + "-av"); d.classList.remove("has-" + k + "-av"); }
    });
    document.dispatchEvent(new CustomEvent("pa:avatars", { detail: j || {} }));
  }
  function keep(j) { try { localStorage.setItem("pa.avatars", JSON.stringify(j)); } catch (e) {} apply(j); }
  try { const c = JSON.parse(localStorage.getItem("pa.avatars") || "null"); if (c) apply(c); } catch (e) {}
  fetch(api + "profile", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).then((j) => { if (j) keep(j); }).catch(() => {});
  window.paAvatars = { set: keep };
})();

// The owl from any page (owner, 2026-12-12: the header chat is the main way in). A sheet over the page holding the owl's
// chat: the same conversation as Home (GET api/active), the same door (POST api/active/say), with the microphone
// (listen.js), a photo (shrunk to a 1568 px JPEG) and the owl's drafts confirmed right here (cards.js). Rollback point:
// git tag pre-chat-sheet-2026-12-12.
(function () {
  const btn = document.getElementById("chat-top"); if (!btn) return;
  const root = document.body.dataset.root || "", api = root + "api/";
  let dlg = null, log = null, q = null, send = null, st = null, lastId = 0, timer = null, img = null;
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function script(src) { return new Promise((ok) => { if (document.querySelector('script[src="' + src + '"]')) return ok(); const s = el("script"); s.src = src; s.onload = ok; s.onerror = ok; document.head.appendChild(s); }); }
  function bubble(m) {
    const who = m.role === "owner" ? "me" : m.role === "house" ? "note" : "ai";
    const li = el("li", who, m.text || "");
    const shot = m.shot || (typeof m.image === "string" && /^(data:image\/|https:|\/|[a-z0-9_\/-]+\.(jpe?g|png|webp)$)/.test(m.image) ? m.image : "");
    if (shot && who === "me") { const im = el("img", "pc-shot"); im.alt = "Your picture"; im.src = /^(data:|https:|\/)/.test(shot) ? shot : root + shot; im.onload = () => { log.scrollTop = log.scrollHeight; }; li.insertBefore(im, li.firstChild); }
    if (m.id) li.dataset.id = m.id;
    log.appendChild(li);
    if (m.drafts && window.paDraftCards) window.paDraftCards.draw(log, m);  // a draft to confirm, here
    return li;
  }
  function pull(scroll) {
    return fetch(api + "active?after=" + lastId, { cache: "no-store" }).then((r) => r.ok ? r.json() : null).then((j) => {
      if (!j) return;
      (j.messages || []).forEach((m) => { if (m.id > lastId && !log.querySelector('li[data-id="' + m.id + '"]')) { bubble(m); lastId = Math.max(lastId, m.id); } });
      if (scroll) log.scrollTop = log.scrollHeight;
    }).catch(() => {});
  }
  function shrink(file) {
    return new Promise((ok, bad) => {
      const url = URL.createObjectURL(file), im = new Image();
      im.onload = () => { const k = Math.min(1, 1568 / Math.max(im.naturalWidth, im.naturalHeight)), c = el("canvas");
        c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k);
        const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url); ok(c.toDataURL("image/jpeg", 0.85)); };
      im.onerror = () => { URL.revokeObjectURL(url); bad(new Error("unreadable")); };
      im.src = url;
    });
  }
  function setImg(d) {
    img = d; const a = dlg.querySelector(".pc-att");
    a.hidden = !d; if (d) a.querySelector("img").src = d;
    q.placeholder = d ? "Ask about the picture…" : "Ask the owl…";
  }
  function build() {
    dlg = el("dialog", "pa-chat"); dlg.setAttribute("aria-label", "Chat with the owl");
    dlg.innerHTML = '<div class="pc-hd"><b>🦉 The owl</b><a href="' + root + 'index.html">Open Home</a><button type="button" class="pc-x" aria-label="Close">✕</button></div>' +
      '<ol class="pc-log" aria-live="polite"></ol>' +
      '<div class="pc-att" hidden><img alt="Picture to send"><button type="button" aria-label="Remove the picture">✕</button></div>' +
      '<form class="pc-form" autocomplete="off">' +
      '<label class="pc-pic" title="Add a photo"><input type="file" accept="image/*" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2"/><circle cx="12" cy="12.5" r="3.5"/><path d="M8 6l1.5-2h5L16 6"/></svg><span class="vh">Add a photo</span></label>' +
      '<textarea id="pc-q" class="grow" rows="1" maxlength="4000" placeholder="Ask the owl…" aria-label="Message to the owl"></textarea>' +
      '<button type="button" class="mic pc-mic" data-listen-for="pc-q" data-listen-status="pc-st" aria-label="Speak">🎤</button>' +
      '<button type="submit" class="pc-send">Send</button></form><p class="pc-st" id="pc-st" role="status"></p>';
    document.body.appendChild(dlg);
    log = dlg.querySelector(".pc-log"); q = dlg.querySelector("textarea"); send = dlg.querySelector(".pc-send"); st = dlg.querySelector(".pc-st");
    dlg.querySelector(".pc-x").addEventListener("click", () => dlg.close());
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", () => { clearInterval(timer); timer = null; });
    dlg.querySelector(".pc-att button").addEventListener("click", () => setImg(null));
    const file = dlg.querySelector(".pc-pic input");
    file.addEventListener("change", () => { const f = file.files && file.files[0]; file.value = ""; if (!f) return;
      shrink(f).then(setImg).catch(() => { st.textContent = "Couldn’t read that picture."; }); });
    // the microphone, wired by listen.js like Home's (hidden where the browser cannot listen)
    script(root + "listen.js").then(() => { const mic = dlg.querySelector(".pc-mic"); if (window.paListen && window.paListen.ok) window.paListen.attach(mic); else mic.hidden = true; });
    dlg.querySelector("form").addEventListener("submit", (e) => {
      e.preventDefault(); const text = q.value.trim(); if ((!text && !img) || send.disabled) return;
      const pic = img; q.value = ""; if (window.paFit) window.paFit(q); setImg(null); st.textContent = "";
      const me = bubble({ role: "owner", text: text || "", shot: pic }), w = el("li", "ai wait", "The owl is thinking…"); log.appendChild(w); log.scrollTop = log.scrollHeight;
      send.disabled = true;
      fetch(api + "active/say", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text || "What do you make of this picture?", image: pic, appearance: window.paAppearance ? window.paAppearance.current() : null }) })
        .then((r) => r.json().then((j) => ({ ok: r.ok, j })))
        .then((x) => {
          w.remove();
          if (!x.ok) { log.appendChild(el("li", "ai err", (x.j && typeof x.j.detail === "string" && x.j.detail) || "Something went wrong.")); q.value = text; if (pic) setImg(pic); return; }
          if (!pic) me.remove();  // the server's copy replaces it; one with a picture stays, so the picture stays in view
          return pull(true).then(() => {
            if (pic) { const dup = [...log.querySelectorAll("li.me[data-id]")].pop(); if (dup && dup !== me && dup.textContent.trim() === (text || "").trim()) dup.remove(); }
            // a draft that failed comes only in the answer (the kept ones came with the messages above)
            const errs = {}; Object.keys(x.j || {}).forEach((k) => { if ((/_draft(_\d)?$/.test(k) || k === "draft") && x.j[k] && x.j[k].error) errs[k] = x.j[k]; });
            if (Object.keys(errs).length && window.paDraftCards) window.paDraftCards.fromReply(log, errs);
            if (x.j.settings && window.paAppearance) window.paAppearance.change(x.j.settings);
            document.dispatchEvent(new CustomEvent("pa:reply", { detail: { text: x.j.reply || "" } }));
            log.scrollTop = log.scrollHeight;
          });
        })
        .catch(() => { w.className = "ai err"; w.textContent = "No connection to the house."; q.value = text; if (pic) setImg(pic); })
        .then(() => { send.disabled = false; });
    });
  }
  // Home's own chat, borrowed whole (owner, 2026-12-12: "check all the functions chat used to have"): the sheet takes
  // the chat card from Home's built page, with its styles, and runs Home's chat script on it, so every feature (reactions,
  // the model switch, New, History, the talk button, drafts, pictures, the microphone) comes as it is, with no copy to
  // keep in step. If that fails, the simple sheet below stays.
  let full = null;
  let home = null;  // on Home: where its chat sits, so closing the sheet puts it back
  function borrow() {
    if (full) return full;
    const own = document.getElementById("brief");
    if (own) {  // Home already has the chat, bound and running: it moves into the sheet while the sheet is open
      home = { parent: own.parentNode, next: own.nextSibling, hidden: own.hidden, cls: own.className };
      const wrap = el("div", "pc-full"); wrap.appendChild(own);
      own.hidden = false; own.classList.add("act"); own.classList.remove("act-hidden");
      dlg.insertBefore(wrap, dlg.querySelector(".pc-log")); dlg.classList.add("borrowed");
      dlg.addEventListener("close", () => { if (!home) return; home.parent.insertBefore(own, home.next); own.hidden = home.hidden; own.className = home.cls; full = null; wrap.remove(); dlg.classList.remove("borrowed"); delete dlg.dataset.tried; }, { once: true });
      full = labLook().then(() => { const lg = own.querySelector(".bq-log"); if (lg) requestAnimationFrame(() => { lg.scrollTop = lg.scrollHeight; }); }); return full;
    }
    full = fetch(root + "index.html", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); }).then((html) => {
      const doc = new DOMParser().parseFromString(html, "text/html"), sec = doc.getElementById("brief");
      if (!sec) throw new Error("no chat on Home");
      doc.querySelectorAll("style").forEach((s) => { if (/\.brief|#brief|\.bq-|\.mic\b/.test(s.textContent)) { const c = el("style"); c.textContent = s.textContent; c.dataset.borrowed = "chat"; document.head.appendChild(c); } });
      const wrap = el("div", "pc-full"); wrap.appendChild(document.adoptNode(sec));
      sec.hidden = false; sec.classList.add("act"); document.documentElement.classList.add("pa-active");
      // the owl's picture: Home's address for it is relative to Home, so it is made whole for this page
      sec.style.setProperty("--owl", "url('" + new URL(root + "logos/agent/owl-avatar.webp?v=2", location.href).href + "')");
      dlg.insertBefore(wrap, dlg.querySelector(".pc-log")); dlg.classList.add("borrowed");
      return labLook().then(() => script(root + "voice.js")).then(() => script(root + "briefing.js")).then(() => script(root + "listen.js"))
        .then(() => { if (window.paListen && window.paListen.scan) window.paListen.scan(); roll(sec); pickLabel(sec); });
    }).catch((e) => { full = null; dlg.classList.remove("borrowed"); throw e; });
    return full;
  }
  // The lab's look for the chat (owner, 2026-12-12: "use the design of the previous version"): the scene's own rules for
  // the chat on the lab, read from scene.css and pointed at the sheet, so the two stay the same without a copy.
  function labLook() {
    if (document.querySelector('style[data-borrowed="lab"]')) return Promise.resolve();
    return fetch(root + "scenes/cryolab-v1/scene.css", { cache: "no-cache" }).then((r) => r.ok ? r.text() : "").then((css) => {
      const out = [];
      function split(sel) {  // a selector list split at its top-level commas only, so :is(a,b) stays whole
        const parts = []; let depth = 0, last = 0;
        for (let k = 0; k < sel.length; k++) { const ch = sel[k]; if (ch === "(") depth++; else if (ch === ")") depth--; else if (ch === "," && !depth) { parts.push(sel.slice(last, k)); last = k + 1; } }
        parts.push(sel.slice(last)); return parts;
      }
      function walk(s, wrap) {
        let i = 0;
        while (i < s.length) {
          const open = s.indexOf("{", i); if (open < 0) break;
          const head = s.slice(i, open).trim();
          let depth = 1, j = open + 1;
          while (j < s.length && depth) { if (s[j] === "{") depth++; else if (s[j] === "}") depth--; j++; }
          const body = s.slice(open + 1, j - 1);
          if (head.startsWith("@media")) { const inner = []; walk(body, inner); if (inner.length) out.push(head + "{" + inner.join("") + "}"); }
          else if (!head.startsWith("@")) {
            const sels = split(head.replace(/\/\*[\s\S]*?\*\//g, "")).map((x) => x.trim()).filter((x) => /\.c1>section\.brief\.act/.test(x) || (/\.c1$/.test(x) && /pa-active|data-bubble/.test(x)) || /^\.act-(roll|pick)/.test(x));  // the owl-mode rules, and the bar's own (the rolling status, the model label), as written
            if (sels.length) (wrap || out).push(sels.map((x) => x.replace(/:root\.pa-active\s*/, "").replace(/(\[data-bubble=[a-z]+\])\s*\.c1/, ":root$1 .pa-chat .pc-full")
              .replace(/^\.c1$/, ".pa-chat .pc-full").replace(/\.c1>section\.brief\.act/, ".pa-chat .pc-full>section.brief.act")).join(",") + "{" + body + "}");
          }
          i = j;
        }
      }
      walk(css.replace(/\/\*[\s\S]*?\*\//g, ""), null);
      const st = el("style"); st.dataset.borrowed = "lab"; st.textContent = out.join("\n"); document.head.appendChild(st);
    }).catch(() => {});
  }
  // the lab's two helpers for the bar, as scene.js runs them on Home: the rolling status and the short model label
  function roll(sec) {
    const st = sec.querySelector("#act-st"), bar = sec.querySelector("#act-bar"); if (!st || !bar || bar.classList.contains("has-roll")) return;
    const TIPS = ["Reading your mail", "Watching your day", "Tracking markets", "Finding papers", "Photo to event", "Tap a reply to rate", "Ask for a new look"];
    const box = el("span", "act-roll"); box.setAttribute("aria-hidden", "true");
    let cur = el("span"); box.appendChild(cur); st.after(box); bar.classList.add("has-roll");
    let i = 0, timer = 0;
    const live = () => st.textContent.trim() || "Listening for news", still = () => /thinking|past chat/i.test(live());
    function show(text) {
      if (cur.textContent === text) return;
      const next = el("span", "in", text), old = cur; box.appendChild(next); cur = next;
      requestAnimationFrame(() => requestAnimationFrame(() => { next.className = ""; old.className = "out"; }));
      setTimeout(() => old.remove(), 450);
    }
    cur.textContent = live();
    new MutationObserver(() => { if (still() || i === 0) { show(live()); i = 0; } }).observe(st, { childList: true, characterData: true, subtree: true });
    timer = setInterval(() => { const list = [live(), ...TIPS]; if (still()) { show(live()); i = 0; return; } i = (i + 1) % list.length; show(list[i]); }, 3000);
  }
  function pickLabel(sec) {
    const sel = sec.querySelector("#act-pick"); if (!sel || sel.parentElement.classList.contains("act-pickwrap")) return;
    const wrap = el("span", "act-pickwrap"), lab = el("span", "act-picklab"); lab.setAttribute("aria-hidden", "true");
    sel.before(wrap); wrap.append(lab, sel);
    const paint = () => { const o = sel.options[sel.selectedIndex]; lab.textContent = o ? o.text.replace(/^Auto · .*/, "Auto") : ""; };
    sel.addEventListener("change", paint); paint();
    new MutationObserver(paint).observe(sel, { attributes: true, childList: true, subtree: true });
    let v = sel.value; setInterval(() => { if (sel.value !== v) { v = sel.value; paint(); } }, 500);
  }
  btn.addEventListener("click", () => {
    if (!dlg) build();
    if (!dlg.classList.contains("borrowed") && !dlg.dataset.tried) {
      dlg.dataset.tried = "1";
      borrow().then(() => { clearInterval(timer); timer = null; }).catch(() => { delete dlg.dataset.tried; startSimple(); });
      dlg.showModal(); return;
    }
    if (dlg.classList.contains("borrowed")) { dlg.showModal(); return; }
    startSimple();
  });
  function startSimple() {
    if (!log.children.length) {
      lastId = 0;
      script(root + "cards.js").then(() => fetch(api + "active", { cache: "no-store" })).then((r) => r.ok ? r.json() : null).then((j) => {
        const ms = (j && j.messages) || []; ms.slice(-30).forEach(bubble); lastId = ms.reduce((a, m) => Math.max(a, m.id || 0), 0); log.scrollTop = log.scrollHeight;
        if (!ms.length) log.appendChild(el("li", "note", "Ask anything; the owl answers here and on Home."));
      }).catch(() => log.appendChild(el("li", "note", "The house did not answer.")));
    }
    if (!dlg.open) dlg.showModal(); setTimeout(() => q.focus(), 50);
    if (!timer) timer = setInterval(() => pull(true), 20000);
  }
})();

// Power (owner, 2026-12-12: the app drew about half the phone's battery in 3.5 h on screen). The look's looping
// animations (the Cyber title panel, the Home scene) redraw the screen every frame, so they play for 5 minutes on a
// page in the phone app (owner, 2026-12-13: 8 s was too short; websites never hold still) and again when it comes
// back, then hold still: <html class="pa-still">, read by app.css and cyber.js. A phone set
// to reduce motion starts still. What shows a state, such as the owl talking or a spinner, keeps moving.
(function () {
  const root = document.documentElement, PLAY = 5 * 60 * 1000;
  // only the phone app (opened from the home screen, on a touch screen); a web page keeps its animations (owner, 2026-12-13)
  const app = (navigator.standalone === true || matchMedia("(display-mode: standalone)").matches) && matchMedia("(pointer: coarse)").matches;
  if (!app) return;
  let t = 0;
  const settle = () => { clearTimeout(t); t = setTimeout(() => root.classList.add("pa-still"), PLAY); };
  const wake = () => { root.classList.remove("pa-still"); settle(); };
  if (matchMedia("(prefers-reduced-motion: reduce)").matches && !root.classList.contains("motion-on")) { root.classList.add("pa-still"); return; }  // Settings' "Keep animations on" still gets the 5 min
  document.addEventListener("visibilitychange", () => { if (!document.hidden) wake(); });
  settle();
})();
