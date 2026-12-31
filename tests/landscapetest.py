#!/usr/bin/env python3
"""Tests landscape (examples/apps/landscape.aa), a genome as an island.

    python3 tests/landscapetest.py               (all of it, side by side)
    python3 tests/landscapetest.py globin asm    (only those)

The rules are written here a second time: the folding, the heights, the flood
that decides where water runs, the rivers, the genes and the houses.  Every
place of three islands is compared with what the program made.  Then roofs
are looked for in the picture where the camera should see them, and the
autopilot flies.
"""
import heapq, itertools, math, multiprocessing, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, LENS, basis, boot, dot, labels, sub  # noqa: E402

PROGRAM = os.path.join(APPS, "landscape.aa")
ONE = 65536
CODE = dict(zip(("".join(c) for c in itertools.product("TCAG", repeat=3)),
                "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))
SIZE = dict(A=2, C=4, D=5, E=6, F=8, G=1, H=7, I=6, K=7, L=6, M=7, N=5, P=4, Q=6, R=9, S=3, T=4, V=5, W=11, Y=9)
COLOUR = {**dict.fromkeys("AVLIMFW", 0xE8B04C), **dict.fromkeys("DE", 0xE05050), **dict.fromkeys("KRH", 0x4878E8),
          **dict.fromkeys("STNQ", 0x58C088), **dict.fromkeys("CGPY", 0xD8D8E0), "*": 0x404048}
FILES = {"globin": ("small", "human-beta-globin"), "phix174": ("small", "phage-phix174"), "mammoth": ("large", "mammoth-mitochondrion")}
ARRAYS = dict(height=0x500000, level=0x508000, flow=0x510000, drain=0x518000, owner=0x520000, house=0x528000, paint=0x530000, place=0x548000)


# ---------------------------------------------------------------------
# the rules, again
# ---------------------------------------------------------------------
def hilbert(n):
    """the places of an n x n square in the order of the curve, by putting four smaller ones together"""
    if n == 1: return [(0, 0)]
    h = n // 2; q = hilbert(h)
    return ([(y, x) for x, y in q] + [(x, y + h) for x, y in q] + [(x + h, y + h) for x, y in q]
            + [(n - 1 - y, h - 1 - x) for x, y in q])


def island(title, seq):
    size = len(seq); side = 32 if size < 4096 else 64; n = side * side
    code = dict(CODE, TGA="W") if "mitochondrion" in title else CODE
    curve = [y * side + x for x, y in hilbert(side)]
    first = [c * size // n for c in range(n + 1)]; mid = [(a + b) // 2 for a, b in zip(first, first[1:])]
    around = max(20, 2 * size // n); high, flow = [0] * n, [0] * n
    for c, p in enumerate(curve):
        s = seq[max(0, mid[c] - around):mid[c] + around]
        high[p] = (s.count("G") + s.count("C")) * 4096 // len(s)
        flow[p] = sum(code[seq[i:i + 3]] == "*" for i in range(first[c], min(first[c + 1], size - 2)))
    stops = sum(flow)
    for _ in range(3):
        for across in (True, False):
            row = (lambda x, z: high[z * side + x]) if across else (lambda x, z: high[x * side + z])
            new = [[(row(max(0, x - 1), z) + 2 * row(x, z) + row(min(side - 1, x + 1), z)) // 4 for x in range(side)] for z in range(side)]
            high = [new[z][x] if across else new[x][z] for z in range(side) for x in range(side)]
    low, top = min(high), max(high); high = [(h - low) * 1023 // max(1, top - low) for h in high]
    # the sea comes in, always over the lowest place next to it; of equal ones, over the one it reached first
    level, drain, heap, order, count = {}, {}, [], [], itertools.count()
    def reach(p, frm, lv): level[p] = max(lv, high[p]); drain[p] = frm; heapq.heappush(heap, (level[p], next(count), p))
    for p in range(n):
        if p % side in (0, side - 1) or p // side in (0, side - 1): reach(p, -1, 0)
    while heap:
        lv, _, p = heapq.heappop(heap); order.append(p); x, z = p % side, p // side
        for a, b in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
            if 0 <= a < side and 0 <= b < side and b * side + a not in level: reach(b * side + a, p, lv)
    for p in reversed(order):
        if drain[p] >= 0: flow[drain[p]] += flow[p]
    river = max(2, stops // 48)
    wet = [flow[p] >= river or level[p] - high[p] >= 80 for p in range(n)]
    owner, house, paint, genes = [0] * n, [0] * n, [0] * n, []
    for aa, sign, a, b in orfs(seq, code):
        cells = range(a * n // size, (b - 1) * n // size + 1); k = len(cells)
        if len(genes) == 99 or 2 * sum(owner[curve[c]] > 0 for c in cells) > k: continue
        genes.append((aa, sign, a, b, cells[0], cells[-1])); half = min(60, k // 8); middle = cells[0] + k // 2
        for c in cells:
            p = curve[c]
            if owner[p]: continue
            owner[p] = len(genes); far = abs(c - middle)
            if far > half or wet[p]: continue
            at = min(max(mid[c], a), b - 1)
            if sign > 0: codon = seq[a + (at - a) // 3 * 3:][:3]
            else: e = b - (b - 1 - at) // 3 * 3; codon = other(seq[max(0, e - 3):e])
            amino = code[codon]; paint[p] = COLOUR[amino]
            house[p] = ((20000 + 9000 * SIZE.get(amino, 0)) * (256 - far * 160 // (half + 1)) >> 8) * (1 if far else 2)
    return dict(side=side, stops=stops, river=river, genes=genes, height=high, level=[level[p] for p in range(n)], flow=flow,
                drain=[drain[p] + 1 for p in range(n)], owner=owner, house=house, paint=paint, place=curve)


def other(s): return s[::-1].translate(str.maketrans("ACGT", "TGCA"))


def orfs(seq, code):
    """every reading frame of 50 or more from ATG to a stop (or the end), longest first -> [(amino acids, strand, from, to)]"""
    r = []; size = len(seq)
    for sign, s in ((1, seq), (-1, other(seq))):
        def add(aa, a, b):
            if aa >= 50: r.append((aa, sign, a, b) if sign > 0 else (aa, sign, size - b, size - a))
        for f in range(3):
            start = None
            for i in range(f, size - 2, 3):
                if s[i:i + 3] == "ATG" and start is None: start = i
                if code[s[i:i + 3]] == "*":
                    if start is not None: add((i - start) // 3, start, i + 3)
                    start = None
            if start is not None: k = (size - start) // 3; add(k, start, start + 3 * k)
    return sorted(r, key=lambda g: -g[0])


# ---------------------------------------------------------------------
# landscape, running
# ---------------------------------------------------------------------
def dna(name):
    with open(os.path.join(E.ROOT, "examples", "dna", *FILES[name]) + ".fa") as f: title, *rest = f.read().split("\n")
    return title, "".join(ln.strip() for ln in rest if ln[:1] != ">").upper()


class Land:
    def __init__(self, name, w=48, h=36, reach=4):
        self.em, self.at = READY, labels(PROGRAM)[0]
        self.em.type(f"landscape {name}.fa\n".encode())
        self.em.until(lambda: self.var("G3_CP"), 4_000_000_000)     # the island is there; the camera is not at its start yet
        self.size(w, h, reach); self.set("MAPON", 0)
        self.frames(1); self.drawn()                                # now it is, and nothing is half done: what a test sets stays

    def size(self, w, h, reach):
        for n, v in (("REACHC", reach), ("G3_MW", w), ("G3_MH", h), ("G3_SW", 0)): self.set(n, v)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def set(self, n, v): self.em.wr(self.at[n], 8, v)
    def array(self, at, n): return [C.s64(self.em.rd(ARRAYS[at] + 8 * i, 8)) for i in range(n)]

    def frames(self, n=1):
        f = self.var("FRAMES") + n; self.em.until(lambda: self.var("FRAMES") >= f, chunk=5000)

    def drawn(self):
        """until a picture is done: it writes the rows below now, and moves nothing"""
        self.set("BARAT", -5); self.em.until(lambda: self.var("BARAT") != -5, chunk=1000)

    def key(self, k):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf); self.frames(2)


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def places(name):
    want = island(*dna(name)); g = Land(name); n = want["side"] ** 2; r = []
    r.append(((g.var("SIDE"), g.var("STOPS"), g.var("RIVER")) == (want["side"], want["stops"], want["river"]),
              f"{want['side']} x {want['side']}, {want['stops']} springs, a river from {want['river']} on"))
    for a in ("place", "height", "level", "drain", "flow", "owner", "house", "paint"):
        got = g.array(a, n)
        if a == "paint": got = [x if h else 0 for x, h in zip(got, want["house"])]
        bad = [(p, x, y) for p, (x, y) in enumerate(zip(got, want[a])) if x != y]
        r.append((not bad, f"{a}: all {n} places {f'but {len(bad)}, the first (place, got, want) {bad[0]}' if bad else ''}"))
    genes = [tuple(C.s64(g.em.rd(0x56C000 + 64 * k + 8 * i, 8)) for i in range(6)) for k in range(g.var("NGENE"))]
    r.append((genes == want["genes"], f"{len(genes)} genes, {sum(h > 0 for h in want['house'])} houses"))
    return r


def t_picture():
    """roofs, where the camera should see them"""
    want = island(*dna("globin")); side = want["side"]
    g = Land("globin", 16, 16, 1); g.size(120, 90, 10)
    city = [p for p, h in enumerate(want["house"]) if h]
    x, z = (sum(v) / len(city) - side // 2 for v in zip(*((p % side, p // side) for p in city)))
    for n, v in dict(AUTO=0, SPEED=0, BANK=0, YAW=20 * ONE, EX=round((x - 1) * ONE), EZ=round((z - 7) * ONE), EY=7 * ONE).items(): g.set(n, v)
    g.frames(2); g.drawn()
    w, h = g.var("G3_W"), g.var("G3_H")
    a = g.var("ANG"); bank = max(-45, min(45, g.var("BANK") * 32 >> 16))
    cam = basis(a, g.var("PITCH"), -bank); eye = [g.var(v) / ONE for v in ("G3_EX", "G3_EY", "G3_EZ")]
    seen = hidden = 0; wrong = []
    for p, high in enumerate(want["house"]):
        if not high: continue
        y = (want["level"][p] * g.var("TALL") // 1023 + 20000 + high) / ONE
        d = sub((p % side - side // 2, y, p // side - side // 2), eye); x, y, z = (dot(c, d) for c in cam)
        if not 1 < z < 9: continue                          # (it draws 10 places far here)
        px, py = int(w / 2 + x / z * w * LENS / 256), int(h / 2 - y / z * w * LENS / 256)
        if not (1 < px < w - 2 and 1 < py < h - 2): continue
        near = [g.em.rd(g.var("G3_ZB") + 4 * ((py + j) * w + px + i), 4) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        near = [2 ** 29 / d if d else 99 for d in near]
        d = min(near, key=lambda d: abs(d - z))
        if abs(d - z) < .3: seen += 1
        elif d < z: hidden += 1                             # something in front
        else: wrong.append((px, py, z, d))                  # (a roof is .32 from its middle to its side)
    return [(not wrong and seen >= 8, f"{seen} roofs where they should be, {hidden} behind something, {len(wrong)} missing {wrong[:2] or ''}")]


def way(want, cell):
    """where the autopilot's way is: the middle of the curve around that cell"""
    side = want["side"]; near = want["place"][max(0, cell - side):cell + side + 1]
    return [sum(v) / len(near) - side // 2 for v in zip(*((p % side, p // side) for p in near))]


def flight(half):
    """half of the tour: a test of its own for each, as it takes a while"""
    want = island(*dna("globin")); g = Land("globin", 16, 16, 1)
    n = len(want["place"]); goal = n // 2 if half == 0 else 0
    if half:
        x, z = way(want, n // 2)
        for v, k in dict(POS=n // 2, EX=round(x * ONE), EZ=round(z * ONE)).items(): g.set(v, k)
    g.set("SPEED", 13000)
    low, off = 99, 0
    for _ in range(150):
        g.frames(1); there = g.var("POS")
        x, z = (g.var(v) / ONE + 16 for v in ("EX", "EZ"))
        i, j = (min(31, max(0, round(v))) for v in (x, z)); off = max(off, i - x, x - i, j - z, z - j)
        low = min(low, g.var("EY") / ONE - (want["level"][j * 32 + i] * g.var("TALL") // 1023 + 20000) / ONE)
        if there >= goal if half == 0 else there < n // 2: break
    else: return [(False, f"the autopilot is stuck at cell {there}")]
    return [(True, "the autopilot " + ("goes from the last half to the end, and begins again" if half else "gets from the first base to the middle one")),
            (low > .5 and off < 8, f"never closer to the ground than {low:.1f}, never farther out than {max(0, off):.1f}")]


def t_keys():
    want = island(*dna("globin")); g = Land("globin", 16, 16, 1); r = []
    g.set("SPEED", 600); g.key("g")
    x, z = way(want, want["genes"][0][4] - 24)
    far = math.hypot(g.var("EX") / ONE - x, g.var("EZ") / ONE - z)
    r.append((g.var("GSEL") == 0 and far < 1, f"G: to the first gene ({far:.2f} from where it begins)"))
    g.key("+"); r.append((g.var("SPEED") > 600, "+: faster"))
    v = g.var("HOVER"); g.key("\x1b[A"); r.append((g.var("HOVER") > v, "up: higher"))
    y = g.var("YAW"); g.key("\x1b[C"); r.append((g.var("YAW") > y and not g.var("AUTO"), "right: it turns, and the autopilot is off"))
    g.key(" "); r.append((g.var("AUTO") == 1, "space: it is on again"))
    g.key("n"); r.append((g.var("NIGHT") == 1 and g.var("G3_LOW") == 0x141C40, "N: night"))
    g.em.type(b"q"); g.em.until(lambda: "pictures in" in g.em.said())
    return r + [(True, "q ends it")]


def t_words():
    em = READY
    em.type(b"landscape\nlandscape tiny.fa\n"); em.until(lambda: "too short" in em.said())
    return [("usage: landscape FILE" in em.said(), "without a file it says how it is used"), (True, "too short: it says so")]


def t_text():
    raw, text = E.boot(E.disk_of(PROGRAM, "examples/dna/small/human-insulin.fa"), [(0, b"landscape human-insulin.fa\n")])
    return [("this screen is text only" in E.typed(text, "landscape human-insulin.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds landscape, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm landscape.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 4_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "landscape"))
    return [(mine == theirs, f"asm landscape.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n in FILES: title, seq = dna(n); fs.add(fs.root, n + ".fa", C.FS_FILE, f"{title}\n{seq}\n".encode())
        fs.add(fs.root, "tiny.fa", C.FS_FILE, b">tiny\nATGGCATAA\n")
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("landscape.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([PROGRAM], (320, 240), add=add)


TESTS = {**{n: lambda n=n: places(n) for n in FILES}, "picture": t_picture, "flight1": lambda: flight(0), "flight2": lambda: flight(1), "keys": t_keys, "words": t_words, "text": t_text, "asm": t_asm}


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
