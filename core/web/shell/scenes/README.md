# Home scenes

A scene is an illustrated, animated launcher at the top of Home, drawn for one style. Each lives in its own versioned
folder (`<name>-v<N>/`) holding everything it needs: `scene.html` (a Jinja partial included by `apps/digest/pages/home.html`),
`scene.css`, `scene.js`, its art, and the scripts that draw the art. The site build publishes the folder's `.css`, `.js`,
`.png` and `.webp` files to `scenes/<folder>/`.

| folder | style | status | what it is |
|---|---|---|---|
| `gallery-v1/` | Pixel-tech | current (2026-11-10) | a pixel gallery: each room hangs from the picture rail as its framed logo; tap a frame to zoom into the room; the owl and lab on the ledge do small tricks, and the crest reads the morning briefing aloud (talking along whenever it is read) |

Settings → **Home scene** turns the current scene on or off per device (`data-scene` on `<html>`; `pa.appearance.scene`).

## Retiring a scene

When a new scene replaces this one, keep `gallery-v1/` exactly as it is (no more work on it) and:

1. give the new scene its own folder and make it the one shown when `data-scene` is unset;
2. change `gallery-v1/scene.css` so its show rule needs `[data-scene=gallery-v1]` instead of "not off";
3. add `gallery-v1` to `APPEARANCE["scene"]` in `core/web/filters.py` and the head script's regex in `base.html`;
4. list it on the Settings tab under an "Archived designs" disclosure, so it can still be restored.
