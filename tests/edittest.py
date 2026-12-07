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
    """just enough of a terminal for what the editor sends"""
    def __init__(self, text, cols=80, rows=25):
        self.cols, self.rows = cols, rows
        self.main = self.grid(); self.alt = None; self.g = self.main
        self.x = self.y = 0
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
                self.g[self.y][self.x] = ch; self.x += 1
            i += 1
    def grid(self): return [[" "] * self.cols for _ in range(self.rows)]
    def lf(self):
        if self.y == self.rows - 1: self.g.pop(0); self.g.append([" "] * self.cols)
        else: self.y += 1
    def csi(self, p, f):
        if f == "H":
            r, c = (p.split(";") + ["1"])[:2] if p else ("1", "1")
            self.y, self.x = int(r or 1) - 1, int(c or 1) - 1
        elif f == "K": self.g[self.y][self.x:] = [" "] * (self.cols - self.x)
        elif p == "?1049" and f == "h": self.alt = self.grid(); self.g = self.alt
        elif p == "?1049" and f == "l": self.g = self.main
    def row(self, y): return "".join(self.g[y]).rstrip()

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

sys.exit(0 if ok else 1)
