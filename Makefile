# Trim the Tree -- build with: make        test headless with: make test
PY      = .venv/bin/python
SRC     = src/main.c src/kernel.s src/assets.s

all: build/trimtree.xex

src/assets.s: art/paint.py art/sprites.py tools/build_assets.py tools/atari.py
	$(PY) tools/build_assets.py

build/trimtree.xex: $(SRC)
	$(PY) tools/check_text.py
	cd src && cl65 -t atari -O -o ../build/trimtree.xex -m ../build/trimtree.map main.c kernel.s assets.s

build/test.xex: $(SRC)
	cd src && cl65 -t atari -O -DAUTOPLAY -o ../build/test.xex -Ln ../build/test.lbl main.c kernel.s assets.s

test: build/test.xex
	$(PY) tools/runtest.py

clean:
	rm -rf build src/*.o

.PHONY: all test clean
