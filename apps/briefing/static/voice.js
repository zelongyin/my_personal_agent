/* The owl's speaking voice (apps/briefing): the phone's own voices, so the text never leaves the device and costs nothing.
   One choice per device (localStorage pa.voice, pa.voice.rate, pa.voice.auto), used by the briefing's Listen, the Listen
   on each owl message, new owl messages read aloud while the app is open, and the picker in Settings, Agent.
   Natural voices first: Premium, then Enhanced (on iPhone they are a free download: Settings, Accessibility, Spoken
   Content, Voices, English), then the better standard ones; the novelty and robot voices are left out. */
(function () {
  var ok = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  var ROBOT = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox|Fred|Junior|Ralph|Kathy|Princess|Deranged|Hysterical|Grandma|Grandpa|Rocko|Shelley|Sandy|Flo|Eddy|Reed)\b/i;
  var GOOD = ["Ava", "Zoe", "Evan", "Nathan", "Joelle", "Noelle", "Allison", "Susan", "Tom", "Samantha", "Serena", "Daniel", "Kate",
    "Oliver", "Jamie", "Moira", "Tessa", "Karen", "Google US English", "Google UK English Female", "Microsoft Aria", "Microsoft Jenny", "Microsoft Guy"];
  function tier(v) { var s = v.name + " " + v.voiceURI; return /premium/i.test(s) ? 0 : /enhanced|neural|natural/i.test(s) ? 1 : 2; }
  function good(v) { for (var i = 0; i < GOOD.length; i++) if (v.name.indexOf(GOOD[i]) === 0) return i; return GOOD.length; }
  function label(v) {
    var t = tier(v), q = t === 0 ? "Premium" : t === 1 ? "Enhanced" : "";
    var name = v.name.replace(/\s*\((premium|enhanced)\)\s*/i, "");
    return name + (q ? " · " + q : "") + " · " + (v.lang || "").replace("_", "-");
  }
  var last = [];
  function list() {
    if (!ok) return [];
    var seen = {}, vs = speechSynthesis.getVoices().filter(function (v) { return /^en([-_]|$)/i.test(v.lang) && !ROBOT.test(v.name); });
    vs.sort(function (a, b) { return tier(a) - tier(b) || good(a) - good(b) || a.name.localeCompare(b.name); });
    // iOS lists one voice under several ids (compact and full); one row per name and language, the best kept (sorted first)
    var out = vs.filter(function (v) { var k = label(v); if (seen[k]) return false; seen[k] = 1; return true; })
      .map(function (v) { return { id: v.voiceURI || v.name, label: label(v), tier: tier(v), voice: v }; });
    if (out.length) last = out; else if (last.length) out = last;  // iOS reports no voices for a moment while speaking
    return out;
  }
  function get(k, d) { try { var v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }
  function put(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  function chosen() {  // the saved id, or the same voice under another id (an id from before duplicates were merged)
    var vs = list(), id = get("pa.voice", ""), lab = get("pa.voice.label", "");
    return vs.find(function (x) { return x.id === id; }) || vs.find(function (x) { return lab && x.label === lab; }) || vs[0] || null;
  }
  function rate() { var r = parseFloat(get("pa.voice.rate", "1")); return isNaN(r) ? 1 : Math.min(1.3, Math.max(0.7, r)); }
  // what the voice should not read: emoji, the clock on reminders, list dots, the owl's [react: …] marks
  function clean(t) {
    return String(t || "").replace(/\[react:[^\]]*\]/g, "").replace(/\p{Extended_Pictographic}/gu, "").replace(/️/g, "")
      .replace(/\s+·\s+/g, ", ").replace(/\s+/g, " ").trim();
  }
  var cur = null;
  function stop() { if (ok) speechSynthesis.cancel(); if (cur && cur.onend) { var f = cur.onend; cur = null; f(); } cur = null; }
  function speak(text, opts) {
    opts = opts || {};
    if (!ok) { if (opts.onerror) opts.onerror("This browser cannot speak."); return null; }
    stop();
    var u = new SpeechSynthesisUtterance(clean(text)), c = opts.voice || chosen();
    if (c) { u.voice = c.voice; u.lang = c.voice.lang; }
    u.rate = opts.rate || rate(); u.pitch = 1;
    var me = { onend: opts.onend || null };
    u.onend = u.onerror = function () { if (cur === me) { cur = null; if (me.onend) me.onend(); } };
    cur = me; speechSynthesis.speak(u);
    return u;
  }
  function ready(cb) {  // the list fills in late on some browsers
    if (!ok) { cb(); return; }
    if (speechSynthesis.getVoices().length) { cb(); return; }
    var done = false; function go() { if (!done) { done = true; cb(); } }
    speechSynthesis.addEventListener("voiceschanged", go); setTimeout(go, 1500);
  }
  window.paVoice = { ok: ok, list: list, chosen: chosen, rate: rate,
    set: function (id) { put("pa.voice", id); var v = list().find(function (x) { return x.id === id; }); if (v) put("pa.voice.label", v.label); },
    setRate: function (r) { put("pa.voice.rate", String(r)); }, auto: function () { return get("pa.voice.auto", "0") === "1"; },
    setAuto: function (on) { put("pa.voice.auto", on ? "1" : "0"); }, speak: speak, stop: stop,
    speaking: function () { return ok && speechSynthesis.speaking; }, ready: ready, clean: clean };
})();
