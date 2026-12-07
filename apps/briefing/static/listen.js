// Speaking to the owl (owner, 2026-12-07, option A; wiki/notes/owl-voice.md). A 🎤 button beside a message box: the
// browser's own speech recognition writes the words live; when you stop (tap again, or a pause), the house's second
// pass (api/active/voice/clean: Haiku with your names, lab words and tickers) fixes what it misheard. "As heard" puts the
// raw words back. Nothing is sent: you check the box and tap Send. Buttons carry data-listen-for="<textarea id>" and
// data-listen-status="<status line id>"; they show only where the browser can listen.
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var api = (document.body.dataset.root || "") + "api/";
  var PAUSE = 2500;  // ms of quiet after speech that ends a message
  function say(el, text, raw, box, base) {
    if (!el) return;
    el.textContent = text;
    if (raw != null) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "as-heard"; b.textContent = "As heard";
      b.addEventListener("click", function () { box.value = base + raw; box.dispatchEvent(new Event("input", { bubbles: true })); el.textContent = "As heard."; box.focus(); });
      el.appendChild(document.createTextNode(" ")); el.appendChild(b);
    }
  }
  function attach(btn) {
    var box = document.getElementById(btn.dataset.listenFor), st = document.getElementById(btn.dataset.listenStatus || "");
    if (!box || btn.dataset.listenReady) return;
    btn.dataset.listenReady = "1";
    if (!SR) { btn.hidden = true; return; }
    btn.hidden = false;
    var rec = null, base = "", heard = "", live = "", quiet = 0, mine = "";
    function put(v) { box.value = v; mine = v; box.dispatchEvent(new Event("input", { bubbles: true })); }
    function stop() { if (rec) { try { rec.stop(); } catch (e) { /* already ended */ } } }
    function polish(raw) {
      if (raw.split(/\s+/).length < 2) { btn.disabled = false; if (st) st.textContent = ""; return; }
      if (st) st.textContent = "Polishing…";
      fetch(api + "active/voice/clean", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: raw }) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) {
          if (!j || box.value !== mine) { if (st) st.textContent = ""; return; }  // you edited it meanwhile: yours stands
          put(base + j.text);
          if (j.changed) say(st, "Polished.", raw, box, base); else if (st) st.textContent = "";
        })
        .catch(function () { if (st) st.textContent = "Kept as heard (the polish was not reachable)."; })
        .then(function () { btn.disabled = false; box.focus(); });
    }
    btn.addEventListener("click", function () {
      if (rec) { stop(); return; }
      base = box.value ? box.value.replace(/\s*$/, " ") : ""; heard = ""; live = "";
      rec = new SR();
      rec.lang = navigator.language || "en-US"; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 1;
      rec.onresult = function (e) {
        live = "";
        for (var i = e.resultIndex; i < e.results.length; i++) {
          var t = e.results[i][0].transcript;
          if (e.results[i].isFinal) heard += t; else live += t;
        }
        put(base + (heard + live).replace(/^\s+/, ""));
        clearTimeout(quiet); quiet = setTimeout(stop, PAUSE);
      };
      rec.onerror = function (e) {
        var why = { "not-allowed": "the microphone is not allowed here", "service-not-allowed": "this app may not listen; the keyboard's mic still works",
          "no-speech": "nothing was heard", "audio-capture": "no microphone was found" }[e.error] || e.error;
        if (st) st.textContent = "Not listening: " + why + ".";
      };
      rec.onend = function () {
        clearTimeout(quiet); rec = null;
        btn.classList.remove("listening"); btn.setAttribute("aria-pressed", "false"); btn.setAttribute("aria-label", "Speak your message");
        var raw = (heard + live).trim();
        if (raw) { btn.disabled = true; polish(raw); } else if (st && /Listening/.test(st.textContent)) st.textContent = "";
      };
      try { rec.start(); } catch (e) { rec = null; if (st) st.textContent = "Not listening: " + e.message; return; }
      btn.classList.add("listening"); btn.setAttribute("aria-pressed", "true"); btn.setAttribute("aria-label", "Stop and polish");
      if (st) st.textContent = "Listening… tap ■ or pause to finish.";
    });
  }
  function all() { document.querySelectorAll("button[data-listen-for]").forEach(attach); }
  window.paListen = { ok: !!SR, attach: attach, scan: all };
  all();
})();
