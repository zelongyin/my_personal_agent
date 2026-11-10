# App icon

An Xmon qubit: the cross-shaped island etched out of a gold ground plane, its readout resonator meandering in from
the corner and the Josephson junction glowing at the foot of the cross. `icon.svg` is the source; `icon-maskable.svg`
keeps the plane full-bleed and shrinks the qubit into Android's safe circle. (The first version, a dilution-fridge
chandelier, was replaced the same day at the owner's request.) The PNGs were rendered from them with headless Chromium (2026-11-09):

| file | size | used by |
|---|---|---|
| `apple-touch-icon.png` | 180 | iPhone home screen (`<link rel="apple-touch-icon">`) |
| `icon-192.png`, `icon-512.png` | 192, 512 | `manifest.json`, purpose `any` |
| `icon-maskable-512.png` | 512 | `manifest.json`, purpose `maskable` |
| `icon.svg` | any | browser tab (`<link rel="icon">`) |
| `apple-touch-icon-pixel.png`, `icon-pixel.svg` | 180, any | the pixel-art Xmon: home screen and tab icon when the Settings tab's icon choice is Pixel Xmon (or Match style with Pixel-tech) |

The pixel icon is drawn by `make_pixel_icon.py` (standard library only) on a 60×60 grid, so each art pixel is exactly 3×3 on the
180 px iPhone icon: `python core/web/shell/icons/make_pixel_icon.py`. The build publishes only the `.png` and `.svg` files.

iOS copies the icon when the app is added to the home screen: after changing it, remove the app and add it again.
To re-render: open each SVG in Chromium with the viewport set to the size and take a screenshot.
