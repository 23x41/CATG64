#!/usr/bin/env python3
"""Tests fold (examples/apps/fold.aa): an RNA folds by its base pairs, a protein by hand.

    python3 tests/foldtest.py               (all of it, side by side)
    python3 tests/foldtest.py trna asm      (only those)

The least energy is worked out here a second time, for every piece of the RNA
and not only for the whole.  The fold that the program traced is then taken
apart into its loops and added up on its own: it must cost just that much.
Every loop has to be drawn as a ring with equal sides.  The puzzle's rules and
points are checked move by move, and the computer has to come within a point
of the best fold of a chain that such programs are measured with.
"""
import itertools, math, multiprocessing, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, LENS, boot, dot, labels, sub  # noqa: E402

PROGRAM = os.path.join(APPS, "fold.aa")
ONE = 65536
KINDS = {"CG": 0, "GC": 1, "GT": 2, "TG": 3, "AT": 4, "TA": 5}
INF = 10 ** 9
# hundredths of a kcal/mol (Turner 2004): a pair on the next one, and loops of 0 to 30 bases
STACK = [[-240, -330, -210, -140, -210, -210],
         [-330, -340, -250, -150, -220, -240],
         [-210, -250, 130, -50, -140, -130],
         [-140, -150, -50, 30, -60, -100],
         [-210, -220, -140, -60, -110, -90],
         [-210, -240, -130, -100, -90, -130]]
HAIR = [0, 0, 0, 540, 560, 570, 540, 600, 550, 640, 650, 660, 670, 680, 690, 690, 700, 710, 710, 720, 720, 730, 730, 740, 740, 750, 750, 750, 760, 760, 770]
BULGE = [0, 380, 280, 320, 360, 400, 440, 459, 470, 480, 490, 500, 510, 520, 530, 540, 540, 550, 550, 560, 570, 570, 580, 580, 580, 590, 590, 600, 600, 600, 610]
INNER = [0, 0, 100, 100, 110, 200, 200, 210, 230, 240, 250, 260, 270, 280, 290, 290, 300, 310, 310, 320, 330, 330, 340, 340, 350, 350, 350, 360, 360, 370, 370]
TRNA = "GCGGATTTAGCTCAGTTGGGAGAGCGCCAGACTGAAGATCTGGAGGTCCTGTGTTCGATCCACAGAATTCGCACCA"      # yeast, phenylalanine
CHAIN = "HPHPPHHPHPPHPHHPPHPH"                           # of Unger and Moult (1993): 9 points is the most there can be
MADE_UP = {"trna": TRNA, "loops": "GGGACCGAAAGGTACGCAAGCGTACCTTCGGGTAGTCCC", "none": "A" * 20,
           "branches": "AGGCGCCAAGCGGCGAAAGCCGCAACCGACGTTCGCGTCGGAAGGCGCCTA",
           "chain": "".join({"H": "CTG", "P": "GAA"}[c] for c in CHAIN).replace("CTG", "ATG", 1) + "TAA"}


# ---------------------------------------------------------------------
# the RNA's rules, again
# ---------------------------------------------------------------------
def ends(kind): return 50 if kind > 1 else 0


def hairpin(s, i, j):
    n, kind = j - i - 1, KINDS[s[i] + s[j]]
    e = HAIR[min(n, 30)] + min(280, 2 * max(0, n - 30))
    if n == 3: return e + ends(kind)
    return e - 80 - (90 if s[i + 1] + s[j - 1] in ("TT", "GA") else 0)


def inner(s, i, j, p, q):
    """the loop between i-j and p-q"""
    t, u = KINDS[s[i] + s[j]], KINDS[s[q] + s[p]]; a, b = p - i - 1, j - q - 1
    if a + b == 0: return STACK[t][u]
    if not a or not b: return BULGE[a + b] + (STACK[t][u] if a + b == 1 else ends(t) + ends(u))
    return INNER[a + b] + min(300, 60 * abs(a - b)) + 70 * ((t > 1) + (u > 1))


def tables(s):
    """-> (least energy if i pairs with j, least energy of i..j in a loop with branches, least energy of the first j)"""
    n = len(s); pair = {}; part = {}
    P, M = (lambda i, j: pair.get((i, j), INF)), (lambda i, j: part.get((i, j), INF))
    for size in range(5, n + 1):
        for i in range(n - size + 1):
            j = i + size - 1; branch = INF
            if s[i] + s[j] in KINDS:
                e = [hairpin(s, i, j)]
                e += [P(p, q) + inner(s, i, j, p, q) for p in range(i + 1, min(j - 4, i + 32)) for q in range(p + 4, j)
                      if (p, q) in pair and p - i - 1 + j - q - 1 <= 30]
                e += [M(i + 1, k) + M(k + 1, j - 1) + 380 + ends(KINDS[s[i] + s[j]]) for k in range(i + 1, j - 1)]
                pair[i, j] = min(e); branch = pair[i, j] + 40 + ends(KINDS[s[i] + s[j]])
            best = min([branch, M(i + 1, j), M(i, j - 1)] + [M(i, k) + M(k + 1, j) for k in range(i, j)])
            if best < INF // 2: part[i, j] = best
    first = [0]
    for j in range(n): first.append(min([first[j]] + [first[i] + P(i, j) + ends(KINDS[s[i] + s[j]]) for i in range(j) if (i, j) in pair]))
    return pair, part, first


def loops(mate, i, j):
    """the loop closed by i-j: its corners in order, and the pairs in it"""
    corners, inside, p = [i], [], i + 1
    while p < j:
        corners.append(p)
        if mate[p] > p: inside.append((p, mate[p])); p = mate[p]; corners.append(p)
        p += 1
    return corners + [j], inside


def energy(s, mate):
    """of that fold, loop by loop.  mate[p] is whom p pairs with, or -1"""
    def closed(i, j):
        _, inside = loops(mate, i, j)
        if not inside: e = hairpin(s, i, j)
        elif len(inside) == 1: e = inner(s, i, j, *inside[0])
        else: e = 340 + sum(40 + ends(KINDS[s[p] + s[q]]) for p, q in [(i, j)] + inside)
        return e + sum(closed(*x) for x in inside)
    return sum(closed(p, q) + ends(KINDS[s[p] + s[q]]) for p, q in loops(mate, -1, len(s))[1])


def points(oily, dirs):
    """of that chain on the grid, or None if a place is taken twice"""
    x = y = 0; at = {}
    for i in range(len(oily)):
        if (x, y) in at: return None
        at[x, y] = i; dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[dirs[i]]; x += dx; y += dy
    return sum(oily[i] and oily[at[p]] and abs(i - at[p]) > 1 for (x, y), i in at.items() for p in ((x + 1, y), (x, y + 1)) if p in at)


# ---------------------------------------------------------------------
# fold, running
# ---------------------------------------------------------------------
def viroid():
    with open(os.path.join(E.ROOT, "examples", "dna", "small", "viroid-pstvd.fa")) as f: return "".join(ln.strip() for ln in f if ln[0] != ">").upper()


class Fold:
    def __init__(self, args, w=16, h=16):
        self.em, self.at = READY, labels(PROGRAM)[0]
        self.em.type(f"fold {args}\n".encode()); self.em.until(lambda: self.var("LAST") and self.var("NP") + self.var("FARR"), 4_000_000_000)
        for n, v in (("G3_MW", w), ("G3_MH", h), ("G3_SW", 0)): self.set(n, v)
        self.frames(1)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def set(self, n, v): self.em.wr(self.at[n], 8, v)
    def quads(self, at, n): return [C.s64(self.em.rd(at + 8 * i, 8)) for i in range(n)]
    def frames(self, n=1): f = self.var("FRAMES") + n; self.em.until(lambda: self.var("FRAMES") >= f, chunk=5000)

    def key(self, *keys):
        for k in keys: self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf, chunk=5000); self.frames(1)

    def bases(self): return "".join("TCAG"[b] for b in self.em.mem[0x500001:0x500001 + self.var("NB")])
    def mates(self): return [p - 1 for p in self.quads(0x501008, self.var("NB"))]
    def least(self): return self.quads(0x508000, self.var("NB") + 1)
    def dirs(self, at=0x512000): return list(self.em.mem[at:at + self.var("NP")])
    def oily(self): return [chr(a) in "AVLIMFW" for a in self.em.mem[0x510000 + self.var("PFROM"):][:self.var("NP")]]


UP, DOWN, RIGHT, LEFT = ("\x1b[" + c for c in "ABCD")


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def rna(args, seq, branches=0):
    g = Fold(args); n = len(seq); r = []
    r.append((g.bases() == seq, f"{args}: {n} bases"))
    pair, part, first = tables(seq); bad = []
    for name, at, want in (("pair", 0x680000, pair), ("part", 0x7BC000, part)):
        for i in range(n):
            got = g.quads(at + 8 * (402 * (i + 1) + 1), n)
            bad += [(name, i, j) for j in range(i, n) if (got[j] if got[j] < 1000000 else INF) != want.get((i, j), INF)]
    r.append((not bad and g.least() == first, f"the least energy of all {n * (n + 1) // 2} pieces; {first[-1] / 100} kcal/mol for the whole {f'{len(bad)} wrong {bad[:2]}' if bad else ''}"))
    mate = g.mates()
    good = all(m < 0 or mate[m] == p for p, m in enumerate(mate)) and energy(seq, mate) == first[-1]
    r.append((good, f"its fold costs that: {''.join('.' if m < 0 else '(' if m > p else ')' for p, m in enumerate(mate))}"))
    if branches: r.append((any(len(loops(mate, i, m)[1]) == branches for i, m in enumerate(mate) if m > i), f"one loop has {branches} branches"))
    x, y = ([v / ONE for v in g.quads(at, n + 2)] for at in (0x502000, 0x503000)); worst = rings = 0
    todo = loops(mate, -1, n)[1]
    while todo:
        corners, inside = loops(mate, *todo.pop()); todo += inside; rings += 1
        at = [(x[p + 1], y[p + 1]) for p in corners]; k = len(at)
        sides = [math.dist(a, b) for a, b in zip(at, at[1:] + at[:1])]
        mid = [sum(v) / k for v in zip(*at)]; radius = .5 / math.sin(math.pi / k)
        turns = [(a[0] - mid[0]) * (b[1] - mid[1]) - (a[1] - mid[1]) * (b[0] - mid[0]) for a, b in zip(at, at[1:])]
        worst = max([worst, *(abs(s - 1) for s in sides), *(abs(math.dist(a, mid) - radius) for a in at)] + [9 * (t >= 0) for t in turns])
    r.append((worst < .02, f"{rings} loops drawn as rings with equal sides (at most {worst:.4f} off)"))
    return r


def t_mutate():
    g = Fold("loops.fa"); seq = MADE_UP["loops"]; r = []
    for _ in range(3):
        g.key("m"); at = g.var("POSN") - 1; new = seq[:at] + "TCAG"[g.var("NEWB")] + seq[at + 1:]
        r.append((new != seq and g.bases() == new and g.least() == tables(new)[2], f"M: base {at + 1} {seq[at]} becomes {new[at]}: {g.least()[-1] / 100} kcal/mol")); seq = new
    g.key("u"); r.append((g.bases() == MADE_UP["loops"] and g.least() == tables(MADE_UP["loops"])[2], "U: as it was"))
    g.key("2"); r.append((g.var("MODE") == 0 and g.var("MSG") > 1, "2: there is no protein in it, and it says so"))
    return r


def puzzle(keys, least, refused):
    g = Fold("chain.fa"); g.key("2"); r = []; oily = g.oily()
    r.append((oily == [c == "H" for c in CHAIN], "the oily ones are where they should be"))
    dirs = [0] * 20; bad = []; done = blocked = 0
    def look(what, new):
        nonlocal dirs, done, blocked
        if points(oily, new) is None: new = dirs; blocked += 1
        else: done += 1
        if g.dirs()[:19] != new[:19] or g.var("SCORE") != points(oily, new): bad.append(what)
        dirs = new
    at = g.var("CURSOR")
    for k in keys:
        g.key(k)
        if k in (LEFT, RIGHT): at += 1 if k == RIGHT else -1
        elif k == "f": new = dirs[:]; new[at - 1], new[at] = new[at], new[at - 1]; look(k, new)
        else: look(k, [d if i < at else (d + (1 if k == UP else 3)) % 4 for i, d in enumerate(dirs)])
        if g.var("CURSOR") != at: bad.append("cursor")
    r.append((not bad and done >= least and blocked >= refused, f"{done} turns and flips, {blocked} refused as a place is taken: chain and points are right {bad or ''}"))
    g.key("r"); r.append((g.dirs()[:19] == [0] * 19 and g.var("SCORE") == 0, "R: straight again"))
    g.key("u"); r.append((g.dirs()[:19] == dirs[:19], "U: and back"))
    return r


def t_computer():
    g = Fold("chain.fa"); g.key("2", "c"); oily = g.oily()
    try: g.em.until(lambda: g.var("BESTS") >= 8, 60_000_000, 200_000)
    except SystemExit: pass
    best = g.var("BESTS"); real = points(oily, g.dirs(0x512100))
    return [(best == real and 8 <= best <= 9, f"it found {best} points of the 9 there can be, and the chain it kept has {real}")]


def t_picture():
    """the protein, where the camera should see it"""
    g = Fold("chain.fa", 160, 120); g.key("2", UP); g.frames(12)
    g.set("STALE", 1); g.em.until(lambda: not g.var("STALE"), chunk=1000)       # a picture is done: it writes the rows below now
    w, h = g.var("G3_W"), g.var("G3_H"); cam = [[v / ONE for v in g.quads(g.at["G3_CM"] + 24 * i, 3)] for i in range(3)]; eye = [g.var(v) / ONE for v in ("G3_EX", "G3_EY", "G3_EZ")]
    x = y = seen = 0; wrong = []
    for i, d in enumerate(g.dirs()):
        a, b, z = (dot(c, sub((x, y, 0), eye)) for c in cam); px, py = int(w / 2 + a / z * w * LENS / 256), int(h / 2 - b / z * w * LENS / 256)
        far = 2 ** 29 / max(1, g.em.rd(g.var("G3_ZB") + 4 * (py * w + px), 4)) if 0 <= px < w and 0 <= py < h else 0
        front = z - (24000 if CHAIN[i] == "H" else 18000) / ONE
        if abs(far - front) < .15 or i == g.var("CURSOR"): seen += 1
        else: wrong.append((i, front, far))
        dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[d]; x += dx; y += dy
    return [(not wrong, f"{seen} amino acids where they should be {wrong[:2] or ''}")]


def t_words():
    em = READY
    em.type(b"fold\nfold tiny.fa\n"); em.until(lambda: "too short" in em.said())
    r = [("usage: fold FILE" in em.said(), "without a file it says how it is used"), (True, "too short: it says so")]
    g = Fold("none.fa"); r.append((g.var("NPAIR") == 0 and g.least()[-1] == 0, "nothing in it can pair: no fold, and it draws a ring"))
    em.type(b"q"); em.until(lambda: "pictures in" in em.said())
    return r + [(True, "q ends it")]


def t_text():
    raw, text = E.boot(E.disk_of(PROGRAM, "examples/dna/small/viroid-pstvd.fa"), [(0, b"fold viroid-pstvd.fa\n")])
    return [("this screen is text only" in E.typed(text, "fold viroid-pstvd.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds fold, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm fold.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 4_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "fold"))
    return [(mine == theirs, f"asm fold.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n, seq in {**MADE_UP, "tiny": "ACGT", "viroid": viroid()}.items(): fs.add(fs.root, n + ".fa", C.FS_FILE, f">{n}\n{seq}\n".encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("fold.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([PROGRAM], (320, 240), add=add)


TESTS = {"trna": lambda: rna("trna.fa", TRNA), "loops": lambda: rna("loops.fa", MADE_UP["loops"]),
         "branches": lambda: rna("branches.fa", MADE_UP["branches"], 2),
         "viroid": lambda: rna("viroid.fa 145 66", viroid()[144:210]), "mutate": t_mutate, "puzzle1": lambda: puzzle((LEFT, UP, UP, RIGHT, RIGHT, UP, UP, UP, "f"), 3, 1),
         "puzzle2": lambda: puzzle((RIGHT, UP, "f", LEFT, LEFT, LEFT, DOWN, "f", DOWN, DOWN), 4, 0), "computer": t_computer,
         "picture": t_picture, "words": t_words, "text": t_text, "asm": t_asm}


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
