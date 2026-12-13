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
    hold();
    // the boards measure the width they are given, and had none while the box was shut
    window.dispatchEvent(new Event("resize"));
    settle();
    setTimeout(settle, 60);           // after the fonts and the board have had their say
  }

  /* Hold the page still underneath. `overflow:hidden` alone is not enough on an iPhone, which goes on
     rubber-banding the document, so the body is pinned where it stood and put back on the way out. */
  var atY = 0;
  function hold() {
    atY = window.scrollY || document.documentElement.scrollTop || 0;
    document.documentElement.classList.add("g-open");
    document.body.style.top = (-atY) + "px";
  }
  function release() {
    document.documentElement.classList.remove("g-open");
    document.body.style.top = "";
    window.scrollTo(0, atY);
  }

  /* Nothing to scroll means nothing should scroll: when the game fits the box, the box stops taking
     drags at all, so a finger on the board cannot slide the page a few pixels and back. */
  function settle() {
    var inner = box.querySelector(".g-in");
    if (inner) box.classList.toggle("still", inner.scrollHeight <= inner.clientHeight + 1);
  }

  function close() {
    if (box.open) box.close();
  }

  cards.querySelectorAll("button[data-game]").forEach(function (b) {
    b.addEventListener("click", function () { open(b.dataset.game); });
  });
  shut.addEventListener("click", close);
  box.addEventListener("close", function () {
    release();
    box.classList.remove("still");
    panes.forEach(function (p) { p.hidden = true; });
  });
  window.addEventListener("resize", function () { if (box.open) setTimeout(settle, 0); });
  // a tap on the backdrop closes it too, but not one that lands on the game
  box.addEventListener("click", function (e) { if (e.target === box) close(); });
})();
