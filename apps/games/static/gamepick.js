/* Opening a game on the Games page.
   The game runs in a <dialog>, which the house's own swipe handler already treats as a reason not to turn
   the page, so a drag inside the board never flips to the next tab. Escape and the × close it. Both games
   are in the page from the start, so opening one fetches nothing; they are only hidden until chosen. */
(function () {
  "use strict";
  var cards = document.getElementById("g-cards"), box = document.getElementById("g-box");
  if (!cards || !box) return;
  var shut = document.getElementById("g-close");
  var panes = box.querySelectorAll(".g-one");
  var KEY = "pa.games.showing";

  function open(name) {
    var found = false;
    panes.forEach(function (p) {
      var mine = p.dataset.game === name;
      p.hidden = !mine;
      if (mine) found = true;
    });
    if (!found) return;
    try { localStorage.setItem(KEY, name); } catch (e) { /* a blocked store costs the page nothing */ }
    if (box.showModal) box.showModal(); else box.setAttribute("open", "");
    document.documentElement.classList.add("g-open");
    // the boards measure the width they are given, and had none while the box was shut
    window.dispatchEvent(new Event("resize"));
  }

  function close() {
    if (box.open) box.close();
  }

  cards.querySelectorAll("button[data-game]").forEach(function (b) {
    b.addEventListener("click", function () { open(b.dataset.game); });
  });
  shut.addEventListener("click", close);
  box.addEventListener("close", function () {
    document.documentElement.classList.remove("g-open");
    panes.forEach(function (p) { p.hidden = true; });
  });
  // a tap on the backdrop closes it too, but not one that lands on the game
  box.addEventListener("click", function (e) { if (e.target === box) close(); });
})();
