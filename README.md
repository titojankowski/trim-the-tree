# Trim the Tree

An interactive Christmas cartoon for the **Atari 8-bit** (800XL, 130XE or any 64K XL/XE).
It is Christmas Eve. Decorate the tree before midnight: pick the lights, save the ornament box from
Mochi the cat, choose the ornaments row by row, put the star on top, and wrap the presents (maybe one
for Mochi too). Your choices change the tree you get.

![The finished tree, with Mochi asleep in a box](media/finale.png)

## Play

Load `trimtree.xex` in an emulator (Altirra, atari800) or on real hardware (SIO2SD, FujiNet, etc.).
Use joystick 1:

| Scene | Do this |
|---|---|
| Title | Fire |
| The lights | ← warm white, ↑ icy blue, → rainbow |
| The cat | Wait. When it says **NOW!**, press fire |
| The ornaments (6 rows) | ← baubles, ↑ candy canes, → bells, ↓ snowflakes, fire: gingerbread |
| The star | Push ↑ when the star is right above the tree |
| The presents | ← red & gold, ↑ stripes, → blue & silver, ↓ mixed; then fire = a box for Mochi |

| | |
|---|---|
| ![Mochi spots the ornament box](media/cat.png) | ![Ornaments, row by row](media/ornaments.png) |

Pictures are frames from the test build, saved from the atari800 emulator.

## How it is made

- 160 × 176 pictures in ANTIC mode E. A display kernel sets three colours on every line, so each line
  has black plus three colours from the 128-colour palette.
- The illustrations are painted with code (`art/paint.py`) and converted to Atari pixels (`tools/`).
- The tree's light and ornament colours are colour tables, so your choices and the twinkling cost no
  memory. The cat and the star are player/missile sprites.
- Music: *O Tannenbaum* (traditional) on POKEY.

## AI use

Made with AI: Claude (Anthropic) wrote all the code and painted all the art from Tito Jankowski's idea
("a game like an animated film where you still make choices, about decorating a Christmas tree").

## Build

Needs `cc65`, `atari800` and Python 3 with Pillow and NumPy.

```sh
python3 -m venv .venv && .venv/bin/pip install pillow numpy
make          # build/trimtree.xex
make test     # plays the game headless and saves checkpoint pictures to build/test/
```

MIT license.
