// Cryo lab, scene v1 (Pixel-tech only). Tap a room's object: it zooms toward you, then the room opens (the door swings
// open onto the Wiki). The rest do tricks: the owl reads the morning briefing, or shows today's top pick; the fridge
// reports its temperature; the crest, sphere, crystals, coins and mug have their own small moves. The reading itself
// is apps/briefing/static/briefing.js (window.paBriefing); here the owl only captions it and talks along.
(function () {
  const scene = document.querySelector(".c1");
  if (!scene) return;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const shown = () => scene.offsetParent !== null;  // the scene is display:none outside Pixel-tech or when switched off
  const bubble = scene.querySelector(".c1-bubble");
  const owl = scene.querySelector('[data-k="owl"]');
  const crest = scene.querySelector('[data-k="z"]');
  const who = (crest && crest.dataset.name) || "Your agent";  // config owner.agent_name, via scene.html
  const canTalk = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let hide, caption = false;  // caption: the bubble is showing the briefing being read

  function say(el, title, body, { href, hint } = {}) {
    bubble.innerHTML = `<b>${esc(title)}</b>` + (href ? `<a href="${esc(href)}">${esc(body)}</a>` : esc(body)) + (hint ? `<small>${esc(hint)}</small>` : "");
    caption = false;
    bubble.hidden = false;
    const s = scene.getBoundingClientRect(), r = el.getBoundingClientRect();
    const left = r.left - s.left + r.width / 2 - bubble.offsetWidth / 2;
    bubble.style.left = Math.max(8, Math.min(s.width - bubble.offsetWidth - 8, left)) + "px";
    const above = r.top - s.top - bubble.offsetHeight - 10;
    bubble.style.top = (above >= 8 ? above : Math.min(s.height - bubble.offsetHeight - 8, r.bottom - s.top + 10)) + "px";  // below if no room above
    clearTimeout(hide);
    hide = setTimeout(() => (bubble.hidden = true), 8000);
  }
  function play(el, cls, ms) {
    el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
    setTimeout(() => el.classList.remove(cls), ms);
  }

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
    if (e.target.closest(".c1-bubble a")) return;  // a link inside the bubble just navigates
    const f = e.target.closest("button.c1-obj, a.c1-obj");
    if (!f) { bubble.hidden = true; return; }
    const trick = TRICKS[f.dataset.k];
    if (trick) { trick(f); return; }
    if (still() || e.metaKey || e.ctrlKey || e.shiftKey || !f.href) return;  // plain navigation
    e.preventDefault();
    bubble.hidden = true;
    if (f.dataset.k === "door") {  // the door swings open, then the Wiki
      f.classList.add("open");
      setTimeout(() => { location.href = f.href; }, 520);
      return;
    }
    const r = f.getBoundingClientRect();
    const s = Math.min(innerWidth / r.width, innerHeight / r.height) * 0.85;
    f.style.setProperty("--zoom", `translate(${innerWidth / 2 - (r.left + r.width / 2)}px, ${innerHeight / 2 - (r.top + r.height / 2)}px) scale(${s})`);
    scene.classList.add("leaving");
    f.classList.add("chosen");
    setTimeout(() => { location.href = f.href; }, 440);
  });

  // the owl talks whenever the briefing is being read, whoever started it (owl, Listen button or brand);
  // briefing.js marks the card with .speaking for as long as it reads
  const card = document.getElementById("brief");
  if (card && owl) new MutationObserver(() => {
    const on = card.classList.contains("speaking");
    owl.classList.toggle("talking", on);
    if (!on && caption) bubble.hidden = true;
  }).observe(card, { attributes: true, attributeFilter: ["class"] });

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
  if (best) try {
    const get = (k) => JSON.parse(localStorage.getItem("pa.minesweeper." + k));
    const level = get("level") || "beginner", t = get("best." + level);
    if (typeof t === "number" && t > 0) {
      best.textContent = "BEST " + (t >= 60 ? `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}` : t + "s");
      best.hidden = false;
    }
  } catch (e) { /* no storage: the arcade just shows its board */ }

  // coming back with the Back button shows the lab again, not the zoomed object or the open door
  addEventListener("pageshow", () => {
    scene.classList.remove("leaving");
    scene.querySelectorAll(".chosen, .open").forEach((f) => f.classList.remove("chosen", "open"));
  });
})();
