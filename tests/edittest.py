#!/usr/bin/env python3
"""Tests the OS's text editor (lib/edit.aa): boots examples/kernel.aa in the
emulator with a CATG64FS disk, types keys on the serial console, and then
checks the files the editor saved (read back with the Python CATG64FS
reader) and what it drew (through a small terminal model).

    python3 tests/edittest.py
"""
import io, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C

UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"
HOME, END, PGUP, PGDN, DEL = "\x1b[H", "\x1b[F", "\x1b[5~", "\x1b[6~", "\x1b[3~"
F2, F3, F5 = "\x1bOQ", "\x1bOR", "\x1b[15~"
BS = "\x7f"
def ctrl(c): return chr(ord(c.upper()) - 64)

items, _, _ = C.load_program(os.path.join(ROOT, "examples", "kernel.aa"))
bundle = C.build_bundle(C.load_program.meta.builtins)

def boot(keys, files=()):
    """run the kernel with these keys; -> (output text, the disk afterwards)"""
    fs = C.FS2(size_mb=8)
    for name, data in files: fs.add(fs.root, name, C.FS_FILE, data)
    out = io.BytesIO()
    emu = C.Emulator(items, out=out, inp=io.BytesIO(keys.encode("latin-1")), timer=5000,
                     disk=fs.to_bytes(), bundle=bundle)
    why = emu.run(3_000_000_000)
    text = out.getvalue().decode("latin-1")
    if why != "input exhausted": print(text[-2000:]); raise SystemExit(f"the kernel stopped: {why}")
    return text, C.FS2(bytes(emu.ata.d))

class Screen:
    """just enough of a terminal for what the editor sends, colours included"""
    def __init__(self, text, cols=80, rows=25):
        self.cols, self.rows = cols, rows
        self.main, self.cmain = self.grid(), self.grid(0)
        self.g, self.c = self.main, self.cmain
        self.x = self.y = 0; self.fg = 0
        i = 0
        while i < len(text):
            ch = text[i]
            if ch == "\x1b" and text[i+1:i+2] == "[":
                m = re.match(r"\x1b\[([?0-9;]*)([A-Za-z])", text[i:])
                self.csi(m.group(1), m.group(2)); i += m.end(); continue
            if ch == "\n": self.x = 0; self.lf()
            elif ch == "\r": self.x = 0
            elif ch >= " ":
                if self.x >= cols: self.x = 0; self.lf()
                self.g[self.y][self.x] = ch; self.c[self.y][self.x] = self.fg; self.x += 1
            i += 1
    def grid(self, fill=" "): return [[fill] * self.cols for _ in range(self.rows)]
    def lf(self):
        if self.y == self.rows - 1:
            self.g.pop(0); self.g.append([" "] * self.cols)
            self.c.pop(0); self.c.append([0] * self.cols)
        else: self.y += 1
    def csi(self, p, f):
        if f == "H":
            r, c = (p.split(";") + ["1"])[:2] if p else ("1", "1")
            self.y, self.x = int(r or 1) - 1, int(c or 1) - 1
        elif f == "K":
            self.g[self.y][self.x:] = [" "] * (self.cols - self.x)
            self.c[self.y][self.x:] = [0] * (self.cols - self.x)
        elif f == "m":
            for n in (p or "0").split(";"):
                n = int(n or 0)
                if n == 0: self.fg = 0
                elif 30 <= n <= 37 or 90 <= n <= 97: self.fg = n
        elif p == "?1049" and f == "h": self.g, self.c = self.grid(), self.grid(0)
        elif p == "?1049" and f == "l": self.g, self.c = self.main, self.cmain
    def row(self, y): return "".join(self.g[y]).rstrip()
    def col(self, y, n): return self.c[y][:n]        # the colour (SGR number) of the first n cells


def shots(text):
    """one Screen for each time the editor took the screen in that session"""
    out = []
    for part in text.split("\x1b[?1049h")[1:]:
        end = part.find("\x1b[?1049l")
        out.append(Screen("\x1b[?1049h" + (part if end < 0 else part[:end])))
    return out

ok = True
def check(cond, msg):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + msg); ok = ok and cond

# 1. typing, moving, cut + paste, go to line, find, Delete, joining and splitting lines
keys = ("edit x.txt\n" + "alpha\nbeta\ngamma\n\tdelta"
        + UP + UP + END + BS + BS + HOME + ctrl("k")          # "be\n" -> cut buffer
        + UP + ctrl("u")                                         # ... pasted above "alpha"
        + ctrl("g") + "4\n" + END + "!"                          # line 4 gets a "!"
        + ctrl("f") + "GAM\n" + DEL                              # find is case-blind; Delete
        + BS + "\n"                                              # join with the line above, split again
        + ctrl("s") + ctrl("q") + "cat x.txt\n")
text, fs = boot(keys)
check(fs.read("/x.txt") == b"be\nalpha\namma\n\tdelta!", f"edits saved: {fs.read('/x.txt')!r}")
check("saved 21 bytes" in text, "the status line says what was saved")

# 2. quitting with unsaved changes asks first, and the file stays as it was
keys = "edit notes.txt\nXYZ" + ctrl("q") + ctrl("q") + "echo back\n"
text, fs = boot(keys, [("notes.txt", b"keep me\n")])
check("unsaved changes" in text, "^Q with changes warns")
check(fs.read("/notes.txt") == b"keep me\n", "^Q ^Q quits without saving")
check("echo back\nback" in re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text), "back at the shell")

# 3. a 3000-line file: go to line 2500, page down and up, edit there
big = b"".join(b"line %d\n" % n for n in range(1, 3001))
keys = ("edit big.txt\n" + ctrl("g") + "2500\n" + "*" + PGDN + PGUP + DOWN + UP
        + ctrl("s") + ctrl("q"))
text, fs = boot(keys, [("big.txt", big)])
lines = fs.read("/big.txt").split(b"\n")
check(lines[2499] == b"*line 2500" and len(lines) == 3001 and lines[2498] == b"line 2499",
      "line 2500 edited in a 3000-line file")
scr = Screen(text[:text.rfind("\x1b[?1049l")])
shown = [scr.row(y) for y in range(23)]
cur = next((y for y, r in enumerate(shown) if r == "*line 2500"), None)
check(cur is not None and all(shown[y] == f"line {2500 + y - cur}" for y in range(23) if y != cur),
      "the screen shows the lines around the cursor, in order")
check("line 2500/3001" in scr.row(23), f"status line: {scr.row(23)!r}")

# 4. tabs and a line wider than the screen
wide = b"\tx\n" + bytes(range(48, 58)) * 20 + b"\n"
keys = "edit wide.txt\n" + DOWN + END + ctrl("q")
text, fs = boot(keys, [("wide.txt", wide)])
scr = Screen(text[:text.rfind("\x1b[?1049l")])
check(scr.row(1).endswith("0123456789") and len(scr.row(1)) < 80, f"scrolled sideways to the end: {scr.row(1)!r}")
keys = "edit wide.txt\n" + ctrl("q")
text, fs = boot(keys, [("wide.txt", wide)])
scr = Screen(text[:text.rfind("\x1b[?1049l")])
check(scr.row(0) == "        x", "a tab is 8 columns")
check(scr.row(1).endswith(">") and len(scr.row(1)) == 80, "a long line is marked with >")

# 5. ^R saves and runs the file, then comes back to the editor
keys = ("edit p.aa\n" + '"six times seven: " K 6 K 7 M PUTN\n' + ctrl("r") + " " + ctrl("q"))
text, fs = boot(keys)
check("six times seven: 42" in text, "^R ran the program")
check("press a key to go back" in text, "and waited for a key")
check(fs.read("/p.aa").startswith(b'"six times seven'), "^R saved it first")

# 6. undo and redo: typing, a cut, a paste
keys = ("edit u.txt\n" + "one\ntwo\nthree"                   # three lines, then ^Z ^Z ^Y
        + ctrl("z") + ctrl("z") + ctrl("y") + ctrl("s") + ctrl("q") + "cat u.txt\n"
        + "edit c.txt\n" + ctrl("k") + ctrl("k")             # two lines cut, then both back
        + ctrl("z") + ctrl("z") + ctrl("s") + ctrl("q") + "cat c.txt\n"
        + "edit c2.txt\n" + ctrl("k") + ctrl("u")            # cut and paste it back, then undo the paste
        + ctrl("z") + ctrl("s") + ctrl("q") + "cat c2.txt\n"
        + "edit c3.txt\n" + ctrl("k") + ctrl("z") + ctrl("y")  # cut, undo, do it again
        + ctrl("s") + ctrl("q") + "cat c3.txt\n"
        + "edit e.txt\n" + ctrl("z") + ctrl("q"))            # nothing to undo
text, fs = boot(keys, [("c.txt", b"a\nb\nc\n"), ("c2.txt", b"x\ny\n"),
                       ("c3.txt", b"p\nq\n"), ("e.txt", b"\n")])
check(fs.read("/u.txt") == b"one\ntwo\n", f"^Z takes back a line of typing, ^Y puts it back: {fs.read('/u.txt')!r}")
check(fs.read("/c.txt") == b"a\nb\nc\n", f"two cut lines come back: {fs.read('/c.txt')!r}")
check(fs.read("/c2.txt") == b"y\n", f"^Z takes back a paste: {fs.read('/c2.txt')!r}")
check(fs.read("/c3.txt") == b"q\n", f"^Y cuts the line again: {fs.read('/c3.txt')!r}")
plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
check("undone" in plain and "done again" in plain, "the status line says what happened")
check("nothing to undo" in plain, "and says when there is nothing to undo")

# 7. find and replace (^T), one match at a time and all at once
keys = ("edit r.txt\n" + ctrl("t") + "cat\n" + "dog\n" + "y" + "n" + ctrl("s") + ctrl("q") + "cat r.txt\n"
        + "edit r2.txt\n" + ctrl("t") + "aa\n" + "bb\n" + "a" + ctrl("s") + ctrl("q") + "cat r2.txt\n"
        + "edit r3.txt\n" + ctrl("t") + "aa\n" + "bb\n" + "a"            # a whole replace is one change
        + ctrl("z") + ctrl("s") + ctrl("q") + "cat r3.txt\n"
        + "edit r4.txt\n" + ctrl("t") + "zz\n" + "yy\n" + ctrl("q"))
text, fs = boot(keys, [("r.txt", b"cat bat cat\n"), ("r2.txt", b"aa aa aa\n"),
                       ("r3.txt", b"aa aa aa\n"), ("r4.txt", b"nothing here\n")])
plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
check(fs.read("/r.txt") == b"dog bat cat\n", f"y replaces one and n leaves the next: {fs.read('/r.txt')!r}")
check(fs.read("/r2.txt") == b"bb bb bb\n", f"a replaces all of them: {fs.read('/r2.txt')!r}")
check(fs.read("/r3.txt") == b"aa aa aa\n", f"one ^Z takes the whole replace back: {fs.read('/r3.txt')!r}")
check("replaced 3" in plain and "replaced 1" in plain, "it says how many were replaced")
check("nothing replaced: zz" in plain, "and says when there was nothing to replace")

# 8. F5 saves and runs, F2 saves, F3 finds again
keys = ("edit p5.aa\n" + '"five by nine: " K 5 K 9 M PUTN\n' + F5 + " " + ctrl("q")
        + "edit f3.txt\n" + ctrl("f") + "needle\n" + F3 + "!" + F2 + ctrl("q") + "cat f3.txt\n")
text, fs = boot(keys, [("f3.txt", b"needle one\nneedle two\nneedle three\n")])
check("five by nine: 45" in text, "F5 ran the program")
check(fs.read("/p5.aa").startswith(b'"five by nine'), "F5 saved it first")
check(fs.read("/f3.txt") == b"needle one\nneedle two\n!needle three\n",
      f"F3 found the next one, F2 saved: {fs.read('/f3.txt')!r}")

# 9. colour: a .aa source, DNA, and plain text left alone
src = b"# a comment\n:MAIN\n  K 42 PUTN\n  &\"hi\" PUTS\n"
keys = ("edit col.aa\n" + ctrl("q") + "edit col.fa\n" + ctrl("q")
        + "edit note.txt\n" + ctrl("q") + "edit plain.txt\n" + ctrl("q"))
text, fs = boot(keys, [("col.aa", src), ("col.fa", b">x gene\nACGTacgt\n"),
                       ("note.txt", b">y\nGG\n"), ("plain.txt", b"K 42 ACGT\n")])
aa, fa, note, plain9 = shots(text)[:4]
check(aa.col(0, 11) == [32] * 11, f"a comment is green: {aa.col(0, 12)}")
check(aa.col(1, 5) == [95] * 5, f"a label stands out: {aa.col(1, 6)}")
check(aa.col(2, 11) == [0, 0, 96, 0, 35, 35, 0, 96, 96, 96, 96],
      f"opcodes and numbers: {aa.col(2, 11)}")
check(aa.col(3, 12) == [0, 0, 33, 33, 33, 33, 33, 0, 96, 96, 96, 96],
      f'&"hi" is a string: {aa.col(3, 12)}')
check(fa.col(0, 7) == [36] * 7 and fa.row(0) == ">x gene", f"a FASTA title: {fa.col(0, 8)}")
check(fa.col(1, 8) == [92, 94, 93, 91, 92, 94, 93, 91], f"a base at a time: {fa.col(1, 8)}")
check(note.col(1, 2) == [93, 93], f"a file that begins with > is DNA too: {note.col(1, 3)}")
check(plain9.col(0, 9) == [0] * 9, f"plain text keeps the terminal's colours: {plain9.col(0, 9)}")
check("^Z undo" in plain9.row(24) and "F5 run" in plain9.row(24), f"the keys are listed: {plain9.row(24)!r}")

sys.exit(0 if ok else 1)
