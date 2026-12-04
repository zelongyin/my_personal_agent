// Cryo lab, scene v1 (Pixel-tech only). Tap a room's object for a card with a short summary; tap the card, or the
// object again, to go in (the door swings open onto the Wiki). The rest do tricks: the owl reads the morning briefing,
// or shows today's top pick; the fridge reports its temperature; the crest, sphere, crystals, coins and mug have their
// own small moves. The reading itself is apps/briefing/static/briefing.js (window.paBriefing); the owl captions it.
(function () {
  const scene = document.querySelector(".c1");
  if (!scene) return;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const shown = () => scene.offsetParent !== null;  // the scene is display:none outside Pixel-tech or when switched off
  const root = document.body.dataset.root || "";
  const bubble = scene.querySelector(".c1-bubble");
  const owl = scene.querySelector('[data-k="owl"]');
  const crest = scene.querySelector('[data-k="z"]');
  const who = (crest && crest.dataset.name) || "Your agent";  // config owner.agent_name, via scene.html
  const canTalk = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const stored = (k) => { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } };
  let hide, caption = false;  // caption: the bubble is showing the briefing being read

  function place(el) {
    bubble.hidden = false;
    const s = scene.getBoundingClientRect(), r = el.getBoundingClientRect();
    const left = r.left - s.left + r.width / 2 - bubble.offsetWidth / 2;
    const vl = Math.max(0, -s.left), vr = Math.min(s.width, document.documentElement.clientWidth - s.left);  // the part on screen (Active mode crops the sides)
    bubble.style.left = Math.max(vl + 8, Math.min(vr - bubble.offsetWidth - 8, left)) + "px";
    const above = r.top - s.top - bubble.offsetHeight - 10;
    bubble.style.top = (above >= 8 ? above : Math.min(s.height - bubble.offsetHeight - 8, r.bottom - s.top + 10)) + "px";  // below if no room above
    clearTimeout(hide);
    hide = setTimeout(() => { bubble.hidden = true; delete bubble.dataset.for; }, 8000);
  }
  function say(el, title, body, { href, hint } = {}) {
    bubble.innerHTML = `<b>${esc(title)}</b>` + (href ? `<a href="${esc(href)}">${esc(body)}</a>` : esc(body)) + (hint ? `<small>${esc(hint)}</small>` : "");
    caption = false;
    delete bubble.dataset.for;
    place(el);
  }
  // a room's card: title, summary, an optional second line, and the way in
  function card(f) {
    const d = f.dataset;
    bubble.innerHTML = `<a class="c1-go" href="${esc(f.href)}"><b>${esc(d.title)}</b><span class="c1-sum">${esc(d.sum)}</span>` +
      (d.more ? `<small>${esc(d.more)}</small>` : "") + `<span class="c1-cta">Open ${esc(d.title)} ›</span></a>`;
    caption = false;
    bubble.dataset.for = d.k;
    place(f);
    const live = LIVE[d.k];
    if (live) Promise.resolve(live()).then((t) => {  // fill in today's numbers when there are any
      const sum = bubble.dataset.for === d.k && bubble.querySelector(".c1-sum");
      if (t && sum) sum.textContent = t;
    }).catch(() => {});
  }
  function play(el, cls, ms) {
    el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
    setTimeout(() => el.classList.remove(cls), ms);
  }
  function go(f) {
    if (f.dataset.k === "door" && !still()) {  // the door swings open, then the Wiki
      f.classList.add("open");
      setTimeout(() => { location.href = f.href; }, 520);
    } else location.href = f.href;
  }

  const api = (path) => fetch(root + "api/" + path, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
  const LIVE = {
    monitor: () => api("markets/watchlist").then((w) => {
      if (!w || !w.length) return null;
      const syms = w.map((x) => x.symbol), more = syms.length > 4 ? ` +${syms.length - 4} more` : "";
      return `Watching ${syms.slice(0, 4).join(", ")}${more}.`;
    }),
    board: () => api("feedback").then((fb) => {
      const n = fb ? Object.keys(fb).length : 0;
      return n ? `${n} item${n === 1 ? "" : "s"} rated so far. Votes and notes teach the agent.` : null;
    }),
    arcade: () => {
      const level = stored("pa.minesweeper.level") || "beginner", t = stored("pa.minesweeper.best." + level);
      if (typeof t !== "number" || t <= 0) return null;
      return `Minesweeper. Your best on ${level}: ${t >= 60 ? `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}` : t + "s"}.`;
    },
  };

  const TRICKS = {
    fridge: (f) => { play(f, "frost", 1600); say(f, "Mixing chamber: 9 mK", "All qubits nice and cold."); },
    z: (f) => { play(f, "spin", 900); say(f, who, "Reading the arXiv so you don’t have to.", { hint: "Today’s top is just below." }); },
    sphere: (f) => { play(f, "wobble", 900); say(f, "Armillary sphere", "Everything orbits something."); },
    crystals: (f) => { play(f, "flash", 1200); say(f, "Entangled pair", "Touch one and the other knows."); },
    coins: (f) => { play(f, "hop", 550); say(f, "Clink!", "Spare change for the arcade."); },
    mug: (f) => { play(scene.querySelector('[data-k="steam"]'), "puff", 1100); say(f, "Still warm", "Second cup of the day."); },
    owl: (f) => {
      const pb = window.paBriefing, b = pb && pb.get();
      if (b) {
        pb.speak();  // starts the reading, or stops it if it is already going
        if (pb.speaking()) { say(f, "Today’s briefing", b.headline, { hint: "Tap me again to stop." }); caption = true; }
        else if (canTalk) say(f, "Hoo!", "Okay, I’ll stop there.");
        else say(f, "Today’s briefing", b.headline, { href: "#brief" });  // this browser cannot read aloud: point at the card
        return;
      }
      play(f, "hop", 550);
      if (f.dataset.title) say(f, "Hoo! Today’s top pick", f.dataset.title, { href: f.dataset.href });
      else say(f, "Hoo!", "Nothing new yet. Come back after the morning run.");
    },
  };

  scene.addEventListener("click", (e) => {
    const goLink = e.target.closest(".c1-go");
    if (goLink) {  // the card: in we go
      const f = scene.querySelector(`a.c1-obj[data-k="${bubble.dataset.for}"]`);
      if (f && f.dataset.k === "door" && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); go(f); }
      return;
    }
    if (e.target.closest(".c1-bubble a")) return;  // any other link inside the bubble just navigates
    const f = e.target.closest("button.c1-obj, a.c1-obj");
    if (!f) { bubble.hidden = true; delete bubble.dataset.for; return; }
    const trick = TRICKS[f.dataset.k];
    if (trick) { trick(f); return; }
    if (e.metaKey || e.ctrlKey || e.shiftKey || !f.href) return;  // a new tab: plain navigation
    e.preventDefault();
    if (!bubble.hidden && bubble.dataset.for === f.dataset.k) { go(f); return; }  // its card is open: a second tap goes in
    play(f, "poke", 450);
    card(f);
    if (e.detail === 0) { const a = bubble.querySelector(".c1-go"); if (a) a.focus({ preventScroll: true }); }  // keyboard: on to the card
  });

  // the owl talks whenever the briefing is being read, whoever started it (owl, Listen button or brand);
  // briefing.js marks the card with .speaking for as long as it reads
  const brief = document.getElementById("brief");
  if (brief && owl) new MutationObserver(() => {
    const on = brief.classList.contains("speaking");
    owl.classList.toggle("talking", on);
    if (!on && caption) bubble.hidden = true;
  }).observe(brief, { attributes: true, attributeFilter: ["class"] });

  // and blinks now and then
  (function blink() {
    setTimeout(() => {
      if (owl && shown() && !still() && !document.hidden && !owl.classList.contains("talking")) {
        owl.classList.add("blink");
        setTimeout(() => owl.classList.remove("blink"), 150);
      }
      blink();
    }, 2600 + Math.random() * 5200);
  })();

  // the arcade's attract screen: your best Minesweeper time at the level you last played (apps/games, localStorage)
  const best = scene.querySelector(".c1-best");
  if (best) {
    const level = stored("pa.minesweeper.level") || "beginner", t = stored("pa.minesweeper.best." + level);
    if (typeof t === "number" && t > 0) {
      best.textContent = "BEST " + (t >= 60 ? `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}` : t + "s");
      best.hidden = false;
    }
  }

  // coming back with the Back button shows the lab again, with the door shut and no card open
  // Active mode: a Board button beside the chat's show/hide button opens the Board and Ideas on the lab, in the chat's
  // look (owner, 2026-11-14). The same lists as Dev → Board (board.js fills them), moved here, so replies work as there.
  // these set up the owl's mode on the lab: now if the chat is already there, else when briefing.js moves it there
  // (pa:active), so a browser new to the mode gets them too; each runs to completion once (back end's catch, 2026-12-04)
  function labOnce(fn) {
    let done = false;
    const run = () => { if (!done && fn() !== false) done = true; };
    run();
    document.addEventListener("pa:active", (e) => { if (e.detail && e.detail.on) setTimeout(run, 0); });
  }
  labOnce(function board() {
    if (!document.documentElement.classList.contains("pa-active") || !scene.querySelector(":scope>.brief.act")) return false;
    const lists = [document.getElementById("board"), document.getElementById("ideas")];
    if (lists.some((x) => !x)) return false;
    const wrap = document.createElement("div");
    wrap.className = "c1-board"; wrap.hidden = true; wrap.setAttribute("aria-label", "Board and Ideas");
    lists.forEach((x) => wrap.appendChild(x));
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "act-boardbtn"; btn.setAttribute("aria-pressed", "false"); btn.setAttribute("aria-label", "Open the Board"); btn.title = "Board and Ideas";
    btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><rect x="6.5" y="8" width="4.5" height="4.5" rx=".5"/><rect x="13" y="8" width="4.5" height="7" rx=".5"/><path d="M6.5 16.5h4.5"/></svg>';
    scene.append(wrap, btn);
    const sw = document.getElementById("bb-switch");
    const mark = () => btn.classList.toggle("has-new", !!(sw && sw.querySelector(".star")) && wrap.hidden);
    if (sw) new MutationObserver(mark).observe(sw, { subtree: true, childList: true });
    mark();
    // the Board and the chat are one switch (owner, 2026-11-14): one shows at a time. Opening the Board lays the chat
    // aside and its button reads "off"; the chat's button, pressed then, closes the Board and brings the chat back
    const eye = document.getElementById("act-eye"), chat = scene.querySelector(":scope>.brief.act");
    const eyeShows = (on) => { if (!eye) return; eye.setAttribute("aria-pressed", on ? "false" : "true");
      eye.setAttribute("aria-label", on ? "Hide the chat" : "Show the chat"); eye.title = eye.getAttribute("aria-label"); };
    const setBoard = (open) => {
      wrap.hidden = !open; scene.classList.toggle("board-open", open);
      btn.setAttribute("aria-pressed", String(open)); btn.setAttribute("aria-label", open ? "Back to the chat" : "Open the Board");
      if (open && window.paBoard) { window.paBoard.show("ideas"); window.paBoard.show("board"); }  // both count as seen
      if (open) wrap.scrollTop = 0;
      eyeShows(!open && !chat.classList.contains("act-hidden"));
      mark();
    };
    btn.addEventListener("click", () => setBoard(wrap.hidden));
    if (eye) eye.addEventListener("click", (e) => {  // registered before briefing.js's own handler, so it runs first
      if (wrap.hidden) return;
      setBoard(false);
      if (!chat.classList.contains("act-hidden")) e.stopImmediatePropagation();  // the chat is already on: just show it
    });
  });
  // the Active bar's status rolls through what the owl does and what you can do here, 3 s each (owner, 2026-11-25).
  // The live state (Listening for news, Thinking it over…, 5 thoughts today) comes first, and Thinking holds still.
  labOnce(function roll() {
    const st = document.getElementById("act-st"), bar = document.getElementById("act-bar");
    if (!st || !bar || !document.documentElement.classList.contains("pa-active")) return false;
    const TIPS = ["Reading your mail", "Watching your day", "Tracking markets", "Finding papers",  // short: they share the row with the switch
      "Photo to event", "Tap a reply to rate", "Ask for a new look"];
    const box = document.createElement("span"); box.className = "act-roll"; box.setAttribute("aria-hidden", "true");
    let cur = document.createElement("span"); box.appendChild(cur); st.after(box); bar.classList.add("has-roll");
    let i = 0, timer = 0;
    const live = () => st.textContent.trim() || "Listening for news";
    const still = () => /thinking|past chat/i.test(live());
    function show(text) {
      if (cur.textContent === text) return;
      const next = document.createElement("span"), old = cur; next.textContent = text; next.className = "in"; box.appendChild(next);
      cur = next;
      requestAnimationFrame(() => requestAnimationFrame(() => { next.className = ""; old.className = "out"; }));
      setTimeout(() => old.remove(), 450);
    }
    function tick() { const list = [live(), ...TIPS]; if (still()) { show(live()); i = 0; return; } i = (i + 1) % list.length; show(list[i]); }
    cur.textContent = live();
    new MutationObserver(() => { if (still() || i === 0) { show(live()); i = 0; } }).observe(st, { childList: true, characterData: true, subtree: true });
    const start = () => { clearInterval(timer); timer = setInterval(tick, 3000); };
    start(); document.addEventListener("visibilitychange", () => { if (document.hidden) clearInterval(timer); else start(); });
  });
  // the model switch shows only the current choice (Auto, or the model with its version and effort), sized to it; the
  // full list (Auto · Opus or Sonnet …) opens from the real select laid over it (owner, 2026-11-25)
  labOnce(function pickLabel() {
    const sel = document.getElementById("act-pick"); if (!sel || sel.parentElement.classList.contains("act-pickwrap")) return;
    const wrap = document.createElement("span"), lab = document.createElement("span");
    wrap.className = "act-pickwrap"; lab.className = "act-picklab"; lab.setAttribute("aria-hidden", "true");
    sel.before(wrap); wrap.append(lab, sel);
    const paint = () => { const o = sel.options[sel.selectedIndex]; lab.textContent = o ? o.text.replace(/^Auto · .*/, "Auto") : ""; };
    sel.addEventListener("change", paint); paint();
    new MutationObserver(paint).observe(sel, { attributes: true, childList: true, subtree: true });
    let v = sel.value; setInterval(() => { if (sel.value !== v) { v = sel.value; paint(); } }, 500);  // briefing.js sets the value without an event
  });
  // History and past chats on the lab show where the messages are; the composer and the bar stay, and a pill at the top
  // (or sending, or New) goes back to the live chat (owner, 2026-11-25)
  labOnce(function back() {
    const chat = scene.querySelector(":scope>.brief.act"); if (!chat) return false;
    const log = document.getElementById("brief-log"), hist = document.getElementById("brief-hist"), backBtn = document.getElementById("act-back");
    const pill = document.createElement("button"); pill.type = "button"; pill.className = "act-backpill"; pill.textContent = "× Back to chat";
    const bq = chat.querySelector(".bq"); if (bq && log) bq.insertBefore(pill, bq.firstChild);
    const leave = () => {
      if (chat.classList.contains("past") && backBtn) backBtn.click();
      if (hist) hist.hidden = true; chat.classList.remove("hist-open");
    };
    pill.addEventListener("click", leave);
    const form = document.getElementById("brief-form"); if (form) form.addEventListener("submit", () => { if (chat.classList.contains("past") || chat.classList.contains("hist-open")) leave(); }, true);
    const nw = document.getElementById("act-refresh"); if (nw) nw.addEventListener("click", () => { if (chat.classList.contains("past")) leave(); }, true);
  });
  // Active mode stretches the lab down to the section bar (scene.css); it needs to know where the lab starts
  // Active mode fills the screen between the tabs and the section bar with the lab (scene.css): where it starts, and
  // how much the bottom bar keeps
  const top = () => {
    const st = document.documentElement.style;
    st.setProperty("--c1top", Math.round(scene.getBoundingClientRect().top + scrollY) + "px");
    const nav = document.querySelector("nav.sections");
    st.setProperty("--c1bot", nav ? Math.ceil(nav.getBoundingClientRect().height) + "px" : getComputedStyle(document.body).paddingBottom);
    st.setProperty("--vh", innerHeight + "px");
  };
  top(); addEventListener("resize", top); addEventListener("load", top);
  addEventListener("pageshow", () => {
    scene.querySelectorAll(".open").forEach((f) => f.classList.remove("open"));
    bubble.hidden = true; delete bubble.dataset.for;
  });
})();
