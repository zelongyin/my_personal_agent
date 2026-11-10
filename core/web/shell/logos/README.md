# Logos, one folder per style

## `pixel-tech/` (used only by the Pixel-tech style)

Twelve framed pixel-art logos cut from the owner's sheet (`sheet.webp`, lossless; 3×4 grid, row by row):
`home`, `research`, `news`, `markets`, `games`, `feedback`, `agent` (Zelong's agent), `quantum-lab`, `code`, `entanglement`,
`orbit`, `quantum-owl`. Each is a square WebP with the dark ground outside its gold frame made transparent.

In use (2026-11-09): each tab's page shows its logo left of the page heading (`style-pixel-tech.css`, keyed on `body[data-tab]`).
The other six are kept for later.

Re-cut a sheet (or a new one with more logos):

    uv run --with pillow python core/web/shell/logos/cut_sheet.py core/web/shell/logos/pixel-tech/sheet.webp core/web/shell/logos/pixel-tech home,research,news,markets,games,feedback,agent,quantum-lab,code,entanglement,orbit,quantum-owl

The site build publishes only the `.webp` logos (not the sheet), at `logos/<style>/<name>.webp`.
