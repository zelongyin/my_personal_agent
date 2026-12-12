// Speaking to the owl (owner, 2026-12-07, option A; wiki/notes/owl-voice.md). A 🎤 button beside a message box: the
// browser's own speech recognition writes the words live; when you stop (tap ■, or a pause), the house's second pass
// (api/active/voice/clean: Haiku with your names, lab words and tickers) fixes what it misheard. "As heard" puts the raw
// words back. Nothing is sent: you check the box and tap Send. Buttons carry data-listen-for="<textarea id>"; they show
// only where the browser can listen. Each button keeps its own status line under its form.
//
// The talk mode (owner, 2026-12-11): a button with data-listen-send also sends what was said through the chat's own form,
// so it shows in the chat as usual, and reads the owl's answer aloud in the voice picked in Settings (Kokoro when the
// house runs it, voice.js). Tapping it while the owl speaks stops the voice and listens again.
//
// The owner's iPhone (2026-12-07): ■ did nothing. Safari's recognizer may never fire `end` after stop(), and the chat's
// footer line, where the status used to go, is redrawn on every refresh. So a session now finishes on our side: ■ ends
// it at once with what was heard (stop(), then abort() if the phone has not answered in a moment), an error ends it, and
// a session that hears nothing for 8 s ends with a hint. The words are rebuilt from all of a session's results each time,
// so a recognizer that repeats finished results cannot double them.
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var api = (document.body.dataset.root || "") + "api/";
  var PAUSE = 2500, GRACE = 1200, DEAF = 8000;  // ms: quiet that ends a message; wait for the phone after ■; nothing heard
  var standalone = window.navigator.standalone === true || (window.matchMedia && matchMedia("(display-mode: standalone)").matches);
  function attach(btn) {
    var box = document.getElementById(btn.dataset.listenFor);
    if (!box || btn.dataset.listenReady) return;
    btn.dataset.listenReady = "1";
    if (!SR) { btn.hidden = true; return; }
    btn.hidden = false;
    var form = btn.closest("form") || box.parentNode, st = document.createElement("p");
    st.className = "mic-st"; st.setAttribute("role", "status"); st.setAttribute("aria-live", "polite");
    form.parentNode.insertBefore(st, form.nextSibling);
    var rec = null, base = "", words = "", mine = "", heardAny = false, done = true, quiet = 0, grace = 0, deaf = 0;
    var talk = !!btn.dataset.listenSend, waiting = false;
    function send() {  // the chat's own Send: the message shows in the chat, and the answer comes back as pa:reply
      if (!box.value.trim()) { say(""); return; }
      waiting = true; say("The owl is answering…");
      if (form.requestSubmit) form.requestSubmit(); else form.dispatchEvent(new Event("submit", { cancelable: true }));
    }
    if (talk) document.addEventListener("pa:reply", function (e) {
      if (!waiting) return;
      waiting = false;
      var d = e.detail || {}, V = window.paVoice;
      if (d.error) { say("Not answered: " + d.error); return; }
      if (!d.text || !V || !V.ok) { say(""); return; }
      say("Speaking… tap to talk again.");
      V.speak(d.text, { onend: function () { if (/Speaking/.test(st.textContent)) say(""); } });
    });
    function say(text, raw) {
      st.textContent = text || "";
      if (raw == null) return;
      var b = document.createElement("button");
      b.type = "button"; b.className = "as-heard"; b.textContent = "As heard";
      b.addEventListener("click", function () { put(base + raw); st.textContent = "As heard."; box.focus(); });
      st.appendChild(document.createTextNode(" ")); st.appendChild(b);
    }
    function put(v) { box.value = v; mine = v; box.dispatchEvent(new Event("input", { bubbles: true })); }
    function look(on) {
      btn.classList.toggle("listening", on); btn.setAttribute("aria-pressed", String(on));
      btn.setAttribute("aria-label", on ? "Stop and polish" : "Speak your message"); btn.title = on ? "Stop" : "Speak";
    }
    function polish(raw) {
      if (raw.split(/\s+/).length < 2) { if (talk) send(); else say(""); return; }
      btn.disabled = true; say("Polishing…");
      fetch(api + "active/voice/clean", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: raw }) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) {
          if (!j) { say("Kept as heard."); return; }
          if (box.value !== mine) { say(""); return; }  // you edited it meanwhile: yours stands
          put(base + j.text);
          if (j.changed) say("Polished.", raw); else say("");
        })
        .catch(function () { say("Kept as heard (the polish was not reachable)."); })
        .then(function () { btn.disabled = false; if (talk) send(); else box.focus(); });
    }
    function finish(why) {  // once per session, whatever the recognizer does or fails to do
      if (done) return;
      done = true;
      clearTimeout(quiet); clearTimeout(grace); clearTimeout(deaf);
      var r = rec; rec = null; look(false); dropMic();
      if (r) { r.onresult = r.onerror = r.onend = r.onstart = null; try { r.abort(); } catch (e) { /* already over */ } }
      var raw = words.replace(/\s+/g, " ").trim();
      if (raw) polish(raw); else { btn.disabled = false; say(why || "Nothing was heard."); }
    }
    function end() {  // ask the phone to finish its last words, and finish ourselves if it does not answer
      if (!rec || done) return;
      look(false); btn.disabled = true; say("Finishing…");  // the tap answers at once
      try { rec.stop(); } catch (e) { /* ended already */ }
      clearTimeout(grace); grace = setTimeout(function () { finish(); }, GRACE);
    }
    /* Ask for the microphone before starting the recognizer. Safari on the owner's phone would start it,
       get no audio and time out with "Nothing was heard" (owner, 2026-12-12), because nothing had ever asked
       for the microphone: the recognizer does not prompt by itself there. getUserMedia does, once, and iOS
       then remembers Allow for the site. We stop the track straight away; we only wanted the permission. */
    /* Every session opens the microphone again and keeps it open until the session ends (owner, 2026-12-12: the second
       tap always heard nothing). On iOS the recognizer gets audio only while the page holds the microphone; asking
       once and closing the track at once worked for the first session only. */
    var asked = false, mic = null;
    function dropMic() { if (mic) { mic.getTracks().forEach(function (t) { t.stop(); }); mic = null; } }
    function withMic(then) {
      if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) { then(); return; }
      if (!asked) say("Asking for the microphone\u2026");
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (s) {
        dropMic(); mic = s;
        asked = true;
        then();
      }).catch(function (err) {
        done = true;
        look(false);
        say(err && err.name === "NotAllowedError"
          ? "The microphone is blocked for this site. Allow it in aA \u2192 Website Settings \u2192 Microphone, then tap again."
          : "No microphone was available.");
      });
    }

    btn.addEventListener("click", function () {
      if (!done) { end(); return; }
      if (talk && window.paVoice) { if (paVoice.speaking()) paVoice.stop(); paVoice.unlock(); }  // this tap lets the answer be heard
      base = box.value ? box.value.replace(/\s*$/, " ") : ""; words = ""; heardAny = false; done = false;
      try {
        rec = new SR();
        rec.lang = navigator.language || "en-US"; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 1;
      } catch (e) { done = true; say("This browser cannot listen here; the keyboard's mic still works."); return; }
      rec.onresult = function (e) {
        var all = "";
        for (var i = 0; i < e.results.length; i++) all += " " + e.results[i][0].transcript;  // the whole session, every time
        all = all.replace(/\s+/g, " ").trim();
        words = all; heardAny = heardAny || !!all;
        put(base + all);
        say("Listening… tap ■ or pause to finish.");
        clearTimeout(deaf); clearTimeout(quiet); quiet = setTimeout(end, PAUSE);
      };
      rec.onerror = function (e) {
        var why = { "not-allowed": "the microphone is not allowed for this site", "service-not-allowed": standalone
          ? "the home-screen app may not listen; try it in Safari, or use the keyboard's mic" : "this browser may not listen here",
          "no-speech": "nothing was heard", "audio-capture": "no microphone was found", "network": "the phone's recognizer is offline" }[e.error];
        if (e.error === "aborted") return;
        finish("Not listening: " + (why || e.error) + ".");
      };
      rec.onend = function () { finish(); };
      withMic(function () { start(); });
    });
    function start() {
      try { rec.start(); } catch (e) { finish("Not listening: " + (e.message || e.name) + "."); return; }
      look(true); say("Listening… tap ■ or pause to finish.");
      deaf = setTimeout(function () {
        if (!heardAny) finish(standalone ? "Nothing reached the page. The home-screen app may not get the microphone: try it in Safari, or use the keyboard's mic."
          : "Nothing was heard. Check the microphone permission, or use the keyboard's mic.");
      }, DEAF);
    }
    document.addEventListener("visibilitychange", function () { if (document.hidden && !done) finish(); });
  }
  function all() { document.querySelectorAll("button[data-listen-for]").forEach(attach); }
  window.paListen = { ok: !!SR, attach: attach, scan: all };
  all();
})();
