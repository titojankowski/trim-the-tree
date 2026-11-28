#!/usr/bin/env python3
"""Make src/assets.s (and build/*.png previews) from the paintings in art/paint.py.

Screen layout: 176 lines of ANTIC mode E, 40 bytes per line. The game copies BASE to the
screen, then applies patches. A patch entry is 4 bytes: offset lo, offset hi, AND mask, OR value.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "art"))
import atari  # noqa: E402
import paint  # noqa: E402
import sprites  # noqa: E402

AW, AH = paint.AW, paint.AH
TREE_LINES = range(0, 146)       # lines with the tree: fixed colour roles
BAYER = atari.BAYER4


def hue_lum(h, l):
    """Atari colour byte for hue 0..15, luminance 0..7."""
    return (h << 4) | (l << 1)


def pal_index(byte):
    return byte >> 1


def set_px(pix, x, y, v):
    if 0 <= x < AW and 0 <= y < AH:
        pix[y, x] = v


def patch_entries(base, new):
    """Bytes that differ -> list of (offset, and_mask, or_value)."""
    a, b = atari.to_bytes(base), atari.to_bytes(new)
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            # mask out exactly the pixels that changed
            mask = 0
            for k in range(4):
                sh = 6 - 2 * k
                if (x >> sh) & 3 != (y >> sh) & 3:
                    mask |= 3 << sh
            out.append((i, (~mask) & 0xFF, y & mask))
    return out


def asm_bytes(name, data, per=16):
    lines = [f"{name}:"]
    data = list(data)
    for i in range(0, len(data), per):
        lines.append("    .byte " + ",".join(f"${v:02X}" for v in data[i:i + per]))
    return "\n".join(lines)


def asm_patch(name, entries):
    flat = []
    for off, andm, orv in entries:
        flat += [off & 0xFF, off >> 8, andm, orv]
    return f"{name}_len = {len(entries)}\n" + asm_bytes(name, flat)


def main():
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    rgb_img, mask = paint.paint_base()
    rgb = paint.to_atari(rgb_img)
    # tree lines: role-based; floor lines: free chooser on the whole picture, then keep only floor rows
    pix, pf0, pf1, pf2 = np.zeros((AH, AW), np.uint8), np.zeros(AH, np.uint8), np.zeros(AH, np.uint8), np.zeros(AH, np.uint8)
    free_pix, free_cols, _ = atari.convert(rgb)
    m = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize((AW, AH), Image.BOX)) > 100
    rgbf = rgb.astype(float)
    for y in range(AH):
        if y in TREE_LINES:
            row = rgbf[y]
            if m[y].any():
                tree = row[m[y]]
                lum = tree @ [0.3, 0.59, 0.11]
                target = tree[lum >= np.percentile(lum, 85)].mean(0)
                d = ((atari.PAL_LAB - atari.oklab(target[None])[0]) ** 2).sum(1)
                d[:16] += 0.02  # not grey
                g = int(d.argmin())
                gl = atari.PAL[g] @ [0.3, 0.59, 0.11]
                t = np.clip((row @ [0.3, 0.59, 0.11]) / max(gl, 1), 0, 1.5)
                thr = BAYER[y % 4][np.arange(AW) % 4] + 0.5
                pix[y] = np.where(m[y] & (t > thr), 1, 0)
                pf0[y] = atari.color_byte(g)
            else:
                pf0[y] = hue_lum(12, 3)
            pf1[y] = hue_lum(0, 1)   # unlit bulbs: very dark grey
            pf2[y] = hue_lum(4, 4)   # ornaments: replaced by the player's choice
        else:
            pix[y] = free_pix[y]
            pf0[y], pf1[y], pf2[y] = [atari.color_byte(c) for c in free_cols[y]]

    base = pix.copy()
    # lights: each bulb is 1 pixel wide, 2 lines tall, colour role 2
    lit = base.copy()
    light_order = []
    for (x, y) in paint.light_spots():
        if y + 1 >= TREE_LINES.stop:
            continue
        set_px(lit, x, y, 2)
        set_px(lit, x, y + 1, 2)
        light_order.append((x, y))
    # one patch per bulb, in stringing order
    bulbs = []
    for (x, y) in light_order:
        one = base.copy()
        set_px(one, x, y, 2)
        set_px(one, x, y + 1, 2)
        bulbs.append(patch_entries(base, one))
    # ornaments: role 3
    orn = []
    for (x, y, _r) in paint.ornament_spots():
        one = base.copy()
        for dy, r in enumerate(paint.ORNAMENT):
            for dx, ch in enumerate(r):
                if ch == "X":
                    set_px(one, x - 2 + dx, y - 2 + dy, 3)
        orn.append(patch_entries(base, one))
    # star topper: role 3 on the top lines
    star = base.copy()
    sx, sy = paint.topper_spot()
    for dy, r in enumerate(paint.STAR):
        for dx, ch in enumerate(r):
            if ch == "X":
                set_px(star, sx + dx, sy + dy, 3)
    star_patch = patch_entries(base, star)
    star_lines = (sy, sy + len(paint.STAR))
    orn_lines = sorted({y - 2 + dy for (_, y, _r) in paint.ornament_spots() for dy in range(len(paint.ORNAMENT))})
    # per line: ornament shade (luminance 0..7, $FF = no ornament) and ornament row (for mixed colours)
    orn_shade = [0xFF] * AH
    orn_row = [0] * AH
    for (_, y, r) in paint.ornament_spots():
        for dy, lum in enumerate([5, 7, 7, 6, 5, 4, 2]):
            if orn_shade[y - 2 + dy] == 0xFF:
                orn_shade[y - 2 + dy] = lum
                orn_row[y - 2 + dy] = r

    # ---- preview of the finished tree (rainbow lights, red ornaments, star)
    full = base.copy()
    for (x, y) in light_order:
        set_px(full, x, y, 2)
        set_px(full, x, y + 1, 2)
    for (x, y, _r) in paint.ornament_spots():
        for dy, r in enumerate(paint.ORNAMENT):
            for dx, ch in enumerate(r):
                if ch == "X":
                    set_px(full, x - 2 + dx, y - 2 + dy, 3)
    full = np.where(star == 3, 3, full)
    cols = np.stack([pf0, pf1, pf2], 1).astype(int) >> 1
    prev_cols = cols.copy()
    for y in TREE_LINES:
        prev_cols[y, 1] = (((y // 3) % 15 + 1) << 3) | 6
        prev_cols[y, 2] = (4 << 3) | 5
    for y in range(*star_lines):
        prev_cols[y, 2] = (1 << 3) | 7
    Image.fromarray(atari.render(base, cols)).resize((640, 352), Image.NEAREST).save(out / "main_bare.png")
    Image.fromarray(atari.render(full, prev_cols)).resize((640, 352), Image.NEAREST).save(out / "main_full.png")
    rgb_img.save(out / "main_paint.png")

    # ---- assembly output
    parts = [
        "; generated by tools/build_assets.py -- do not edit",
        '.export _base_screen, _base_pf0, _base_pf1, _base_pf2',
        '.export _bulbs, _bulbs_count, _orns, _orns_count, _star_patch, _star_patch_len',
        '.export _star_top, _star_bottom, _orn_lines, _orn_lines_count',
        '.export _sprite_data, _sprite_frames, _orn_shade, _orn_row',
        '.segment "RODATA"',
        asm_bytes("_base_screen", atari.to_bytes(base), 40),
        asm_bytes("_base_pf0", pf0.tolist()),
        asm_bytes("_base_pf1", pf1.tolist()),
        asm_bytes("_base_pf2", pf2.tolist()),
    ]
    # bulbs and ornaments: tables of pointers + counts (each bulb/ornament is its own small patch)
    for name, group in (("bulb", bulbs), ("orn", orn)):
        for i, e in enumerate(group):
            parts.append(asm_patch(f"{name}{i}", e))
        parts.append(f"_{name}s:")
        for i, e in enumerate(group):
            parts.append(f"    .word {name}{i}")
            parts.append(f"    .byte {len(e)}")
        parts.append(f"_{name}s_count: .byte {len(group)}")
    parts.append(asm_patch("_star_patch_data", star_patch))
    parts.append(f"_star_patch: .word _star_patch_data\n_star_patch_len: .byte {len(star_patch)}")
    parts.append(f"_star_top: .byte {star_lines[0]}\n_star_bottom: .byte {star_lines[1]}")
    parts.append(asm_bytes("_orn_lines", orn_lines) + f"\n_orn_lines_count: .byte {len(orn_lines)}")
    parts.append(asm_bytes("_orn_shade", orn_shade))
    parts.append(asm_bytes("_orn_row", orn_row))
    sp, frames = sprites.build()
    parts.append(asm_bytes("_sprite_data", sp))
    parts.append(f"_sprite_frames: .byte {frames}")
    (ROOT / "src" / "assets.s").write_text("\n".join(parts) + "\n")
    print(f"base {len(atari.to_bytes(base))} B, bulbs {len(bulbs)} ({sum(map(len, bulbs))} entries), "
          f"ornaments {len(orn)} ({sum(map(len, orn))} entries), star {len(star_patch)} entries, "
          f"sprite frames {frames}")


if __name__ == "__main__":
    main()
