---
name: games
title: Games
purpose: Offer the owner a game on the phone.
status: standard
phase: workhorse
trigger:
  owner: [opening the Games page]
sources: {}
goal: none
record:
  owns: []
  reads: [config/games.yaml]
acts: []
emits: {}
listens: {}
shows: [Games]
notes: [wiki/notes/games.md]
budget: {run_cost_cap_usd: 0}
flow:
  - code: "On every site build, reads config/games.yaml for the defaults a device starts with"
  - show: "Writes the Games page, with its own script and stylesheet beside it"
  - wait: "Until you open Games"
  - code: "Plays in your browser; your look, board size and best time stay on the device"
---

## What it is for

A small shelf of games, as one static page: Minesweeper and Bottle sort. The page is a row of icon cards;
tapping one opens that game in a box over the page, which the browser holds open so a drag across a board
cannot scroll or swipe the page away. Minesweeper has three looks, five mine drawings and a board
that fits itself to the box, so a full expert grid is all there on a phone; pick a number of cells across
to zoom in and scroll instead. While the board fits, a drag across it cannot roll the page. Bottle sort deals a puzzle
it has already solved itself, in four levels from five colours to ten in deeper bottles, and fits its
bottles into at most three rows.

## How it decides

Plain code in the browser: `static/minesweeper.js` and `static/bottles.js` each hold their board rules apart
from the view, so the rules can be tested without a page; `static/gamepick.js` opens and closes the box; and
`static/games.css` holds the looks and the bottles' glass. All are copied beside the page and linked from it,
so nothing of this piece sits in the frame. No model, no network, nothing written to the record. The page is rendered on every
site build, not on a timer, and `build.py` reads one file, `config/games.yaml`, for the defaults a device gets
before the owner has chosen: level, style, mine and cells across. Changing a default there resets every
device's stored choice once. Each device keeps its own choices and best time in its browser.

## Take it out and

The Games tab goes and the folder takes its styles and script with it. One thread is left: the arcade cabinet
in the Cryo lab scene reads this device's best time from `pa.minesweeper.best.*`, so it would show nothing.
Nothing in the record changes, and no other piece notices.
