// Morning briefing on Home: load briefing.json, show the card, read it aloud on "Listen" or when the brand is tapped.
(function () {
  var box = document.getElementById("brief");
  if (!box) return;
  var root = document.body.dataset.root || "";
  var headline = document.getElementById("brief-headline"), text = document.getElementById("brief-text");
  var dayEl = document.getElementById("brief-day"), btn = document.getElementById("brief-listen"), note = document.getElementById("brief-note");
  var brief = null, utter = null, brand = document.querySelector(".brand");
  var canSpeak = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;

  function pickVoice() {
    var vs = speechSynthesis.getVoices().filter(function (v) { return /^en(-|_)?(US|GB)?/i.test(v.lang); });
    var pref = ["Samantha", "Ava", "Allison", "Google US English", "Microsoft Aria", "Daniel", "Karen"];
    for (var i = 0; i < pref.length; i++) { var v = vs.find(function (x) { return x.name.indexOf(pref[i]) === 0; }); if (v) return v; }
    return vs[0] || null;
  }
  function stop() { if (canSpeak) speechSynthesis.cancel(); box.classList.remove("speaking"); btn.textContent = "Listen"; }
  function speak() {
    if (!brief || !canSpeak) { note.textContent = canSpeak ? "" : "This browser cannot speak."; return; }
    if (speechSynthesis.speaking) { stop(); return; }
    utter = new SpeechSynthesisUtterance(brief.headline + ". " + brief.text);
    var v = pickVoice(); if (v) utter.voice = v;
    utter.rate = 1.0; utter.pitch = 1.0;
    utter.onend = stop; utter.onerror = stop;
    box.classList.add("speaking"); btn.textContent = "Stop";
    speechSynthesis.speak(utter);
  }
  function show(b) {
    brief = b;
    var d = new Date(b.day + "T12:00:00");
    dayEl.textContent = "Briefing · " + d.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });
    headline.textContent = b.headline; text.textContent = b.text;
    box.hidden = false;
    if (!canSpeak) btn.hidden = true;
    if (brand) { brand.title = "Tap to hear today’s briefing"; brand.setAttribute("aria-label", "Zelong’s agent. Tap to hear today’s briefing"); }
  }
  fetch(root + "briefing.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (b) { if (b && b.text) show(b); }).catch(function () {});
  btn.addEventListener("click", speak);
  // Tapping the agent's name on Home shows the briefing and reads it (elsewhere the tap still refreshes the page).
  if (brand) brand.addEventListener("click", function (e) {
    if (!brief) return;
    e.preventDefault(); e.stopImmediatePropagation();
    box.scrollIntoView({ behavior: "smooth", block: "start" });
    speak();
  }, true);
  // The agent figure in the Home scene (scenes/gallery-v1, [data-k="agent"]) also speaks; the scene keeps its own animation.
  document.addEventListener("click", function (e) {
    var f = e.target.closest && e.target.closest('.g1-frame[data-k="agent"]');
    if (!f || !brief) return;
    speak();
  }, true);
  // For the scene's bubble: today's briefing, if any.
  window.paBriefing = { get: function () { return brief; }, speak: speak, stop: stop, speaking: function () { return canSpeak && speechSynthesis.speaking; } };
  if (canSpeak) speechSynthesis.onvoiceschanged = function () {};
})();
