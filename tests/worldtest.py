#!/usr/bin/env python3
"""Tests world (examples/apps/world.aa): three files of DNA make a place to walk about in.

    python3 tests/worldtest.py               (all of it, side by side)
    python3 tests/worldtest.py menu walk     (only those)

The island, the plants and the animals are compared with the rules of landscapetest.py,
gardentest.py and creaturestest.py, which were written for the three programs world takes them
from.  What is new is here a second time: where the plants stand, which parts of the island hang
together, every step of a walk with the houses, lakes and shores in its way, the other animal's
moods, and the menus with the keyboard and the mouse.
"""
import math, os, random, re, sys
import rig
from rig import APPS, C, DOWN, LEFT, RIGHT, UP, Run
import creaturestest as CT, gardentest as GT, landscapetest as LT

WORLD = os.path.join(APPS, "world.aa")
ONE = 65536
FILES = {"small": ["human-beta-globin", "cat-agouti", "human-insulin", "viroid-pstvd", "phage-phix174"], "large": ["ebola-virus"]}
R = random.Random("world")
MADE = {"mito": (">made up mitochondrion, complete", "".join(R.choices("TCAG", (4, 2, 3, 3), k=2600))),
        "tiny": (">tiny", "ATGGCATAA"), "none": (">none", "ACGT" * 30)}
MADE["lakes"] = (">lakes", "".join("".join(R.choices("TCAG", R.choice(((6, 1, 6, 1), (1, 5, 1, 5), (3, 2, 3, 2))), k=70)) for _ in range(45)))

def one_gene():
    """a garden of one plant only: a gene of 70, and no other in any frame"""
    for n in range(10 ** 6):
        d = random.Random(n); s = "ATG" + "".join(d.choice("GCT GAT AAA GGT TCT TTA GAA CGT GTT CAT TGT ATT GGA CTT".split()) for _ in range(69)) + "TAA"
        if len(GT.genes(s)) == 1 and len({x[0] for x in GT.build(s)}) == 3: return s
MADE["single"] = (">single", one_gene())


def dna(name):
    """-> its title and its bases"""
    if name in MADE: return MADE[name]
    folder = next(d for d, n in FILES.items() if name in n)
    with open(os.path.join(rig.E.ROOT, "examples/dna", folder, name + ".fa")) as f: title, *rest = f.read().split("\n")
    return title, "".join(c for ln in rest if ln[:1] != ">" for c in ln.upper() if c in "ACGT")


def quot(a, b): return abs(a) // b * (1 if a >= 0 else -1)
def yaw(a): return (a & 1023) << 16


class World(Run):
    """world, running, with a small picture (or none: blind)"""
    def __init__(self, line, views=1, blind=True, size=(48, 36)):
        super().__init__(rig.READY, WORLD, line)
        self.wait(lambda: self.var("VIEWS") == 8 and self.var("SLOT") == 5); self.set("VIEWS", views)
        self.set("SY_FIX", 0); self.set("SY_HOLD", 12)   # a clear noon from the very start, so that
        # neither the weather nor the hour moves the colours under a test about something else --
        # and the plant pictures are baked under the same sky the plants themselves are drawn in
        if blind:
            self.blind().em.blind[self.at["DRAW"]] = 0
            self.em.blind[self.at["RP_PORTRAIT"]] = 2; self.em.blind[self.at["RP_CHART"]] = 0
        self.small = size
        if len(line.split()) > 1: self.begun()
    def begun(self):
        self.wait(lambda: self.var("MODE"), 4_000_000_000)
        for n, v in (("G3_MW", self.small[0]), ("G3_MH", self.small[1]), ("G3_SW", 0), ("FIXED", 1),
                     ("REACHC", 6), ("RP_OPEACE", 1)): self.set(n, v)
        self.frames(2)                  # peaceful: these tests are about the island, and a fight
        # stops its clock (what the creatures do in a fight is rpgtest's business)
    def press(self, k, f, n=8):
        """type k until f holds: a keypress can be missed inside a long redraw"""
        for _ in range(n):
            if f(): return True
            self.em.type(k)
            try: self.wait(f, 200_000_000, chunk=400)
            except SystemExit: continue
            return True
        return False
    def table(self, n, size, at=None): a = self.at.get(n, at); return [C.s64(self.em.rd((at or a) + 8 * i, 8)) for i in range(size)]
    def walker(self, n, at, v=None):
        a = self.at["WALKERS"] + 128 * n + at
        if v is None: return C.s64(self.em.rd(a, 8))
        self.em.wr(a, 8, v)
    def hold(self, *ways):
        for w in range(9): self.set("PL_HOLD", 100000 if w in ways else 0, w)
    def ticks(self, n):
        end = self.var("TICKN") + n; self.wait(lambda: self.var("TICKN") >= end, chunk=800); self.whole()
    def whole(self):
        """until a picture is just done: no tick is half way through"""
        f = self.var("FRAMES"); self.wait(lambda: self.var("FRAMES") > f, chunk=60)
    def start(self):
        """a click on Start, held until it is seen: then the pictures stop for a while"""
        x, y = box(5); self.kernel("__T_MX", x); self.kernel("__T_MY", y); self.kernel("__T_MOLD", 1)
        self.wait(lambda: self.var("GOING") == 2, chunk=1000); self.kernel("__T_MOLD", 0)
    def text(self, name, at=0): a = self.at[name] + at; return bytes(self.em.mem[a:a + 200]).split(b"\0")[0].decode()
    def files(self): return [self.text("CHO", 64 * k) for k in range(4)]
    def quit(self):
        """Q offers to save first (the Game tab opens), and a second Q leaves for good;
        Esc leaves at once, but not from inside that screen"""
        self.em.type(b"q"); self.wait(lambda: not self.em.inp.buf, chunk=400)
        self.em.go(4_000_000)
        if self.var("RP_OPEN"): self.em.type(b"q")
        self.ended()


VEG = dict(VEGK=0x5A0000, VEGX=0x5A8000, VEGZ=0x5B0000, VEGS=0x5B8000, VEGY=0x5C0000)
X, Z, YAW, V, TURN, PITCH, WALK, STEP, GX, GZ, MOOD, WAIT, BUMP = range(0, 104, 8)


class Place:
    """the rules: an island one can walk on, and what grows there"""
    def __init__(self, land, garden=None):
        self.w = LT.island(*dna(land)); self.side = self.w["side"]; self.n = self.side ** 2
        self.tall = max(200000, self.side * 11000 - 344000) * 9 >> 4
        w = self.w; self.lake = [w["level"][p] - w["height"][p] >= 80 for p in range(self.n)]
        self.wet = [self.lake[p] or w["flow"][p] >= w["river"] for p in range(self.n)]
        self.part, self.largest = self.parts()
        if garden: self.veg = self.grow(dna(garden)[1])
    def spot(self, p): return (p % self.side - self.side // 2) * ONE, (p // self.side - self.side // 2) * ONE
    def inside(self, i, j): return 0 <= i < self.side and 0 <= j < self.side
    def high(self, i, j): return self.w["level"][j * self.side + i] * self.tall // 1023 + 20000 if self.inside(i, j) else -26000
    def corners(self, x, z):
        """the triangle of the ground there -> [(i, j)], and how far into its square"""
        i, j = (x >> 16) + self.side // 2, (z >> 16) + self.side // 2; fx, fz = x & 65535, z & 65535
        return [(i, j), (i + 1, j + 1), (i + 1, j) if fx >= fz else (i, j + 1)], fx, fz
    def ground(self, x, z):
        (a, b, c), fx, fz = self.corners(x, z); a, b, c = self.high(*a), self.high(*b), self.high(*c)
        return a + ((b - c) * fz >> 16) + ((c - a) * fx >> 16) if fx >= fz else a + ((b - c) * fx >> 16) + ((c - a) * fz >> 16)
    def free(self, x, z):
        if self.ground(x, z) < 5000: return False
        three, fx, fz = self.corners(x, z); (i, j) = three[0]
        if all(self.inside(*c) for c in three) and all(self.lake[b * self.side + a] for a, b in three): return False
        i, j = i + (fx >= 32768), j + (fz >= 32768); dx, dz = ((f + 32768 & 65535) - 32768 for f in (fx, fz))
        return not (self.inside(i, j) and self.w["house"][j * self.side + i] and abs(dx) < 31000 and abs(dz) < 31000)
    def parts(self):
        part, count, best = [0] * self.n, 0, (0, 0)
        for p in range(self.n):
            if part[p] or self.lake[p]: continue
            count += 1; todo, size = [p], 0; part[p] = count
            while todo:
                q = todo.pop(); size += 1; i, j = q % self.side, q // self.side
                for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
                    r = b * self.side + a
                    if self.inside(a, b) and not part[r] and not self.lake[r]: part[r] = count; todo.append(r)
            if size > best[0]: best = size, count
        return part, best[1]
    def good(self, p): return self.part[p] == self.largest and not self.w["house"][p] and self.w["flow"][p] < self.w["river"] and self.free(*self.spot(p))
    def grow(self, seq):
        """-> {place: (kind, x, z, size, side)}, by the garden's own dice"""
        dice, kinds, out = CT.Dice(CT.seed(seq)), min(5, len(GT.genes(seq))), {}
        for p in range(self.n):
            d = dice(256)
            if d >= (20 if self.w["owner"][p] else 96) or self.w["house"][p] or self.wet[p] or self.w["level"][p] > 800: continue
            x, z = self.spot(p); out[p] = dice(kinds) + 1, x + dice(32768) - 16384, z + dice(32768) - 16384, 26000 + dice(18000), dice(1024)
        return out


# ---------------------------------------------------------------------
# what three files make
# ---------------------------------------------------------------------
def island(name):
    g = World(f"world human-insulin {name} cat-agouti"); p = Place(name); r = []
    r.append(((g.var("IS_SIDE"), g.var("IS_STOPS"), g.var("IS_RIVER"), g.var("IS_TALL")) == (p.side, p.w["stops"], p.w["river"], p.tall), f"{name}: {p.side} x {p.side}, {p.w['stops']} springs"))
    for a, at in LT.ARRAYS.items():
        got = g.table(a, p.n, at)
        if a == "paint": got = [x if h else 0 for x, h in zip(got, p.w["house"])]
        bad = [(k, x, y) for k, (x, y) in enumerate(zip(got, p.w[a])) if x != y]
        r.append((not bad, f"{a}: all {p.n} places {f'but {len(bad)}, the first (place, got, want) {bad[0]}' if bad else ''}"))
    part = g.table(None, p.n, 0x5C8000); r.append((part == p.part and g.var("LARGEST") == p.largest, f"{max(p.part)} parts to walk in, the largest has {p.part.count(p.largest)} places"))
    me = [g.walker(0, k) for k in (X, Z)]; at = [q for q in range(p.n) if p.spot(q) == tuple(me)]
    genes = p.w["genes"]; k0 = genes[0][4] if genes else 0; first = next(q for q in p.w["place"][k0:] + p.w["place"][:k0] if p.good(q))
    r.append((at == [first], f"you begin at the first good place of {'the longest gene' if genes else 'the sequence'}"))
    r.append((bytes(g.em.mem[g.at["FA_CODE"]:g.at["FA_CODE"] + 64]).decode() == "".join(LT.CODE.values()), "and the genetic code is the usual one again"))
    return r


def t_island(): return island("human-beta-globin")
def t_mito(): return island("mito")
def t_lakes(): return island("lakes")


def t_garden():
    """the plants, and where they stand"""
    g = World("world human-insulin human-beta-globin phage-phix174"); p = Place("human-beta-globin", "phage-phix174"); r = []
    genes = GT.genes(dna("phage-phix174")[1])[:5]; r.append((g.var("NPL") == 5, "five kinds of plants"))
    for k, (aa, sign, first, seq) in enumerate(genes):
        want, got = GT.build(seq), []; info = g.at["PN_PLANTS"] + 128 * k; count = g.em.rd(info + 24, 8)
        for n in range(count):
            q = [C.s64(g.em.rd(0x600000 + (k << 17) + 128 * n + 8 * i, 8)) for i in range(13)]; v = [[x / ONE for x in q[i:i + 3]] for i in (2, 5, 8)]
            got.append((("rod", "leaf", "flower")[q[0]], q[1], *v, q[11] / ONE if not q[0] else q[11], q[12]))
        bad = [n for n, (w, h) in enumerate(zip(want, got)) if (w[0], w[1], w[6]) != (h[0], h[1], h[6]) or abs(w[5] - h[5]) > .002 or max(abs(a - b) for s, t in zip(w[2:5], h[2:5]) if s for a, b in zip(s, t)) > .02]
        r.append((not bad and len(want) == count, f"plant {k + 1}: {aa} amino acids, {len(want)} parts {bad[:3] or ''}"))
    got = {n: g.table(None, p.n, a) for n, a in VEG.items()}
    have = {q: tuple(got[n][q] for n in VEG) for q in range(p.n) if got["VEGK"][q]}
    r.append((have == p.veg and g.var("VEGN") == len(have) > 50, f"{len(have)} of them, each where its garden's dice put it")); return r


def t_animals():
    """you and the other one, as creatures makes them"""
    g = World("world human-beta-globin human-insulin cat-agouti phage-phix174"); r = []; drawn = g.em.blind; g.set("NEARBY", 0); g.set("REACHC", 1)
    for n, name in enumerate(("human-beta-globin", "phage-phix174")):
        aa = GT.genes(dna(name)[1])[0][0]; s = dna(name)[1]; _, sign, first, _ = GT.genes(s)[0]
        if sign < 0: s = LT.other(s)
        want = CT.Animal(s[first:first + 3 * min(CT.MOST, aa + 1)]); base = g.at["AN_ANIMALS"] + 1024 * n
        info = [C.s64(g.em.rd(base + 8 * i, 8)) for i in range(95)]
        same = (info[1:12], [info[12 + 5 * k:17 + 5 * k] for k in range(11)], info[67:78], info[89], info[90], info[91]) == want.numbers()
        g.set("PL_LAST", g.kernel("__TICKS")); step = info[93]
        r.append((same, f"{name}: {info[0]} codons, the same numbers"))
        # its shape: let both stand, then look at one picture
        g.walker(1, X, g.walker(0, X) + 70000); g.walker(1, Z, g.walker(0, Z)); g.walker(1, MOOD, 2); g.walker(1, WAIT, 10 ** 6); g.em.blind = drawn; g.ticks(80)
        g.set("AN_CLOCK", 100); step = g.em.rd(base + 744, 8); g.em.blind = {}; f = g.var("FRAMES"); g.wait(lambda: g.var("FRAMES") > f)
        if C.s64(g.em.rd(base + 744, 8)) != C.s64(step): r.append((False, "it does not stand still")); continue
        shape = want.shape(C.s64(step)); count = C.s64(g.em.rd(base + 752, 8)); far = 0; bad = count != len(shape)
        for i, (kind, at, rad, col) in enumerate(shape):
            q = [C.s64(g.em.rd(0x580000 + 32768 * n + 96 * i + 8 * j, 8)) for j in range(12)]
            far = max(far, *(abs(x / ONE - y) for x, y in zip(q[1:], at))); bad = bad or q[0] != kind or q[11] != col
        r.append((not bad and far < .01, f"{len(shape)} parts, where Python has them (to {far:.4f})"))
    return r


# ---------------------------------------------------------------------
# walking
# ---------------------------------------------------------------------
class Walk:
    def __init__(self, g, place):
        self.g, self.p = g, place; self.sin = g.table(None, 1024, g.var("G3_SINT")); self.read()
        self.walk, self.long = g.walker(0, WALK), g.walker(0, STEP)
    def read(self): self.s = [self.g.walker(0, k) for k in (X, Z, YAW, V, TURN)]
    def tick(self, turn, way, run=False):
        """-> was something in the way?"""
        x, z, a, v, t = self.s; go = way * self.walk
        if go > 0 and run: go = go * 9 >> 2
        if go < 0: go = quot(go, 2)
        v += quot(go - v, 8); v = v if abs(v) > 8 else 0
        t += quot(turn * 200000 - t, 5); t = t if abs(t) > 5 else 0
        a = a + t & 0x3FFFFFF; sn, cs = self.sin[a >> 16], self.sin[(a >> 16) + 256 & 1023]; bump = False
        if v:
            dx, dz = v * sn >> 16, v * cs >> 16
            for b, (i, j) in enumerate(((dx, dz), (dx, 0), (0, dz))):
                if self.p.free(x + i, z + j): x += i; z += j; break
                bump = True
            else: v = 0
        self.s = [x, z, a, v, t]; return bump


def walk(name, seed):
    """from beside houses, lakes and shores, with random keys"""
    g = World(f"world human-beta-globin {name} cat-agouti"); p = Place(name); w = Walk(g, p); D = random.Random(seed); bad = []; done = bumps = 0
    r = [(p.w["house"].count(0) < p.n, f"{sum(h > 0 for h in p.w['house'])} houses, {sum(p.lake)} places in lakes")]
    near = [[q for q in range(p.n) if p.free(*p.spot(q)) and any(p.inside(a, b) and what(b * p.side + a) or not p.inside(a, b) and shore for a, b in ((q % p.side + 1, q // p.side), (q % p.side - 1, q // p.side), (q % p.side, q // p.side + 1), (q % p.side, q // p.side - 1)))]
            for what, shore in ((lambda q: p.w["house"][q], False), (lambda q: p.lake[q], False), (lambda q: False, True))]
    near = [x for x in near if x]
    for turn in range(18):
        x, z = p.spot(D.choice(near[turn % len(near)])); keys = D.choice(((2,), (2,), (4,), (2, 0), (2, 1), (4, 7), (3,), (6, 5))); run = D.random() < .5
        g.walker(0, X, x); g.walker(0, Z, z); g.walker(0, YAW, yaw(D.randrange(1024))); g.walker(0, V, 0); g.walker(0, TURN, 0); g.set("RUNS", run); g.hold(*keys); g.whole(); w.read()
        t = g.var("TICKN"); g.ticks(90); n = g.var("TICKN") - t; done += n
        for _ in range(n): bumps += w.tick((1 in keys or 7 in keys) - (0 in keys or 5 in keys), (2 in keys or 4 in keys) - (3 in keys or 6 in keys), run)
        got = [g.walker(0, k) for k in (X, Z, YAW, V, TURN)]
        if got != w.s or not p.free(*got[:2]): bad.append((turn, got, w.s))
    r.append((not bad and done > 1500, f"{done} ticks of walking as in Python, {bumps} of them against something {bad[:1] or ''}")); r.append((bumps > 100, "never in a house, a lake or the sea")); return r


def t_walk1(): return walk("human-beta-globin", 1)
def t_walk2(): return walk("lakes", 2)


def t_legs():
    """the feet go as far as the animal, and the camera follows it round"""
    g = World("world human-beta-globin human-insulin cat-agouti"); r = []; base = g.at["AN_ANIMALS"] + 744
    s0, g0 = C.s64(g.em.rd(base, 8)), g.var("FRAMES"); g.hold(2); g.ticks(60); s1 = C.s64(g.em.rd(base, 8)); r.append((s1 > s0 + 300, "ahead: its legs go"))
    g.hold(3); g.ticks(60); s2 = C.s64(g.em.rd(base, 8)); g.ticks(40); r.append((C.s64(g.em.rd(base, 8)) < s2 and g.walker(0, V) < 0, "back: they go the other way, and slower"))
    g.hold(1); g.ticks(100); g.hold(); g.ticks(120); a, b = g.walker(0, YAW), g.var("CAMYAW"); r.append((abs((a - b + 0x2000000 & 0x3FFFFFF) - 0x2000000) < ONE * 2 and g.walker(0, V) == 0, "it stands still, and the camera is behind it"))
    d = g.var("DIST"); g.key("+"); r.append((g.var("DIST") < d, "+: nearer")); g.key("-"); g.key("-"); r.append((g.var("DIST") > d, "-: farther"))
    g.key("m"); r.append((g.var("MAPON") == 0, "M: no map")); g.set("SY_HOLD", -1); g.frames(2)
    h, off = g.var("SY_HOURV"), g.var("SY_OFF"); g.key("n")       # (the hour is the clock's again for this one,
    # and it goes on while the key is on its way: 20:59 can have become 0:00)
    r.append((g.var("SY_OFF") - off == 3 * 3600 and (g.var("SY_HOURV") - h) % 24 in (3, 4), f"N: three hours on, {h} becomes {g.var('SY_HOURV')}")); g.quit()
    return r + [("pictures in" in g.said(), "Q ends it")]


def t_other():
    """the other animal wanders, comes, looks, and loses interest"""
    g = World("world human-beta-globin human-insulin cat-agouti cat-agouti"); p = Place("human-insulin"); r = []; seen = set(); bad = 0
    home = g.walker(1, X), g.walker(1, Z); r.append((any(p.good(q) and math.dist(p.spot(q), home) < ONE for q in range(p.n)), "it begins at a good place"))
    def far(): return math.hypot(g.walker(0, X) - g.walker(1, X), g.walker(0, Z) - g.walker(1, Z)) / ONE
    g.walker(1, WAIT, 10 ** 6); went = 0
    for _ in range(14):
        a = g.walker(1, X), g.walker(1, Z); g.ticks(100); b = g.walker(1, X), g.walker(1, Z); went += math.dist(a, b) / ONE; bad += not p.free(*b); seen.add((g.walker(1, GX), g.walker(1, GZ)))
    r.append((not bad and went > 5 and len(seen) > 1, f"it wanders: {went:.1f} places in 14 seconds, towards {len(seen)} goals, never where one cannot stand"))
    r.append((all(p.good(q) for s in seen for q in range(p.n) if p.spot(q) == s), "all its goals are good places"))
    g.walker(1, WAIT, 0); q = next(q for q in range(p.n) if p.good(q) and 1.5 < math.hypot(*(a - g.walker(0, k) for a, k in zip(p.spot(q), (X, Z)))) / ONE < 3.5)
    x, z = p.spot(q); g.walker(1, X, x); g.walker(1, Z, z); g.ticks(5); r.append((g.walker(1, MOOD) == 1, "near you it gets curious")); close = 9
    for _ in range(60):
        g.ticks(25); close = min(close, far())
        if g.walker(1, MOOD) == 2: break
    g.ticks(150); a = math.atan2(g.walker(0, X) - g.walker(1, X), g.walker(0, Z) - g.walker(1, Z)) * 512 / math.pi; off = abs((g.walker(1, YAW) / ONE - a + 512) % 1024 - 512)
    r.append((g.walker(1, MOOD) == 2 and .5 < far() < 2.7 and off < 40, f"it stands {far():.1f} from you and looks at you ({off:.0f} of 1024 off)")); r.append((close > .5, "it does not walk into you"))
    g.walker(1, WAIT, 3); g.ticks(10); r.append((g.walker(1, MOOD) == 0 and g.walker(1, WAIT) > 1000, "then it goes its own way")); return r


# ---------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------
def look(g):
    """the picture in memory, whole, and its depths: the second one from now on, as the first may be half done"""
    for _ in range(2): g.set("BARAT", -5); g.wait(lambda: g.var("BARAT") != -5, chunk=500)
    n = g.var("G3_W") * g.var("G3_H"); return [memoryview(bytes(g.em.mem[p:p + 4 * n])).cast("I").tolist() for p in (g.var("G3_VIEW"), g.var("G3_ZB"))]


def t_pictures():
    """a plant far away is a picture of itself: it covers what the real one covers"""
    g = World("world human-insulin human-beta-globin single", views=8, size=(96, 72)); g.em.blind = {g.at["ANIMAL"]: 1, g.at["IS_SEA"]: 0, g.at["BAR"]: 0}; p = Place("human-beta-globin", "single"); r = []; g.set("MAPON", 0); worst = 1; hues = []
    for q in range(p.n): g.em.wr(VEG["VEGK"] + 8 * q, 8, 0)
    tries = 0
    for q in random.Random(3).sample(sorted(p.veg), len(p.veg)):
        k, x, z, size, side = p.veg[q]; me = next((s for s in (p.spot(q - 2 * p.side), p.spot(q - p.side)) if q >= 3 * p.side and p.free(*s)), None)
        if not me or p.ground(x, z) < p.ground(*me) - 9000: continue
        g.walker(0, X, me[0]); g.walker(0, Z, me[1]); g.walker(0, YAW, 0); g.walker(0, V, 0); g.set("CAMYAW", 0); g.set("REACHC", 5)
        got = []
        for near, kind in ((0, 0), (9 * ONE, k), (0, k)):
            g.set("NEARBY", near); g.em.wr(VEG["VEGK"] + 8 * q, 8, kind); got.append(look(g)); n = g.var("FULLN"), g.var("PICN")
            if kind: good = n == ((1, 0) if near else (0, 1))
        g.em.wr(VEG["VEGK"] + 8 * q, 8, 0); empty, full, pic = ([c & 0xFFFFFF for c in a] for a, _ in got); W = g.var("G3_W")
        a, b = ({i for i, (u, v) in enumerate(zip(empty, s)) if u != v} for s in (full, pic))
        if len(a) < 60: continue
        grown = {i + d for i in a for d in (0, 1, -1, W, -W, W + 1, W - 1, 1 - W, -1 - W)}; back = {i + d for i in b for d in (0, 1, -1, W, -W, W + 1, W - 1, 1 - W, -1 - W)}
        fit = min(len(b & grown) / max(1, len(b)), len(a & back) / len(a)); worst = min(worst, fit); tries += 1
        mean = [[sum(s[i] >> h & 255 for i in m) / max(1, len(m)) for h in (16, 8, 0)] for s, m in ((full, a), (pic, b))]; hues.append(max(abs(u - v) for u, v in zip(*mean)))
        if not good: r.append((False, f"drawn {n}"))
        if tries == 3: break
    r.append((tries == 3 and worst > .8, f"{tries} plants, in full and as pictures: at least {worst:.0%} of the dots within one of each other")); r.append((bool(hues) and max(hues) < 30, f"and the same colours, to {max(hues or [999]):.0f} of 255"))
    spans = g.em.mem[0x5E4000:0x5E4000 + 256]; pic = memoryview(bytes(g.em.mem[0x6A0000:0x6A0000 + 49152])).cast("I"); ok = True
    for y in range(128):
        on = [x for x in range(96) if pic[96 * y + x]]; ok = ok and (list(spans[2 * y:2 * y + 2]) == ([on[0], on[-1] + 1] if on else [0, 0]))
        ok = ok and not (on and (on[0] < 1 or on[-1] > 94))
    r.append((ok, "where each row of a picture begins and ends, and none is cut off")); return r


# ---------------------------------------------------------------------
# the menus
# ---------------------------------------------------------------------
def box(slot): return (190 + 60, 92 + 60 * slot + 10) if slot < 4 else (190 + 215 * (slot - 4) + 40, 92 + 244 + 10)
def row(slot, k): top = 92 + 60 * slot; return 190 + 60, (top + 28 if slot < 2 else top - 200) + 18 * k + 8


T_GAME = int(re.search(r"\.const RP_TGAME\s+(\d+)",
                            open(os.path.join(APPS, "rpginfo.inc")).read())[1])


def t_menu():
    """by keyboard and by mouse"""
    g = World("world"); g.frames(3); r = []; S, L = "/dna/small/", "/dna/large/"
    r.append((g.files() == [S + "human-beta-globin.fa", "", L + "ebola-virus.fa", ""], "it begins with the ones it knows, if they are on the disk"))
    g.key("\n"); r.append((g.var("MODE") == 0 and "needs a creature" in g.text("ERR"), "Start with something missing: " + g.text("ERR")))
    g.key(UP); g.key(UP); g.key("\n"); r.append((g.var("SLOT") == 3 and g.var("OPENED") == 1 and g.var("FOLDER") == 0 and g.var("NDIRS") == 2, "up, up, Enter: the garden's list, with the two folders"))
    dirs = [g.text("DIRS", 32 * k) for k in range(2)]; r.append((sorted(dirs) == ["large", "small"], f"they are {dirs}"))
    for _ in range(dirs.index("small")): g.key(DOWN)
    g.key("\n"); names = [bytes(g.em.mem[0x5E0000 + 64 * i:0x5E0000 + 64 * i + 40]).split(b"\0")[0].decode() for i in range(g.var("NLIST"))]
    small = [n + ".fa" for n in (*FILES["small"], *MADE)]; r.append((sorted(names) == sorted(small), f"Enter: the {len(names)} .fa files of small, and not its README"))
    g.key("c"); r.append((names[g.var("AT")] == "cat-agouti.fa", "c: the one with a c")); g.key("\n"); r.append((g.files()[3] == S + "cat-agouti.fa" and not g.var("OPENED"), "Enter takes it, and the list closes"))
    g.click(*box(0)); r.append((g.var("OPENED") == 1 and g.var("SLOT") == 0 and names[g.var("AT")] == "human-beta-globin.fa", "a click on the creature: its folder, at the chosen file"))
    k = names.index("human-insulin.fa") + 1 - g.var("TOPROW"); g.click(*row(0, k)); r.append((g.files()[0] == S + "human-insulin.fa" and not g.var("OPENED"), "a click on another one takes it"))
    g.click(*box(0)); g.click(*box(0)); r.append((not g.var("OPENED") and g.var("SLOT") == 0, "two clicks: open, and closed"))
    g.click(*box(0)); g.set("TOPROW", 0); g.click(*row(0, 0)); r.append((g.var("FOLDER") == 0 and g.var("OPENED") == 1, "back to the folders")); g.key("\x1b", 80); r.append((not g.var("OPENED"), "Esc closes it"))
    g.click(*box(2)); g.key(LEFT); g.click(*row(2, dirs.index("small"))); g.set("TOPROW", 0); g.click(*row(2, names.index("human-beta-globin.fa") + 1)); r.append((g.files()[2] == S + "human-beta-globin.fa", "the landscape from small, in a list that opens upwards"))
    g.click(*box(1)); g.click(*row(1, 1 + dirs.index("small"))); g.set("TOPROW", 0); g.click(*row(1, 1 + names.index("viroid-pstvd.fa"))); r.append((g.files()[1] == S + "viroid-pstvd.fa", "somebody to meet"))
    g.start(); g.wait(lambda: "or more" in g.text("ERR"), chunk=20000); r.append(("viroid-pstvd.fa has no gene" in g.text("ERR") and not g.var("MODE"), g.text("ERR")))
    g.frames(2); g.click(*box(1)); g.key(LEFT, 3); g.click(*row(1, 0)); r.append((g.files()[1] == "" and not g.var("OPENED"), "or nobody"))
    g.key("\x1b[B"); want = g.files(); g.start(); g.begun(); r.append((g.var("MODE") == 1 and g.var("IS_SIDE") == 32 and g.var("NPL") == min(5, len(GT.genes(dna("cat-agouti")[1]))), "Start: there it is"))
    g.set("INFOON", 1)                                                        # the info screen, as
    g.wait(lambda: g.var("RP_OPEN") == 1, chunk=400)                          # Tab opens it (rpgtest
    g.wait(lambda: g.var("RP_FRESH") == 0, chunk=400)                         # has the keys to it)
    r.append((g.var("RP_OPEN") == 1, "the info screen opens over the island"))
    g.set("RP_TAB", T_GAME); g.set("RP_ROW", 4)                               # its Game tab, other DNA
    g.press(b"\r", lambda: g.var("MODE") == 0); g.frames(2)
    r.append((g.files() == want, "Tab, then Game and other DNA: the menus again, as they were")); g.quit(); return r + [(True, "Q ends it")]


def t_random():
    g = World("world"); g.frames(3); seen = set(); r = []; ok = True
    for _ in range(6):
        g.key("r"); f = g.files(); seen.add(tuple(f)); ok = ok and all(os.path.basename(x)[:-3] in (*FILES["small"], *MADE, *FILES["large"]) for x in f)
    r.append((ok and len(seen) > 3, f"R: {len(seen)} different places out of 6, all of files that are there")); r.append((g.var("SLOT") == 5, "and Start is still the next thing"))
    g.em.type(b"\x1b"); g.wait(lambda: not g.em.inp.buf); g.ended(); return r + [(True, "Esc ends it")]


def t_words():
    r = []
    for line, want in (("world human-insulin", "usage: world"), ("world human-insulin nosuch cat-agouti", "no such file: nosuch"), ("world human-insulin tiny cat-agouti", "too short: an island takes 60"),
                       ("world none human-insulin cat-agouti", "has no gene of 20"), ("world human-insulin human-insulin viroid-pstvd", "viroid-pstvd.fa has no gene of 20")):
        g = Run(rig.READY, WORLD, line); g.ended(); r.append((want in g.said(), f"{line}: {next((x for x in g.said().splitlines() if want in x), 'no such words')[:90]}"))
    return r


def t_text():
    raw, text = rig.E.boot(rig.E.disk_of(WORLD), [(0, b"world\n")])
    return [("this screen is text only" in rig.E.typed(text, "world"), "with no pixels it says so and ends")]


def t_asm(): return rig.builds(rig.READY, "world")


def boot():
    files = {}
    for d, names in FILES.items():
        for n in names:
            with open(os.path.join(rig.E.ROOT, "examples/dna", d, n + ".fa"), "rb") as f: files[f"dna/{d}/{n}.fa"] = f.read()
    for n, (title, seq) in MADE.items(): files[f"dna/small/{n}.fa"] = f"{title}\n{seq}\n".encode()
    files["dna/small/README.txt"] = b"not DNA\n"
    rig.READY = rig.ready([WORLD], files, sources=("world.aa", "fasta.inc", "dna.inc", "g3d.inc", "ui.inc", "play.inc", "isle.inc", "flora.inc", "fauna.inc", "rpg.inc", "skills.inc", "rpginfo.inc", "fight.inc", "items.inc", "school.inc", "cell.inc", "casino.inc", "quest.inc", "pets.inc", "sky.inc", "travel.inc", "cave.inc", "arena.inc"), video=(640, 480))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
