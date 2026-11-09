// Private shell: feedback buttons -> POST api/feedback (served by core/web/api.py, Phase 1 task 6).
(function () {
  const api = (document.body.dataset.base || "") + "api/";
  document.querySelectorAll(".card").forEach((card) => {
    const id = card.dataset.id;
    const note = card.querySelector("input.note");
    card.querySelectorAll(".actions button[data-verdict]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const body = { item_id: Number(id), verdict: Number(btn.dataset.verdict), note: note ? note.value : "" };
        try {
          const r = await fetch(api + "feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
          if (!r.ok) throw new Error(r.status);
          card.querySelectorAll(".actions button").forEach((b) => b.classList.remove("on-up", "on-down"));
          btn.classList.add(body.verdict > 0 ? "on-up" : "on-down");
        } catch (e) {
          btn.textContent = "offline"; setTimeout(() => (btn.textContent = btn.dataset.label), 1500);
        }
      });
    });
  });
  document.querySelectorAll(".toggle").forEach((t) => t.addEventListener("click", () => t.parentElement.classList.toggle("open")));
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
})();
