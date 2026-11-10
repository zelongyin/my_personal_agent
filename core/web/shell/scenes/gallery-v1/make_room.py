"""Draw the Gallery wall's room (pixel art, 120x140) and write room.png next to this file.

Pure standard library. Run from the repo root:  python core/web/shell/scenes/gallery-v1/make_room.py
The page scales the image with image-rendering: pixelated; the frames, light and motion are layered on in scene.css.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

W, H = 120, 140
HERE = Path(__file__).resolve().parent
RAIL, LEDGE, BASE, FLOOR = 8, 104, 128, 130  # rows: picture rail, wainscot ledge, baseboard, floor

PAL = {
    "W0": (0x0A, 0x1B, 0x20), "W1": (0x10, 0x29, 0x30), "W2": (0x15, 0x33, 0x3B), "W3": (0x1D, 0x42, 0x4A),  # papered wall
    "G0": (0xF2, 0xC9, 0x4C), "G1": (0xC9, 0x8E, 0x1C), "G2": (0x86, 0x58, 0x10),                              # gold trim
    "K0": (0x2E, 0x1B, 0x10), "K1": (0x4E, 0x30, 0x1C), "K2": (0x6E, 0x44, 0x27), "K3": (0x92, 0x5E, 0x34),  # wood
    "F0": (0x22, 0x15, 0x0D), "F1": (0x45, 0x2B, 0x19), "F2": (0x5E, 0x3B, 0x22),                              # floor
    "R0": (0x13, 0x3F, 0x3A), "R1": (0x1F, 0x6B, 0x60), "R2": (0xA4, 0x48, 0x1A),                              # rug
}
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def draw() -> list[list[str]]:
    g = [["W1"] * W for _ in range(H)]

    def rect(x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(H - 1, y1) + 1):
            for x in range(max(0, x0), min(W - 1, x1) + 1):
                g[y][x] = c

    # wall: a quiet diamond damask, darker toward the corners
    for y in range(RAIL + 2, LEDGE):
        for x in range(W):
            dx, dy = (x + (6 if (y // 12) % 2 else 0)) % 12, y % 12
            if abs(dx - 6) + abs(dy - 6) == 3:
                g[y][x] = "W2"
            if (dx, dy) == (6, 6):
                g[y][x] = "W3"
            edge = min(x, W - 1 - x)
            if edge < 7 and BAYER[y % 4][x % 4] > edge * 2:
                g[y][x] = "W0"
    # crown moulding and the picture rail the frames hang from
    rect(0, 0, W - 1, 3, "K1")
    rect(0, 4, W - 1, 4, "G1")
    rect(0, 5, W - 1, 5, "K0")
    rect(0, RAIL, W - 1, RAIL, "G1")
    rect(0, RAIL + 1, W - 1, RAIL + 1, "G2")
    for x in range(0, W, 2):
        g[RAIL][x] = "G0" if x % 8 == 0 else g[RAIL][x]
    # wainscot: ledge, gold trim, four raised panels
    rect(0, LEDGE, W - 1, LEDGE, "K3")
    rect(0, LEDGE + 1, W - 1, LEDGE + 2, "K2")
    rect(0, LEDGE + 3, W - 1, LEDGE + 3, "G1")
    rect(0, LEDGE + 4, W - 1, BASE - 1, "K1")
    for i in range(4):
        x0 = 4 + i * 29
        rect(x0, LEDGE + 8, x0 + 24, BASE - 5, "K2")
        rect(x0, LEDGE + 8, x0 + 24, LEDGE + 8, "K3")
        rect(x0, LEDGE + 8, x0, BASE - 5, "K3")
        rect(x0, BASE - 5, x0 + 24, BASE - 5, "K0")
        rect(x0 + 24, LEDGE + 8, x0 + 24, BASE - 5, "K0")
    rect(0, BASE, W - 1, FLOOR - 1, "K0")
    # floor planks with a small rug
    for y in range(FLOOR, H):
        for x in range(W):
            band = (y - FLOOR) // 3
            seam = (x + band * 17) % 30 == 0
            g[y][x] = "F0" if seam or (y - FLOOR) % 3 == 2 else ("F2" if band % 2 else "F1")
    rect(34, FLOOR + 2, 85, H - 2, "R0")
    rect(36, FLOOR + 3, 83, H - 3, "R1")
    for x in range(38, 82, 4):
        g[FLOOR + 5][x] = "R2"
        g[H - 5][x + 2] = "R2"
    return g


def png(grid: list[list[str]]) -> bytes:
    rows = b"".join(b"\x00" + b"".join(bytes(PAL[c]) for c in row) for row in grid)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    (HERE / "room.png").write_bytes(png(draw()))
    print("wrote", HERE / "room.png")
