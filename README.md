# nnw — not now web

`nnw` reads [noweb](https://www.cs.tufts.edu/~nr/noweb/) literate
programs and writes what noweb writes, byte for byte. It is one Python
file with no dependencies beyond the standard library, so a project
can carry it and build where noweb is not installed. noweb is not
packaged for Fedora, RHEL, or Windows, and building it needs Icon or a
C toolchain and a TeX tree.

```
nnw weave -delay [-latex] [-index] FILE    # noweave -latex -delay [-index]
nnw tangle [-Rname ...] [-tK] FILE...      # notangle
nnw roots FILE...                          # noroots
nnw check FILE...                          # undefined and cyclic chunks
```

`weave` writes LaTeX for `noweb.sty`, the way `noweave -delay` does:
the document's first chunk is its own preamble. `tangle` follows
notangle exactly, including references in the middle of a line,
indentation, tabs (expanded by default; kept with `-tK`), the
`@<<` and `@@` escapes, repeated definitions, and notangle's messages
and exit statuses: 2 for an undefined or cyclic chunk, 3 for a missing
root, 1 for a markup error. `roots` lists roots in order of
definition; noroots lists them in awk's hash order, which changes
from one awk to another.

Not supported yet: weaving without `-delay`, HTML, `-autodefs`,
`-filter`, and notangle's `-L` line directives. nnw says so and exits
rather than writing something different.

## Using it in a project

Copy `nnw.py` into the project and fall back to it:

```make
NOWEAVE := $(shell command -v noweave >/dev/null 2>&1 \
             && echo noweave -latex -delay \
             || echo python3 tools/nnw.py weave -delay)
```

From Python: `nnw.weave(text, filename, delay=True, index=False)`,
`nnw.tangle([(text, filename)], root="*")`, `nnw.roots(...)`, and
`nnw.check(...)`.

## Tests

```
python3 -m unittest discover -s tests
NNW_CORPUS=../LinuxBook/noweb python3 -m unittest discover -s tests
```

The parity tests run noweave, notangle, and noroots when they are on
`PATH`, and compare every output and exit status on synthetic cases
and on every `.nw` file in `NNW_CORPUS`. The host-free tests pin
outputs checked against noweb 2.13.

The weaver began as `anodyne_studio/noweave.py` in Practical Game
Development's ArcadeIDE. See `NOTICE` for noweb's copyright and
license; nnw is not noweb and is not endorsed by its author.
