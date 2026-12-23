#!/usr/bin/env python3
"""Tests badge (examples/apps/badge.aa) and lib/badge.aa: a file's own icon
and jingle, in the program and on the desktop.

    python3 tests/badgetest.py              (all of it, side by side)

The number, the 49 squares and every byte of the song are worked out here
again from the file's bytes, and compared with the pixels and with the song
the kernel is asked to play.
"""
import os, random
import rig
from rig import APPS, C, DOWN, E, RIGHT, Run

BADGE = os.path.join(APPS, "badge.aa")
M64 = 2 ** 64 - 1
PAL = [0xFF2BD6, 0x00F0FF, 0x39FF14, 0xFFE45E, 0xFF6A3D, 0x8A6CFF, 0x3D9BFF, 0xFF4F6E]
rnd = random.Random("badge")
def dna(n): return "".join(rnd.choice("ACGT") for _ in range(n)).encode()
BIG = dna(70000)
FILES = {"a.fa": b">a\n" + dna(300), "b.txt": b"hello", "empty.txt": b"", "big.fa": BIG, "f/one.fa": b">one\n" + dna(5000), "f/two.fa": b">two\n" + dna(4096 - 5),
         **{f"f/n{i}.txt": b"%d" % i for i in range(5)}, "f/sub/x.txt": b"x"}


def number(b):
    h = len(b) * 0x9E3779B97F4A7C15 & M64 ^ 0xCBF29CE484222325
    b = b[:65536]; b += bytes(-len(b) % 4096)
    for i in range(0, len(b), 8):
        h = (h ^ int.from_bytes(b[i:i + 8], "little")) * 0x100000001B3 & M64; h ^= h >> 32
    return h or 1


class Rand:
    def __init__(self, n): self.s = n ^ 0x5851F42D4C957F2D or 1
    def __call__(self, n):
        s = self.s; s ^= s >> 12; s ^= s << 25 & M64; s ^= s >> 27; self.s = s
        return ((s * 0x2545F4914F6CDD1D & M64) >> 32) * n >> 32


def icon(n):
    r = Rand(n); a = r(8); two = PAL[(a + 1 + r(6)) % 8]; g = [[0x1A1230] * 7 for _ in range(7)]
    for i in range(28):
        v = r(8)
        if v >= 4: g[i // 4][i % 4] = g[i // 4][6 - i % 4] = two if v == 7 else PAL[a]
    return g


def song(n):
    r = Rand(n); wave = [0, 1, 2, 4, 5][r(5)]; scale = [[0, 2, 4, 7, 9, 12, 14, 16, 19, 21], [0, 3, 5, 7, 10, 12, 15, 17, 19, 22]][r(2)]
    root = 60 + r(8); at = 2 + r(5); rows = [[(0, 0)] * 3 for _ in range(16)]
    for row in range(15):
        if row < 14:
            if row == 0 or r(4): at = min(9, max(0, at + r(5) - 2)); rows[row][0] = (root + scale[at], 0)
            if row % 4 == 0: rows[row][1] = (root + scale[r(3) * (row != 12)] - 24, 1)
            if r(3) == 0: rows[row][2] = (110, 2)
        else: rows[row][:2] = [(root + scale[5], 0), (root + scale[0] - 24, 1)]
    return (b"CATGSONG" + bytes([18, 16, 3, 1, 1, 0, 3, 190, wave, 150, 124, 1, 0, 0, 0, 0, 2, 220, 188, 2, 0, 0, 0, 0, 6, 70, 40, 0, 0, 0, 0, 0, 0])
            + bytes(x for row in rows for c in row for x in c))


def seen(pix, x, y, cell): return [[pix[y + cell * j + cell // 2][x + cell * i + cell // 2] for i in range(7)] for j in range(7)]
def played(em): a = em.lab["__BG_BUF"]; return bytes(em.mem[a:a + 137])


def t_files():
    r = []
    for name in ("a.fa", "b.txt", "empty.txt", "big.fa"):
        p = Run(rig.READY, BADGE, f"badge {name}"); p.frames(2); n = number(FILES[name])
        cell = p.var("CEL"); got = seen(p.picture(), (p.var("UI_W") - 7 * cell) // 2, (p.var("UI_AH") - 7 * cell) // 2, cell)
        songs = [c for c in p.em.calls if c[0] == "SONG"]
        r.append((n == p.em.rd(0x640000, 8) and got == icon(n), f"{name}: its number and its 49 squares"))
        r.append((played(p.em) == song(n) and [c[2:] for c in songs] == [(137, 2)], "and every note of its jingle, once"))
        k = len(songs); p.key("\n"); r.append((sum(c[0] == "SONG" for c in p.em.calls) == k + 1, "Enter: again"))
        p.em.type(b"q"); p.ended()
    return r


def t_rules():
    a = number(FILES["a.fa"]); changed = bytearray(FILES["a.fa"]); changed[200] ^= 6
    late = bytearray(BIG); late[69000] ^= 6
    ns = [number(b"%d" % i) for i in range(2000)]; notes = [b for n in ns for b in song(n)[41::2] if b]
    return [(number(changed) != a and icon(number(changed)) != icon(a), "one letter changed: another icon"),
            (number(late) == number(BIG), "(but not after the first 64 KB, as it says)"),
            (len({str(icon(n)) for n in ns}) == 2000 and len({song(n) for n in ns}) == 2000, "2000 files: 2000 icons, 2000 jingles"),
            (min(notes) >= 36 and max(notes) <= 110, "2.9 seconds, and no note too low or high to hear")]


def t_folder():
    p = Run(rig.READY, BADGE, "badge f"); p.frames(2); pix = p.picture(); r = []
    names = [p.bytes(0x600000 + 64 * i, 40).split(b"\0")[0].decode() for i in range(p.var("COUNT"))]
    r.append((sorted(names) == sorted(n[2:] for n in FILES if n.startswith("f/") and n.count("/") == 1), f"{len(names)} files, and not the folder in it"))
    across, high = p.var("ACROSS"), p.var("HIGH"); page = across * high
    bad = [n for i, n in enumerate(names[:page]) if seen(pix, i % across * 144 + 44, i // across * 116 + 16, 8) != icon(number(FILES["f/" + n]))]
    r.append((not bad, f"{min(page, len(names))} icons in their places {bad or ''}"))
    p.key(RIGHT); p.key("j"); r.append((p.var("SEL") == 1 and played(p.em) == song(number(FILES["f/" + names[1]])), "right, J: the second one's jingle"))
    p.key(DOWN); want = 1 + across if 1 + across < len(names) else 1; r.append((p.var("SEL") == want, "down: the row below"))
    p.click(10, 10); r.append((p.var("SEL") == 0, "a click chooses")); p.em.calls.clear(); p.click(10, 10)
    r.append((p.em.calls and played(p.em) == song(number(FILES["f/" + names[0]])), "and a click on the chosen one plays"))
    return r


def t_words():
    r = []
    for line, want in (("badge", "usage: badge FILE"), ("badge nothing.fa", "no such file or folder: nothing.fa")):
        p = Run(rig.READY, BADGE, line); p.ended(); r.append((want in p.said(), want))
    raw, text = E.boot(E.disk_of(BADGE, "examples/apps/readme.txt"), [(0, b"badge readme.txt\n")])
    return r + [("this screen is text only" in E.typed(text, "badge readme.txt"), "no pixels: it says so")]


def t_desktop():
    em = rig.READY; p = Run(em, BADGE, "cd f"); p.ended(); p = Run(em, BADGE, "gui"); r = []
    em.until(lambda: "gui: /f 9 items" in em.said(), 3_000_000_000, 1_000_000); em.go(20_000_000)
    names = {n[2:]: b for n, b in FILES.items() if n.startswith("f/") and n.count("/") == 1}
    pix = p.picture(); at = em.lab["GUI_ITEMS"]; bad = []; ok = 0
    items = [bytes(em.mem[at + 48 * i:at + 48 * i + 40]).split(b"\0")[0].decode() for i in range(8)]
    for i, n in enumerate(items):
        if n in names:
            ok += seen(pix, 32 + i % 4 * 144 + 36, 96 + i // 4 * 128 + 22, 8) == icon(number(names[n])) or bad.append(n) or 0
    r.append((ok >= 5 and not bad, f"the desktop's tiles have the same icons ({ok}) {bad or ''}"))
    i = next(i for i, n in enumerate(items) if n in names)
    em.type(RIGHT.encode() * i + b"j"); em.until(lambda: "gui: jingle" in em.said(), 3_000_000_000, 1_000_000); em.go(3_000_000)
    return r + [(f"gui: jingle {items[i]}" in em.said() and played(em) == song(number(names[items[i]])), "J plays the chosen file's jingle")]


def t_asm(): return rig.builds(rig.READY, "badge")


def boot(): rig.READY = rig.ready([BADGE], FILES, video=(640, 480), sources=("badge.aa", "fasta.inc", "ui.inc"), card=True)


if __name__ == "__main__":
    rig.main({"files": t_files, "rules": t_rules, "folder": t_folder, "words": t_words, "desktop": t_desktop, "asm": t_asm}, boot)
