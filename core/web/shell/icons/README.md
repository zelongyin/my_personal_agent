# App icon

A dilution-refrigerator chandelier (the gold stages qubits live in) with a qubit glowing at the mixing chamber,
on midnight sapphire. `icon.svg` is the source; `icon-maskable.svg` is the same drawing shrunk into Android's
safe circle. The PNGs were rendered from them with headless Chromium (2026-11-09):

| file | size | used by |
|---|---|---|
| `apple-touch-icon.png` | 180 | iPhone home screen (`<link rel="apple-touch-icon">`) |
| `icon-192.png`, `icon-512.png` | 192, 512 | `manifest.json`, purpose `any` |
| `icon-maskable-512.png` | 512 | `manifest.json`, purpose `maskable` |
| `icon.svg` | any | browser tab (`<link rel="icon">`) |

iOS copies the icon when the app is added to the home screen: after changing it, remove the app and add it again.
To re-render: open each SVG in Chromium with the viewport set to the size and take a screenshot.
