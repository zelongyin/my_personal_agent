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
  // Vote highlights come from the API, never from the built page (which goes stale after a vote).
  async function applyVotes() {
    const cards = document.querySelectorAll(".card[data-id]");
    if (!cards.length) return;
    try {
      const r = await fetch(api + "feedback", { cache: "no-store" });
      if (!r.ok) return;
      const votes = await r.json();
      cards.forEach((card) => {
        const v = votes[card.dataset.id] || 0;
        card.querySelectorAll(".actions button").forEach((b) => {
          b.classList.remove("on-up", "on-down");
          if (v !== 0 && Number(b.dataset.verdict) === v) b.classList.add(v > 0 ? "on-up" : "on-down");
        });
      });
    } catch (e) {}
  }
  applyVotes();
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") applyVotes(); });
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

// Feedback tab: drop box + timeline (notes and votes), rendered from the API.
(function () {
  const form = document.getElementById("drop");
  const tl = document.getElementById("timeline");
  if (!form || !tl) return;
  const root = document.body.dataset.root || "";
  const api = root + "api/";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const status = document.getElementById("drop-status");

  function render(events) {
    if (!events.length) { tl.innerHTML = '<p class="muted small">Nothing yet.</p>'; return; }
    let html = "", day = "";
    for (const e of events) {
      const d = new Date(e.created_at);
      const dayKey = d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
      if (dayKey !== day) { day = dayKey; html += `<div class="tl-day">${esc(day)}</div>`; }
      const time = d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
      if (e.type === "vote") {
        const k = e.verdict > 0 ? "useful" : e.verdict < 0 ? "not useful" : "cleared";
        html += `<div class="tl"><span class="t">${time} · vote · ${esc(e.source)}</span><span class="k">${k}</span>` +
          `<p><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>${e.text ? " — " + esc(e.text) : ""}</p></div>`;
      } else {
        html += `<div class="tl" data-id="${e.id}"><span class="t">${time} · ${esc(e.kind)}</span>` +
          `<button class="del" title="delete">delete</button>` +
          (e.text ? `<p>${esc(e.text)}</p>` : "") +
          (e.url ? `<p><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.url)}</a></p>` : "") +
          (e.file_path ? `<img src="${root}${esc(e.file_path)}" alt="">` : "") + `</div>`;
      }
    }
    tl.innerHTML = html;
    tl.querySelectorAll(".del").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("Delete this note?")) return;
      await fetch(api + "notes/" + b.parentElement.dataset.id, { method: "DELETE" });
      load();
    }));
  }
  async function load() {
    try {
      const r = await fetch(api + "timeline", { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      render(await r.json());
    } catch (e) { tl.innerHTML = `<p class="muted small">Could not load (${esc(e.message)}). Are you on the tailnet?</p>`; }
  }
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(form);
    const file = fd.get("file");
    status.textContent = "saving…";
    try {
      let r;
      if (file && file.size) {
        const up = new FormData(); up.append("file", file); up.append("text", fd.get("text") || "");
        r = await fetch(api + "notes/upload", { method: "POST", body: up });
      } else {
        r = await fetch(api + "notes", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: fd.get("text") || "", url: fd.get("url") || "" }) });
      }
      if (!r.ok) throw new Error((await r.json()).detail || r.status);
      form.reset(); status.textContent = "saved"; setTimeout(() => (status.textContent = ""), 1500);
      load();
    } catch (e) { status.textContent = "failed: " + e.message; }
  });
  load();
})();
