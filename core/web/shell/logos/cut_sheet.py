"""Cut a sheet of framed logos (a grid on a dark ground) into one WebP per logo with a transparent outside.

    uv run --with pillow python core/web/shell/logos/cut_sheet.py SHEET OUT_DIR name1,name2,...

Names go row by row. The grid is found from the dark gaps between tiles; the ground outside each frame is flood-filled
from the tile's edges to transparent (the frame stops the fill, so the inside of the frame keeps its colour), the logo is
trimmed and centred on a square canvas. Only the .webp files are published by the site build.
"""
from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

from PIL import Image


def gaps(profile: list[int], threshold: float) -> list[tuple[int, int]]:
    runs, start = [], None
    for i, v in enumerate(profile):
        if v <= threshold and start is None:
            start = i
        if v > threshold and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(profile) - 1))
    return [r for r in runs if r[1] - r[0] >= 3]


def cells(edges: list[tuple[int, int]], size: int) -> list[tuple[int, int]]:
    """Cell spans between gap midpoints (outer gaps included)."""
    mids = [(a + b) // 2 for a, b in edges]
    if not edges or edges[0][0] > 0:
        mids.insert(0, 0)
    if not edges or edges[-1][1] < size - 1:
        mids.append(size - 1)
    return [(mids[i], mids[i + 1]) for i in range(len(mids) - 1)]


def cut(sheet: Path, out: Path, names: list[str], tol: int = 42) -> None:
    im = Image.open(sheet).convert("RGBA")
    w, h = im.size
    px = im.load()

    def warm(c):  # frame and artwork are gold/warm; the ground is dark teal
        return (c[0] + c[1] + c[2]) / 3 > 95 and c[0] > c[1]

    cols = [sum(warm(px[x, y]) for y in range(0, h, 2)) for x in range(w)]
    rows = [sum(warm(px[x, y]) for x in range(0, w, 2)) for y in range(h)]
    xs = cells(gaps(cols, max(cols) * 0.02), w)
    ys = cells(gaps(rows, max(rows) * 0.02), h)
    ground = px[(xs[0][1] + xs[1][0]) // 2 if len(xs) > 1 else 0, ys[0][0]]
    out.mkdir(parents=True, exist_ok=True)
    k = 0
    for y0, y1 in ys:
        for x0, x1 in xs:
            if k >= len(names):
                return
            tile = im.crop((x0, y0, x1 + 1, y1 + 1))
            tw, th = tile.size
            p = tile.load()
            seen = bytearray(tw * th)
            q = deque([(x, 0) for x in range(tw)] + [(x, th - 1) for x in range(tw)]
                      + [(0, y) for y in range(th)] + [(tw - 1, y) for y in range(th)])
            while q:
                x, y = q.popleft()
                if x < 0 or y < 0 or x >= tw or y >= th or seen[y * tw + x]:
                    continue
                seen[y * tw + x] = 1
                r, g, b, _ = p[x, y]
                if abs(r - ground[0]) + abs(g - ground[1]) + abs(b - ground[2]) >= tol:
                    continue
                p[x, y] = (r, g, b, 0)
                q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
            tile = tile.crop(tile.getbbox())
            tw, th = tile.size
            side = max(tw, th) + 4
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(tile, ((side - tw) // 2, (side - th) // 2))
            square.save(out / f"{names[k]}.webp", "WEBP", quality=88, method=6)
            print(f"{names[k]}: {side}px")
            k += 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    cut(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(","))
