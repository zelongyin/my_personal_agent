// Speak into any text box (owner, 2026-12-16: "a voice button, like a circle, in the lower right corner … across the app").
// A round mic sits at the lower right of every private page, above a page's own round button when it has one (CDB's +).
// Tap a text box, then the mic: the browser's speech recognition writes the words at the cursor live; a pause of 2.5 s,
// or a second tap, ends it. The box gets an input event, so a page saves it as if typed. Nothing is sent anywhere by
// this button; it is a keyboard. It shows only where the browser can listen. The same iPhone lessons as the chat's
// talk button (apps/briefing/static/listen.js): ask for the microphone each time and hold it while listening, and end
// a session on our side when the phone never says it ended.
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR || document.documentElement.classList.contains("pa-public")) return;
  var PAUSE = 2500, GRACE = 1200, DEAF = 8000, KEEP = 60000;  // ms
  var btn = document.createElement("button"), tip = document.createElement("p");
  btn.type = "button"; btn.className = "pa-mic"; btn.setAttribute("aria-label", "Speak into the text box"); btn.setAttribute("aria-pressed", "false");
  btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/></svg>';
  tip.className = "pa-mic-tip"; tip.setAttribute("role", "status"); tip.setAttribute("aria-live", "polite"); tip.hidden = true;
  document.body.append(btn, tip);

  function editable(el) {
    if (!el || el.disabled || el.readOnly) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === "TEXTAREA") return true;
    return el.tagName === "INPUT" && /^(text|search|url|email|tel|)$/.test(el.type);
  }
  var last = null, lastAt = 0;
  document.addEventListener("focusin", function (e) { if (editable(e.target)) { last = e.target; lastAt = Date.now(); } });
  btn.addEventListener("pointerdown", function (e) { e.preventDefault(); });  // keep the box focused and the keyboard up
  btn.addEventListener("mousedown", function (e) { e.preventDefault(); });

  var tipT = 0;
  function say(t, keep) {
    clearTimeout(tipT); tip.textContent = t || ""; tip.hidden = !t;
    if (t && !keep) tipT = setTimeout(function () { tip.hidden = true; }, 3500);
  }
  function look(on) { btn.classList.toggle("listening", on); btn.setAttribute("aria-pressed", String(on)); }

  var rec = null, box = null, before = "", after = "", done = true, quiet = 0, grace = 0, deaf = 0, heard = false, mic = null;
  function dropMic() { if (mic) { mic.getTracks().forEach(function (t) { t.stop(); }); mic = null; } }
  function put(words) {
    var gap = before && !/\s$/.test(before) && words ? " " : "", v = before + gap + words + after;
    if (box.isContentEditable) box.textContent = v; else box.value = v;
    if (!box.isContentEditable && box.setSelectionRange) try { var at = (before + gap + words).length; box.setSelectionRange(at, at); } catch (e) { /* not a caret box */ }
    box.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function finish(why) {
    if (done) return;
    done = true; clearTimeout(quiet); clearTimeout(grace); clearTimeout(deaf);
    var r = rec; rec = null; look(false); dropMic();
    if (r) { r.onresult = r.onerror = r.onend = null; try { r.abort(); } catch (e) { /* over */ } }
    if (box) box.dispatchEvent(new Event("change", { bubbles: true }));
    say(why || (heard ? "" : "Nothing was heard."));
  }
  function end() {
    if (!rec || done) return;
    look(false); say("Finishing…", true);
    try { rec.stop(); } catch (e) { /* ended */ }
    clearTimeout(grace); grace = setTimeout(function () { finish(); }, GRACE);
  }
  btn.addEventListener("click", function () {
    if (!done) { end(); return; }
    var a = document.activeElement;
    box = editable(a) ? a : (last && document.contains(last) && Date.now() - lastAt < KEEP ? last : null);
    if (!box) { say("Tap a text box first, then the mic."); return; }
    var v = box.isContentEditable ? box.textContent : box.value, s = v.length, e = v.length;
    try { if (!box.isContentEditable && box.selectionStart != null) { s = box.selectionStart; e = box.selectionEnd; } } catch (x) { /* no caret */ }
    before = v.slice(0, s); after = v.slice(e); heard = false; done = false;
    try { rec = new SR(); rec.lang = navigator.language || "en-US"; rec.continuous = true; rec.interimResults = true; }
    catch (x) { done = true; say("This browser cannot listen here; the keyboard's mic still works."); return; }
    rec.onresult = function (ev) {
      var all = "";
      for (var i = 0; i < ev.results.length; i++) all += " " + ev.results[i][0].transcript;
      all = all.replace(/\s+/g, " ").trim(); heard = heard || !!all;
      put(all); say("Listening… pause or tap to finish.", true);
      clearTimeout(deaf); clearTimeout(quiet); quiet = setTimeout(end, PAUSE);
    };
    rec.onerror = function (ev) {
      if (ev.error === "aborted") return;
      finish("Not listening: " + ({ "not-allowed": "the microphone is not allowed", "service-not-allowed": "this app may not listen; try Safari or the keyboard's mic",
        "no-speech": "nothing was heard", "audio-capture": "no microphone", "network": "the recognizer is offline" }[ev.error] || ev.error) + ".");
    };
    rec.onend = function () { finish(); };
    var go = function () {
      try { rec.start(); } catch (x) { finish("Not listening: " + (x.message || x.name) + "."); return; }
      look(true); say("Listening… pause or tap to finish.", true);
      deaf = setTimeout(function () { if (!heard) finish("Nothing was heard. Check the microphone permission, or use the keyboard's mic."); }, DEAF);
    };
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) { go(); return; }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (m) { dropMic(); mic = m; if (!done) go(); else dropMic(); })
      .catch(function (err) {
        done = true; look(false);
        say(err && err.name === "NotAllowedError" ? "The microphone is blocked. Allow it in aA → Website Settings → Microphone." : "No microphone was available.");
      });
  });
  document.addEventListener("visibilitychange", function () { if (document.hidden) finish(); });

  // above the keyboard while one is up (iOS overlays it on fixed buttons)
  var vv = window.visualViewport;
  if (vv) {
    var lift = function () { var k = Math.max(0, window.innerHeight - vv.height - vv.offsetTop); document.documentElement.style.setProperty("--pa-kb", k + "px"); document.documentElement.classList.toggle("pa-kb", k > 80); };
    vv.addEventListener("resize", lift); vv.addEventListener("scroll", lift);
  }
})();
