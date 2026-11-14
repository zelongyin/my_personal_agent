# Home scenes

A scene is an illustrated, animated launcher at the top of Home, drawn for one style. Each lives in its own versioned
folder (`<name>-v<N>/`) holding everything it needs: `scene.html` (a Jinja partial included by `apps/digest/pages/home.html`),
`scene.css`, `scene.js`, its art, and the scripts that make the art. The site build publishes the folder's `.css`, `.js`,
`.png` and `.webp` files to `scenes/<folder>/` (not subfolders, so a scene's `src/` stays private to the repo).

| folder | style | status | what it is |
|---|---|---|---|
| `cryolab-v1/` | every style (Pixel-tech 2026-11-10, all 2026-11-13) | current | the owner's pixel lab, at dawn or at night in dark mode. Tapping a room's object opens a card with a short summary, and the card (or a second tap) goes in: notebook Research, newspaper stand News, monitor Markets, mailbox Mailbox, arcade Games, cork board Feedback, laptop Settings, door Wiki. The owl reads the morning briefing or shows the top pick; the fridge, crest, sphere, crystals, coins and mug do small tricks. `make_scene.py` cuts the layers from the owner's art in `src/` |
| `gallery-v1/` | Pixel-tech | archived (2026-11-10) | a pixel gallery: each room hangs from the picture rail as its framed logo; the owl, lab and crest on the ledge do small tricks |

Settings → **Home scene** turns the current scene on or off per device, and its **Archived designs** disclosure brings back
an earlier one (`data-scene` on `<html>`, `pa.appearance.scene`: empty for the current scene, `off`, or an archived folder's name).
An archived scene's markup sits in a `<template>` on Home and is only built into the page when chosen.

## Retiring a scene

When a new scene replaces the current one, keep the old folder exactly as it is (no more work on it) and:

1. give the new scene its own folder and make it the one shown when `data-scene` is unset;
2. change the old `scene.css` so its show rules need `[data-scene=<old folder>]` instead of an unset `data-scene`;
3. add the old folder's name to `APPEARANCE["scene"]` in `core/web/filters.py` and to the head script's regex in `base.html`;
4. list it under Settings → Home scene → Archived designs, and wrap its include in home.html in a `<template>` like gallery-v1's.
