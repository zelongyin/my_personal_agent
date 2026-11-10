# Fonts (self-hosted; the site loads nothing from a CDN)

| file | family | source | license |
|---|---|---|---|
| `literata.woff2`, `literata-italic.woff2` | Literata (Contents style) | google/fonts `ofl/literata`, variable, cut to wght 400–700 (italic 400–600), opsz 12–48 (italic 12–24) | SIL OFL 1.1, `OFL-Literata.txt` |
| `archivo.woff2` | Archivo (Instrument and Swiss styles) | google/fonts `ofl/archivo`, variable, cut to wght 400–850, wdth 75–100 | SIL OFL 1.1, `OFL-Archivo.txt` |
| `pixelify.woff2` | Pixelify Sans (Pixel-tech style) | google/fonts `ofl/pixelifysans`, variable wght 400–700 | SIL OFL 1.1, `OFL-PixelifySans.txt` |
| `atkinson-next.woff2` | Atkinson Hyperlegible Next (Triage and Pixel-tech styles) | google/fonts `ofl/atkinsonhyperlegiblenext`, variable, cut to wght 400–750 | SIL OFL 1.1, `OFL-AtkinsonHyperlegibleNext.txt` |

Subset 2026-11-09 with fontTools (`varLib.instancer`, then `subset --flavor=woff2`) to Latin, Latin Extended A/B and Additional, Greek,
punctuation, super/subscripts, arrows and the math symbols the TeX filter emits; features kept: kern liga calt ccmp locl mark mkmk
smcp c2sc onum lnum tnum pnum case sups frac. Classic and Focus use the phone's own font.
