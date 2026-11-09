// Private shell: feedback buttons -> POST api/feedback (served by core/web/api.py, Phase 1 task 6).
(function () {
  const root = document.body.dataset.root || "";
  const api = root + "api/";
  document.querySelectorAll(".card").forEach((card) => {
    const id = card.dataset.id;
    const note = card.querySelector("input.note");
    card.querySelectorAll(".actions button[data-verdict]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        // Tapping the active button again cancels the vote (verdict 0 = no opinion).
        const active = btn.classList.contains("on-up") || btn.classList.contains("on-down");
        const verdict = active ? 0 : Number(btn.dataset.verdict);
        const body = { item_id: Number(id), verdict, note: note ? note.value : "" };
        try {
          const r = await fetch(api + "feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
          if (!r.ok) throw new Error(r.status);
          card.querySelectorAll(".actions button").forEach((b) => b.classList.remove("on-up", "on-down"));
          if (verdict !== 0) btn.classList.add(verdict > 0 ? "on-up" : "on-down");
        } catch (e) {
          btn.textContent = "offline"; setTimeout(() => (btn.textContent = btn.dataset.label), 1500);
        }
      });
    });
  });
  document.querySelectorAll(".toggle").forEach((t) => t.addEventListener("click", () => t.parentElement.classList.toggle("open")));
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

  // iOS home-screen apps keep the old page alive when reopened. When the app becomes visible,
  // ask the server for the current build id and reload if a newer site has been built.
  const mine = document.body.dataset.build || "";
  const inDays = location.pathname.includes("/days/");
  async function checkForNewBuild() {
    try {
      const r = await fetch(root + "build.json?t=" + Date.now(), { cache: "no-store" });
      if (!r.ok) return;
      const { build_id } = await r.json();
      if (build_id && mine && build_id !== mine && !inDays) location.reload();
    } catch (e) {}
  }
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") checkForNewBuild(); });
  window.addEventListener("pageshow", (e) => { if (e.persisted) checkForNewBuild(); });
  const brand = document.querySelector(".brand");
  if (brand) brand.addEventListener("click", (e) => { e.preventDefault(); location.href = root + "index.html?t=" + Date.now(); });
})();
