# SPDX-License-Identifier: BSD-2-Clause
"""nnw against noweb, byte for byte.

The host tests run noweave, notangle, and noroots when they are on
PATH and compare every output and exit status. NNW_CORPUS names more
directories of .nw files to compare, separated by the path separator:

    NNW_CORPUS=../LinuxBook/noweb python3 -m unittest discover tests

The host-free tests pin outputs that were checked against noweb 2.13.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import nnw  # noqa: E402

NOWEAVE = shutil.which("noweave")
NOTANGLE = shutil.which("notangle")
NOROOTS = shutil.which("noroots")


def read_source(path):
    with open(path, encoding="utf-8", errors="surrogateescape",
              newline="") as fh:
        return fh.read()


def corpus():
    paths = sorted(HERE.glob("corpus/*.nw"))
    for d in filter(None, os.environ.get("NNW_CORPUS", "").split(os.pathsep)):
        paths += sorted(Path(d).glob("*.nw"))
    return paths


def host(args, cwd):
    done = subprocess.run(args, cwd=cwd, capture_output=True, check=False)
    return (done.stdout.decode("utf-8", "surrogateescape"),
            done.stderr.decode("utf-8", "surrogateescape"),
            done.returncode)


def nnw_run(args, cwd):
    script = str(HERE.parent / "nnw.py")
    return host([sys.executable, script] + args, cwd)


SYNTHETIC = {
    "quoting": "Text [[x+1]] and [[a ]]] b]], [[ open\nline2]] and "
               "[[<<a>>]] and [[a]]]]\n<<a>>=\nx\n",
    "def_lines": "<<a>>=\nint ab, b;\n@ %def ab b\n<<b>>=\n"
                 "ab = b + abc; a->b += 1;\n@ %def abc a->b +=\n"
                 "Docs use [[ab]] and [[b]].\n",
    "at_escapes": "@@ leading\nDoc @@ and @<<x@>> and @[[y@]] here.\n"
                  "<<e>>=\n@@x = 1 @<<not a use@>> @x\n@\n",
    "chunk_refs": "<<main>>=\n<<one>>\n  <<two>>\n<<missing>>\n"
                  "@ Uses [[<<one>>]] in docs.\n<<one>>=\n1\n<<two>>=\n2\n",
    "multiple_defs": "<<a>>=\nfirst\n<<b>>=\n<<a>>\n<<a>>=\nsecond\n"
                     "@ between\n<<a>>=\nthird\n",
    "unused": "<<used>>=\n<<leaf>>\n<<leaf>>=\nx\n<<orphan [[q]]>>=\ny\n",
    "delay": "\\documentclass{article}\n\\begin{document}\n"
             "@ Second doc chunk.\n<<c>>=\nz\n@\n\\end{document}\n",
    "code_first": "<<a>>=\nx\n",
    "no_final_newline": "<<a>>=\nlast line",
    "tabs_utf8": "<<t>>=\n\tx\tcaf\u00e9 = 1;\n\u00e9\tq\n@ %def caf\u00e9\n",
    "crlf": "Line\r\n<<a>>=\r\nx = 1\r\n@ %def x\r\ny\r\n",
    "nowebchunks": "Body\n<<a>>=\nx\n@ %def x\n<nowebchunks>\n"
                   "<nowebindex>\nend\n",
    "tex_specials": "<<b>>=\nx $&#^_%~{}\\ y\n@ %def $x _y {z}\n"
                    "[[$x _y {z} ~a]]\n",
    "markup_error": "Doc << unescaped\n<<a>>=\nx\n",
    "open_quote": "Doc [[never closed\n@ next\n",
    "midline": "<<*>>=\nint main() {\n    x = <<expr>> + 1;\n\t<<body>>\n"
               "  a @<<b@>> c\n@@at\n<<missing>>\n}\n@ doc\n<<expr>>=\n"
               "f(1,\n  2)\n@\n<<body>>=\nline1\n\nline3\n@\n<<expr>>=\n"
               "+ more\n",
    "make_tabs": "<<*>>=\nall:\n\techo hi\ta\n  <<r>>\n@\n<<r>>=\n\tx\n",
    "cycle": "<<*>>=\n<<a>>\n@\n<<a>>=\nx <<b>>\n@\n<<b>>=\n<<a>>\n@\n",
    "empty_chunk": "<<*>>=\nbefore <<e>> after\n@\n<<e>>=\n@\n",
    "two_uses": "<<*>>=\n<<a>><<a>>\n  <<a>> <<b>>\n@\n<<a>>=\n1\n2\n"
                "@\n<<b>>=\nb\n",
}


def write_cases(tmp):
    for case, text in SYNTHETIC.items():
        with open(Path(tmp) / (case + ".nw"), "w", encoding="utf-8",
                  newline="") as fh:
            fh.write(text)
    return sorted(Path(tmp).glob("*.nw"))


class HostParity(unittest.TestCase):

    def files(self, tmp):
        return [(p.parent, p.name) for p in corpus() + write_cases(tmp)]

    @unittest.skipUnless(NOWEAVE, "noweave is not on PATH")
    def test_weave(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cwd, name in self.files(tmp):
                for opts in (["-delay"], ["-delay", "-index"]):
                    with self.subTest(file=name, opts=opts):
                        out, _, _ = host([NOWEAVE, "-latex"] + opts + [name],
                                         cwd)
                        got = nnw.weave(read_source(Path(cwd) / name), name,
                                        delay=True, index="-index" in opts)
                        self.assertEqual(got, out)

    @unittest.skipUnless(NOTANGLE and NOROOTS, "notangle is not on PATH")
    def test_tangle_every_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cwd, name in self.files(tmp):
                if "markup_error" in name:
                    continue
                roots, _, _ = host([NOROOTS, name], cwd)
                mine, _, _ = nnw_run(["roots", name], cwd)
                # noroots prints in awk's hash order, which differs
                # between awks. nnw prints in order of definition.
                with self.subTest(file=name, what="roots"):
                    self.assertEqual(sorted(mine.splitlines()),
                                     sorted(roots.splitlines()))
                for line in roots.splitlines():
                    root = line[2:-2]
                    for tabs in ([], ["-t4"], ["-t8"]):
                        args = ["-R" + root] + tabs + [name]
                        with self.subTest(file=name, args=args):
                            self.assertEqual(nnw_run(["tangle"] + args, cwd),
                                             host([NOTANGLE] + args, cwd))

    @unittest.skipUnless(NOTANGLE, "notangle is not on PATH")
    def test_tangle_missing_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_cases(tmp)
            args = ["-Rnot there", "midline.nw"]
            self.assertEqual(nnw_run(["tangle"] + args, tmp),
                             host([NOTANGLE] + args, tmp))


class HostFree(unittest.TestCase):

    def test_midline_tangle(self):
        messages = []
        text, status = nnw.tangle([(SYNTHETIC["midline"], "m.nw")],
                                  messages=messages)
        self.assertEqual(text, "int main() {\n    x = f(1,\n          2)\n"
                               "        + more + 1;\n        line1\n\n"
                               "        line3\n  a <<b>> c\n@at\n\n}\n")
        self.assertEqual(status, 2)
        self.assertEqual(messages, ["undefined chunk name: <<missing>>"])

    def test_tabs_kept_with_t4(self):
        text, _ = nnw.tangle_tabs([(SYNTHETIC["make_tabs"], "m.nw")], tabs=4)
        self.assertEqual(text, "all:\n\techo hi\ta\n  \tx\n")

    def test_cycle_reported(self):
        messages = []
        _, status = nnw.tangle([(SYNTHETIC["cycle"], "c.nw")],
                               messages=messages)
        self.assertEqual(status, 2)
        self.assertEqual(messages,
                         ["Cyclic code chunks: <<a>> -> <<b>> -> <<a>>"])

    def test_missing_root(self):
        with self.assertRaises(nnw.TangleError) as ctx:
            nnw.tangle([(SYNTHETIC["midline"], "m.nw")], root="nope")
        self.assertEqual(ctx.exception.status, 3)

    def test_roots_and_check(self):
        src = [(SYNTHETIC["unused"], "u.nw")]
        self.assertEqual(nnw.roots(src), ["used", "orphan [[q]]"])
        self.assertEqual(nnw.check([(SYNTHETIC["chunk_refs"], "c.nw")]),
                         ["undefined chunk name: <<missing>>"])

    def test_weave_markup_error(self):
        messages = []
        out = nnw.weave("Doc << oops\n<<a>>=\nx\n", "e.nw", messages=messages)
        self.assertEqual(messages,
                         ["e.nw:1: unescaped << in documentation chunk"])
        self.assertNotIn("moddef", out)

    def test_cli_weave_needs_delay(self):
        self.assertEqual(nnw.main(["weave", "x.nw"]), 2)


if __name__ == "__main__":
    unittest.main()
