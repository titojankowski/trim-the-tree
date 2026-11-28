#!/usr/bin/env python3
"""Fail if any string in src/main.c is longer than one 40-column text line."""
import re
import sys
from pathlib import Path

s = (Path(__file__).resolve().parent.parent / "src" / "main.c").read_text()
bad = [t for t in re.findall(r'"((?:[^"\\]|\\.)*)"', s) if len(t) > 40]
for t in bad:
    print(f"too long ({len(t)}): {t}")
sys.exit(1 if bad else 0)
