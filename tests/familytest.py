#!/usr/bin/env python3
"""Tests family (examples/apps/family.aa): a family tree out of DNA files.

    python3 tests/familytest.py               (all of it, side by side)
    python3 tests/familytest.py tree asm      (only those)

Seven species are made here: two genes change along a tree that is known, with
losses, gains, other gene orders and genes on the other strand.  Everything
the program works out is worked out again in Python: the genes, which amino
acids lie on which, the distances, the tree, its hundred redraws and where the
branches are drawn.  And the tree has to be the one the species were made by.
"""
import collections, itertools, multiprocessing, os, random, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, boot, labels  # noqa: E402

PROGRAM = os.path.join(APPS, "family.aa")
ACIDS, ONE, M64 = "ARNDCQEGHILKMFPSTWYV", 1 << 20, (1 << 64) - 1
CODE = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
MITO = CODE[:14] + "W" + CODE[15:34] + "M" + CODE[35:]
MAXS, MAXCOL, LAID, DMAT, PICKS = 40, 26000, 0x750000, 0x870000, 0x850000


def blosum():
    """from the program's file, and it is looked at too: symmetric, and the sums that BLOSUM62 has"""
    rows = re.search(r":BLOSUM\n((?:  \.ascii .*\n){20})", open(PROGRAM).read()).group(1).splitlines()
    return [[ord(c) - 69 for c in r.split('"')[1]] for r in rows]


# ---------------------------------------------------------------------
# species made up here
# ---------------------------------------------------------------------
KIN = ((("ape", "human"), "mouse"), (("hen", "moa"), ("shark", "carp")))         # who came from whom
CLADES = [{"ape", "human"}, {"ape", "human", "mouse"}, {"hen", "moa"}, {"shark", "carp"}]


def comp(s): return s[::-1].translate(str.maketrans("ACGT", "TGCA"))


def species():
    r = random.Random(11); codons = {a: ["".join(c) for c, x in zip(itertools.product("TCAG", repeat=3), MITO) if x == a] for a in ACIDS}
    def change(gene, n):
        g = list(gene)
        for _ in range(n): g[r.randrange(5, len(g) - 5)] = r.choice(ACIDS)
        if r.random() < .3: del g[(at := r.randrange(20, len(g) - 20)):at + r.randint(1, 3)]
        elif r.random() < .3: at = r.randrange(20, len(g) - 20); g[at:at] = r.choices(ACIDS, k=2)
        return g
    out = {}
    def grow(kin, genes, n):
        genes = [change(g, n) for g in genes]
        if isinstance(kin, str): out[kin] = genes; return
        for k in kin: grow(k, genes, 9)
    grow(KIN, [r.choices(ACIDS, k=n) for n in (104, 118)], 0)
    files = {}
    for i, (name, genes) in enumerate(sorted(out.items())):
        a, b = ("TAA" + "".join(r.choice(codons[x]) for x in g) + "TAG" for g in genes)
        if i % 3 == 1: a, b = b, a
        if i % 3 == 2: b = comp(b)
        noise = lambda n: "".join(r.choices("ACGT", k=n))
        files[f"{name}-mitochondrion.fa"] = f">{name} mitochondrion\n" + noise(20 + i) + a + noise(31) + b + noise(17) + "\n"
    files["yam-mitochondrion.fa"] = ">yam mitochondrion\n" + "".join(r.choices("ACGT", k=400)) + "\n"          # shares nothing
    return files


# ---------------------------------------------------------------------
# the rules, again
# ---------------------------------------------------------------------
def genes(text, least=100):
    """-> [(amino acids, first base, last + 1)], both strands"""
    head, _, seq = text.partition("\n"); seq = "".join(seq.split()); code = MITO if "mitochondri" in head else CODE; out = []
    for minus, s in enumerate((seq, comp(seq))):
        for f in range(3):
            acids, i = [], f
            def end():
                if len(acids) >= least: lo, hi = i - 3 * len(acids), i; out.append((acids[:], *((len(s) - hi, len(s) - lo) if minus else (lo, hi))))
                acids.clear()
            while i + 3 <= len(s):
                a = code["TCAG".index(s[i]) * 16 + "TCAG".index(s[i + 1]) * 4 + "TCAG".index(s[i + 2])]
                if a == "*": end()
                else: acids.append(ACIDS.index(a))
                i += 3
            end()
    return out


def places(ref):
    """the first file's genes, and the first place of each"""
    at = [0, *itertools.accumulate(len(g) for g, _, _ in ref)]
    return [(n, g) for n, (g, _, _) in zip(at, ref)], at[-1]


def seek(a, b, best):
    at = collections.defaultdict(list)
    for i in range(len(a) - 2): at[tuple(a[i:i + 3])].insert(0, i)
    n = collections.Counter()
    for j in range(len(b) - 2):
        for i in at.get(tuple(b[j:j + 3]), ()):
            d = (j - i + 8192) >> 5; n[d] += 1
            if n[d] > best[0]: best = (n[d], d, b)
    return best


def align(a, b, shift, B):
    """Smith and Waterman, with b from 128 to the left to 127 to the right of a's place -> [(i, j)]"""
    H, way, best, at = collections.defaultdict(int), {}, 0, None
    for i, x in enumerate(a):
        for j in range(max(0, i + shift), min(len(b), i + shift + 256)):
            h, t = H[i - 1, j - 1] + B[x][b[j]], 1
            if H[i - 1, j] - 12 > h: h, t = H[i - 1, j] - 12, 2
            if H[i, j - 1] - 12 > h: h, t = H[i, j - 1] - 12, 3
            if h > 0: H[i, j], way[i, j] = h, t
            if h > best: best, at = h, (i, j)
    out = []
    while best >= 150 and at in way:
        i, j = at; t = way[at]
        if t == 1: out.append(at)
        at = (i - (t < 3), j - (t != 2))
    return out


def lay(ref, n, other, B):
    """for each place of the first file's genes: amino acid + 1, or 0"""
    row = [0] * n
    for base, a in ref:
        best = (0, 0, None)
        for b, _, _ in other: best = seek(a, b, best)
        if best[0] >= 6:
            for i, j in align(a, best[2], best[1] * 32 - 8304, B): row[base + i] = best[2][j] + 1
    return row


def apart(bad, n):
    p = (bad << 20) // n; q = max(ONE // 20, ONE - (p + (p * p >> 20) // 5)); up = part = 0
    while q < ONE: q, up = q * 2, up + 1
    for _ in range(20):
        q, part = q * q >> 20, part * 2
        if q >= 2 * ONE: q, part = q >> 1, part + 1
    return ((up << 20) - part) * 726817 >> 20


def cut(a, b): return abs(a) // b * (-1 if a < 0 else 1)


def join(d):
    """neighbour joining -> ({joint: its species}, [(node, node, length)])"""
    n = len(d); d = {(i, j): d[i][j] for i in range(n) for j in range(n)}; slot = list(range(n)); mask = {i: 1 << i for i in slot}; edges = []; new = n
    while len(slot) > 2:
        k = len(slot); s = [sum(d[i, j] for j in range(k)) for i in range(k)]
        _, i, j = min(((k - 2) * d[i, j] - s[i] - s[j], i, j) for i in range(k) for j in range(i + 1, k))
        dij = d[i, j]; li = (dij >> 1) + cut(s[i] - s[j], 2 * (k - 2))
        edges += [(new, slot[i], li), (new, slot[j], dij - li)]; mask[new] = mask[slot[i]] | mask[slot[j]]
        far = [0 if x == i else (d[i, x] + d[j, x] - dij) >> 1 for x in range(k)]
        slot[i] = new; new += 1
        for x in range(k): d[x, i] = d[i, x] = far[x]
        last = [x for x in range(k) if x != j and x != k - 1]; order = [k - 1 if x == j else x for x in range(k - 1)] if j != k - 1 else last
        slot = [slot[x] for x in order]; d = {(a, b): d[x, y] for a, x in enumerate(order) for b, y in enumerate(order)}
    return mask, edges + [(slot[0], slot[1], d[0, 1])]


def split(m, n): return m ^ ((1 << n) - 1) if m & 1 else m


class Lots:
    """dna.inc's random numbers, from a sequence"""
    def __init__(self, seq):
        h = 0xCBF29CE484222325
        for c in seq: h = (h ^ "TCAG".index(c)) * 0x100000001B3 & M64
        self.s = h or 1

    def __call__(self, n):
        s = self.s; s ^= s >> 12; s = (s ^ s << 25) & M64; s ^= s >> 27; self.s = s
        return ((s * 0x2545F4914F6CDD1D & M64) >> 32) * n >> 32


class Model:
    def __init__(self, files):
        B = blosum(); found = {n: genes(t) for n, t in files.items()}; first = next(iter(files))
        self.ref, n = places(found[first]); rows = {f: lay(self.ref, n, g, B) for f, g in found.items()}
        self.names = [f for f in files if sum(map(bool, rows[f])) >= 50]; self.out = len(files) - len(self.names)
        at = [c for c in range(n) if all(rows[f][c] for f in self.names)]
        self.rows = [[rows[f][c] for c in at] for f in self.names]; self.nc = len(at); self.n = len(self.names)
        self.genes = sum(sum(b <= c < b + len(g) for c in at) > 9 for b, g in self.ref)
        self.d = self.measure(range(self.nc)); self.mask, self.edges = join(self.d)
        self.lots = Lots("".join(files[first].partition("\n")[2].split()))

    def measure(self, at):
        at = list(at)
        return [[apart(sum(a[c] != b[c] for c in at), self.nc) if a is not b else 0 for b in self.rows] for a in self.rows]

    def support(self, times):
        n, have = self.n, collections.Counter()
        for _ in range(times):
            mask, _ = join(self.measure([self.lots(self.nc) for _ in range(self.nc)])); drawn = {split(m, n) for i, m in mask.items() if i >= n}
            for i, m in self.mask.items(): have[i] += i >= n and split(m, n) in drawn
        return have

    def clades(self):
        """the parts the branches make of the species, by name"""
        s = lambda m: frozenset(f.split("-")[0] for i, f in enumerate(self.names) if m >> i & 1)
        return {s(m) for i, m in self.mask.items() if i >= self.n} | {s(m ^ (1 << self.n) - 1) for i, m in self.mask.items() if i >= self.n}

    def ways(self, a):
        """from node a: {node: (how far, the one before)}"""
        out, todo = {a: (0, None)}, [a]
        while todo:
            x = todo.pop()
            for p, q, l in self.edges:
                for u, v in ((p, q), (q, p)):
                    if u == x and v not in out: out[v] = (out[x][0] + max(l, 0), x); todo.append(v)
        return out


FILES = species()


# ---------------------------------------------------------------------
# family, running
# ---------------------------------------------------------------------
class Family:
    def __init__(self, args=""):
        self.em, self.at = READY, labels(PROGRAM)[0]
        self.em.type(f"family {args}".strip().encode() + b"\n")
        self.em.until(lambda: self.var("FRAMES") > 0 and self.var("ALLN"), 4_000_000_000)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def set(self, n, v): self.em.wr(self.at[n], 8, v)
    def quads(self, at, n): return [C.s64(self.em.rd((self.at[at] if isinstance(at, str) else at) + 8 * i, 8)) for i in range(n)]
    def drawn(self): self.em.until(lambda: self.var("DONE") and not self.var("STALE"), chunk=20_000)

    def key(self, k):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf, chunk=5000); f = self.var("FRAMES") + 2
        self.em.until(lambda: self.var("FRAMES") >= f, chunk=5000); self.drawn()

    def name(self, i): return bytes(self.em.mem[0x87C000 + 40 * i:][:40]).split(b"\0")[0].decode()
    def call(self, name, *args):
        """run one of the program's own routines here and now, and give back what it leaves"""
        em = self.em; keep = (em.pc, em.rbx, em.rsp)
        for v in args: em.push(v & (2 ** 64 - 1))
        stop = em.steps + 100000; em.push_r(back := self.at["MAIN"])                      # (where it returns to: nothing is run there)
        em.pc = self.at[name]
        while em.pc != back and em.steps < stop: em.go(1)
        out = C.s64(em.pop()); em.pc, em.rbx, em.rsp = keep
        return out

    def branch(self, i): return self.call("BRANCHOF", i)

    def edges(self):
        """each branch from the two joints' own lists"""
        n = self.var("ALLN"); deg, to, long = self.quads("DEG", n), self.quads("NBR", 3 * n), self.quads("NBL", 3 * n)
        return sorted((a, to[3 * a + q], long[3 * a + q]) for a in range(n) for q in range(deg[a]))


UP, DOWN = "\x1b[A", "\x1b[B"


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_tree():
    g, m = Family(), Model(FILES); n = g.var("NS"); r = []
    r.append((n == m.n == 7 and [g.name(i) for i in range(n)] == [f.split("-")[0] for f in m.names], f"{n} species, with short names; yam shares nothing and is left out"))
    r.append((g.var("LEFTOUT") == m.out == 1 and g.var("GENESN") == m.genes == 2, "from two genes"))
    rows = [list(g.em.mem[LAID + MAXCOL * i:][:g.var("NC")]) for i in range(n)]
    r.append((rows == m.rows and m.nc > 150, f"the {m.nc} amino acids that all have, laid on each other"))
    d = [g.quads(DMAT + 8 * MAXS * i, n) for i in range(n)]
    r.append((d == m.d, "how far apart each two are"))
    same = [g.quads(DMAT + 0x8000 + 8 * MAXS * i, n) for i in range(n)]
    r.append((same == [[sum(x == y for x, y in zip(a, b)) for b in m.rows] for a in m.rows], "how many each two share"))
    both = sorted((x, y, max(0, l)) for a, b, l in m.edges for x, y in ((a, b), (b, a)))
    r.append((g.edges() == both, "neighbour joining: every branch and its length"))
    r.append((all(frozenset(c) in m.clades() for c in CLADES), "it is the tree they were made by"))
    return r


def t_support():
    g, m = Family(), Model(FILES); times = 12
    g.em.until(lambda: g.var("REPS") >= times, 4_000_000_000, 2000); times = g.var("REPS"); have = m.support(times)
    got = {i: g.quads("SUPP", g.var("ALLN"))[i] for i in range(m.n, g.var("ALLN"))}
    if got != {i: have[i] for i in got}:                    # (the next one may just have been counted)
        extra = m.support(1); have = {i: have[i] + extra[i] for i in got}
    return [(got == {i: have[i] for i in got}, f"{times} trees with places drawn by lot: a branch is found {sorted(got.values())} times")]


def layout(g, m, root=None):
    """is every node where it should be?  root: the outsider, or the middle"""
    n, total = m.n, len(m.mask); x, y, up = g.quads("NODEX", 80), g.quads("NODEY", 80), g.quads("FROMN", 80)
    a, b = g.var("ROOTA"), g.var("ROOTB"); long = {(p, q): max(0, l) for u, v, l in m.edges for p, q in ((u, v), (v, u))}
    bad = [i for i in range(total) if i not in (a, b) and x[i] != x[up[i]] + long[i, up[i]]]
    if x[a] + x[b] != long[a, b] or up[a] != 79 or up[b] != 79 or x[79]: bad.append("root")
    kids = collections.defaultdict(list)
    for i in range(total): kids[up[i]].append(i)
    def leaves(i): return [i] if i < n else [z for k in sorted(kids[i], key=lambda k: y[k]) for z in leaves(k)]
    for i in [79, *range(n, total)]:
        p, q = sorted(kids[i], key=lambda k: y[k])
        if y[i] != (y[p] + y[q]) // 2 or len(leaves(p)) > len(leaves(q)): bad.append(("order", i, y[i], y[p], y[q]))
    order = leaves(79)
    for i in range(total):                                  # the number beside a branch is that of what it parts
        part = split(sum(1 << z for z in leaves(i)), n)
        want = next((j for j in range(n, total) if split(m.mask[j], n) == part), -1) if i != b else -1
        if g.branch(i) != want: bad.append(("branch", i, g.branch(i), want))
    if [y[i] for i in order] != [k << 16 for k in range(n)] or g.quads(0x87D000, n) != order: bad.append("rows")
    if root is None:
        most = max(w[0] for s in range(n) for t, w in m.ways(s).items() if t < n)
        side = [max(x[i] for i in leaves(k)) for k in (a, b)]
        if any(abs(2 * s - most) > 2 for s in side): bad.append(("middle", side, most))
    elif root not in (a, b) or abs(2 * x[root] - long[a, b]) > 1: bad.append("outsider")
    return bad


def t_root():
    g, m = Family(), Model(FILES); r = [(not layout(g, m), f"the root is in the middle of the longest way, and joints between their two {layout(g, m) or ''}")]
    order = g.quads(0x87D000, m.n); at = order.index(g.var("CHOSEN")); ok = True
    for k in (DOWN, DOWN, UP): g.key(k); at = (at + (1 if k == DOWN else -1)) % m.n; ok &= g.var("CHOSEN") == order[at]
    r.append((ok, "up and down choose"))
    g.key("r"); bad = layout(g, m, g.var("CHOSEN")); r.append((not bad, f"R: {g.name(g.var('CHOSEN'))} is the outsider {bad or ''}"))
    g.key("m"); r.append((not layout(g, m), "M: the middle again"))
    deep = g.em.rbx; g.key("2"); g.key("3"); g.key("1"); r.append((g.em.rbx == deep, "drawing all three views leaves nothing on the stack"))
    return r


def pixel(em, x, y):
    return em.vram_px(x, y) if hasattr(em, "vram_px") else None


def t_words():
    em = READY; r = []
    for cmd, say in (("family nowhere", "no such folder: nowhere"), ("family /dna/large hen,moa", "takes 3 files or more, and /dna/large has 2 .fa files"),
                     ("family /odd", "too few genes in common")):
        em.type(cmd.encode() + b"\n"); em.until(lambda: say in em.said()); r.append((True, f"{cmd}: {say}"))
    em.until(lambda: em.said().rstrip().endswith("catg>"))
    g = Family("/dna/large ape,moa,carp,hen"); r.append((g.var("NS") == 4, "words with commas between them: these four"))
    em.type(b"q"); n = em.said().count("catg>"); em.until(lambda: em.said().count("catg>") > n); r.append((True, "q ends it"))
    return r


def t_text():
    raw, text = E.boot(E.disk_of(PROGRAM, "examples/dna/small/human-insulin.fa"), [(0, b"family /\n")])
    return [("this screen is text only" in E.typed(text, "family /"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds family, and byte for byte the same"""
    em = READY; n = em.said().count("catg> ")
    em.type(b"cd src\nasm family.aa mine\n"); em.until(lambda: em.said().count("catg> ") >= n + 2, 4_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d)); mine, theirs = (fs.read(p) for p in ("src/mine", "family"))
    return [(mine == theirs, f"asm family.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        d = fs.add(fs.add(fs.root, "dna", C.FS_DIR), "large", C.FS_DIR)
        fs.add(d, "README.txt", C.FS_FILE, b"hen moa ape: not a sequence\n")
        for n, t in FILES.items(): fs.add(d, n, C.FS_FILE, t.encode())
        d = fs.add(fs.root, "odd", C.FS_DIR)
        for i in range(3): fs.add(d, f"odd{i}.fa", C.FS_FILE, f">{i}\n{'ACGTTGCAAC' * 12}\n".encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("family.aa", "g3d.inc", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([PROGRAM], (320, 240), add=add)


TESTS = {"tree": t_tree, "support": t_support, "root": t_root, "words": t_words, "text": t_text, "asm": t_asm}


def one(name):
    t0 = time.time()
    try: r = TESTS[name]()
    except (SystemExit, Exception) as e: r = [(False, f"{type(e).__name__}: {str(e)[-400:]}")]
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
