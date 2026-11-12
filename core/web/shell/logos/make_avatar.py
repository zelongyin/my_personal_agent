"""The agent's profile picture: the quantum owl's head and chest, cut from its logo, on the logo's own dark ground.

    uv run --with pillow python core/web/shell/logos/make_avatar.py

Writes logos/agent/owl-avatar.webp (square, 192 px; the pages round or frame it per style).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SRC = HERE / "pixel-tech" / "quantum-owl.webp"
BOX = (84, 44, 300, 260)  # head, ears and upper chest; leaves out the gold frame and the QUANTUM OWL lettering
SIZE = 192
GEM = (164, 50, 214, 102)  # the forehead gem; its Φ reads as a letter at avatar size, so it is filled with the gem's teal


def main() -> None:
    im = Image.open(SRC).convert("RGBA")
    ground = im.getpixel((60, 70))[:3]  # the logo's dark teal inside its frame
    px = im.load()
    x0, y0, x1, y1 = GEM
    face = [(x, y) for x in range(x0, x1) for y in range(y0, y1) if px[x, y][3] > 0 and px[x, y][1] > px[x, y][0] + 20]
    if face:  # repaint the gem's teal face as a plain gradient, lighter at the top, keeping its gold and dark rim
        ys = [y for _, y in face]
        top, bottom = min(ys), max(ys)
        for x, y in face:
            k = (y - top) / max(1, bottom - top)
            px[x, y] = (round(30 - 18 * k), round(150 - 75 * k), round(140 - 70 * k), 255)
    crop = im.crop(BOX)
    tile = Image.new("RGBA", crop.size, (*ground, 255))
    tile.alpha_composite(crop)
    tile.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS).save(HERE / "agent" / "owl-avatar.webp", "WEBP", quality=88, method=6)
    print("wrote", HERE / "agent" / "owl-avatar.webp", "ground", ground)


if __name__ == "__main__":
    main()
