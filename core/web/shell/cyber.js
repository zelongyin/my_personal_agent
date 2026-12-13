// Cyber, page furniture (owner, 2026-12-11: the Lab Overview's look on every page). Loaded by base.html only in the Cyber
// style. The page's title and lead become a HUD panel (the emblem, the title, a clock, a scan line), a decorative trace
// runs under it, and the page's sections take turns at four neon colours (style-cyber.css). Decoration only: nothing is
// read or sent, and the Lab Overview, which draws its own, is left alone.
(function () {
  if (document.documentElement.dataset.style !== "cyber" || document.querySelector(".lx")) return;

  // one emblem per page (owner, 2026-12-11: "give some varieties"): the same hex frame, a different animated glyph inside
  var HEX = '<polygon class="hex" points="32,3 57,17.5 57,46.5 32,61 7,46.5 7,17.5"/><circle class="ring" cx="32" cy="32" r="25"/>';
  var G = {
    transmon: '<g class="orb"><ellipse cx="32" cy="32" rx="22" ry="8"/><circle cx="54" cy="32" r="2"/></g><rect class="pad" x="15" y="25" width="12" height="14" rx="2"/><rect class="pad" x="37" y="25" width="12" height="14" rx="2"/><path class="jj" d="M27 32h10M32 28v8"/><circle class="core" cx="32" cy="32" r="1.8"/>',
    radar: '<circle class="ln" cx="32" cy="32" r="16"/><circle class="ln" cx="32" cy="32" r="9"/><g class="sweep"><path class="beam" d="M32 32L32 14A18 18 0 0 1 46 21Z"/></g><circle class="blip" cx="40" cy="25" r="1.8"/><circle class="blip b2" cx="24" cy="38" r="1.5"/>',
    atom: '<g class="spin3"><ellipse class="ln" cx="32" cy="32" rx="18" ry="6"/><ellipse class="ln" cx="32" cy="32" rx="18" ry="6" transform="rotate(60 32 32)"/><ellipse class="ln" cx="32" cy="32" rx="18" ry="6" transform="rotate(120 32 32)"/></g><circle class="core" cx="32" cy="32" r="3"/>',
    candles: '<path class="ln" d="M14 46h36"/><g class="c1"><path class="wick" d="M20 18v28"/><rect class="up" x="17" y="24" width="6" height="14"/></g><g class="c2"><path class="wick" d="M32 14v26"/><rect class="dn" x="29" y="20" width="6" height="12"/></g><g class="c3"><path class="wick" d="M44 12v24"/><rect class="up" x="41" y="16" width="6" height="12"/></g>',
    calendar: '<rect class="ln" x="16" y="18" width="32" height="28" rx="2"/><path class="ln" d="M16 26h32M23 14v8M41 14v8"/><rect class="today" x="35" y="31" width="7" height="7"/><path class="tick" d="M21 34h6M21 40h10"/>',
    mail: '<rect class="ln" x="15" y="20" width="34" height="24" rx="2"/><path class="flap" d="M15 21l17 13 17-13"/><circle class="blip" cx="48" cy="20" r="3"/>',
    gear: '<g class="spin3"><circle class="ln" cx="32" cy="32" r="9"/><path class="ln" d="M32 15v6M32 43v6M15 32h6M43 32h6M20 20l4 4M40 40l4 4M20 44l4-4M40 24l4-4"/></g><circle class="core" cx="32" cy="32" r="2.5"/>',
    wafer: '<g class="spin3"><path class="ln" d="M32 14a18 18 0 1 1-5 .7L32 18z"/><path class="die" d="M24 24h5v5h-5zM31 24h5v5h-5zM38 24h4v5h-4zM24 31h5v5h-5zM31 31h5v5h-5zM38 31h4v5h-4zM24 38h5v4h-5zM31 38h5v4h-5z"/></g><path class="beamv" d="M32 6v26"/>',
    fridge: '<path class="ln" d="M18 16h28M21 24h22M24 32h16M27 40h10"/><path class="flowv" d="M32 16v30"/><circle class="core" cx="32" cy="48" r="2.5"/>',
    circuit: '<path class="ln" d="M12 40h12l5-9h9l5-12h9"/><path class="run" d="M12 40h12l5-9h9l5-12h9"/><circle class="ln" cx="12" cy="40" r="2"/><circle class="ln" cx="52" cy="19" r="2"/>',
    terminal: '<rect class="ln" x="14" y="18" width="36" height="28" rx="2"/><path class="ln" d="M20 28l5 4-5 4"/><path class="cursor" d="M29 38h8"/>',
    book: '<path class="ln" d="M32 20c-5-3-11-3-16-1v26c5-2 11-2 16 1 5-3 11-3 16-1V19c-5-2-11-2-16 1zM32 20v26"/><path class="tick" d="M20 26h8M20 31h8M36 26h8M36 31h8"/>',
    pad: '<rect class="ln" x="13" y="24" width="38" height="18" rx="9"/><path class="ln" d="M22 29v8M18 33h8"/><circle class="blip" cx="41" cy="31" r="2"/><circle class="blip b2" cx="45" cy="35" r="2"/>'
  };
  var BY = { home: "transmon", news: "radar", research: "atom", markets: "candles", work: "calendar", settings: "gear", chips: "wafer", fridges: "fridge",
    sop: "circuit", recipes: "circuit", feedback: "terminal", furniture: "terminal", history: "terminal", notes: "book", devices: "book", blog: "book",
    games: "pad", board: "terminal" };
  function logo() {
    var tab = document.body.dataset.tab || "", k = BY[tab] || (/mailbox/.test(location.pathname) ? "mail" : "transmon");
    if (tab === "work" && /mailbox/.test(location.pathname)) k = "mail";
    return '<svg class="cy-logo g-' + k + '" viewBox="0 0 64 64" aria-hidden="true">' + HEX + G[k] + "</svg>";
  }

  // the strip under the title differs by page (owner, 2026-12-11: "stop adding a signal panel on every page"): a level
  // meter, a scrolling code stream, the day's hours with now lit, a wave, or nothing
  var WAVE = "M0,20.0 L4,23.2 L8,26.2 L12,28.8 L16,30.8 L20,32.1 L24,32.6 L28,32.2 L32,31.1 L36,29.3 L40,27.0 L44,24.3 L48,21.4 L52,18.6 L56,16.0 L60,13.8 L64,12.1 L68,11.0 L72,10.5 L76,10.7 L80,11.5 L84,12.7 L88,14.4 L92,16.2 L96,18.1 L100,20.0 L104,21.7 L108,23.1 L112,24.1 L116,24.8 L120,25.1 L124,25.0 L128,24.6 L132,23.9 L136,23.1 L140,22.2 L144,21.3 L148,20.4 L152,19.6 L156,19.0 L160,18.6 L164,18.3 L168,18.2 L172,18.2 L176,18.3 L180,18.5 L184,18.7 L188,19.0 L192,19.4 L196,19.7 L200,20.0 L204,20.3 L208,20.6 L212,21.0 L216,21.3 L220,21.5 L224,21.7 L228,21.8 L232,21.8 L236,21.7 L240,21.4 L244,21.0 L248,20.4 L252,19.6 L256,18.7 L260,17.8 L264,16.9 L268,16.1 L272,15.4 L276,15.0 L280,14.9 L284,15.2 L288,15.9 L292,16.9 L296,18.3 L300,20.0 L304,21.9 L308,23.8 L312,25.6 L316,27.3 L320,28.5 L324,29.3 L328,29.5 L332,29.0 L336,27.9 L340,26.2 L344,24.0 L348,21.4 L352,18.6 L356,15.7 L360,13.0 L364,10.7 L368,8.9 L372,7.8 L376,7.4 L380,7.9 L384,9.2 L388,11.2 L392,13.8 L396,16.8 L400,20.0 L404,23.2 L408,26.2 L412,28.8 L416,30.8 L420,32.1 L424,32.6 L428,32.2 L432,31.1 L436,29.3 L440,27.0 L444,24.3 L448,21.4 L452,18.6 L456,16.0 L460,13.8 L464,12.1 L468,11.0 L472,10.5 L476,10.7 L480,11.5 L484,12.7 L488,14.4 L492,16.2 L496,18.1 L500,20.0 L504,21.7 L508,23.1 L512,24.1 L516,24.8 L520,25.1 L524,25.0 L528,24.6 L532,23.9 L536,23.1 L540,22.2 L544,21.3 L548,20.4 L552,19.6 L556,19.0 L560,18.6 L564,18.3 L568,18.2 L572,18.2 L576,18.3 L580,18.5 L584,18.7 L588,19.0 L592,19.4 L596,19.7 L600,20.0 L604,20.3 L608,20.6 L612,21.0 L616,21.3 L620,21.5 L624,21.7 L628,21.8 L632,21.8 L636,21.7 L640,21.4 L644,21.0 L648,20.4 L652,19.6 L656,18.7 L660,17.8 L664,16.9 L668,16.1 L672,15.4 L676,15.0 L680,14.9 L684,15.2 L688,15.9 L692,16.9 L696,18.3 L700,20.0 L704,21.9 L708,23.8 L712,25.6 L716,27.3 L720,28.5 L724,29.3 L728,29.5 L732,29.0 L736,27.9 L740,26.2 L744,24.0 L748,21.4 L752,18.6 L756,15.7 L760,13.0 L764,10.7 L768,8.9 L772,7.8 L776,7.4 L780,7.9 L784,9.2 L788,11.2 L792,13.8 L796,16.8 L800,20.0";
  var STRIP = { news: "bars", markets: "bars", research: "ids", work: "hours", feedback: "stream", furniture: "stream", history: "stream",
    fridges: "wave", chips: "bars", sop: "stream", overview: "", home: "", settings: "" };
  function strip(tab, h1) {
    var kind = tab in STRIP ? STRIP[tab] : "bars"; if (!kind) return null;
    var d = document.createElement("div"); d.className = "cy-strip cy-" + kind; d.setAttribute("aria-hidden", "true");
    if (kind === "wave") d.innerHTML = '<svg viewBox="0 0 800 40" preserveAspectRatio="none"><path d="' + WAVE + '"/></svg>';
    if (kind === "bars") { var s = ""; for (var k = 0; k < 32; k++) s += '<i style="--k:' + k + ';--h:' + (25 + ((k * 37) % 70)) + '%"></i>'; d.innerHTML = s; }
    if (kind === "stream") { var h = ""; for (var n = 0; n < 60; n++) h += (n * 2654435761 >>> 0).toString(16).slice(0, 4) + " "; d.innerHTML = "<span>" + h + h + "</span>"; }
    if (kind === "ids") {  // a ticker of paper-like ids, decorative
      var z = ""; for (var q = 0; q < 40; q++) z += "2612." + String(10000 + ((q * 7919) % 89999)).slice(0, 5) + "  ";
      d.innerHTML = "<span>" + z + z + "</span>";
    }
    if (kind === "hours") {
      var now = new Date().getHours(), x = "";
      for (var hr = 0; hr < 24; hr++) x += '<i class="' + (hr < now ? "past" : hr === now ? "now" : "") + '">' + (hr % 6 === 0 ? "<b>" + String(hr).padStart(2, "0") + "</b>" : "") + "</i>";
      d.innerHTML = x;
    }
    return d;
  }
  function run() {
    var main = document.querySelector("main"), h1 = main && main.querySelector("h1");
    if (!h1 || h1.closest(".cy-hud")) return;
    if (!h1.textContent.trim()) return;
    var hud = document.createElement("header"); hud.className = "cy-hud";
    hud.innerHTML = '<i class="cy-scan" aria-hidden="true"></i>' +
      logo() +
      '<div class="cy-tt"></div><span class="cy-clock" aria-hidden="true"></span>';
    h1.parentNode.insertBefore(hud, h1);
    var tt = hud.querySelector(".cy-tt"); tt.appendChild(h1);
    var sub = tt.nextSibling && null; var nx = hud.nextElementSibling;
    if (nx && nx.matches("p.sub")) tt.appendChild(nx);
    // a page that hides its title in one view (Beamwrite's write) shows that view's own heading in the panel instead
    var alt = document.createElement("div"); alt.className = "cy-alt"; alt.hidden = true; tt.insertBefore(alt, tt.firstChild);
    function sync() {
      var off = h1.hidden || getComputedStyle(h1).display === "none", h2 = null;
      if (off) h2 = Array.prototype.find.call(main.querySelectorAll("h2"), function (x) { return !x.closest(".cy-hud") && (x.offsetParent || x.classList.contains("cy-dup")) && x.textContent.trim(); });
      main.querySelectorAll(".cy-dup").forEach(function (x) { if (x !== h2) x.classList.remove("cy-dup"); });
      if (h2) h2.classList.add("cy-dup");  // the panel shows it, so the page copy steps aside
      alt.hidden = !off; alt.textContent = h2 ? h2.textContent.trim() : "";
      hud.hidden = off && !h2;
    }
    new MutationObserver(function () { requestAnimationFrame(sync); }).observe(main, { attributes: true, attributeFilter: ["hidden"], subtree: true, childList: true, characterData: true });
    sync();
    var sc = strip(document.body.dataset.tab || "", h1);
    if (sc) hud.appendChild(sc);  // inside the title panel, along its foot (owner, 2026-12-11: "joined ... to look integrated")
    var clock = hud.querySelector(".cy-clock");
    // seconds while the panel moves; once the page holds still (app.js, pa-still) minutes, redrawn once a minute (power)
    var ct = 0;
    function tick() {
      clearTimeout(ct);
      var still = document.documentElement.classList.contains("pa-still"), now = new Date();
      try { clock.textContent = now.toLocaleTimeString("en-GB", still ? { hour: "2-digit", minute: "2-digit" } : { hour: "2-digit", minute: "2-digit", second: "2-digit" }); } catch (e) {}
      ct = setTimeout(tick, still ? (60 - now.getSeconds()) * 1000 : 1000);
    }
    tick();
    document.addEventListener("visibilitychange", function () { if (!document.hidden) setTimeout(tick, 50); });  // seconds again on return
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
