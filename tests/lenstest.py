#!/usr/bin/env python3
"""Tests lens (examples/apps/lens.aa), which looks at a DNA file in four ways.

    python3 tests/lenstest.py               (all of it, side by side)
    python3 tests/lenstest.py walk dots     (only those)

Python works out what each view should show straight from the sequence: the
fractal by really playing the chaos game with a point and four corners, the
dot plot by comparing strings, the glass by angle and distance.  Then it looks
at the pixels lens drew on the emulator.
"""
import itertools, math, multiprocessing, os, random, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, boot, labels, rgb  # noqa: E402

LENS = os.path.join(APPS, "lens.aa")
SW, SH = 320, 240
AH = SH - 40                                                # the drawing's rows; text below
CODE = dict(zip(("".join(c) for c in itertools.product("TCAG", repeat=3)),
                "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))
BLUE, PINK = 0x40B4FF, 0xFF50C8


def revcomp(s): return s[::-1].translate(str.maketrans("ACGT", "TGCA"))


def files():
    """made-up sequences: a gene of 91 codons between two short ends, and pieces of one sequence shuffled"""
    rnd = random.Random("lens")
    def dna(n): return "".join(rnd.choice("ACGT") for _ in range(n))
    sense = [c for c in CODE if CODE[c] != "*"]
    gene = ["ATG"] + [rnd.choice(sense) for _ in range(89)] + ["TAA"]
    a = dna(130)
    b = dna(20) + a[70:115] + dna(15) + revcomp(a[10:50]) + dna(9)      # one piece moved, one turned round
    long1 = dna(700)
    long2 = long1[300:500] + dna(60) + revcomp(long1[50:250]) + dna(40)
    return {"gene": "TTTAAC" * 4 + "".join(gene) + "TTGCAC" * 3, "a": a, "b": b,
            "long1": long1, "long2": long2, "tiny": "ACGTACGTAC"}, gene


FILES, GENE = files()


# ---------------------------------------------------------------------
# lens, running
# ---------------------------------------------------------------------
class Lens:
    def __init__(self, args, keys=""):
        self.em, self.at = READY, labels(LENS)[0]
        self.em.type(f"lens {args}\n".encode())
        self.wait(1)
        for n, k in enumerate(keys): self.key(k)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def wait(self, n): self.em.until(lambda: self.var("SHOWN") >= n)

    def key(self, k):
        n = self.var("SHOWN")
        self.em.type(k.encode()); self.wait(n + 1)

    def picture(self):
        f = memoryview(bytes(self.em.framebuffer()[2])).cast("I")
        return [[f[y * SW + x] & 0xFFFFFF for x in range(SW)] for y in range(AH)]


class Canvas:
    """what the drawing should be: a colour for each pixel"""
    def __init__(self): self.p = [[0x080412] * SW for _ in range(AH)]

    def box(self, x, y, w, h, c):
        for r in self.p[max(0, y):max(0, y + h)]:
            for i in range(max(0, x), min(SW, x + w)): r[i] = c

    def check(self, pix, near=0, skip=()):
        """the pixels that are not (nearly) this colour"""
        return [(x, y, hex(pix[y][x]), hex(self.p[y][x])) for y in range(AH) for x in range(SW)
                if any(abs(a - b) > near for a, b in zip(rgb(pix[y][x]), rgb(self.p[y][x])))
                and not any(l <= x < r and t <= y < b for l, t, r, b in skip)]


def between(stops, at):
    """the colour at 0..1 along these"""
    n = min(int(at * (len(stops) - 1)), len(stops) - 2); f = at * (len(stops) - 1) - n
    r, g, b = (round(p * (1 - f) + q * f) for p, q in zip(rgb(stops[n]), rgb(stops[n + 1])))
    return r << 16 | g << 8 | b


# ---------------------------------------------------------------------
# the four views
# ---------------------------------------------------------------------
def fractal(l, seq):
    k = l.var("KF"); n = 2 ** k
    corner = {"A": (0, 0), "C": (0, 1), "G": (1, 1), "T": (1, 0)}       # x, and up
    x, y, often = .5, .5, {}
    for i, b in enumerate(seq):
        x, y = (x + corner[b][0]) / 2, (y + corner[b][1]) / 2
        if i >= k - 1: often[int(x * n), int(y * n)] = often.get((int(x * n), int(y * n)), 0) + 1
    side = min(SW, AH - 40); ox, oy = (SW - side) // 2, (AH - side) // 2
    c = Canvas(); c.box(ox, oy, side, side, 0x120828)
    for (px, py), m in often.items():
        a, b = px * side // n, (n - 1 - py) * side // n
        heat = max(20, 255 * math.sqrt(m / max(often.values())))
        c.box(ox + a, oy + b, (px + 1) * side // n - a, (n - py) * side // n - b,
              between([0x2A1258, 0x7A28C8, 0xFF2BD6, 0xFFC030, 0xFFFFFF], heat / 256))
    names = [(ox - 24, 0, ox, AH), (ox + side, 0, ox + side + 24, AH)]
    bad = c.check(l.picture(), 9, names)
    return not bad, f"K {k}: {len(often)} of {n * n} places used, {len(bad)} pixels wrong {bad[:3] or ''}"


def t_fractal():
    l = Lens("gene.fa"); seq = FILES["gene"]; r = [fractal(l, seq)]
    k = l.var("KF"); l.key("-"); r.append((l.var("KF") == k - 1, "- makes K one less")); r.append(fractal(l, seq))
    l.key("+"); l.key("+"); r.append((l.var("KF") == k + 1, "+ one more")); r.append(fractal(l, seq))
    l.em.type(b"q"); n = l.em.said().count("catg> ")
    l.em.until(lambda: l.em.said().count("catg> ") > n)
    return r + [(True, "q goes back to the prompt")]


def t_walk():
    l = Lens("gene.fa", "2"); seq = FILES["gene"]
    way = {"A": -1j, "C": 1j, "G": 1, "T": -1}                          # down the screen is +
    path = list(itertools.accumulate((way[b] for b in seq), initial=0))
    xs, ys = [int(p.real) for p in path], [int(p.imag) for p in path]
    s = min((SW - 60) / (max(xs) - min(xs) + 1), (AH - 40) / (max(ys) - min(ys) + 1))
    s = min(20, int(s)) if s >= 1 else s
    wide = (max(1, int(s)) * 2 + 1) // 3
    ox, oy = int(SW - (max(xs) + min(xs)) * s) // 2, int(AH - (max(ys) + min(ys)) * s) // 2
    c = Canvas()
    at = [(ox + math.floor(x * s), oy + math.floor(y * s)) for x, y in zip(xs, ys)]
    hues = [0xFF3048, 0xFFB020, 0xB8F040, 0x20E070, 0x20C8F0, 0x5070FF, 0xC050F0]
    for i, ((x, y), (u, v)) in enumerate(zip(at, at[1:])):
        c.box(min(x, u), min(y, v), abs(x - u) + wide, abs(y - v) + wide, between(hues, i / len(seq)))
    for (x, y), col in ((at[0], 0x39FF14), (at[-1], 0xFFFFFF)): c.box(x + wide // 2 - 3, y + wide // 2 - 3, 6, 6, col)
    bad = c.check(l.picture(), 4)
    return [(s >= 1, f"{len(seq)} steps of {s} pixels"), (not bad, f"the path, its colours, start and end: {len(bad)} pixels wrong {bad[:3] or ''}")]


def dots(l, a, b):
    k = l.var("KD"); rc = revcomp(b)
    s = min((SW - 40) * 65536 // len(a), (AH - 20) * 65536 // len(b))
    ox, oy = (SW - (len(a) * s >> 16)) // 2, (AH - (len(b) * s >> 16)) // 2
    c = Canvas(); c.box(ox, oy, (len(a) * s >> 16) + 1, (len(b) * s >> 16) + 1, 0x140C28)
    size, count = (s >> 16) + 1, [0, 0]
    for j in range(len(b) - k + 1):
        for turned, (t, col) in enumerate(((b, BLUE), (rc, PINK))):
            for i in range(len(a) - k + 1):
                if a[i:i + k] != t[j:j + k]: continue
                count[turned] += 1
                for n in range(k if s >= 65536 else 1):
                    row = len(b) - 1 - (j + n) if turned else j + n
                    c.box(ox + ((i + n) * s >> 16), oy + (row * s >> 16), size, size, col)
    bad = c.check(l.picture())
    return not bad and min(count) > 0, f"K {k}: {count[0]} runs the same way round, {count[1]} on the other strand, {len(bad)} pixels wrong {bad[:3] or ''}"


def t_dots():
    l = Lens("a.fa b.fa", "3"); a, b = FILES["a"], FILES["b"]
    r = [dots(l, a, b)]; k = l.var("KD")
    l.key("+"); r.append((l.var("KD") == k + 1, "+ makes K one more")); r.append(dots(l, a, b))
    return r


def t_dots_long():
    return [dots(Lens("long1.fa long2.fa", "3"), FILES["long1"], FILES["long2"])]


def t_dots_self():
    return [dots(Lens("b.fa", "3"), FILES["b"], FILES["b"])]


def t_glass():
    l = Lens("gene.fa", "4"); pix = l.picture()
    rings = next(n for n in itertools.count(1) if 1 + 3 * n * (n - 1) >= len(GENE))
    rad = min(SW, AH) // 2 - 8
    kind = {a: c for c, s in ((0xFF3048, "DE"), (0x4A6CFF, "KRH"), (0x30D060, "STNQCY"), (0xFFB020, "AVLIMFW"),
                             (0xC050F0, "GP"), (0xFFFFFF, "*")) for a in s}
    bad, spots = [], [(0, 0, 0)]
    for r in range(1, rings):
        for p in range(6 * r):                                          # clockwise from the top; odd rings half a pane back
            turn = (p + .5 - .5 * (r % 2)) / (6 * r) * 2 * math.pi
            spots.append((r, math.sin(turn), -math.cos(turn)))
    for n, (r, dx, dy) in enumerate(spots):
        d = (r + .5) * rad / rings if r else rad / rings / 2
        got = rgb(pix[round(AH // 2 + d * dy)][round(SW // 2 + d * dx)] if r else pix[AH // 2 - round(d)][SW // 2])
        if n < len(GENE):
            shade = (184 + 24 * ("TCAG".index(GENE[n][2]))) / 256
            want = [v * shade for v in rgb(kind[CODE[GENE[n]]])]
        else: want = rgb(0x1A1638)
        if any(abs(g - w) > 12 for g, w in zip(got, want)): bad.append((n, got, [round(w) for w in want]))
    leads = 0
    for r in range(1, rings):                                           # dark between the rings
        d = r * rad / rings
        leads += any(max(rgb(pix[AH // 2 - round(d) + e][SW // 2])) < 16 for e in (-1, 0, 1))
    out = all(pix[y][x] == 0x080412 for y in range(AH) for x in range(SW) if math.hypot(x - SW // 2, y - AH // 2) > rad + 1.5)
    return [(l.var("GENEN") == len(GENE), f"the longest gene: {l.var('GENEN')} codons with its stop"),
            (not bad, f"{len(spots)} panes in {rings} rings, each in its amino acid's colour: {len(bad)} wrong {bad[:3] or ''}"),
            (leads == rings - 1, "lead between the rings"), (out, "nothing outside the window")]


def t_words():
    em = READY
    em.type(b"lens\nlens tiny.fa\nlens a.fa tiny.fa\n")
    em.until(lambda: em.said().count("20 bases at least") == 2)
    return [("usage: lens FILE" in em.said(), "without a file it says how it is used"), (True, "a sequence too short, as the first or the second file: it says so")]


def t_text():
    raw, text = E.boot(E.disk_of(LENS, "examples/dna/small/viroid-pstvd.fa"), [(0, b"lens viroid-pstvd.fa\n")])
    return [("this screen is text only" in E.typed(text, "lens viroid-pstvd.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds lens, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm lens.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 3_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "lens"))
    return [(mine == theirs, f"asm lens.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n, s in FILES.items(): fs.add(fs.root, n + ".fa", C.FS_FILE, f">{n}\n{s}\n".encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("lens.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([LENS], (SW, SH), add=add)


TESTS = {"fractal": t_fractal, "walk": t_walk, "dots": t_dots, "dots-long": t_dots_long, "dots-self": t_dots_self,
         "glass": t_glass, "words": t_words, "text": t_text, "asm": t_asm}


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
