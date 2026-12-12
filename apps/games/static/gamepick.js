/* Which game the Games page is showing. The choice is kept on this device, like every other choice here.
   Both games are on the page already; this only shows one of them, so neither has to be rebuilt or fetched. */
(function () {
  "use strict";
  var pick = document.getElementById("g-pick");
  if (!pick) return;
  var KEY = "pa.games.showing", title = document.getElementById("g-title");
  var panes = document.querySelectorAll(".g-one");
  var buttons = pick.querySelectorAll("button[data-game]");

  function show(name) {
    var found = false;
    panes.forEach(function (p) {
      var mine = p.dataset.game === name;
      p.hidden = !mine;
      if (mine) found = true;
    });
    if (!found) return show("minesweeper");
    buttons.forEach(function (b) {
      var mine = b.dataset.game === name;
      b.setAttribute("aria-pressed", mine ? "true" : "false");
      b.classList.toggle("on", mine);
      if (mine && title) title.textContent = b.textContent;
    });
    try { localStorage.setItem(KEY, name); } catch (e) { /* a blocked store costs the page nothing */ }
  }

  buttons.forEach(function (b) {
    b.addEventListener("click", function () { show(b.dataset.game); });
  });
  var was = "minesweeper";
  try { was = localStorage.getItem(KEY) || was; } catch (e) { /* ignore */ }
  show(was);
})();
