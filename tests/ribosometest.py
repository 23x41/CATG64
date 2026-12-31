#!/usr/bin/env python3
"""Tests ribosome (examples/apps/ribosome.aa), which translates a gene in 3-D.

    python3 tests/ribosometest.py                (all of it, side by side)
    python3 tests/ribosometest.py notes asm      (only those)

The genes, the proteins, the note of every amino acid and the place of every
bead of the chain are worked out here a second time, and compared with what
the program has, plays and draws.
"""
import io, itertools, math, multiprocessing, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, LENS, Machine, Wire, dot, labels, sub  # noqa: E402

PROGRAM = os.path.join(APPS, "ribosome.aa")
ONE = 65536
CODE = dict(zip(("".join(c) for c in itertools.product("TCAG", repeat=3)),
                "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))
SIZE = dict(A=2, C=4, D=5, E=6, F=8, G=1, H=7, I=6, K=7, L=6, M=7, N=5, P=4, Q=6, R=9, S=3, T=4, V=5, W=11, Y=9)
KIND = {a: k for k, s in enumerate(("AVLIMFW", "DE", "KRH", "STNQ", "CGPY")) for a in s}
SCALE = [11000, 13081, 14683, 16481, 19600, 22000, 26163, 29366, 32963, 39200, 44000, 52325, 58733, 65926, 78399, 88000]
NOTE = dict(A=12, V=10, I=9, L=8, M=7, F=5, W=3, D=10, E=8, H=9, K=7, R=5, S=11, T=9, N=8, Q=6, G=13, P=11, C=10, Y=4)
START = [(4, 44000, 170, 600), (4, 66000, 130, 600)]
STOP = [(2, 44000, 170, 900), (5, 66000, 110, 900)]
MADE_UP = {"open": "CC" + "ATG" + "GCAGATCTTAAACGT" * 6 + "GC",         # a gene that the file ends in,
           "all": "GGC" + "ATG" + "".join(c for c, a in CODE.items() if a != "*") + "TAG" + "CATTC"}      # and one with every codon
FILES = {"insulin": ("small", "human-insulin"), "mammoth": ("large", "mammoth-mitochondrion")}


# ---------------------------------------------------------------------
# the rules, again
# ---------------------------------------------------------------------
def dna(name):
    if name in MADE_UP: return ">" + name, MADE_UP[name]
    with open(os.path.join(E.ROOT, "examples", "dna", *FILES[name]) + ".fa") as f: title, *rest = f.read().split("\n")
    return title, "".join(ln.strip() for ln in rest if ln[:1] != ">").upper()


def genes(name):
    """-> [(amino acids, strand, first base in the file, the bases from ATG to the stop, 60 before, 60 after)], longest first"""
    title, seq = dna(name); r = []
    code = dict(CODE, TGA="W") if "mitochondrion" in title else CODE
    for sign, s in ((1, seq), (-1, seq[::-1].translate(str.maketrans("ACGT", "TGCA")))):
        def add(a, b, stop):
            if (b - a) // 3 - stop >= 20:
                r.append(((b - a) // 3 - stop, sign, a + 1 if sign > 0 else len(s) - a, s[a:b], s[max(0, a - 60):a], s[b:b + 60]))
        for f in range(3):
            start = None
            for i in range(f, len(s) - 2, 3):
                if s[i:i + 3] == "ATG" and start is None: start = i
                if code[s[i:i + 3]] == "*":
                    if start is not None: add(start, i + 3, 1)
                    start = None
            if start is not None: add(start, start + (len(s) - start) // 3 * 3, 0)
    return sorted(r, key=lambda g: -g[0])[:8], code


def protein(bases, code): return "".join(code[bases[i:i + 3]] for i in range(0, len(bases), 3))


def note(a, pace): return ([5, 3, 1, 2, 4][KIND[a]], SCALE[NOTE[a]], [150, 95, 105, 200, 190][KIND[a]], min(900, max(200, 16 * pace)))


def smooth(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)


def axis(s):
    """the middle of the chain, s from its start -> (place, the way it goes)"""
    if s <= 1.7: return (.1, 4.4 + s, 0), (0, 1)
    s -= 1.7; turn = 1.2 * math.pi / 2
    if s <= turn: a = s / 1.2; return (.1 + 1.2 * (1 - math.cos(a)), 6.1 + 1.2 * math.sin(a), 0), (math.sin(a), math.cos(a))
    s -= turn
    if s <= 6.6: return (1.3 + s, 7.3, 0), (1, 0)
    a = (s - 6.6) / 2.4; turns = a / 2 / math.pi
    if turns > 2: return None
    r = 3 - .75 * turns
    return (7.9 + r * math.sin(a), 4.3 + r * math.cos(a), .35 * turns), (math.cos(a), -math.sin(a))


def chain(step, part, over=0):
    """where the beads are, the newest first, when codon `step` is read and that is this far; over: how far apart the halves are"""
    joins = part >= .4 and over == 0; made = step + joins
    bond = smooth((part - .4) / .3); shift = 0 if over else smooth((part - .55) / .45)
    r = []
    for n in range(min(made, 136)):
        s = max(0, .3 * n - (.3 * (1 - bond) if joins else 0)) + 2.5 * smooth(over)
        at = axis(s)
        if not at: break
        (x, y, z), (tx, ty) = at
        if joins: x += (1 - shift) * 1.65 * .3 * max(0, 1 - s / 1.7)
        a = math.radians(100 * (made - 1 - n)); w = .42 * min(s, 1)
        r.append((x - ty * w * math.cos(a), y + tx * w * math.cos(a), z + w * math.sin(a)))
    return r


# ---------------------------------------------------------------------
# ribosome, running
# ---------------------------------------------------------------------
class Listener(Machine):
    """notes what SOUND is asked for"""
    watch, calls = 0, ()
    def op_CALL(self, _):
        if self.rd(self.rbx, 8) == self.watch: self.calls.append(tuple(C.s64(self.rd(self.rbx + 8 * k, 8)) for k in (4, 3, 2, 1)))
        super().op_CALL(_)


class Ribosome:
    def __init__(self, name, w=16, h=16):
        self.em, self.at = READY, labels(PROGRAM)[0]
        self.em.calls = []
        self.em.type(f"ribosome {name}.fa\n".encode()); self.em.until(lambda: self.var("LAST"), chunk=5000)
        for n, v in (("G3_MW", w), ("G3_MH", h), ("G3_SW", 0), ("OTHERS", 1), ("AFTER", 6)): self.set(n, v)

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def set(self, n, v): self.em.wr(self.at[n], 8, v)
    def info(self, k, i): return C.s64(self.em.rd(self.at["GENES"] + 64 * k + 8 * i, 8))

    def frames(self, n=1):
        f = self.var("FRAMES") + n; self.em.until(lambda: self.var("FRAMES") >= f, chunk=5000)

    def key(self, k):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf); self.frames(2)

    def hold(self, step, part, phase=1, rel=0):
        """stop at that moment, and draw it"""
        if self.var("AUTO"): self.set("AUTO", 0); self.frames(1)          # it may be in the middle of a move
        for n, v in dict(AUTO=0, STEP=step, PART=round(part * ONE), SUNG=int(part >= .4), PHASE=phase, REL=round(rel * ONE)).items(): self.set(n, v)
        self.frames(2)

    def beads(self):
        return [[C.s64(self.em.rd(0x5F0000 + 32 * n + 8 * i, 8)) / ONE for i in range(3)] for n in range(self.var("SHOWN"))]


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_genes(*names):
    r = []
    for name in names:
        g = Ribosome(name); want, code = genes(name); bad = []
        for k, (aa, sign, first, bases, before, after) in enumerate(want):
            lead, size = g.info(k, 4), g.info(k, 5)
            at = 0x500000 + 0x1E000 * k
            got = "".join("TCAG"[b] for b in g.em.mem[at:at + size])
            if (g.info(k, 0), g.info(k, 1), g.info(k, 2), g.info(k, 3), lead, got) != (aa, sign, first, len(bases) // 3, len(before), before + bases + after): bad.append(k + 1)
        r.append((g.var("NGENE") == len(want) and not bad, f"{name}: {len(want)} genes and what is around them {f'wrong: {bad}' if bad else ''}"))
        g.em.type(b"q"); n = g.em.said().count("pictures in"); g.em.until(lambda: g.em.said().count("pictures in") > n)
        g.set("LAST", 0)
    return r


def notes(name):
    """a whole gene, fast: every note, and the end"""
    (aa, _, _, bases, _, _), code = (lambda g: (g[0][0], g[1]))(genes(name)); p = protein(bases, code)
    g = Ribosome(name); g.set("PACE", 3)
    g.em.until(lambda: g.var("PHASE") == 2, 4_000_000_000); g.frames(1)
    want = START + [note(a, 3) for a in p[1:] if a != "*"] + (STOP if p[-1] == "*" else [])
    bad = next((i for i, (x, y) in enumerate(zip(g.em.calls, want)) if x != y), None)
    return [(g.em.calls == want, f"{name}: {len(want)} notes in their order" + ("" if bad is None else f", but number {bad}: {g.em.calls[bad]}, not {want[bad]}") + ("" if len(g.em.calls) == len(want) else f", but it played {len(g.em.calls)}")),
            ((g.var("STEP"), g.var("MADE")) == (aa, aa), f"it ends {'at the stop codon' if p[-1] == '*' else 'where the file does'}, with {aa} amino acids")]


def t_chain():
    g = Ribosome("insulin"); worst = 0; count = []; short = []
    for step, part, phase, rel in ((1, 0, 1, 0), (1, .5, 1, 0), (7, .45, 1, 0), (30, .62, 1, 0), (109, .8, 1, 0), (110, 1, 2, .5), (110, 1, 2, 1)):
        g.hold(step, part, phase, rel); want, got = chain(step, part, rel), g.beads(); count.append(len(got))
        if len(got) != len(want): short.append((step, part, len(got), len(want))); continue
        worst = max([worst, *(abs(a - b) for p, q in zip(want, got) for a, b in zip(p, q))])
    return [(not short and worst < .05, f"seven moments, {count} beads: each within {worst:.3f} of its place {short or ''}")]


def t_picture():
    """the beads are where the camera should see them"""
    g = Ribosome("insulin", 160, 120); g.hold(60, .2)
    g.set("STALE", 1); g.em.until(lambda: not g.var("STALE"), chunk=1000)       # a picture is done: it writes the rows below now
    w, h = g.var("G3_W"), g.var("G3_H"); cam = [[C.s64(g.em.rd(g.at["G3_CM"] + 8 * (3 * i + j), 8)) / ONE for j in range(3)] for i in range(3)]; eye = [g.var(v) / ONE for v in ("G3_EX", "G3_EY", "G3_EZ")]
    bases = genes("insulin")[0][0][3]; p = protein(bases, CODE)
    seen = hidden = 0; wrong = []
    for n, at in enumerate(chain(60, .2)):
        x, y, z = (dot(c, sub(at, eye)) for c in cam); px, py = int(w / 2 + x / z * w * LENS / 256), int(h / 2 - y / z * w * LENS / 256)
        if not (0 <= px < w and 0 <= py < h): wrong.append((n, "outside the picture")); continue
        d = 2 ** 29 / max(1, g.em.rd(g.var("G3_ZB") + 4 * (py * w + px), 4)); front = z - (.2 + .02 * SIZE[p[59 - n]])
        if abs(d - front) < .15: seen += 1
        elif d < front: hidden += 1
        else: wrong.append((n, z, d))
    return [(not wrong and seen >= 30, f"{seen} beads where they should be, {hidden} behind others, {len(wrong)} wrong {wrong[:2] or ''}")]


def t_keys():
    g = Ribosome("insulin"); r = []
    g.em.until(lambda: g.var("PHASE") == 1 and len(g.em.calls) >= len(START), chunk=5000)      # (PHASE comes first, then the notes)
    r.append((g.em.calls == START, "the halves come together, and ATG sounds"))
    g.key(" "); at = g.var("STEP"), g.var("PART"); g.frames(2); r.append(((g.var("STEP"), g.var("PART")) == at, "space: it stops"))
    g.key(" "); g.key("+"); r.append((g.var("PACE") == 37, "+: faster")); g.key("-"); r.append((g.var("PACE") > 45, "-: slower"))
    g.em.type(b"q"); g.em.until(lambda: "pictures in" in g.em.said())
    return r + [(True, "q ends it")]


def t_more():
    g = Ribosome("insulin"); r = []
    g.set("PACE", 10); g.key("s"); n = len(g.em.calls); g.em.until(lambda: g.var("STEP") > 3, chunk=5000)
    r.append((len(g.em.calls) == n, "S: no sound"))
    g.key("\x1b[C"); r.append(((g.var("SEL"), g.var("STEP")) == (1, 1), "right: the next gene, from its start"))
    g.key("\x1b[D"); g.key("\x1b[D"); r.append((g.var("SEL") == g.var("NGENE") - 1, "left, left: the last one"))
    return r


def t_words():
    em = READY
    em.type(b"ribosome\nribosome none.fa\n"); em.until(lambda: "no gene of 20" in em.said())
    return [("usage: ribosome FILE" in em.said(), "without a file it says how it is used"), (True, "no gene: it says so")]


def t_text():
    raw, text = E.boot(E.disk_of(PROGRAM, "examples/dna/small/human-insulin.fa"), [(0, b"ribosome human-insulin.fa\n")])
    return [("this screen is text only" in E.typed(text, "ribosome human-insulin.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds ribosome, and byte for byte the same"""
    em = READY
    n = em.said().count("catg> ")
    em.type(b"cd src\nasm ribosome.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= n + 2, 4_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(p) for p in ("src/mine", "ribosome"))
    return [(mine == theirs, f"asm ribosome.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    fs = C.FS2(C.make_disk([PROGRAM], dna=False)[0])
    for n in (*FILES, *MADE_UP): title, seq = dna(n); fs.add(fs.root, n + ".fa", C.FS_FILE, f"{title}\n{seq}\n".encode())
    fs.add(fs.root, "none.fa", C.FS_FILE, b">none\n" + b"ACGT" * 30 + b"\n")
    d = fs.add(fs.root, "src", C.FS_DIR)
    for n in ("ribosome.aa", "g3d.inc", "fasta.inc", "dna.inc"):
        with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    items, _, _ = C.load_program(E.KERNEL); where = C.load_program.meta.labels["__SND_SOUND"]
    em = Listener(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=fs.to_bytes(), bundle=C.build_bundle(C.load_program.meta.builtins), video=(320, 240))
    em.watch, em.calls = em.addrs[where], []
    em.until(lambda: "catg> " in em.said())
    return em


TESTS = {"genes": lambda: t_genes("insulin", "open", "all"), "mammoth": lambda: t_genes("mammoth"), "notes": lambda: notes("all"), "open": lambda: notes("open"), "chain": t_chain, "picture": t_picture,
         "keys": t_keys, "more": t_more, "words": t_words, "text": t_text, "asm": t_asm}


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
