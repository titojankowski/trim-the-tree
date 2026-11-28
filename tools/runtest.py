#!/usr/bin/env python3
"""Play the AUTOPLAY build in atari800 with no window, save the machine state at every
checkpoint(), and draw each state to build/test/checkpoint-N.png.

Usage: tools/runtest.py [count]   (default 10 checkpoints)
"""
import gzip
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import atari  # noqa: E402

OUT = ROOT / "build" / "test"


def labels(path):
    out = {}
    for line in path.read_text().splitlines():
        m = re.match(r"al ([0-9A-F]+) \.(\S+)", line)
        if m:
            out[m.group(2)] = int(m.group(1), 16)
    return out


def run(count):
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.a8s"):
        f.unlink()
    lab = labels(ROOT / "build" / "test.lbl")
    cmds = [f"BPC {lab['_checkpoint']:04X}"]
    for i in range(1, count + 1):
        cmds += ["CONT", f"SAVESTATE {OUT / f'state-{i}.a8s'}"]
    script = "\n".join(cmds) + "\n"
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    cmd = ["script", "-q", "/dev/null", "atari800", "-nobasic", "-xl", "-turbo", "-monitor",
           "-run", str(ROOT / "build" / "test.xex")]
    log = open(OUT / "monitor.log", "w")
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True, env=env)
    p.stdin.write(script)
    p.stdin.flush()  # keep stdin open: the emulator quits when it closes
    last = OUT / f"state-{count}.a8s"
    t0 = time.time()
    while time.time() - t0 < 240 and not last.exists():
        time.sleep(0.5)
    time.sleep(1)
    try:
        p.stdin.write("QUIT\n")
        p.stdin.close()
        p.wait(timeout=10)
    except Exception:
        p.kill()
    log.close()
    return lab


def ram_of(state: Path, lab) -> bytes:
    data = state.read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    # find the 64K RAM image: the rainbow table must sit at its link address
    sig = bytes([0x3C, 0x3C, 0x3C, 0x1E, 0x1E, 0x1E, 0xCC, 0xCC])
    at = data.find(sig)
    while at >= 0:
        base = at - lab["_rainbow_tab"]
        if base >= 0 and len(data) >= base + 0x10000:
            return data[base:base + 0x10000]
        at = data.find(sig, at + 1)
    raise RuntimeError(f"RAM not found in {state}")


def font():
    rom = Path.home() / "rom" / "ATARIXL.ROM"
    if rom.exists():
        return rom.read_bytes()[0x2000:0x2400]
    return None


def draw(ram: bytes, lab) -> Image.Image:
    scr = np.frombuffer(ram[0x8010:0x8010 + 7040], np.uint8).reshape(176, 40)
    pix = np.zeros((176, 160), np.uint8)
    for k in range(4):
        pix[:, k::4] = (scr >> (6 - 2 * k)) & 3
    pf = [np.frombuffer(ram[lab[n]:lab[n] + 176], np.uint8) for n in ("_pf0", "_pf1", "_pf2")]
    cols = np.stack([p >> 1 for p in pf], 1).astype(int)
    img = atari.render(pix, cols)
    # sprites: two pairs, 16 lines, players at $A400 + 0x100 * n, picture line 0 = player byte 32
    sx = ram[lab["_spr_x"]:lab["_spr_x"] + 2]
    for pair in (1, 0):  # hardware priority: player 0 is in front, so draw pair 1 first
        if sx[pair] == 255:
            continue
        colr = atari.PAL[ram[704 + pair * 2] >> 1].astype(np.uint8)
        for half in range(2):
            mem = ram[0xA400 + (pair * 2 + half) * 0x100:][:256]
            for y in range(176):
                b = mem[32 + y]
                for bit in range(8):
                    if b & (0x80 >> bit):
                        x = sx[pair] + half * 8 + bit
                        if 0 <= x < 160:
                            img[y, x] = colr
    # text lines below the picture (mode 2: 40 columns of 8 x 8, drawn at half width to fit 160)
    big = Image.fromarray(img).resize((640, 352), Image.NEAREST)
    canvas = Image.new("RGB", (640, 352 + 40), (0, 0, 0))
    canvas.paste(big, (0, 0))
    fnt = font()
    if fnt:
        t = np.zeros((16, 320), np.uint8)
        for row in range(2):
            for col in range(40):
                c = ram[0x9C00 + row * 40 + col] & 0x7F
                glyph = fnt[c * 8:c * 8 + 8]
                for gy in range(8):
                    for gx in range(8):
                        if glyph[gy] & (0x80 >> gx):
                            t[row * 8 + gy, col * 8 + gx] = 230
        timg = Image.fromarray(t).resize((640, 32), Image.NEAREST).convert("RGB")
        canvas.paste(timg, (0, 352 + 4))
    return canvas


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    lab = run(count)
    states = sorted(OUT.glob("state-*.a8s"), key=lambda p: int(p.stem.split("-")[1]))
    for st in states:
        n = st.stem.split("-")[1]
        ram = ram_of(st, lab)
        draw(ram, lab).save(OUT / f"checkpoint-{n}.png")
        print(f"checkpoint {n}: marker={ram[0x6F0]}")
    if len(states) < count:
        print(f"only {len(states)} of {count} checkpoints reached; see {OUT / 'monitor.log'}")
        sys.exit(1)


if __name__ == "__main__":
    main()
