"""Paint the illustrations at high resolution; they are converted to Atari pixels later.

Main view: 160 x 176 mode-E pixels (176 picture lines; 2 text lines go below).
Canvas: 640 x 352 (4 x 2 per Atari pixel, because a mode-E pixel is 2 color clocks wide).

Colour roles on the tree lines (see tools/build_assets.py):
  0 black   - the dark room, needle shadows
  1 PF0     - needle green (one shade per line, from this painting)
  2 PF1     - the lights (colour table chosen by the player, cycled to twinkle)
  3 PF2     - ornaments and the topper (colour table chosen by the player)
Everything is drawn with a fixed random seed, so every build makes the same pictures.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CW, CH = 640, 352
AW, AH = 160, 176           # Atari pixels
SX, SY = CW // AW, CH // AH  # 4, 2

TREE_CX = 320
TREE_TOP = 40      # canvas y of the tip
TREE_BASE = 286    # canvas y of the lowest branches
TREE_HALF = 150    # half width at the base


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def tree_half(y):
    """Half width of the tree at canvas height y (0 above the tip)."""
    if y < TREE_TOP:
        return 0
    f = (y - TREE_TOP) / (TREE_BASE - TREE_TOP)
    tier = (f * 5) % 1.0  # five tiers that flare out
    return TREE_HALF * min(1.0, f * 0.86 + 0.14 * tier) if y <= TREE_BASE + 10 else 0


def paint_base(seed=7):
    """The dark room and the bare tree. Returns (rgb image, tree mask)."""
    rng = random.Random(seed)
    img = Image.new("RGB", (CW, CH), (0, 0, 0))
    d = ImageDraw.Draw(img)
    # floor: warm planks lit by a fire off-screen to the right, fading into the dark
    for y in range(292, CH):
        t = (y - 292) / (CH - 292)
        d.line([(0, y), (CW, y)], fill=lerp((40, 22, 12), (96, 56, 30), t))
    for i in range(-14, 26):
        d.line([(320 + i * 26, 292), (320 + i * 64, CH)], fill=(30, 16, 8), width=2)
    # tree stand: a red bucket
    d.polygon([(TREE_CX - 40, 336), (TREE_CX - 30, 296), (TREE_CX + 30, 296), (TREE_CX + 40, 336)], fill=(150, 30, 26))
    d.rectangle([TREE_CX - 40, 330, TREE_CX + 40, 338], fill=(104, 18, 16))
    d.rectangle([TREE_CX - 31, 300, TREE_CX + 31, 304], fill=(196, 64, 50))
    d.rectangle([TREE_CX - 7, 284, TREE_CX + 7, 298], fill=(70, 42, 24))
    # the box of ornaments, on the floor to the left (the cat wants it)
    bx0, by0, bx1, by1 = 70, 300, 170, 340
    d.polygon([(bx0, by0), (bx1, by0), (bx1 + 14, by0 - 10), (bx0 + 14, by0 - 10)], fill=(176, 128, 80))
    d.rectangle([bx0, by0, bx1, by1], fill=(140, 96, 56))
    d.rectangle([bx0, by0, bx1, by0 + 8], fill=(180, 40, 40))
    d.polygon([(bx1, by0), (bx1 + 14, by0 - 10), (bx1 + 14, by1 - 10), (bx1, by1)], fill=(96, 62, 36))
    for i, c in enumerate([(220, 50, 50), (240, 200, 60), (70, 120, 230)]):
        d.ellipse([bx0 + 16 + i * 26, by0 - 16, bx0 + 34 + i * 26, by0 + 2], fill=c)
    # tree silhouette with a jagged edge
    mask = Image.new("L", (CW, CH), 0)
    md = ImageDraw.Draw(mask)
    left, right = [], []
    for y in range(TREE_TOP, TREE_BASE + 12, 3):
        h = tree_half(y) + rng.uniform(-6, 6) * (y > TREE_TOP + 10)
        left.append((TREE_CX - h, y))
        right.append((TREE_CX + h, y))
    md.polygon(left + right[::-1], fill=255)
    m = np.asarray(mask) > 0
    # needles: shade from dark (left, inside) to light (right edge, near the fire)
    a = np.asarray(img).astype(float)
    yy, xx = np.mgrid[0:CH, 0:CW]
    half = np.array([tree_half(y) for y in range(CH)])[:, None]
    side = np.where(half > 0, (xx - TREE_CX) / np.maximum(half, 1), 0)
    depth = np.clip(1 - np.abs(side), 0, 1)
    base_light = 0.35 + 0.45 * (side + 1) / 2 + 0.2 * (yy / CH)
    tierf = ((yy - TREE_TOP) / (TREE_BASE - TREE_TOP) * 5) % 1.0
    light = base_light * (0.55 + 0.45 * tierf)  # each tier is lit at its lower edge
    green = np.stack([18 + 30 * light, 70 + 120 * light, 36 + 50 * light], -1)
    a = np.where(m[..., None], green, a)
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    # needle strokes for texture
    for _ in range(5200):
        y = rng.uniform(TREE_TOP + 4, TREE_BASE + 6)
        h = tree_half(y)
        x = TREE_CX + rng.uniform(-1, 1) * h * 0.97
        if not m[int(y), int(x)]:
            continue
        s = (x - TREE_CX) / max(h, 1)
        lum = 0.25 + 0.6 * (s + 1) / 2 + rng.uniform(-0.25, 0.25)
        c = lerp((6, 26, 12), (110, 200, 110), lum)
        ang = math.radians(rng.choice([205, 225, 315, 335]) + rng.uniform(-12, 12))
        ln = rng.uniform(8, 18)
        d.line([(x, y), (x + math.cos(ang) * ln, y - math.sin(ang) * ln * 0.6)], fill=c, width=2)
    img = Image.fromarray(np.where(m[..., None], np.asarray(img), np.asarray(img) * 0 + np.asarray(img)).astype(np.uint8))
    return img, m


# ------------------------------------------------------------ decorations (positions in Atari pixels)

def light_spots(seed=11):
    """Bulb positions along a spiral that winds up the tree, bottom to top (order = stringing order)."""
    rng = random.Random(seed)
    pts = []
    turns = 7.5
    n = 190
    for i in range(n):
        f = i / (n - 1)
        y = TREE_BASE - 8 - f * (TREE_BASE - TREE_TOP - 20)
        h = tree_half(y) * 0.92
        ang = f * turns * 2 * math.pi
        x = TREE_CX + math.sin(ang) * h
        if math.cos(ang) < -0.25:   # behind the tree: hidden
            continue
        pts.append((int(x / SX), int(y / SY) + rng.choice([0, 0, 1])))
    return pts


ORN_ROWS = [84, 118, 152, 186, 220, 254]   # canvas y of the 6 ornament rows


def ornament_spots(seed=5):
    """(x, y, row) in Atari pixels; y is the top line of the 7-line ornament. Rows are straight,
    so each row has its own 7 colour lines and can hold a different kind of ornament."""
    rng = random.Random(seed)
    spots = []
    for i, r in enumerate(ORN_ROWS):
        h = tree_half(r + 6) * 0.82
        k = 2 + i  # more ornaments lower down, where the tree is wider
        for j in range(k):
            f = (j + 0.5 + (0.5 if i % 2 else 0)) / (k + (0.5 if i % 2 else 0))
            x = TREE_CX - h + 2 * h * f + rng.uniform(-6, 6)
            spots.append((int(x / SX), int(r / SY) - 2, i))
    return spots


# Ornament kinds: 5 x 7 pixel shapes. Colours come from the colour table of the row's 7 lines.
SHAPES = {
    "bauble": [".XX..", "XXXX.", "XXXX.", "XXXX.", "XXXX.", "XXXX.", ".XX.."],
    "cane":   [".XXX.", "XX.XX", "XX...", "XX...", "XX...", "XX...", "XX..."],
    "bell":   ["..X..", ".XXX.", ".XXX.", ".XXX.", "XXXXX", "XXXXX", "..X.."],
    "flake":  ["..X..", "X.X.X", ".XXX.", "XXXXX", ".XXX.", "X.X.X", "..X.."],
    "cookie": [".XXX.", ".XXX.", "XXXXX", ".XXX.", ".XXX.", ".X.X.", "XX.XX"],
}
SHAPE_ORDER = ["bauble", "cane", "bell", "flake", "cookie"]

# Presents on the floor (Atari pixels): x, top line, width, height. Colour role 3 on floor lines.
PRESENTS = [(94, 150, 16, 20), (52, 156, 14, 14), (110, 160, 12, 10)]
MOCHI_BOX = (124, 140)   # sprite position (x, top line) of the box for Mochi


STAR = ["....X....",
        "....X....",
        "...XXX...",
        "XXXXXXXXX",
        ".XXXXXXX.",
        "..XXXXX..",
        "..XX.XX..",
        ".XX...XX.",
        ".X.....X."]


def topper_spot():
    return int(TREE_CX / SX) - 4, int(TREE_TOP / SY) - 10


def to_atari(img):
    """640 x 352 canvas -> 160 x 176 Atari pixels."""
    return np.asarray(img.filter(ImageFilter.GaussianBlur(0.7)).resize((AW, AH), Image.LANCZOS))
