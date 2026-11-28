#!/usr/bin/env python3
"""Put the BASIC-off routine (build/basicoff.bin, assembled for $0600) in front of a XEX file,
with an INITAD segment so it runs before the game loads. Usage: add_basicoff.py in.xex out.xex"""
import sys
from pathlib import Path

code = Path("build/basicoff.bin").read_bytes()
game = Path(sys.argv[1]).read_bytes()
assert game[:2] == b"\xff\xff", "not a XEX file"
start = 0x0600
seg = b"\xff\xff" + start.to_bytes(2, "little") + (start + len(code) - 1).to_bytes(2, "little") + code
init = (0x02E2).to_bytes(2, "little") + (0x02E3).to_bytes(2, "little") + start.to_bytes(2, "little")
Path(sys.argv[2]).write_bytes(seg + init + game[2:])
print(f"{sys.argv[2]}: BASIC-off routine ({len(code)} bytes) + game")
