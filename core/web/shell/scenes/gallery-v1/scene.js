// Gallery wall, scene v1 (Pixel-tech only). Tap a hanging frame: it zooms toward you, then its room opens.
// The ledge pieces talk instead: the owl shows today's top pick, the lab reports its temperature, the crest spins.
(function () {
  const scene = document.querySelector(".g1");
  if (!scene) return;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const bubble = scene.querySelector(".g1-bubble");
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let hide;

  function say(el, title, body, href) {
    bubble.innerHTML = `<b>${esc(title)}</b>` + (href ? `<a href="${esc(href)}">${esc(body)}</a>` : esc(body));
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
      if (f.dataset.title) say(f, "Hoo! Today’s top pick", f.dataset.title, f.dataset.href);
      else say(f, "Hoo!", "Nothing new yet. Come back after the morning run.");
      return;
    }
    if (k === "lab") { play(f, "frost", 1600); say(f, "Mixing chamber: 9 mK", "All qubits nice and cold."); return; }
    if (k === "agent") { play(f, "spin", 900); say(f, "Zelong’s agent", "Reading the arXiv so you don’t have to."); return; }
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
  // coming back with the Back button shows the wall again, not the zoomed frame
  addEventListener("pageshow", () => {
    scene.classList.remove("leaving");
    scene.querySelectorAll(".chosen").forEach((f) => f.classList.remove("chosen"));
  });
})();
