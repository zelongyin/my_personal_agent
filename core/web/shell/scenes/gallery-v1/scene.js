// Gallery wall, scene v1 (Pixel-tech only). Tap a hanging frame: it zooms toward you, then its room opens.
// The ledge pieces talk instead: the owl shows today's top pick, the lab reports its temperature, and the crest reads
// the morning briefing aloud. The reading itself is apps/briefing/static/briefing.js (window.paBriefing); here the
// crest only captions it and talks along.
(function () {
  const scene = document.querySelector(".g1");
  if (!scene) return;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const bubble = scene.querySelector(".g1-bubble");
  const crest = scene.querySelector('.g1-frame[data-k="agent"]');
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
    bubble.style.top = Math.max(8, r.top - s.top - bubble.offsetHeight - 10) + "px";
    clearTimeout(hide);
    hide = setTimeout(() => (bubble.hidden = true), 8000);
  }
  function play(el, cls, ms) {
    el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
    setTimeout(() => el.classList.remove(cls), ms);
  }

  scene.addEventListener("click", (e) => {
    if (e.target.closest(".g1-bubble a")) return;                   // a link inside the bubble just navigates
    const f = e.target.closest(".g1-frame");
    if (!f) { bubble.hidden = true; return; }
    const k = f.dataset.k;
    if (k === "owl") {
      play(f, "poke", 550);
      if (f.dataset.title) say(f, "Hoo! Today’s top pick", f.dataset.title, { href: f.dataset.href });
      else say(f, "Hoo!", "Nothing new yet. Come back after the morning run.");
      return;
    }
    if (k === "lab") { play(f, "frost", 1600); say(f, "Mixing chamber: 9 mK", "All qubits nice and cold."); return; }
    if (k === "agent") {
      // briefing.js has already started or stopped the reading: its listener runs first, in the capture phase
      play(f, "spin", 900);
      const pb = window.paBriefing, b = pb && pb.get();
      if (!b) say(f, who, "Reading the arXiv so you don’t have to.");
      else if (pb.speaking()) { say(f, "Today’s briefing", b.headline, { hint: "Tap me again to stop." }); caption = true; }
      else if (canTalk) say(f, who, "Okay, I’ll stop there.");
      else say(f, "Today’s briefing", b.headline, { href: "#brief" });  // this browser cannot read aloud: point at the card
      return;
    }
    if (k === "home") {
      e.preventDefault(); play(f, "poke", 550);
      const today = document.getElementById("today");
      if (today) today.scrollIntoView({ behavior: still() ? "auto" : "smooth", block: "start" });
      return;
    }
    if (still() || e.metaKey || e.ctrlKey || e.shiftKey || !f.href) return;  // plain navigation
    e.preventDefault();
    const r = f.getBoundingClientRect();
    const s = Math.min(innerWidth / r.width, innerHeight / r.height) * 0.85;
    f.style.setProperty("--zoom", `translate(${innerWidth / 2 - (r.left + r.width / 2)}px, ${innerHeight / 2 - (r.top + r.height / 2)}px) scale(${s})`);
    bubble.hidden = true;
    scene.classList.add("leaving");
    f.classList.add("chosen");
    setTimeout(() => { location.href = f.href; }, 440);
  });
  // the crest talks whenever the briefing is being read, whoever started it (crest, Listen button or brand);
  // briefing.js marks the card with .speaking for as long as it reads
  const card = document.getElementById("brief");
  if (card && crest) new MutationObserver(() => {
    const on = card.classList.contains("speaking");
    crest.classList.toggle("talking", on);
    if (!on && caption) bubble.hidden = true;
  }).observe(card, { attributes: true, attributeFilter: ["class"] });
  // coming back with the Back button shows the wall again, not the zoomed frame
  addEventListener("pageshow", () => {
    scene.classList.remove("leaving");
    scene.querySelectorAll(".chosen").forEach((f) => f.classList.remove("chosen"));
  });
})();
