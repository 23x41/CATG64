#!/usr/bin/env python3
"""Tests garden (examples/apps/garden.aa), where every gene grows a plant.

    python3 tests/gardentest.py              (all of it, side by side)
    python3 tests/gardentest.py globin asm   (only those)

The growing rules are written here a second time, in floating point, and
every part of every plant is compared with what the program made: its kind,
place, directions, thickness and shade.  Mutations are read off the screen's
message, done to a copy of the gene here, and the regrown plant compared.
"""
import itertools, math, multiprocessing, os, random, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, LENS, basis, boot, dot, labels, rgb, sub  # noqa: E402

GARDEN = os.path.join(APPS, "garden.aa")
W, H = 80, 60
ONE = 65536
CODE = dict(zip(("".join(c) for c in itertools.product("TCAG", repeat=3)),
                "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))
COD = 300                                                   # codons that draw
LEN = dict(A=.6, V=.8, L=1, I=1, M=1, F=1.2, W=1.4)


# ---------------------------------------------------------------------
# the rules, again
# ---------------------------------------------------------------------
def rot(a, b, t):
    c, s = math.cos(t * math.pi / 512), math.sin(t * math.pi / 512)
    return [x * c + y * s for x, y in zip(a, b)], [y * c - x * s for x, y in zip(a, b)]


def norm(a): n = math.sqrt(sum(x * x for x in a)); return [x / n for x in a]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def protein(seq):
    """the codons that draw"""
    p = []
    for i in range(0, len(seq) - 2, 3):
        p.append(seq[i:i + 3])
        if CODE[p[-1]] == "*" or len(p) == COD: break
    return p


def build(seq):
    """-> [(kind, codon, place, a, b, thickness or shade, branches from the stem)]"""
    cod = protein(seq); n = left = len(cod); out, stack, depth = [], [], 0
    pos, f, l, u = [0, 0, 0], [0, 1, 0], [-1, 0, 0], [0, 0, 1]          # the tip, the way it grows, and to its side
    def leaf(i, size, shade):
        out.append(("leaf", i, pos, [size * (a * .8 + b * .6) for a, b in zip(l, f)], [x * size * .36 for x in u], shade, depth))
    for i, c in enumerate(cod):
        a, shade = CODE[c], "TCAG".index(c[2])
        if a in LEN:
            d = LEN[a] * (1 if depth else .6); q = [p + d * x for p, x in zip(pos, f)]
            out.append(("rod", i, pos, q, None, .035 + .022 * math.sqrt(left), depth)); pos = q
            f = norm([f[0], f[1] + (.10 if depth else .25), f[2]]); l = norm(cross(u, f)); u = cross(f, l)
        elif a in "DEKRHG":
            l, u = rot(l, u, 391)                                       # 137.5 degrees
            if a in "KRH": leaf(i, {"K": 1.7, "R": 2, "H": 1.3}[a], shade)
            elif a == "G":
                at = [p + .5 * x + .35 * y for p, x, y in zip(pos, l, f)]
                out.append(("rod", i, pos, at, None, .03, 4))
                out.append(("flower", i, at, [.75 * x for x in u], [.75 * x for x in norm([y - x for x, y in zip(l, f)])], shade, depth))
            elif depth < 4 and left > 3:
                stack.append((pos, f, l, u, left, depth)); left = left // 3 + 3; depth += 1
                f, l = rot(f, l, 150 if a == "D" else 110)
            else: leaf(i, 1.5, shade)
        elif a in "ST": f, l = rot(f, l, 40 if a == "S" else -40)
        elif a in "NQ": f, u = rot(f, u, 40 if a == "N" else -40)
        elif a in "CY": l, u = rot(l, u, 128 if a == "C" else -128)
        elif a == "*": out.append(("flower", i, pos, [1.6 * x for x in l], [1.6 * x for x in u], shade, depth))
        left -= 1
        if stack and (left <= 0 or a == "P"):
            if a != "P": leaf(i, 1.2, shade)
            pos, f, l, u, left, depth = stack.pop(); left = min(left - 1, n - i - 1)
    return out


def genes(seq):
    """every reading frame from ATG to a stop (or the end), longest first -> [(amino acids, sign, first base, bases from there)]"""
    r = []
    for sign, s in ((1, seq), (-1, seq[::-1].translate(str.maketrans("ACGT", "TGCA")))):
        for f in range(3):
            start = None
            for i in range(f, len(s) - 2, 3):
                if s[i:i + 3] == "ATG" and start is None: start = i
                if CODE[s[i:i + 3]] == "*":
                    if start is not None: r.append(((i - start) // 3, sign, start, s[start:start + 1200]))
                    start = None
            if start is not None: r.append(((len(s) - start) // 3, sign, start, s[start:start + 1200]))
    return sorted((g for g in r if g[0] >= 20), key=lambda g: -g[0])


# ---------------------------------------------------------------------
# garden, running
# ---------------------------------------------------------------------
def dna(name):
    if name in MADE: return MADE[name]
    with open(os.path.join(E.ROOT, "examples", "dna", "small", name + ".fa")) as f:
        return "".join(ln.strip() for ln in f if ln[0] != ">").upper()


rnd = random.Random("garden")
MADE = {"edge": "ATG" + "TATTGGCAAGGTAAA" * 6 + "TAA" + "GCAGATCTTAAACGT" * 5,      # codons one step from a stop, and more after it
        "none": "ACGT" * 30}


class Garden:
    def __init__(self, name, more=""):
        self.em, self.at = READY, labels(GARDEN)[0]
        self.genes = genes(dna(name))[:5]
        self.em.type(f"garden {name}.fa{more}\n".encode())
        self.em.until(lambda: self.var("LAST"))
        for n, v in (("G3_MW", W), ("G3_MH", H), ("G3_SW", 0)): self.em.wr(self.at[n], 8, v)     # a small picture: the emulator is slow

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def info(self, k, at): return C.s64(self.em.rd(self.at["PLANTS"] + 128 * k + at, 8))

    def frame(self):
        """a whole picture from now on, and stop right after it"""
        f = self.var("FRAMES"); self.em.until(lambda: self.var("FRAMES") > f, chunk=5000)
        self.em.wr(self.at["G3_NEW"], 8, 1); self.em.until(lambda: not self.var("G3_NEW"), chunk=1000)

    def key(self, k):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf); self.frame()

    def change(self, k):
        """M, D or U, until the plant is built again"""
        self.em.wr(self.at["BARAT"], 8, 99); self.em.type(k.encode()); self.em.until(lambda: self.var("BARAT") == -1, chunk=5000)

    def message(self):
        b = bytes(self.em.mem[self.at["MSG"]:self.at["MSG"] + 200]); return b[:b.index(0)].decode()

    def parts(self, k):
        r = []
        for n in range(self.info(k, 24)):
            q = [C.s64(self.em.rd(0x600000 + (k << 17) + 128 * n + 8 * i, 8)) for i in range(13)]
            v = [[x / ONE for x in q[i:i + 3]] for i in (2, 5, 8)]
            r.append((("rod", "leaf", "flower")[q[0]], q[1], *v, q[11] / ONE if not q[0] else q[11], q[12]))
        return r

    def compare(self, k, seq):
        """-> what is different between plant k and the one these bases grow"""
        want, got, bad = build(seq), self.parts(k), []
        if len(want) != len(got): return [f"{len(got)} parts, not {len(want)}"]
        for n, (w, g) in enumerate(zip(want, got)):
            far = max(abs(a - b) for p, q in zip(w[2:5], g[2:5]) if p for a, b in zip(p, q))
            if (w[0], w[1], w[6]) != (g[0], g[1], g[6]) or far > .02 or abs(w[5] - g[5]) > .002: bad.append((n, w, g))
        return bad[:1]


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def plants(name):
    g = Garden(name); r = []
    r.append((g.var("NPL") == len(g.genes), f"{name}: {len(g.genes)} plants"))
    for k, (aa, sign, first, seq) in enumerate(g.genes):
        bad = g.compare(k, seq)
        r.append((not bad and (g.info(k, 48), g.info(k, 56)) == (aa, sign),
                  f"plant {k + 1}: {aa} amino acids, {len(build(seq))} parts {bad or ''}"))
    return r


def t_picture():
    """the middle of each flower is where the camera should see it"""
    g = Garden("human-beta-globin")
    g.key(" ")
    for n, v in (("G3_MW", 2 * W), ("G3_MH", 2 * H), ("G3_SW", 0)): g.em.wr(g.at[n], 8, v)
    g.em.wr(g.at["CLOCK"], 8, 100); g.em.wr(g.at["PLANTS"] + 40, 8, 1000 * ONE)
    young = g.info(1, 40)
    g.frame(); g.frame()
    w, h, size = g.var("G3_W"), g.var("G3_H"), g.info(0, 32) / ONE
    far, a = g.var("FAR") / ONE, C.s64(g.var("ANG"))
    cam = basis(-a, -12, 0); eye = (far * math.sin(a * math.pi / 512), 2, -far * math.cos(a * math.pi / 512))
    seen = hidden = 0; wrong = []
    for p in g.parts(0):
        if p[0] != "flower": continue
        x, y, z = (dot(c, sub([v * size for v in p[2]], eye)) for c in cam)
        px, py = int(w / 2 + x / z * w * LENS / 256), int(h / 2 - y / z * w * LENS / 256)
        if not (0 < px < w - 1 and 0 < py < h - 1): continue
        near = [g.em.rd(g.var("G3_ZB") + 4 * ((py + j) * w + px + i), 4) for i in (0, -1, 1) for j in (0, -1, 1)]
        near = [2 ** 29 / d if d else 99 for d in near]     # its middle is a dot or two wide
        d = min(near, key=lambda d: abs(d - z))
        if d < z - .3: hidden += 1                          # something in front
        elif d > z + .12: wrong.append((px, py, z, d))
        else: seen += 1
    return [(not wrong and seen >= 6, f"{seen} flowers where they should be, {hidden} behind something, {len(wrong)} missing {wrong[:2] or ''}"),
            (0 < g.info(1, 40) > young, "the other plants go on growing")]


def rand(state, n):
    """FA_RAND: xorshift64*"""
    m = 2 ** 64 - 1
    state ^= state >> 12; state ^= state << 25 & m; state ^= state >> 27
    return state, ((state * 0x2545F4914F6CDD1D & m) >> 32) * n >> 32


def kind_of(old, new):
    a, b = CODE[old], CODE[new]
    return "same" if a == b else "cut" if b == "*" else "on" if a == "*" else "other"


def mutations(seq, state, count):
    """what pressing M this often does from these random numbers on -> [(base, old codon, new codon, the gene then)]"""
    r = []
    for _ in range(count):
        state, at = rand(state, max(1, 3 * len(protein(seq)) - 3)); at += 3
        state, by = rand(state, 3)
        new = seq[:at] + "TCAG"[("TCAG".index(seq[at]) + 1 + by) % 4] + seq[at + 1:]
        c = at // 3 * 3; r.append((at, seq[c:c + 3], new[c:c + 3], new)); seq = new
    return r


def t_mutate():
    g = Garden("edge"); r = []; seq = g.genes[0][3]
    for n in ("G3_MW", "G3_MH"): g.em.wr(g.at[n], 8, 16)
    g.em.wr(g.at["G3_SW"], 8, 0)
    seed = next(n for n in itertools.count(1) if len({kind_of(o, w) for _, o, w, _ in mutations(seq, n, 5)}) == 4)
    g.em.wr(g.at["FA_STATE"], 8, seed)                      # five mutations of all four kinds
    say = {"same": "the same amino acid: only a shade changes", "cut": "a stop: the plant is cut short",
           "on": "and the stop is gone: it grows on", "other": "another amino acid"}
    def name(c): return f"{c} ({CODE[c].replace('*', 'stop')})"
    for at, old, new, now in mutations(seq, seed, 5):
        g.change("m"); m = g.message()
        good = m == f"base {at + 1}: codon {at // 3 + 1} {name(old)} becomes {name(new)}, {'still a stop' if CODE[old] == CODE[new] == '*' else say[kind_of(old, new)]}"
        bad = g.compare(0, now); r.append((good and not bad, f"{m} {bad or ''}"))
    g.change("u")
    r.append((not g.compare(0, seq), "U: the gene and the plant as they were"))
    for n in range(2):
        g.change("d"); m = g.message()
        t = re.match(r"base (\d+) \((.)\) is gone: every codon from number (\d+) on", m); at = int(t[1]) - 1
        good = seq[at] == t[2] and int(t[3]) == at // 3 + 1
        seq = seq[:at] + seq[at + 1:]
        bad = g.compare(0, seq); r.append((good and not bad, f"{m}: now {len(protein(seq))} codons {bad or ''}"))
    return r


def t_words():
    em = READY
    em.type(b"garden\ngarden none.fa\n"); em.until(lambda: "no gene of 20" in em.said())
    r = [("usage: garden FILE" in em.said(), "without a file it says how it is used"), (True, "no gene: it says so")]
    g = Garden("edge"); em.type(b"q"); em.until(lambda: "pictures in" in em.said())
    return r + [(True, "q ends it")]


def t_saver():
    """`garden FILE saver`, as lib/saver.aa runs it"""
    g = Garden("human-beta-globin", " saver"); g.em.wr(g.at["TOUR"], 8, 1000); g.em.until(lambda: g.var("SEL") == 1)
    return [(g.var("SAVER") == 1, "as a screensaver it goes on to the next plant by itself")]


def t_text():
    raw, text = E.boot(E.disk_of(GARDEN, "examples/dna/small/human-insulin.fa"), [(0, b"garden human-insulin.fa\n")])
    return [("this screen is text only" in E.typed(text, "garden human-insulin.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds garden, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm garden.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 3_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "garden"))
    return [(mine == theirs, f"asm garden.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n in ("human-beta-globin", "phage-phix174", *MADE): fs.add(fs.root, n + ".fa", C.FS_FILE, f">{n}\n{dna(n)}\n".encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("garden.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([GARDEN], (320, 240), add=add)


TESTS = {"globin": lambda: plants("human-beta-globin"), "phix174": lambda: plants("phage-phix174"), "picture": t_picture,
         "mutate": t_mutate, "words": t_words, "saver": t_saver, "text": t_text, "asm": t_asm}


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
