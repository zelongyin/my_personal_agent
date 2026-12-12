/* The owl's speaking voice (apps/briefing): the phone's own voices, so the text never leaves the device and costs nothing.
   One choice per device (localStorage pa.voice, pa.voice.rate, pa.voice.auto), used by the briefing's Listen, the Listen
   on each owl message, new owl messages read aloud while the app is open, and the picker in Settings, Agent.
   Natural voices first: Premium, then Enhanced (on iPhone they are a free download: Settings, Accessibility, Spoken
   Content, Voices, English), then the better standard ones; the novelty and robot voices are left out.
   Kokoro (owner, 2026-12-11): natural voices made on the house's own server (apps/active/kokoro.py, pa-voice) come first
   when it runs; text goes to the house only, a sentence at a time, the next fetched while one plays, and the phone's own
   voice takes over if the house cannot speak. */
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
  // the house's Kokoro voices, remembered so the list is ready at once; refreshed from api/active/kokoro on each load
  var api = ((document.body && document.body.dataset.root) || "") + "api/", kv = [];
  try { kv = JSON.parse(localStorage.getItem("pa.kokoro") || "[]"); } catch (e) { kv = []; }
  fetch(api + "active/kokoro", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
    if (!j) return; kv = j.on ? j.voices : []; try { localStorage.setItem("pa.kokoro", JSON.stringify(kv)); } catch (e) { /* private */ }
  }).catch(function () {});
  function kokoros() { return kv.map(function (v) { return { id: "kokoro:" + v.id, label: v.label + " · Kokoro", tier: -1, kokoro: v.id }; }); }
  function list() {
    if (!ok) return kokoros();
    var seen = {}, vs = speechSynthesis.getVoices().filter(function (v) { return /^en([-_]|$)/i.test(v.lang) && !ROBOT.test(v.name); });
    vs.sort(function (a, b) { return tier(a) - tier(b) || good(a) - good(b) || a.name.localeCompare(b.name); });
    // iOS lists one voice under several ids (compact and full); one row per name and language, the best kept (sorted first)
    var out = vs.filter(function (v) { var k = label(v); if (seen[k]) return false; seen[k] = 1; return true; })
      .map(function (v) { return { id: v.voiceURI || v.name, label: label(v), tier: tier(v), voice: v }; });
    if (out.length) last = out; else if (last.length) out = last;  // iOS reports no voices for a moment while speaking
    return kokoros().concat(out);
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
  var cur = null, au = null;
  var SILENT = "data:audio/mpeg;base64,SUQzBAAAAAAAI1RTU0UAAAAPAAADTGF2ZjYwLjE2LjEwMAAAAAAAAAAAAAAA//OEwAAAAAAAAAAAAEluZm8AAAAPAAAACQAABCAARUVFRUVFRUVFRUVdXV1dXV1dXV1dXXR0dHR0dHR0dHR0i4uLi4uLi4uLi4uioqKioqKioqKiorq6urq6urq6urq60dHR0dHR0dHR0dHo6Ojo6Ojo6Ojo6P//////////////AAAAAExhdmM2MC4zMQAAAAAAAAAAAAAAACQD8AAAAAAAAAQgDeb0IwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//NExAAAAANIAAAAAExBTUUzLjEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExFMAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExKYAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExKwAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExKwAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExKwAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMu//NExKwAAANIAAAAADEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NExKwAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NExKwAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV";
  function stop() {
    if (ok) speechSynthesis.cancel();
    if (au) { au.onended = au.onerror = null; au.pause(); }
    if (cur) cur.stopped = true;
    if (cur && cur.onend) { var f = cur.onend; cur = null; f(); }
    cur = null;
  }
  function pieces(t) {
    // The house makes speech at about real time on its two cores (2026-12-11: a 260-character piece kept the owner
    // waiting 20 s), so the first piece is only the opening phrase, up to about 60 characters (speech in ~3 s), and the
    // rest come in pieces up to 100, each made while the one before plays (longer ones left gaps).
    var out = [], rest = clean(t), first = true;
    while (rest) {
      var cap = first ? 60 : 100, cut = rest.length;
      if (rest.length > cap) {
        var win = rest.slice(0, cap + 1), m = win.search(/[.!?…](\s|$)(?![\s\S]*[.!?…](\s|$))/);
        cut = m > 15 ? m + 1 : -1;
        if (cut < 0) { var c = Math.max(win.lastIndexOf(", "), win.lastIndexOf("; "), win.lastIndexOf(": ")); cut = c > 15 ? c + 1 : win.lastIndexOf(" "); }
        if (cut <= 0) cut = cap;
      } else if (first) {
        var s1 = rest.search(/[.!?…]\s/); if (s1 > 15) cut = s1 + 1;  // a short reply still starts with its first sentence
      }
      out.push(rest.slice(0, cut).trim()); rest = rest.slice(cut).trim(); first = false;
    }
    return out.filter(Boolean);
  }
  function kspeak(text, c, opts) {  // the house's Kokoro voice: one audio element, unlocked by this tap, fed sentence by sentence
    if (!au) au = new Audio();
    au.src = SILENT; var p = au.play(); if (p && p.catch) p.catch(function () {});  // iPhone plays later only if it played now
    var me = { onend: opts.onend || null, stopped: false }, parts = pieces(text), got = [], speed = opts.rate || rate();
    cur = me;
    function want(i) {
      if (got[i] || i >= parts.length) return got[i];
      got[i] = fetch(api + "active/speak", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: parts[i], voice: c.kokoro, speed: speed }) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.blob(); });
      return got[i];
    }
    function done() { if (cur === me) { cur = null; if (me.onend) me.onend(); } }
    function play(i) {
      if (me.stopped) return;
      if (i >= parts.length) return done();
      want(i).then(function (blob) {
        if (me.stopped) return;
        want(i + 1); want(i + 2);  // the next two are made while this one plays: the house has two cores, and one piece
                                   // made at about real time left a pause before each piece (owner, 2026-12-12)
        var url = URL.createObjectURL(blob);
        au.onended = function () { URL.revokeObjectURL(url); play(i + 1); };
        au.onerror = au.onended;
        au.src = url; var q = au.play(); if (q && q.catch) q.catch(function () { au.onended(); });
      }).catch(function () {  // the house could not speak: the phone's own voice says the rest
        if (me.stopped) return;
        cur = null;
        if (ok) speak(parts.slice(i).join(" "), { voice: list().find(function (x) { return !x.kokoro; }), onend: me.onend });
        else done();
      });
    }
    want(0); want(1); play(0);
    return me;
  }
  function speak(text, opts) {
    opts = opts || {};
    var c0 = opts.voice || chosen();
    if (c0 && c0.kokoro) { stop(); return kspeak(text, c0, opts); }
    if (!ok) { if (opts.onerror) opts.onerror("This browser cannot speak."); return null; }
    stop();
    var u = new SpeechSynthesisUtterance(clean(text)), c = c0 && !c0.kokoro ? c0 : null;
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
  window.paVoice = { ok: ok || kv.length > 0, list: list, chosen: chosen, rate: rate,
    set: function (id) { put("pa.voice", id); var v = list().find(function (x) { return x.id === id; }); if (v) put("pa.voice.label", v.label); },
    setRate: function (r) { put("pa.voice.rate", String(r)); }, auto: function () { return get("pa.voice.auto", "0") === "1"; },
    setAuto: function (on) { put("pa.voice.auto", on ? "1" : "0"); }, speak: speak, stop: stop,
    unlock: function () { if (!au) au = new Audio(); au.src = SILENT; var p = au.play(); if (p && p.catch) p.catch(function () {}); },
    speaking: function () { return !!(cur && au && !au.paused) || (ok && speechSynthesis.speaking); }, ready: ready, clean: clean };
})();
