// Cyber, page furniture (owner, 2026-12-11: the Lab Overview's look on every page). Loaded by base.html only in the Cyber
// style. The page's title and lead become a HUD panel (the emblem, the title, a clock, a scan line), a decorative trace
// runs under it, and the page's sections take turns at four neon colours (style-cyber.css). Decoration only: nothing is
// read or sent, and the Lab Overview, which draws its own, is left alone.
(function () {
  if (document.documentElement.dataset.style !== "cyber" || document.querySelector(".lx")) return;
  function run() {
    var main = document.querySelector("main"), h1 = main && main.querySelector("h1");
    if (!h1 || h1.closest(".cy-hud")) return;
    var hud = document.createElement("header"); hud.className = "cy-hud";
    hud.innerHTML = '<i class="cy-scan" aria-hidden="true"></i>' +
      '<svg class="cy-logo" viewBox="0 0 64 64" aria-hidden="true"><polygon class="hex" points="32,3 57,17.5 57,46.5 32,61 7,46.5 7,17.5"/>' +
      '<circle class="ring" cx="32" cy="32" r="25"/><g class="orb"><ellipse cx="32" cy="32" rx="22" ry="8"/><circle cx="54" cy="32" r="2"/></g>' +
      '<rect class="pad" x="15" y="25" width="12" height="14" rx="2"/><rect class="pad" x="37" y="25" width="12" height="14" rx="2"/>' +
      '<path class="jj" d="M27 32h10M32 28v8"/><circle class="core" cx="32" cy="32" r="1.8"/></svg>' +
      '<div class="cy-tt"></div><span class="cy-clock" aria-hidden="true"></span>';
    h1.parentNode.insertBefore(hud, h1);
    var tt = hud.querySelector(".cy-tt"); tt.appendChild(h1);
    var sub = tt.nextSibling && null; var nx = hud.nextElementSibling;
    if (nx && nx.matches("p.sub")) tt.appendChild(nx);
    var sc = document.createElement("div"); sc.className = "cy-scope"; sc.setAttribute("aria-hidden", "true");
    sc.innerHTML = '<b>' + (h1.textContent || "").trim().split(/\s+/)[0].toUpperCase().slice(0, 14) + ' // SIGNAL</b>' +
      '<svg viewBox="0 0 800 40" preserveAspectRatio="none"><path d="M0,20.0 L4,23.2 L8,26.2 L12,28.8 L16,30.8 L20,32.1 L24,32.6 L28,32.2 L32,31.1 L36,29.3 L40,27.0 L44,24.3 L48,21.4 L52,18.6 L56,16.0 L60,13.8 L64,12.1 L68,11.0 L72,10.5 L76,10.7 L80,11.5 L84,12.7 L88,14.4 L92,16.2 L96,18.1 L100,20.0 L104,21.7 L108,23.1 L112,24.1 L116,24.8 L120,25.1 L124,25.0 L128,24.6 L132,23.9 L136,23.1 L140,22.2 L144,21.3 L148,20.4 L152,19.6 L156,19.0 L160,18.6 L164,18.3 L168,18.2 L172,18.2 L176,18.3 L180,18.5 L184,18.7 L188,19.0 L192,19.4 L196,19.7 L200,20.0 L204,20.3 L208,20.6 L212,21.0 L216,21.3 L220,21.5 L224,21.7 L228,21.8 L232,21.8 L236,21.7 L240,21.4 L244,21.0 L248,20.4 L252,19.6 L256,18.7 L260,17.8 L264,16.9 L268,16.1 L272,15.4 L276,15.0 L280,14.9 L284,15.2 L288,15.9 L292,16.9 L296,18.3 L300,20.0 L304,21.9 L308,23.8 L312,25.6 L316,27.3 L320,28.5 L324,29.3 L328,29.5 L332,29.0 L336,27.9 L340,26.2 L344,24.0 L348,21.4 L352,18.6 L356,15.7 L360,13.0 L364,10.7 L368,8.9 L372,7.8 L376,7.4 L380,7.9 L384,9.2 L388,11.2 L392,13.8 L396,16.8 L400,20.0 L404,23.2 L408,26.2 L412,28.8 L416,30.8 L420,32.1 L424,32.6 L428,32.2 L432,31.1 L436,29.3 L440,27.0 L444,24.3 L448,21.4 L452,18.6 L456,16.0 L460,13.8 L464,12.1 L468,11.0 L472,10.5 L476,10.7 L480,11.5 L484,12.7 L488,14.4 L492,16.2 L496,18.1 L500,20.0 L504,21.7 L508,23.1 L512,24.1 L516,24.8 L520,25.1 L524,25.0 L528,24.6 L532,23.9 L536,23.1 L540,22.2 L544,21.3 L548,20.4 L552,19.6 L556,19.0 L560,18.6 L564,18.3 L568,18.2 L572,18.2 L576,18.3 L580,18.5 L584,18.7 L588,19.0 L592,19.4 L596,19.7 L600,20.0 L604,20.3 L608,20.6 L612,21.0 L616,21.3 L620,21.5 L624,21.7 L628,21.8 L632,21.8 L636,21.7 L640,21.4 L644,21.0 L648,20.4 L652,19.6 L656,18.7 L660,17.8 L664,16.9 L668,16.1 L672,15.4 L676,15.0 L680,14.9 L684,15.2 L688,15.9 L692,16.9 L696,18.3 L700,20.0 L704,21.9 L708,23.8 L712,25.6 L716,27.3 L720,28.5 L724,29.3 L728,29.5 L732,29.0 L736,27.9 L740,26.2 L744,24.0 L748,21.4 L752,18.6 L756,15.7 L760,13.0 L764,10.7 L768,8.9 L772,7.8 L776,7.4 L780,7.9 L784,9.2 L788,11.2 L792,13.8 L796,16.8 L800,20.0"/></svg>';
    hud.after(sc);
    var clock = hud.querySelector(".cy-clock");
    (function tick() { try { clock.textContent = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); } catch (e) {} setTimeout(tick, 1000); })();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
