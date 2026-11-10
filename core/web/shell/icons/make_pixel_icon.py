"""Draw the pixel-art app icon (the Xmon qubit on a 60x60 grid) and write it as PNG and SVG.

Pure standard library, no Pillow. Run from the repo root:
    python core/web/shell/icons/make_pixel_icon.py
Writes apple-touch-icon-pixel.png (180 px, each art pixel exactly 3x3 on an iPhone) and icon-pixel.svg next to this file.
"""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

N = 60  # grid size; 180 px icon = 3 screen pixels per art pixel
HERE = Path(__file__).resolve().parent

PAL = {
    "G0": (0xFF, 0xF3, 0xC9), "G1": (0xF6, 0xD5, 0x8B), "G2": (0xE6, 0xB5, 0x5A), "G3": (0xC9, 0x8E, 0x33),
    "G4": (0x9C, 0x65, 0x19), "G5": (0x6E, 0x43, 0x0C),                                        # gold, light to dark
    "T0": (0x05, 0x0B, 0x1A), "T1": (0x0B, 0x17, 0x36), "T2": (0x16, 0x29, 0x5A),              # etched trench
    "W": (0xFF, 0xFF, 0xFF), "C0": (0xE9, 0xFA, 0xFF), "C1": (0x9F, 0xE0, 0xFF), "C2": (0x4A, 0xA3, 0xFF),
    "C3": (0x2A, 0x62, 0xD6),                                                                   # junction glow
    "S": (0xFF, 0xF7, 0xD1),                                                                    # sparkle
}
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]  # ordered dithering, /16


def dither(x: int, y: int, frac: float) -> bool:
    return frac * 16 > BAYER[y % 4][x % 4] + 0.5


def draw() -> list[list[str]]:
    g = [["G2"] * N for _ in range(N)]
    # ground plane: diagonal gold gradient, dithered between four tones, with a lighter sheen across the anti-diagonal
    tones = ["G1", "G2", "G3", "G4"]
    for y in range(N):
        for x in range(N):
            v = (x + y) / (2 * (N - 1)) * (len(tones) - 1)
            i, f = int(v), v - int(v)
            if f > 0.72 or (f > 0.5 and dither(x, y, 0.5)):  # solid bands, a narrow dithered seam between them
                i = min(i + 1, len(tones) - 1)
            d = abs((x + y) - (N - 1))
            if d <= 2 or (d == 3 and dither(x, y, 0.5)):
                i = max(i - 1, 0)
            g[y][x] = tones[i]

    def rect(x0, y0, x1, y1, c):  # inclusive
        for yy in range(max(0, y0), min(N - 1, y1) + 1):
            for xx in range(max(0, x0), min(N - 1, x1) + 1):
                g[yy][xx] = c

    # readout resonator: a coplanar-waveguide meander in from the top-right corner (3 px trench, 1 px centre line)
    path = [(47, -1), (47, 6), (55, 6), (55, 11), (41, 11), (41, 16), (52, 16)]
    for (ax, ay), (bx, by) in zip(path, path[1:], strict=False):
        rect(min(ax, bx) - 1, min(ay, by) - 1, max(ax, bx) + 1, max(ay, by) + 1, "T1")
    for (ax, ay), (bx, by) in zip(path, path[1:], strict=False):
        rect(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), "G1")

    # the Xmon: a cross-shaped trench etched into the plane, the island inside it
    rect(25, 10, 34, 49, "T1")
    rect(10, 25, 49, 34, "T1")
    for x, y in [(25, 10), (34, 10), (25, 49), (34, 49), (10, 25), (10, 34), (49, 25), (49, 34)]:
        g[y][x] = tones[1]  # round the trench's outer corners by one pixel
    for x in range(26, 34):
        g[10][x] = "T2"  # lit upper lip of the trench
    for y in range(26, 34):
        g[y][10] = "T2"
    for x in range(26, 34):
        g[49][x] = "T0"
    for y in range(26, 34):
        g[y][49] = "T0"
    rect(27, 12, 32, 47, "G2")
    rect(12, 27, 47, 32, "G2")
    for y in range(12, 48):  # vertical arm: lit left edge, shaded right edge
        g[y][27], g[y][28], g[y][32], g[y][31] = "G0", "G1", "G4", "G3"
    for x in range(12, 48):  # horizontal arm: lit top edge, shaded bottom edge
        g[27][x], g[28][x], g[32][x], g[31][x] = "G0", "G1", "G4", "G3"
    for x in range(27, 33):
        g[12][x] = "G0"  # caps of the vertical arm
        g[47][x] = "G4"
    for y in range(27, 33):
        g[y][12] = "G0"
        g[y][47] = "G4"
    for y in range(29, 31):  # the crossing reads as one piece of metal
        for x in range(29, 31):
            g[y][x] = "G1"

    # Josephson junction at the foot of the cross: a bright bridge with a dithered blue glow in the trench
    cx, cy = 29.5, 48.5
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - cx, y - cy)
            if g[y][x].startswith("T") and d < 8:
                if d < 2:
                    g[y][x] = "C0"
                elif d < 3.5:
                    g[y][x] = "C1"
                elif d < 5.5:
                    g[y][x] = "C2" if dither(x, y, 0.75) else "C3"
                elif dither(x, y, (8 - d) / 2.5 * 0.5):
                    g[y][x] = "C3"
    for y in range(N):  # the light spills onto the gold around the junction
        for x in range(N):
            d = math.hypot(x - cx, y - cy)
            if g[y][x].startswith("G") and d < 5.2:
                if d < 2.6:
                    g[y][x] = "C0"
                elif d < 3.8:
                    g[y][x] = "C1" if dither(x, y, 0.7) else "G0"
                elif dither(x, y, 0.3):
                    g[y][x] = "C1"
    for x, y in [(29, 53), (30, 53), (29, 54), (30, 54), (24, 48), (35, 48), (25, 52), (34, 52)]:
        g[y][x] = "C1"  # short rays
    for x in (29, 30):
        g[48][x] = g[49][x] = "W"

    # sparkles, four-pointed like the ones in pixel art
    for sx, sy, n in [(8, 8, 2), (52, 47, 2), (7, 46, 1)]:
        g[sy][sx] = "W"
        for k in range(1, n + 1):
            for x, y in [(sx + k, sy), (sx - k, sy), (sx, sy + k), (sx, sy - k)]:
                if 0 <= x < N and 0 <= y < N:
                    g[y][x] = "S" if k < n or n == 1 else "G0"
    return g


def png(grid: list[list[str]], scale: int) -> bytes:
    rows = b""
    for row in grid:
        line = b"".join(bytes(PAL[c]) * scale for c in row)
        rows += (b"\x00" + line) * scale
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    size = N * scale
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def svg(grid: list[list[str]]) -> str:
    """One rect per horizontal run of a colour; crisp at any size."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {N} {N}" shape-rendering="crispEdges">',
           "<title>Zelong’s agent: an Xmon qubit in pixel art</title>"]
    for y, row in enumerate(grid):
        x = 0
        while x < N:
            c, start = row[x], x
            while x < N and row[x] == c:
                x += 1
            out.append(f'<rect x="{start}" y="{y}" width="{x - start}" height="1" fill="#%02x%02x%02x"/>' % PAL[c])
    out.append("</svg>\n")
    return "\n".join(out)


if __name__ == "__main__":
    art = draw()
    (HERE / "apple-touch-icon-pixel.png").write_bytes(png(art, 3))
    (HERE / "icon-pixel.svg").write_text(svg(art), encoding="utf-8")
    print("wrote", HERE / "apple-touch-icon-pixel.png", HERE / "icon-pixel.svg")
