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


def main() -> None:
    im = Image.open(SRC).convert("RGBA")
    ground = im.getpixel((60, 70))[:3]  # the logo's dark teal inside its frame
    crop = im.crop(BOX)
    tile = Image.new("RGBA", crop.size, (*ground, 255))
    tile.alpha_composite(crop)
    tile.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS).save(HERE / "agent" / "owl-avatar.webp", "WEBP", quality=88, method=6)
    print("wrote", HERE / "agent" / "owl-avatar.webp", "ground", ground)


if __name__ == "__main__":
    main()
