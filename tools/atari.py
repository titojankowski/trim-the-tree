"""Atari 8-bit color model and the image converter.

Screen: ANTIC mode E, 160 x 192, 2 bits per pixel. Pixel values:
  0 = COLBK (always black here, so the side borders stay black)
  1 = COLPF0, 2 = COLPF1, 3 = COLPF2  -> set again on every scanline by a DLI
So each line has black + 3 free colors from the 128-color NTSC palette.
"""
import numpy as np

W, H = 160, 192


def ntsc_palette() -> np.ndarray:
    """128 RGB colours (index = Atari colour byte >> 1), from the A8E/jsA8E emulator's palette formula
    (js/render/palette.js). An earlier home-made formula put the hues in the wrong places."""
    angle = [0.0, 163.0, 150.0, 109.0, 42.0, 17.0, -3.0, -14.0, -26.0, -53.0, -80.0,
             -107.0, -134.0, -161.0, -188.0, -197.0]
    pal = np.zeros((16, 8, 3))
    for hue in range(16):
        for l8 in range(8):
            lum = l8 * 2
            if hue == 0:
                ds, dy = 0.0, lum / 15.0
            else:
                ds, dy = 0.5, (lum + 0.9) / 15.9
            a = np.radians(angle[hue])
            r = dy + ds * np.sin(a)
            g = dy - 27 / 53 * ds * np.sin(a) - 10 / 53 * ds * np.cos(a)
            b = dy + ds * np.cos(a)
            pal[hue, l8] = np.clip(np.array([r, g, b]) * 256, 0, 255)
    return np.floor(pal.reshape(128, 3))


PAL = ntsc_palette()


def color_byte(index: int) -> int:
    return (index << 1) & 0xFE


def _lin(rgb):
    return (np.asarray(rgb, float) / 255.0) ** 2.2


PAL_LIN = _lin(PAL)
BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16 - 0.5


def oklab(rgb) -> np.ndarray:
    """sRGB 0..255 -> OKLab (perceptual: equal distances look about equally different)."""
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    lms = np.cbrt(c @ m1.T)
    lab = lms @ m2.T
    lab[..., 1:] *= 1.4  # weigh hue a bit more: a green tree must stay green
    return lab


PAL_LAB = oklab(PAL)


def _choose(lab_px: np.ndarray, weights: np.ndarray, keep=None, k: int = 3) -> list:
    """Pick 3 palette colors (besides black) that best cover these pixels."""
    D = ((lab_px[:, None, :] - PAL_LAB[None]) ** 2).sum(-1)  # pixels x 128
    base = D[:, 0].copy()  # black is always available
    chosen = []
    for _ in range(k):  # greedy
        cost = (np.minimum(base[:, None], D) * weights[:, None]).sum(0)
        cost[[0] + chosen] = np.inf
        best = int(cost.argmin())
        chosen.append(best)
        base = np.minimum(base, D[:, best])
    for _ in range(2):  # improve: try every color in every slot
        for slot in range(k):
            others = [c for i, c in enumerate(chosen) if i != slot]
            b = np.minimum(D[:, 0], D[:, others].min(1))
            cost = (np.minimum(b[:, None], D) * weights[:, None]).sum(0)
            cost[[0] + others] = np.inf
            if keep is not None:  # small bonus for keeping the line above's colors (less flicker in bands)
                for c in keep:
                    cost[c] *= 0.97
            chosen[slot] = int(cost.argmin())
    return chosen


def convert(img: np.ndarray, fixed=None, dither: float = 1.0, k: int = 3):
    """img: H x W x 3 uint8 (160 x 192 logical pixels).

    fixed: optional {line: [c1, c2, c3]} palette indices to force on some lines.
    Returns (pixels H x W of 0..3, colors H x 3 of palette indices, preview H x W x 3 uint8).
    """
    lab = oklab(img)
    H = img.shape[0]
    pix = np.zeros((H, W), np.uint8)
    cols = np.zeros((H, 3), np.int16)
    prev = None
    for y in range(H):
        if fixed and y in fixed:
            choice = list(fixed[y])
        else:
            rows = [r for r in (y - 1, y, y + 1) if 0 <= r < H]
            px = np.vstack([lab[r] for r in rows])
            w = np.concatenate([np.full(W, 1.0 if r == y else 0.35) for r in rows])
            choice = _choose(px, w, prev, k)
            if prev is not None and k == 3:  # same color -> same register as the line above
                ordered = [None, None, None]
                rest = []
                for c in choice:
                    if c in prev and ordered[prev.index(c)] is None:
                        ordered[prev.index(c)] = c
                    else:
                        rest.append(c)
                choice = [o if o is not None else rest.pop(0) for o in ordered]
        prev = choice
        line_pal = PAL_LAB[[0] + choice]
        choice = list(choice) + [0] * (3 - len(choice))
        cols[y] = choice
        row = lab[y]
        d = ((row[:, None, :] - line_pal[None]) ** 2).sum(-1)
        nearest = np.argsort(d, 1)[:, :2]
        a, b = line_pal[nearest[:, 0]], line_pal[nearest[:, 1]]
        ab = b - a
        t = ((row - a) * ab).sum(1) / np.maximum((ab ** 2).sum(1), 1e-9)
        thr = BAYER4[y % 4][np.arange(W) % 4] * dither + 0.5
        pix[y] = np.where(t > thr, nearest[:, 1], nearest[:, 0])
    return pix, cols, render(pix, cols)


def render(pix: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """What the Atari shows: H x W x 3 uint8."""
    H = pix.shape[0]
    out = np.zeros((H, W, 3), np.uint8)
    for y in range(H):
        lp = np.vstack([PAL[0], PAL[cols[y]]]).astype(np.uint8)
        out[y] = lp[pix[y]]
    return out


def to_bytes(pix: np.ndarray) -> bytes:
    """Pack 2-bit pixels, 4 per byte, left pixel in the high bits."""
    p = pix.reshape(pix.shape[0], W // 4, 4).astype(np.uint8)
    return bytes((p[..., 0] << 6 | p[..., 1] << 4 | p[..., 2] << 2 | p[..., 3]).reshape(-1).tolist())


def show_big(preview: np.ndarray, scale: int = 4):
    """Upscale for viewing on a modern screen: each Atari pixel is 2 wide by 1 tall."""
    from PIL import Image
    im = Image.fromarray(preview).resize((W * 2 * scale // 2 * 2, H * scale // 1), Image.NEAREST)
    return im
