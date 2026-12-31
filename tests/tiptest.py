#!/usr/bin/env python3
"""Tests the box that says what a tile on the desktop is (lib/tips.aa,
lib/gui.aa): the pointer rests on every tile in turn, and what the box says,
where it is and that it goes away again are checked.

    python3 tests/tiptest.py              (all of it, side by side)
"""
import os, re
import rig
from rig import APPS, C, E, RIGHT, Run

HELLO = os.path.join(APPS, "hello.aa")
W, H, CYAN = 800, 600, 0x00F0FF
LONG = "This text goes on and on with many words " * 12
FILES = {
    "f/a.txt": b"\n\n== Notes ==\nfirst line,\nsecond  line. Not this.\n",
    "f/b.txt": LONG.encode(),
    "f/c.txt": b"x" * 100,
    "f/d.txt": b"",
    "f/e.bin": b"MZ\x00\x01\x02 not text",
    "f/f.wav": b"RIFF\x24\0\0\0WAVEfmt ",
    "f/g.txt": "caf\u00e9 \u2192 ok".encode(),
    "f/h.txt": b"One paragraph\nof two lines\n\nand another one",
    "f/i.fa": b">NM_1.2 Homo sapiens str. K-12 insulin, mRNA\nACGTACGT\n",
    "f/j.fa": b"ACGTACGT\n",
    "f/k.aa": b"# k.aa -- counts sheep (a -- b)\n# until morning\n#   catg> k 10\n",
    "f/l.aa": b"  K 1 K 2 A\n",
    "f/m.aa": b"# =====\n# SWAP   symbol Z   (a b -- b a)\n# =====\n# Swaps the two\n# on top. More.\n",
    "f/n.inc": b"# n.inc -- shared pieces\n\n  K 1\n",
    "f/sub/x.txt": b"x", "f/sub/y.txt": b"y", "small/x.txt": b"x",
}
WANT = {
    "a.txt": ("Notes == first line, second line.", None), "b.txt": None, "c.txt": None, "d.txt": ("A file that is empty, or not text.", "file \u00b7 0 bytes"),
    "e.bin": ("A file that is empty, or not text.", None), "f.wav": ("A recorded sound. Play it with: wav NAME", None),
    "g.txt": ("Caf? ? ok", None), "h.txt": ("One paragraph of two lines", None),
    "i.fa": ("NM_1.2 Homo sapiens str. K-12 insulin, mRNA", "DNA \u00b7 54 bytes"), "j.fa": ("A DNA sequence without a title.", "DNA \u00b7 9 bytes"),
    "k.aa": ("Counts sheep (a -- b) until morning", None), "l.aa": ("A program's source, without a comment at its start.", "CATG64 source \u00b7 12 bytes"),
    "m.aa": ("SWAP symbol Z (a b -- b a) Swaps the two on top.", None), "n.inc": ("Shared pieces", None),
    "sub": ("A folder. Click to look inside.", "folder \u00b7 2 items"), "..": ("Back to the folder above this one.", "folder"),
}


def the_list():
    s = open(os.path.join(E.ROOT, "lib/tips.aa")).read().split(":__TIP_LIST", 1)[1]
    return re.findall(r'^\.string "([^"]*)" \.string "([^"]*)"$', s, re.M)


class Desk:
    def __init__(self, folder=None):
        self.p = p = Run(rig.READY, HELLO, f"cd {folder}" if folder else "cd /"); p.ended()
        rig.READY.blind = {rig.READY.lab["__GU_WALL"]: 0}                      # (the wallpaper is most of the time it takes)
        p = self.p = Run(rig.READY, HELLO, "gui"); self.em = em = p.em
        em.until(lambda: re.search(r"gui: \S+ \d+ items", p.said()), 6_000_000_000, 500_000)
        em.until(lambda: p.kernel("__T_PUP"), 6_000_000_000, 500_000)
        at = em.lab["GUI_ITEMS"]; n = p.kernel("__GU_N")
        self.items = [p.bytes(at + 48 * i, 40).split(b"\0")[0].decode() for i in range(n)]; self.tips = 0
    def xy(self, i):
        c = self.p.kernel("__GU_COLS"); return 32 + i % c * 144, 96 + i // c * 128
    def move(self, x, y, steps=1_500_000): self.p.kernel("__T_MX", x); self.p.kernel("__T_MY", y); self.em.go(steps)
    def rest(self, name):
        """the pointer goes to that tile and rests there -> (name, lines, last line, box)"""
        k, p = self.p.said().count("gui: tip "), self.p; page, i = divmod(self.items.index(name), p.kernel("__GU_PER"))
        if page != p.kernel("__GU_PAGE"):
            self.em.type(b"\x1b[6~" if page else b"\x1b[5~"); self.em.until(lambda: p.kernel("__GU_PAGE") == page, 40_000_000, 50_000); self.em.go(3_000_000)
        x, y = self.xy(i)
        self.p.kernel("__T_MX", x + 60); self.p.kernel("__T_MY", y + 40)
        self.em.until(lambda: p.said().count("gui: tip ") > k, 40_000_000, 50_000); self.em.go(3_000_000)
        box = [p.kernel("__TIP_" + c) for c in "XYWH"]; fb = p.kernel("__T_FB"); pitch = p.kernel("__T_PITCH")
        end = fb + (box[1] + box[3] - 1) * pitch + (box[0] + box[2] - 1) * 4                  # the box's last dot: the log has it before the screen
        self.em.until(lambda: self.em.rd(end, 4) & 0xFFFFFF == CYAN, 40_000_000, 50_000)
        s = lambda a: p.bytes(a, 64).split(b"\0")[0].decode(); L = self.em.lab
        return (s(p.kernel("__TIP_NAME")), [s(L["__TIP_LN"] + 48 * i) for i in range(p.kernel("__TIP_N"))], s(L["__TIP_LAST"]),
                [p.kernel("__TIP_" + c) for c in "XYWH"])


def inside(box): x, y, w, h = box; return x >= 0 and y >= 0 and x + w <= W and y + h <= H - 40


def t_list():
    have = dict(the_list()); names = [f[:-3] for d in (APPS, os.path.join(APPS, "games")) for f in os.listdir(d) if f.endswith(".aa")]
    missing = [n for n in names + ["orbit"] if n not in have]
    kernel = [os.path.basename(b)[:-3] for b in re.findall(r'^\.builtin "([^"]+)"', open(E.KERNEL).read(), re.M)]
    return [(not missing, f"every program on the disk is in the list {missing or ''}"),
            (all(k in have for k in kernel + ["edit", "web", "dna/", "small/", "medium/", "large/", "examples/", "games/", "songs/"]), "so is what is in the kernel, and the folders"),
            (len(have) == len(the_list()), "nothing twice"), (max(map(len, have.values())) <= 44 * 4 - 20, "and none too long for its box")]


def files(names):
    d = Desk("f"); r = []
    for n in names:
        name, lines, last, box = d.rest(n); text = " ".join(lines); want = WANT[n]
        ok = name == n and inside(box) and all(len(s) <= 44 for s in lines)
        if n == "b.txt": ok = ok and len(lines) == 4 and lines[3].endswith("...") and LONG.startswith(text[:-3])
        elif n == "c.txt": ok = ok and "".join(lines) == "X" + "x" * 99
        else: ok = ok and text == want[0] and want[1] in (None, last)
        r.append((ok, f"{n}: {text[:60]} ({last}) at {box}"))
    return r


def t_text(): return files([n for n in WANT if n.endswith(".txt")])
def t_other(): return files([n for n in WANT if n[-3:] in ("bin", "wav")] + ["sub", ".."])
def t_dna(): return files([n for n in WANT if n.endswith(".fa")])
def t_source(): return files([n for n in WANT if n[-3:] in (".aa", "inc")])


def t_box():
    d = Desk(); p = d.p; r = []; frame = lambda b, px: px[b[1]][b[0]] == px[b[1] + b[3] - 1][b[0] + b[2] - 1] == px[b[1]][b[0] + b[2] // 2] == CYAN
    r.append((not p.said().count("gui: tip"), "nothing while the mouse has not moved"))
    name, lines, last, box = d.rest("hello"); have = dict(the_list())
    r.append((" ".join(lines) == have["hello"] and last.startswith("program \u00b7 ") and last.endswith(" bytes"), f"a program: {lines} {last}"))
    r.append((frame(box, p.picture()), f"the box is on the screen, {box}"))
    k = p.said().count("gui: tip"); x, y = d.xy(d.items.index("hello")); d.move(x + 70, y + 50, 4_000_000)
    r.append((frame(box, p.picture()) and p.said().count("gui: tip") == k, "it stays while the pointer moves on the tile"))
    d.move(790, 60, 4_000_000); a = p.picture(); r.append((p.kernel("__GU_TIP") == -1 and a[box[1]][box[0]] != CYAN and a[box[1] + box[3] - 1][box[0] + 60] != CYAN, "and goes with it"))
    name, lines, last, box = d.rest("shell"); r.append((last == "built into the kernel" and " ".join(lines) == have["shell"], f"a program in the kernel: {lines}"))
    d.em.type(RIGHT.encode()); d.em.go(6_000_000); r.append((p.kernel("__GU_TIP") == -1 and p.picture()[box[1]][box[0]] != CYAN, "a key takes it away"))
    k = p.said().count("gui: tip"); d.em.go(6_000_000); r.append((p.said().count("gui: tip") == k, "for good, while the pointer rests"))
    name, lines, last, box = d.rest("small"); r.append((" ".join(lines) == have["small/"] and last == "folder \u00b7 1 item", f"a folder with a name it knows: {lines} {last}"))
    bad = []
    for n in d.items[-4:]:
        t = d.rest(n)
        if not inside(t[3]) or t[0] != n or not t[1]: bad.append(t)
    r.append((not bad, f"the last tiles' boxes are on the screen too {bad or ''}"))
    return r


def boot(): rig.READY = rig.ready([HELLO], FILES, video=(W, H))


if __name__ == "__main__":
    rig.main({"list": t_list, "text": t_text, "other": t_other, "dna": t_dna, "source": t_source, "box": t_box}, boot)
