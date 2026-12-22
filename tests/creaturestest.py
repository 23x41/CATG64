#!/usr/bin/env python3
"""Tests creatures (examples/apps/creatures.aa), where a gene is an animal.

    python3 tests/creaturestest.py              (all of it, side by side)
    python3 tests/creaturestest.py breed asm    (only those)

The rules are written here a second time: the eleven regions of a gene, the
numbers each gives, and the animal those make, in floating point.  Every
number and every ball, rod, cone and triangle is compared.  Children are bred
here too, from the same random numbers, and a saved one is read again.
"""
import itertools, math, multiprocessing, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, boot, labels  # noqa: E402
from gardentest import CODE, genes, rand  # noqa: E402

CREATURES = os.path.join(APPS, "creatures.aa")
W, H, ONE = 48, 36, 65536
PARTS = ["eyes", "horns", "head", "neck", "body", "girth", "legs", "back", "tail", "skin", "gait"]
EYES, HORNS, HEAD, NECK, BODY, GIRTH, LEGS, BACK, TAIL, SKIN, GAIT = range(11)
OILY, ACID, BASIC, POLAR, OTHER = range(5)
KIND = {a: k for k, s in enumerate(("AVLIMFW", "DE", "KRH", "STNQ", "CGPY")) for a in s}
USUAL = (92, 31, 36, 61, 36)
MOST = 1300                                                 # codons


# ---------------------------------------------------------------------
# the rules, again
# ---------------------------------------------------------------------
def sin(a): return math.sin((a & 1023) * math.pi / 512)
def cos(a): return math.cos((a & 1023) * math.pi / 512)
def quot(a, b): return abs(a) // b * (1 if a >= 0 else -1)
def dim(c, n): return sum((c >> s & 255) * n // 256 << s for s in (0, 8, 16))


def mix(a, b, n):
    return dim(a, 256 - n) + dim(b, n)


def hue(n):
    c = (0xFF5A4A, 0xFF9A38, 0xFFD84A, 0x6CD24C, 0x2CC8A8, 0x3C96FF, 0x6A5CFF, 0xD050E8, 0xFF5A4A)
    n = (n & 255) * 8
    return mix(c[n >> 8], c[(n >> 8) + 1], n & 255)


class Animal:
    def __init__(self, seq, reg=None):
        self.seq = seq; n = len(seq) // 3
        self.reg = reg or [(r + 1) * (n - 2) // 11 - r * (n - 2) // 11 for r in range(11)]
        cod = [seq[i:i + 3] for i in range(0, 3 * n, 3)]
        self.stop, self.read, self.k, gc, at = 0, [], [], 0, 1
        for r, long in enumerate(self.reg):
            got = []
            for i in range(at, at + long):
                if self.stop: break
                if CODE[cod[i]] == "*": self.stop = i
                else: got.append(cod[i])
            at += long; self.read.append(len(got)); m = len(got)
            if r == SKIN: gc = sum(c[2] in "CG" for c in got)
            num = [sum(KIND[CODE[c]] == k for c in got) for k in range(5)]
            self.k.append([m and min(255, max(0, 128 + quot((256 * x - m * u) * 48, math.isqrt(u * (256 - u) * m)))) for x, u in zip(num, USUAL)])
        self.col, self.col2 = 0xD8D8E0, 0xB0B0BC
        if self.read[SKIN]:
            s = self.k[SKIN]; h = s[OILY] * 5 + s[ACID] * 3 + s[POLAR] * 7
            shade = 160 + (gc * 256 // self.read[SKIN] * 96 >> 8)
            self.col, self.col2 = dim(hue(h), shade), dim(hue(h + 64 + s[OTHER] // 2), shade)

    def numbers(self): return self.reg, self.k, self.read, self.col, self.col2, self.stop
    def lin(self, r, k, a, b): return a + self.k[r][k] / 256 * (b - a)
    def some(self, r, k): return self.k[r][k] >> 6

    def shape(self, step):
        """-> [(kind, places, radius, colour)]"""
        out, lin, some = [], self.lin, self.some
        def ball(p, r, c): out.append((0, [*p], r, c))
        def rod(p, q, r, c): out.append((1, [*p, *q], r, c))
        def cone(p, q, r, c): out.append((2, [*p, *q], r, c))
        def tri(p, q, s, c): out.append((3, [*p, *q, *s], None, c))
        c1, c2, dark = self.col, self.col2, dim(self.col, 205)
        # the back
        g = lin(GIRTH, OILY, .28, .56); n = 3 + (self.k[BODY][OILY] * 5 >> 8); gap = .62 * g
        legs = some(LEGS, OILY) + 1 if self.read[LEGS] else 0
        leg = lin(LEGS, ACID, .35, 1.2) if legs else 0
        stride = max(leg, .3) * lin(GAIT, OILY, .15, .45)
        y0 = .9 * leg + .75 * g + sin(2 * step) * lin(GAIT, BASIC, 0, .08) + (0 if legs else .25 * g)
        pat, seg = some(SKIN, OTHER), []
        for i in range(n):
            arch = sin(256 * (2 * i + 1) // n)
            p = (sin(step + 90 * i) * lin(GAIT, POLAR, 0, .08), y0 + arch * lin(BODY, BASIC, -.1, .3), (n - 1) * gap / 2 - i * gap)
            r = g * (.72 + .28 * arch); seg.append((p, r)); c = c2 if i & pat & 1 else c1
            ball(p, r, c); ball((p[0], p[1] - .18 * r, p[2]), .9 * r, mix(c, 0xFFF4D8, 150))
            for s in (1, -1) if pat & 2 else ():
                ball((p[0] + .7 * s * r, p[1] + .45 * r, p[2] + .26 * r), .24 * r, c2)
                ball((p[0] + .43 * s * r, p[1] + .72 * r, p[2] - .28 * r), .2 * r, c2)
        # legs
        thick = lin(LEGS, BASIC, .05, .13); foot = thick * lin(LEGS, POLAR, 1.2, 2.3)
        for j in range(legs):
            p, r = seg[n // 2 if legs == 1 else j * (n - 1) // (legs - 1)]
            for s in (1, -1):
                f = step + 512 * j + (512 if s < 0 else 0)
                hip = (p[0] + .65 * s * r, p[1] - .35 * r, p[2])
                toe = (hip[0] + .18 * s, max(0, sin(f)) * leg * .3 + foot, hip[2] - cos(f) * stride)
                knee = ((hip[0] + toe[0]) / 2 + .08 * s, (hip[1] + toe[1]) / 2, (hip[2] + toe[2]) / 2 + .18 * leg)
                ball(hip, 1.8 * thick, dark); rod(hip, knee, 1.25 * thick, dark); ball(knee, 1.3 * thick, dark)
                rod(knee, toe, thick, dark); ball((toe[0], toe[1], toe[2] + foot / 2), foot, c2)
        # neck and head
        hr = lin(HEAD, OILY, .24, .46); (x, y, z), r = seg[0]; y += .3 * r; z += .4 * r
        up = (quot(self.k[NECK][ACID] * 170, 256) + 60) + math.floor(8 * sin(step) + 1e-9); long = lin(NECK, OILY, .05, 1.2) + g / 2 + hr / 4
        hy, hz = y + sin(up) * long, z + cos(up) * long
        for k in range(8): ball((x, y + (hy - y) * k / 8, z + (hz - z) * k / 8), .62 * g + (.58 * hr - .62 * g) * k / 8, c1)
        ball((x, hy, hz), hr, c1); snout = lin(HEAD, BASIC, 0, .5)
        for k in (1, 2, 3): ball((x, hy - .15 * hr, hz + snout * k / 3 + .55 * hr), (.72 - .1 * k) * hr, mix(c1, 0xFFF4D8, 60))
        ball((x, hy, hz + snout + .95 * hr), .15 * hr, 0x201820)
        if self.k[HEAD][POLAR] >= 128:
            e = lin(HEAD, POLAR, -.25, .7)
            for s in (1, -1): cone((x + .55 * s * hr, hy + .7 * hr, hz - .15 * hr), (x + s * (hr + e / 2), hy + .7 * hr + e, hz - .25 * hr), .28 * hr, dark)
        eyes = {0: [(0, .52, .85)], 1: [(.55, .5, .67), (-.55, .5, .67)], 2: [(0, .8, .6), (.65, .35, .68), (-.65, .35, .68)],
                3: [(.36, .75, .55), (-.36, .75, .55), (.75, .2, .63), (-.75, .2, .63)]}[some(EYES, OILY)]
        er = hr * lin(EYES, ACID, .2, .42); stalk = max(0, self.k[EYES][POLAR] - 150) * 330 / ONE; iris = dim(hue(self.k[EYES][BASIC]), 190)
        for a, b, c in eyes:
            p = (x + a * (.9 * hr + stalk / 2), hy + b * .9 * hr + stalk, hz + c * .9 * hr)
            if stalk: rod((x + a * hr / 2, hy + b * hr / 2, hz + c * hr / 2), p, .4 * er, dark)
            ball(p, er, 0xF8F8F8); ball((p[0] + .15 * a * er, p[1], p[2] + .5 * er), .7 * er, iris)
            ball((p[0] + .3 * a * er, p[1], p[2] + .9 * er), .4 * er, 0x101010)
        # horns
        h = lin(HORNS, OILY, .15, .75)
        for k in range(some(HORNS, OTHER)):
            for s in (1, -1):
                b = (x + s * hr * (.25 + .2 * k), hy + .8 * hr, hz - .28 * k * hr)
                cone(b, (b[0] + .35 * s * h, b[1] + h, b[2] - h * lin(HORNS, BASIC, -.2, .5)), .18 * hr, 0xE8DCC0)
        # on the back
        kind, big = some(BACK, OTHER), lin(BACK, OILY, .12, .5)
        for (x, y, z), r in seg if kind in (1, 2) else ():
            y += .85 * r
            if kind == 1: cone((x, y, z), (x, y + big, z - .3 * big), .3 * big, c2)
            else: tri((x, y, z + .6 * big), (x, y + 1.4 * big, z), (x, y, z - .6 * big), c2)
        if kind == 3:
            (x, y, z), r = seg[1]; span = lin(BACK, OILY, .7, 1.7); up = 70 + math.floor(90 * sin(2 * step) + 1e-9)
            for s in (1, -1):
                a = (x + .4 * s * r, y + .7 * r, z); tip = (a[0] + s * cos(up) * span, a[1] + sin(up) * span, z - .2); back = (a[0], a[1], z - .5)
                tri((a[0], a[1], z + .22), tip, back, c2)
                tri(back, tip, ((a[0] + tip[0]) / 2, (a[1] + tip[1]) / 2, z - .9), dim(c2, 215))
        # the tail
        if self.read[TAIL]:
            (x, y, z), r = seg[-1]; n = 3 + (self.k[TAIL][POLAR] * 9 >> 8); gap = lin(TAIL, ACID, .1, .24); up = -40
            for k in range(n):
                y = max(.08, y + sin(up) * gap); z -= cos(up) * gap; at = x + .03 * k * sin(step - 70 * k)
                ball((at, y, z), .65 * g * (n - k) / n + .05, c2 if k & pat & 1 else c1)
                up += -6 + (self.k[TAIL][OILY] * 48 >> 8)
            if self.k[TAIL][OTHER] >= 150: ball((at, y, z - gap), .15, c2)
        return out


def seed(seq):
    """FA_SEED: FNV-1a over the bases"""
    h = 0xCBF29CE484222325
    for c in seq: h = (h ^ "TCAG".index(c)) * 0x100000001B3 % 2 ** 64
    return h or 1


class Dice:
    def __init__(self, state): self.state = state
    def __call__(self, n): self.state, r = rand(self.state, n); return r


def change(seq, dice):
    """-> the gene with one base changed, and which"""
    at = 3 + dice(len(seq) - 6); by = dice(3)
    return seq[:at] + "TCAG"[("TCAG".index(seq[at]) + 1 + by) % 4] + seq[at + 1:], at


def breed(a, b, dice):
    """-> the child, whom each region is from, and its new base"""
    cross = 1 + dice(10); who = dice(2); both, at, reg, of, seq = (a, b), [1, 1], [], [], a.seq[:3]
    for r in range(11):
        if dice(4) == 0 and r or r == cross: who ^= 1
        n = both[who].reg[r]; reg.append(n); of.append(who + 1)
        seq += both[who].seq[3 * at[who]:3 * (at[who] + n)]
        at = [x + p.reg[r] for x, p in zip(at, both)]
    seq += both[who].seq[-3:]
    now, at = change(seq, dice)
    return Animal(now, reg), of, at


def says(a, old, new, at):
    """what the bottom row should say about base `at`; a is the animal before, new the gene after"""
    i = at // 3; o, n = old[3 * i:3 * i + 3], new[3 * i:3 * i + 3]; x, y = CODE[o], CODE[n]
    region = next(r for r in range(11) if i <= sum(a.reg[:r + 1]))
    if a.stop and a.stop < i: what = ": after the stop, nothing changes"
    elif y == "*": what = ": still a stop" if x == "*" else ": a stop! The rest is missing"
    elif x == "*": what = ": the stop is gone, and the rest is back"
    elif x == y: what = ": the same amino acid, " + ("only a shade" if region == SKIN else "nothing") + " changes"
    elif KIND[x] == KIND[y]: what = ": another of the same kind, nothing changes"
    else: what = f": other {PARTS[region]}"
    return f"base {at + 1}, {o} ({x.replace('*', 'stop')}) becomes {n} ({y.replace('*', 'stop')}){what}"


# ---------------------------------------------------------------------
# creatures, running
# ---------------------------------------------------------------------
def dna(name):
    if name in MADE: return MADE[name]
    with open(os.path.join(E.ROOT, "examples", "dna", "small", name + ".fa")) as f:
        return "".join(c for ln in f if ln[0] != ">" for c in ln.upper() if c in "ACGT")


FILES = ["human-beta-globin", "cat-agouti", "human-insulin", "jellyfish-gfp", "spider-silk", "phage-phix174", "chicken-lysozyme", "human-histone-h4"]
MADE = {"long": "ATG" + "GCTAAAGATTCTGGT" * 300 + "TAA", "none": "ACGT" * 30,       # longer than what is read; no gene
        "tiny": "ATG" + "TTGAAAGACAGCGGC" * 4 + "TAG", "edge": "ATG" + "TATTGGCAAGGTAAA" * 9 + "TAA"}      # codons one step from a stop


def first(name):
    g = genes(dna(name))[0]; seq = longest(name)
    return Animal(seq[:3 * min(MOST, g[0] + 1)])


def longest(name):
    """the longest gene, to its end (gardentest's genes stop at 1200 bases)"""
    aa, sign, start, _ = genes(dna(name))[0]; s = dna(name)
    if sign < 0: s = s[::-1].translate(str.maketrans("ACGT", "TGCA"))
    s = s[start:start + 3 * aa + 3]
    return s[:len(s) // 3 * 3]                              # one without a stop runs off the end


class Zoo:
    def __init__(self, *names):
        self.em, self.at = READY, labels(CREATURES)[0]
        self.em.type(("creatures " + " ".join(n + ".fa" for n in names) + "\n").encode())
        self.em.until(lambda: self.var("LAST"))
        for n, v in (("G3_MW", W), ("G3_MH", H), ("G3_SW", 0)): self.em.wr(self.at[n], 8, v)       # a small picture: the emulator is slow
        self.dice = Dice(seed(dna(names[0])) if len(names) < 2 else (seed(dna(names[0])) * 3 % 2 ** 64 ^ seed(dna(names[1]))) | 1)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def info(self, a, at): return C.s64(self.em.rd(self.at["ANIMALS"] + 1024 * a + at, 8))
    def text(self, at): b = bytes(self.em.mem[at:at + 400]); return b[:b.index(0)].decode()
    def message(self): return self.text(self.at["MSG"])
    def of(self): return [self.info(1, 624 + 8 * r) for r in range(11)]

    def key(self, k):
        """what it does is done when the bottom row wants to be drawn again"""
        self.em.wr(self.at["BARAT"], 8, 99); self.em.type(k.encode()); self.em.until(lambda: self.var("BARAT") == -1, chunk=5000)

    def animal(self, a):
        n = self.info(a, 0)
        return "".join("TCAG"[b] for b in self.em.mem[0x500000 + 8192 * a:0x500000 + 8192 * a + 3 * n])

    def numbers(self, a):
        q = [self.info(a, 8 * i) for i in range(92)]
        return q[1:12], [q[12 + 5 * r:17 + 5 * r] for r in range(11)], q[67:78], q[89], q[90], q[91]

    def same(self, a, want):
        """-> what is different between animal a and the one it should be"""
        if self.animal(a) != want.seq: return "other bases"
        return "".join(f"{n}: {g} not {w}; " for n, g, w in zip(("regions", "numbers", "read", "colour", "colour 2", "stop"), self.numbers(a), want.numbers()) if g != w)

    def still(self, steps):
        """all stand at these steps, and the picture is drawn"""
        self.em.wr(self.at["AUTO"], 8, 0); self.em.wr(self.at["CLOCK"], 8, 100)
        for a, s in enumerate(steps): self.em.wr(self.at["ANIMALS"] + 1024 * a + 744, 8, s)
        for _ in range(2):
            f = self.var("FRAMES"); self.em.until(lambda: self.var("FRAMES") > f, chunk=5000)

    def looks(self, a, want, step):
        shape, n = want.shape(step), self.info(a, 752)
        if n != len(shape): return f"{n} parts, not {len(shape)}"
        for i, (kind, at, r, c) in enumerate(shape):
            q = [C.s64(self.em.rd(0x510000 + 32768 * a + 96 * i + 8 * j, 8)) for j in range(12)]
            far = max(abs(x / ONE - y) for x, y in zip(q[1:], at))
            if q[0] != kind or far > .01 or q[11] != c or r is not None and abs(q[10] / ONE - r) > .003:
                return f"part {i}: {q[0]} {[round(x / ONE, 3) for x in q[1:11]]} {q[11]:x}, not {kind} {[round(x, 3) for x in at]} {r} {c:x}"
        return ""


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def pair(one, two):
    z = Zoo(one, two); r = []
    a, b = first(one), first(two); child, of, at = breed(a, b, z.dice)
    z.still(steps := (137, 480, 901))
    for i, (who, w) in enumerate(((one, a), (f"their child, from parents {''.join(map(str, of))}", child), (two, b))):
        bad = z.same(i, w) or (i == 1 and z.of() != of and "its regions are from others") or z.looks(i, w, steps[i])
        r.append((not bad, f"{who}: {len(w.seq) // 3} codons, {len(w.shape(0))} parts {bad or ''}"))
    return r


def t_breed():
    """children, and children of children"""
    z = Zoo("human-beta-globin", "cat-agouti"); r = []
    a, b = first("human-beta-globin"), first("cat-agouti"); child, of, at = breed(a, b, z.dice)
    different = set()
    for n in range(2, 6):
        child, of, at = breed(a, b, z.dice); z.key("b"); different.add(child.seq)
        bad = z.same(1, child) or (z.of() != of and "from others")
        r.append((not bad and f"base {at + 1}, " in z.message(), f"{z.message()} {bad or ''}"))
        if n == 3:
            z.key("1"); r.append((not z.same(0, child) and z.info(1, 0) == 0 and z.var("SEL") == 0, z.message())); a = child
            z.key("2"); r.append(("no child yet" in z.message() and not z.same(2, b), z.message()))
    return r + [(len(different) == 4, "four different children")]


def t_save():
    """a child saved, and read again"""
    z = Zoo("human-beta-globin", "cat-agouti"); r = []
    child, of, at = breed(first("human-beta-globin"), first("cat-agouti"), z.dice)
    z.key("s"); r.append((z.message() == "saved as creature1.fa", z.message()))
    z.key("m"); z.key("s"); r.append((z.message() == "saved as creature2.fa", "and changed again: " + z.message()))
    mutant = Animal(change(child.seq, z.dice)[0], child.reg)
    fs = C.FS2(bytes(z.em.ata.d)); title, *lines = fs.read("creature1.fa").decode().split("\n")
    r.append((title.startswith(">creature " + " ".join(map(str, child.reg)) + " child 1 of human-beta-globin ") and "".join(lines) == child.seq, title))
    z.em.type(b"q"); z.em.until(lambda: "pictures in" in z.em.said())
    z.em.wr(z.at["LAST"], 8, 0); z = Zoo2("creature1", "creature2")
    r.append((not (z.same(0, child) or z.same(2, mutant)), f"read again, both are as they were {z.same(0, child)}{z.same(2, mutant)}"))
    return r


def Zoo2(*names):
    MADE.update({n: "A" for n in names}); return Zoo(*names)


def t_mutate():
    """mutations of every sort, found by trying seeds here first"""
    z = Zoo("edge"); a = first("edge"); r = []
    def plan(s):
        d, x, out = Dice(s), a, []
        for _ in range(6):
            new, at = change(x.seq, d); out.append((says(x, x.seq, new, at), Animal(new, a.reg))); x = out[-1][1]
        return out
    sorts = (": other ", "same kind", "same amino acid", "a stop!", "stop is gone", "after the stop")
    todo = next(p for p in map(plan, range(1, 10 ** 6)) if all(any(s in m for m, _ in p) for s in sorts))
    s = next(s for s in range(1, 10 ** 6) if [m for m, _ in plan(s)] == [m for m, _ in todo])
    z.em.wr(z.at["FA_STATE"], 8, s)
    for m, want in todo:
        z.key("m"); bad = z.same(0, want); r.append((z.message() == m and not bad, f"{z.message()} {bad or ''}"))
        if "a stop!" in m: z.still((300, 0, 0)); bad = z.looks(0, want, 300); r.append((not bad, f"what is left of it: {z.info(0, 752)} parts {bad}"))
    z.key("u"); bad = z.same(0, a); r.append((not bad, f"U: as it was {bad}"))
    z.key("b"); r.append(("needs two parents" in z.message(), "one alone has no children"))
    return r


def t_walk():
    """it goes as far as its feet do, and stops when told to"""
    z = Zoo("human-histone-h4"); a = first("human-histone-h4"); r = []
    turn, step = z.info(0, 736), z.info(0, 744)
    f = z.var("FRAMES"); z.em.until(lambda: z.var("FRAMES") > f + 3)
    leg = a.lin(LEGS, ACID, .35, 1.2); stride = max(leg, .3) * a.lin(GAIT, OILY, .15, .45)
    went = (z.info(0, 736) - turn) / ONE / 1024 * 2 * math.pi * 1.5; feet = 4 * stride * (z.info(0, 744) - step) / 1024
    r.append((went > 0 and abs(went / feet - 1) < .03, f"it went {went:.3f}, its feet {feet:.3f}"))
    z.em.type(b" "); z.em.until(lambda: not z.var("AUTO")); f, at = z.var("FRAMES"), z.info(0, 736)
    z.em.until(lambda: z.var("FRAMES") > f + 1)
    return r + [(z.info(0, 736) == at, "space: it stands still")]


def t_words():
    em = READY
    em.type(b"creatures\ncreatures none.fa\ncreatures long.fa none.fa\n"); em.until(lambda: em.said().count("none.fa: no gene of 20") == 2)
    r = [("usage: creatures FILE" in em.said(), "without a file it says how it is used"), (True, "no gene: it says which file")]
    z = Zoo("tiny"); em.type(b"q"); em.until(lambda: "pictures in" in em.said())
    return r + [(True, "q ends it")]


def t_text():
    raw, text = E.boot(E.disk_of(CREATURES, "examples/dna/small/human-insulin.fa"), [(0, b"creatures human-insulin.fa\n")])
    return [("this screen is text only" in E.typed(text, "creatures human-insulin.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds creatures, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm creatures.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 3_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "creatures"))
    return [(mine == theirs, f"asm creatures.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n in (*FILES, *MADE): fs.add(fs.root, n + ".fa", C.FS_FILE, f">{n}\n{dna(n)}\n".encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("creatures.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([CREATURES], (320, 240), add=add)


TESTS = {"globin": lambda: pair("human-beta-globin", "cat-agouti"), "gfp": lambda: pair("human-insulin", "jellyfish-gfp"),
         "silk": lambda: pair("spider-silk", "phage-phix174"), "long": lambda: pair("long", "tiny"),
         "lysozyme": lambda: pair("chicken-lysozyme", "human-histone-h4"),
         "breed": t_breed, "save": t_save, "mutate": t_mutate, "walk": t_walk, "words": t_words, "text": t_text, "asm": t_asm}


def one(name):
    t0 = time.time()
    try: r = TESTS[name]()
    except (SystemExit, Exception) as e: r = [(False, f"{type(e).__name__}: {e}")]
    return time.time() - t0, r


if __name__ == "__main__":
    ok, t0 = True, time.time()
    names = sys.argv[1:] or list(TESTS)
    with multiprocessing.get_context("fork").Pool(1) as pool:            # a machine of its own, while the others' boots
        text = pool.apply_async(one, ["text"]) if "text" in names else None
        names = [n for n in names if n != "text"]
        READY = ready() if names else None
        print(f"booted ({time.time() - t0:.0f}s)", flush=True)
        text = [("text", text.get())] if text else []
    for name, (took, res) in itertools.chain(text, E.side_by_side(one, names) if names else ()):
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            ok = ok and good
            print(("  ok    " if good else "  FAIL  ") + what)
        sys.stdout.flush()
    print("all passed" if ok else "FAILED", f"({time.time() - t0:.0f}s)")
    sys.exit(not ok)
