// Offline and speed (BRIEF §6 Phase 1 step 5). Art and fonts (scenes, logos, icons, fonts: images and woff2) are served
// from the cache at once and refreshed in the background, so Home's scene draws instantly on every open. Pages, data,
// CSS and JS go to the network first, but fall back to the cached copy after 2.5 s on a slow link instead of waiting.
const CACHE = "pa-v2";
const ART = /\.(webp|png|svg|jpe?g|woff2)$/;
self.addEventListener("install", (e) => { self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
function save(req, res) { if (res && res.ok) { const c = res.clone(); caches.open(CACHE).then((x) => x.put(req, c)); } return res; }
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin || url.pathname.includes("/api/") || url.pathname.endsWith("build.json")) return;  // always live
  if (ART.test(url.pathname) && !url.pathname.includes("/uploads/")) {  // stale-while-revalidate
    e.respondWith(caches.match(req).then((hit) => {
      const fresh = fetch(req).then((r) => save(req, r));
      if (hit) { e.waitUntil(fresh.catch(() => {})); return hit; }
      return fresh;
    }));
    return;
  }
  const net = fetch(req, { cache: "no-cache" }).then((r) => save(req, r));  // ask the server each time (a cheap 304), so a phone never keeps a stale style
  e.waitUntil(net.catch(() => {}));  // a late answer still refreshes the cache
  e.respondWith(new Promise((resolve, reject) => {
    let done = false;
    const fallback = () => caches.match(req).then((hit) => { if (hit && !done) { done = true; resolve(hit); } return hit; });
    const timer = setTimeout(fallback, 2500);
    net.then((r) => { clearTimeout(timer); if (!done) { done = true; resolve(r); } })
      .catch(() => { clearTimeout(timer); fallback().then((hit) => { if (!hit && !done) reject(new Error("offline")); }); });
  }));
});

// Web Push (core/notify/push.py): payload {title, body, url, tag}. Tapping opens the page (mailbox.html#m<id>).
self.addEventListener("push", (e) => {
  let d = {}; try { d = e.data ? e.data.json() : {}; } catch (x) { d = { body: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.title || "Your agent",
    { body: d.body || "", tag: d.tag || undefined, data: { url: d.url || "index.html" }, icon: "icons/icon-192.png", badge: "icons/icon-192.png" }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const target = new URL(e.notification.data && e.notification.data.url || "index.html", self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((cs) => {
    for (const c of cs) { if ("focus" in c) { c.navigate(target); return c.focus(); } }
    return self.clients.openWindow(target);
  }));
});
