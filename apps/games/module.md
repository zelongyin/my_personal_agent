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

Minesweeper, as one static page. Three looks, five mine drawings and a board that scrolls when it is wider
than the screen, so a full expert grid works on a phone.

## How it decides

Plain code in the browser: `static/minesweeper.js` holds the board rules apart from the view, so the rules can
be tested without a page, and `static/games.css` holds the three looks. Both are copied beside the page and
linked from it, so nothing of this piece sits in the frame. No model, no network, nothing written to the record. The page is rendered on every
site build, not on a timer, and `build.py` reads one file, `config/games.yaml`, for the defaults a device gets
before the owner has chosen: level, style, mine and cells across. Changing a default there resets every
device's stored choice once. Each device keeps its own choices and best time in its browser.

## Take it out and

The Games tab goes and the folder takes its styles and script with it. One thread is left: the arcade cabinet
in the Cryo lab scene reads this device's best time from `pa.minesweeper.best.*`, so it would show nothing.
Nothing in the record changes, and no other piece notices.
