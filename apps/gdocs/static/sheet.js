/* sheet.html: the Read button asks the house to read one Google Sheet's layout and formulas (routes.py, sheet.py).
   The title can come in the link (?title=...), so a Board item or a message can hand over a ready-to-tap page. */
(function () {
  var root = document.body.dataset.root || "", api = root + "api/gdocs/sheet";
  var form = document.getElementById("sheet-form"), box = document.getElementById("sheet-title");
  var said = document.getElementById("sheet-said"), list = document.getElementById("sheet-kept");
  if (!form) return;
  var given = new URLSearchParams(location.search).get("title");
  if (given) box.value = given;
  function say(text, bad) { said.textContent = text; said.hidden = !text; said.classList.toggle("bad", !!bad); }
  function show(kept) {
    list.textContent = "";
    if (!kept || !kept.length) { var e = document.createElement("li"); e.className = "empty"; e.textContent = "None yet."; list.appendChild(e); return; }
    kept.forEach(function (k) {
      var li = document.createElement("li");
      li.textContent = k.title + " — " + (k.tabs || []).length + " tabs: " + (k.tabs || []).join(", ");
      list.appendChild(li);
    });
  }
  var btn = form.querySelector("button");
  function poll(n) {
    fetch(api).then(function (r) { return r.json(); }).then(function (j) {
      show(j.kept);
      if (j.state !== "running") {
        btn.disabled = false;
        if (n > 0) say(j.error ? "Not read: " + j.error : "Read. The back end can build from it now.", !!j.error);
        return;
      }
      btn.disabled = true;
      if (n === 0) say("Reading…");
      if (n < 60) setTimeout(function () { poll(n + 1); }, 4000); else say("Still reading. Reload in a minute.", true);
    }).catch(function () { if (n > 0) say("The house did not answer.", true); });
  }
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (!box.value.trim()) return;
    btn.disabled = true; say("Reading the sheet. This takes about a minute.");
    fetch(api, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: box.value.trim() }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (o) {
        if (!o.ok) { btn.disabled = false; say(typeof o.j.detail === "string" ? o.j.detail : "Give the sheet's exact title, on one line.", true); return; }
        setTimeout(function () { poll(1); }, 4000);
      })
      .catch(function () { btn.disabled = false; say("The house did not answer.", true); });
  });
  poll(0);
})();
