---
name: cryolab-scene-art
description: "The Cryo lab Home scene (cryolab-v1): how its layers are cut from the owner's art, and what's still open"
metadata:
  type: project
---

Cryo lab (`core/web/shell/scenes/cryolab-v1/`) has been the current Pixel-tech Home scene since 2026-11-10 (commit 0521fd1). Gallery wall (gallery-v1) is archived and restorable in Settings → Home scene → Archived designs.

The owner's art is in `src/`: scene/plate, scene-night/plate-night, owl-shut, owl-talk. Each furnished image is an in-place edit of its empty plate, so `make_scene.py` cuts every object by differencing the two (per-object boxes, max-channel thresholds). The owl's frames take only the eyes or the beak from their edits, because the generator redrew a little of the body. Re-run the script with:

`uv run --with pillow --with numpy --with scipy python core/web/shell/scenes/cryolab-v1/make_scene.py`

It regenerates the sprites and sprites.css.

**Why:** new objects or frames should come as in-place edits of `src/scene.webp`. That is far easier for the owner than separate transparent images, and they line up with the scene automatically.

**How to apply:**
- To add an object, ask for "edit this image: add X, change nothing else". Then add a box to OBJECTS and wire a key in scene.html/scene.js.
- Still open: a live market chart on the monitor (needs a small data feed into Home's build). The arcade already shows the Minesweeper best time from localStorage.

See [[design-styles-settings]].
