"""Cut the Cryo lab scene into layers: the empty room (dawn and night) and one sprite per object.

The art is the owner's, in src/. scene.webp is the furnished dawn room and plate.webp the same room emptied; the
image generator made one as an in-place edit of the other, so the two line up pixel for pixel. scene-night and
plate-night are the same pair at night. owl-shut and owl-talk are the dawn room with only the owl's eyes closed or
its beak open. An object is wherever a scene differs from its plate inside that object's box below.

Writes, next to this file: plate.webp and plate-night.webp, <key>.webp and <key>-night.webp for every sprite, and
sprites.css (each sprite's place in the room and its images). Run from the repo root:

    uv run --with pillow --with numpy --with scipy python core/web/shell/scenes/cryolab-v1/make_scene.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
W, H = 1086, 1448  # source pixels; sprites.css places everything in percent of these

# key, box (x0, y0, x1, y1) in source pixels, difference threshold. Order matters: a pixel belongs to the first
# object that claims it (the owl before the fridge it stands on, the steam before its mug).
OBJECTS = [
    ("glow", (396, 1072, 716, 1150), 0),  # the cyan pool on the floor under the fridge: a soft layer of its own, so it can pulse
    ("owl", (446, 306, 562, 435), 40),
    ("fridge", (394, 298, 718, 1145), 40),
    ("sphere", (126, 110, 242, 234), 40),
    ("crystals", (250, 150, 366, 234), 40),
    ("z", (516, 44, 580, 100), 40),
    ("mailbox", (626, 168, 720, 262), 40),
    ("monitor", (722, 226, 992, 402), 22),  # its dark frame is close to the wall colour
    ("coins", (798, 410, 932, 482), 40),
    ("board", (740, 522, 988, 722), 40),
    ("laptop", (148, 730, 294, 845), 40),
    ("steam", (305, 712, 372, 786), 25),
    ("mug", (305, 786, 382, 845), 40),
    ("notebook", (96, 845, 352, 958), 40),
    ("arcade", (743, 726, 982, 1082), 40),
    ("news", (96, 1068, 252, 1272), 40),
]
# the four-point sparkles hanging in the air (boxes around each)
SPARKS = [(312, 128, 342, 160), (423, 342, 453, 374), (685, 538, 716, 570), (682, 800, 713, 832)]
DOOR = (477, 112, 609, 280)  # the door leaf, cut from the plates so it can swing open
# the owl's frames take only these parts from their edits (the generator also redrew the body a little,
# which would flicker as the frames swap): the eyes for the blink, the beak for talking
FRAMES = {"owl-shut": ("owl-shut", (486, 324, 554, 364)), "owl-talk": ("owl-talk", (504, 352, 540, 386))}
# the art's news stand held blank sheets; print a newspaper on the front one (its corners, and the rack's front
# crossbar that hides part of it): masthead, rule, headline, a photo and two columns of type
NEWS_SHEET = [(143, 1106), (202, 1094), (214, 1192), (152, 1196)]
NEWS_BAR = [(140, 1140), (245, 1114), (245, 1138), (140, 1166)]


def load(name: str) -> np.ndarray:
    return np.asarray(Image.open(SRC / f"{name}.webp").convert("RGB")).astype(np.int16)


def diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.abs(a - b).max(axis=2)


def clean(m: np.ndarray, min_area: int = 25) -> np.ndarray:
    m = nd.binary_opening(m, iterations=1)
    m = nd.binary_closing(m, iterations=3)
    m = nd.binary_fill_holes(m)
    lab, n = nd.label(m)
    if not n:
        return m
    sizes = nd.sum(m, lab, range(1, n + 1))
    return np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= min_area])


def boxed(m: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    x0, y0, x1, y1 = box
    out = np.zeros_like(m)
    out[y0:y1, x0:x1] = m[y0:y1, x0:x1]
    return out


def inside(poly: list[tuple[int, int]], xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Which points lie inside the polygon (even-odd rule)."""
    res = np.zeros(xs.shape, bool)
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1], strict=True):
        res ^= ((y1 > ys) != (y2 > ys)) & (xs < (x2 - x1) * (ys - y1) / (y2 - y1 + 1e-9) + x1)
    return res


def print_newspaper(day: np.ndarray, night: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ink a newspaper onto the news stand's front sheet, in the sheet's own tilt, for both lights."""
    ys, xs = np.mgrid[0:H, 0:W]
    sheet = inside(NEWS_SHEET, xs, ys) & ~inside(NEWS_BAR, xs, ys)
    paper = np.median(day[sheet], axis=0)
    sheet &= np.abs(day - paper).max(axis=2) < 60  # only where the paper shows, not the rack's wood
    (x0, y0), (x1, y1) = NEWS_SHEET[0], NEWS_SHEET[1]
    length = float(np.hypot(x1 - x0, y1 - y0))
    c, s = (x1 - x0) / length, (y1 - y0) / length
    u, v = (xs - x0) * c + (ys - y0) * s, -(xs - x0) * s + (ys - y0) * c  # along and down the sheet
    ink = np.zeros((H, W), np.float32)
    rng = np.random.default_rng(7)

    def band(v0: float, v1: float, u0: float, u1: float, k: float) -> None:
        sel = (v >= v0) & (v < v1) & (u >= u0) & (u < u1)
        ink[sel] = np.maximum(ink[sel], k)

    m, col = 5, length / 2
    u_ = m
    while u_ < length - m - 2:  # the masthead's letters
        w = rng.integers(3, 6)
        band(4, 10, u_, min(u_ + w, length - m), 0.72)
        u_ += w + 1
    band(12, 13.5, m, length - m, 0.45)  # rule under the masthead
    band(16, 20, m, length * 0.78, 0.6)  # headline
    band(24, 39, col + 2, length - m, 0.28)  # photo, with a frame
    for f in ((24, 25.5, col + 2, length - m), (37.5, 39, col + 2, length - m), (24, 39, col + 2, col + 3.5), (24, 39, length - m - 1.5, length - m)):
        band(*f, 0.5)
    for row in np.arange(24, 92, 5):  # two columns of type, ragged words
        for a0, a1 in ((m, col - 2), (col + 2, length - m)):
            if a0 > col and row < 42:
                continue
            u_ = a0
            while u_ < a1 - 2:
                w = rng.integers(4, 11)
                band(row, row + 2, u_, min(u_ + w, a1), 0.42)
                u_ += w + 2
    k = (ink * sheet)[..., None]
    return tuple((img * (1 - k) + img * 0.18 * k).round().astype(np.int16) for img in (day, night))


def sprite(rgb: np.ndarray, mask: np.ndarray, bbox: tuple[int, int, int, int], alpha: np.ndarray | None = None) -> Image.Image:
    """The masked pixels inside bbox as RGBA, with the edge softened by a fraction of a pixel (or a given alpha)."""
    x0, y0, x1, y1 = bbox
    if alpha is None:
        a = nd.gaussian_filter(mask.astype(np.float32), 0.6)
        a = np.clip(a * 1.6, 0, 1) * 255
    else:
        a = alpha * 255
    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), a.astype(np.uint8)])
    return Image.fromarray(rgba[y0:y1, x0:x1], "RGBA")


def bbox_of(mask: np.ndarray, pad: int = 2) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(mask)
    return (max(0, xs.min() - pad), max(0, ys.min() - pad), min(W, xs.max() + 1 + pad), min(H, ys.max() + 1 + pad))


def fit_light(day: np.ndarray, night: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Per-channel linear map from dawn colours to night colours, fitted over the masked pixels."""
    coef = []
    for c in range(3):
        x, y = day[..., c][mask].astype(np.float64), night[..., c][mask].astype(np.float64)
        a, b = np.polyfit(x, y, 1)
        coef.append((a, b))
    return np.array(coef)


def save(im: Image.Image, name: str, **kw) -> None:
    im.save(HERE / f"{name}.webp", "WEBP", method=6, **kw)


def main() -> None:
    day, plate, night, plate_n = load("scene"), load("plate"), load("scene-night"), load("plate-night")
    d_day, d_night = diff(day, plate), diff(night, plate_n)
    claimed = np.zeros((H, W), bool)
    rules, placed = [], []

    def place(key: str, bbox: tuple[int, int, int, int]) -> None:
        x0, y0, x1, y1 = bbox
        placed.append((key, f"left:{x0 / W * 100:.3f}%;top:{y0 / H * 100:.3f}%;width:{(x1 - x0) / W * 100:.3f}%;height:{(y1 - y0) / H * 100:.3f}%"))

    # sparkles first, so the objects around them leave them out
    for i, box in enumerate(SPARKS, start=1):
        m = boxed(clean(d_day > 40, 10), box)
        m = nd.binary_dilation(m, iterations=2) & boxed(np.ones((H, W), bool), box)
        claimed |= m
        bb = bbox_of(m)
        key = f"spark{i}"
        save(sprite(day, m, bb), key, quality=92, alpha_quality=100)
        save(sprite(night, m, bb), f"{key}-night", quality=92, alpha_quality=100)
        place(key, bb)
    sparks = len(SPARKS)

    masks = {}
    for key, box, t in OBJECTS:
        if key == "glow":  # alpha follows how much light the glow adds to the floor
            m = boxed(np.ones((H, W), bool), box)
            bb = box
            for light_img, base, name in ((day, plate, key), (night, plate_n, f"{key}-night")):
                a = np.clip((diff(light_img, base).astype(np.float32) - 6) / 45, 0, 1) * m
                save(sprite(light_img, m, bb, nd.gaussian_filter(a, 1.0)), name, quality=92, alpha_quality=100)
            claimed |= m
            place(key, bb)
            continue
        m = boxed(clean(d_day > t), box) & ~claimed
        m = nd.binary_dilation(m, iterations=2) & boxed(np.ones((H, W), bool), box) & ~claimed
        near = nd.binary_dilation(m, iterations=6)
        mn = m | (boxed(clean(d_night > t), box) & near & ~claimed)  # night glows may reach a little further
        claimed |= mn
        masks[key] = (m, mn)
        bb = bbox_of(mn)
        d_img, n_img = print_newspaper(day, night) if key == "news" else (day, night)
        save(sprite(d_img, m, bb), key, quality=92, alpha_quality=100)
        save(sprite(n_img, mn, bb), f"{key}-night", quality=92, alpha_quality=100)
        place(key, bb)
        if key == "owl":
            light = fit_light(day, night, m)
            for frame, (src_name, part) in FRAMES.items():
                src = load(src_name)
                changed = nd.binary_dilation(boxed(diff(src, day) > 20, part), iterations=2) & m
                blend = nd.gaussian_filter(changed.astype(np.float32), 1.0)[..., None]  # soft seam around the part
                f_day = (day * (1 - blend) + src * blend).round().astype(np.int16)
                lit = np.stack([light[c, 0] * src[..., c] + light[c, 1] for c in range(3)], axis=2)
                f_night = (night * (1 - blend) + lit * blend).round().astype(np.int16)
                save(sprite(f_day, m, bb), frame, quality=92, alpha_quality=100)
                save(sprite(f_night, mn, bb), f"{frame}-night", quality=92, alpha_quality=100)

    # the door leaf, from the plates (it is part of the room, not an object)
    door = np.zeros((H, W), bool)
    x0, y0, x1, y1 = DOOR
    door[y0:y1, x0:x1] = True
    save(sprite(plate, door, DOOR), "door", quality=92, alpha_quality=100)
    save(sprite(plate_n, door, DOOR), "door-night", quality=92, alpha_quality=100)
    place("door", DOOR)

    save(Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8)), "plate", quality=84)
    save(Image.fromarray(np.clip(plate_n, 0, 255).astype(np.uint8)), "plate-night", quality=84)

    frames = {"owl": ("owl-shut", "owl-talk")}
    day_rules, night_rules = [".c1-plate{background-image:url(plate.webp)}"], [".c1-plate{background-image:url(plate-night.webp)}"]
    for key, pos in placed:
        rules.append(f".c1 [data-k={key}]{{{pos}}}")
        day_rules.append(f".c1 [data-k={key}]>.c1-img{{background-image:url({key}.webp)}}")
        night_rules.append(f".c1 [data-k={key}]>.c1-img{{background-image:url({key}-night.webp)}}")
        for i, fr in enumerate(frames.get(key, ())):
            cls = ("c1-shut", "c1-talk")[i]
            day_rules.append(f".c1 [data-k={key}]>.{cls}{{background-image:url({fr}.webp)}}")
            night_rules.append(f".c1 [data-k={key}]>.{cls}{{background-image:url({fr}-night.webp)}}")
    css = ["/* Cryo lab, scene v1: where each layer sits (percent of the room) and its dawn and night images.",
           "   Generated by make_scene.py from src/; edit the script, not this file. */", *rules, *day_rules,
           "@media (prefers-color-scheme:dark){",
           *(f":root:not([data-theme=light]) {r}" for r in night_rules), "}",
           *(f":root[data-theme=dark] {r}" for r in night_rules)]
    (HERE / "sprites.css").write_text("\n".join(css) + "\n", encoding="utf-8")
    print(f"{len(placed)} layers ({sparks} sparkles) -> {HERE}")


if __name__ == "__main__":
    main()
