# Trim the Tree -- build with: make        test headless with: make test
PY      = .venv/bin/python
SRC     = src/main.c src/kernel.s src/assets.s

all: build/trimtree.xex

src/assets.s: art/paint.py art/sprites.py tools/build_assets.py tools/atari.py
	$(PY) tools/build_assets.py

build/basicoff.bin: src/basicoff.s
	cl65 -t none --start-addr 0x600 -o build/basicoff.bin src/basicoff.s

build/trimtree.xex: $(SRC) build/basicoff.bin tools/add_basicoff.py
	$(PY) tools/check_text.py
	cd src && cl65 -t atari -O -o ../build/game.xex -m ../build/trimtree.map main.c kernel.s assets.s
	$(PY) tools/add_basicoff.py build/game.xex build/trimtree.xex

build/test.xex: $(SRC)
	cd src && cl65 -t atari -O -DAUTOPLAY -o ../build/test.xex -Ln ../build/test.lbl main.c kernel.s assets.s

test: build/test.xex
	$(PY) tools/runtest.py

clean:
	rm -rf build src/*.o

.PHONY: all test clean
