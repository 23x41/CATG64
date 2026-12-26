#!/usr/bin/env python3
"""Tests codonfall (examples/apps/codonfall.aa): the same well, the same rules and the same
little stack machine in Python -- where a base lands, which codon is read out of the well
(across before down), what each of the 64 opcodes does to the stack, the scars, the stop
codons that sweep a row or a column, gravity, chains and the score -- and a whole game of
120 drops from a real gene, every number compared after each one.

The tables in the program are held equal to CODON_TO_OP in CATG64.py, so the game's genetic
code is the assembler's.

    python3 tests/codonfalltest.py            (all of it, side by side)
    python3 tests/codonfalltest.py codons     (one test)
"""
import os, random, sys
import rig
from rig import APPS, Run
import CATG64 as C

CODONFALL = os.path.join(APPS, "codonfall.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
GENE = "human-insulin.fa"
B = "TCAG"                                    # fasta.inc's base codes: T=0 C=1 A=2 G=3
ALPHA = [3, 1, 0, 2]                          # ... and where each one comes in "ACGT"
W, H, SCAR, TSMAX, RSMAX, NQ = 12, 18, 9, 16, 8, 6
CELLS = 0xA00000
M64 = 2 ** 64 - 1

CODONS = sorted(C.CODON_TO_OP)
NAMES = [C.CODON_TO_OP[c] for c in CODONS]
# the 29 opcodes the little stack machine can really run, and what each needs on the stack
RUNS = {"LIT": 0, "DUP": 1, "DROP": 1, "SWAP": 2, "OVER": 2, "ROT": 3, "PICK": 1, "TOR": 1,
        "RFROM": 0, "ADD": 2, "SUB": 2, "MUL": 2, "DIV": 2, "MOD": 2, "UDIVMOD": 2, "NEG": 1,
        "AND": 2, "OR": 2, "XOR": 2, "INV": 1, "SHL": 2, "SHR": 2, "SAR": 2,
        "EQ": 2, "LT": 2, "GT": 2, "ULT": 2, "NOT": 1, "START": 0}
STOPS = {"HALT", "RET", "WAIT"}               # TAA, TAG and TGA: biology's stop codons too
KINDS = [2 if n in STOPS else (0 if n in RUNS else 1) for n in NAMES]
NEEDS = [RUNS.get(n, 0) for n in NAMES]
CODE = {c: i for i, c in enumerate(CODONS)}   # "AGT" -> 11


def parse(path):
    """the file's bases as fasta.inc reads them"""
    with open(path) as f:
        return [B.index(c) for ln in f if ln[:1] not in (">", ";")
                for c in ln.upper().replace("U", "T") if c in B]


def s64(v): return C.s64(v)


def idiv(a, b):
    """DIV as the machine does it"""
    a, b = s64(a), s64(b)
    if b == 0: return 0
    if b == -1: return -a & M64
    q = abs(a) // abs(b)
    return (q if (a < 0) == (b < 0) else -q) & M64


def imod(a, b):
    a, b = s64(a), s64(b)
    if b == 0 or b == -1: return 0
    r = abs(a) % abs(b)
    return (-r if a < 0 else r) & M64


class Well:
    """codonfall's well, its little stack and its score, played by the same rules"""

    def __init__(self, gene=None):
        self.g = [[0] * W for _ in range(H)]
        self.score = self.run = self.chain = 0
        self.level, self.grav = 1, 28
        self.ts, self.rs = [], []
        self.last, self.lastc, self.fizz, self.bonus, self.swept = 0, -1, 0, 0, 0
        self.mode, self.gene, self.gi = 0, gene, 0
        self.px, self.py, self.pb = W // 2, 0, 0
        self.q = [self.raw() for _ in range(NQ)]
        self.spawn()

    # --- the bases that come ---
    def raw(self):
        if not self.gene: return 0
        if self.gi >= len(self.gene): self.gi = 0
        b = self.gene[self.gi]; self.gi += 1
        return b

    def nextb(self):
        b = self.q.pop(0); self.q.append(self.raw())
        return b

    def ahead(self, k): return self.q[k]

    def spawn(self):
        self.pb, self.px, self.py = self.nextb(), W // 2, 0
        if self.g[0][self.px]: self.mode = 2

    # --- moving ---
    def moveby(self, d):
        nx = self.px + d
        if 0 <= nx < W and not self.g[self.py][nx]: self.px = nx

    def canfall(self): return self.py + 1 < H and not self.g[self.py + 1][self.px]

    def dropnow(self):
        while self.canfall(): self.py += 1
        self.land()

    def land(self):
        self.g[self.py][self.px] = self.pb + 1
        self.settle()
        if self.mode != 2: self.spawn()

    # --- reading the well ---
    def triple(self, r, c, d):
        """the codon of the three cells from here, or None"""
        cod = 0
        for k in range(3):
            v = self.g[r + d * k][c + (1 - d) * k]
            if v == 0 or v == SCAR: return None
            cod = cod * 4 + ALPHA[v - 1]
        return cod

    def find(self):
        """across first, left to right and top down; then down"""
        for d in (0, 1):
            for r in range(H - d * 2):
                for c in range(W - (1 - d) * 2):
                    cod = self.triple(r, c, d)
                    if cod is not None: return r, c, d, cod
        return None

    def settle(self):
        self.chain = 0
        while True:
            t = self.find()
            if t is None: return
            self.chain += 1
            self.resolve(*t)

    def resolve(self, r, c, d, cod):
        self.lastc, self.last, self.swept = cod, KINDS[cod], 0
        if self.last == 1:
            for k in range(3): self.g[r + d * k][c + (1 - d) * k] = SCAR
            return
        if self.last == 2:
            n = 0
            for i in range(H if d else W):
                rr, cc = (i, c) if d else (r, i)
                if self.g[rr][cc]: n += 1; self.g[rr][cc] = 0
            self.swept = n
            self.score += 5 * n * self.chain
            self.gravity()
            self.run += 1; self.levelup()
            return
        self.runcodon(cod)
        for k in range(3): self.g[r + d * k][c + (1 - d) * k] = 0
        self.gravity()
        self.score += 10 * self.chain + (0 if self.fizz else self.bonus)
        self.run += 1; self.levelup()

    def gravity(self):
        for c in range(W):
            col = [self.g[r][c] for r in range(H) if self.g[r][c]]
            for r in range(H): self.g[r][c] = 0
            for i, v in enumerate(col): self.g[H - len(col) + i][c] = v

    def levelup(self):
        self.level = self.run // 10 + 1
        self.grav = max(5, 28 - 2 * (self.level - 1))

    # --- the little stack machine ---
    def push(self, v):
        if len(self.ts) >= TSMAX: self.fizz = 1; return
        self.ts.append(v & M64)

    def pop(self):
        if not self.ts: self.fizz = 1; return 0
        return self.ts.pop()

    def runcodon(self, cod):
        self.fizz, self.bonus = 0, 0
        if NEEDS[cod] > len(self.ts): self.fizz = 1; return
        self.act(NAMES[cod], cod)
        if self.fizz: return
        if self.ts: self.bonus = abs(s64(self.ts[-1])) % 10

    def act(self, name, cod):
        t = self.ts
        if name == "LIT":                         # its number is the next codon waiting
            v = 0
            for b in self.q[:3]: v = v * 4 + ALPHA[b]
            self.push(v)
        elif name == "DUP": self.push(t[-1])
        elif name == "DROP": t.pop()
        elif name == "OVER": self.push(t[-2])
        elif name == "SWAP": t[-1], t[-2] = t[-2], t[-1]
        elif name == "ROT": t[-3], t[-2], t[-1] = t[-2], t[-1], t[-3]
        elif name == "PICK":
            n = s64(self.pop())
            if n < 0 or n >= len(t): self.fizz = 1
            else: self.push(t[len(t) - 1 - n])
        elif name == "TOR":
            if len(self.rs) >= RSMAX: self.fizz = 1
            else: self.rs.append(self.pop())
        elif name == "RFROM":
            if not self.rs: self.fizz = 1
            else: self.push(self.rs.pop())
        elif name == "START": pass
        elif name in ("NEG", "INV", "NOT"):
            a = self.pop()
            self.push({"NEG": -a, "INV": ~a, "NOT": int(a == 0)}[name])
        elif name == "UDIVMOD":
            b, a = self.pop(), self.pop()
            r, q = (a % b, a // b) if b else (0, 0)
            self.push(r); self.push(q)
        else:
            b, a = self.pop(), self.pop()
            self.push({"ADD": a + b, "SUB": a - b, "MUL": a * b,
                       "DIV": idiv(a, b), "MOD": imod(a, b),
                       "AND": a & b, "OR": a | b, "XOR": a ^ b,
                       "SHL": a << (b & 63), "SHR": a >> (b & 63),
                       "SAR": s64(a) >> (b & 63),
                       "EQ": int(a == b), "LT": int(s64(a) < s64(b)),
                       "GT": int(s64(a) > s64(b)), "ULT": int(a < b)}[name])

    # --- what the program should hold ---
    def cells(self):
        return bytes(v for row in self.g for v in row)


VARS = ("MODE SCORE CF_RUN CF_LEVEL CF_CHAIN CF_TSN CF_RSN CF_LAST CF_LASTC CF_FIZZ "
        "CF_BONUS CF_SWEPT CF_GI CF_PX CF_PY CF_PB CF_GRAV").split()


def start(line=f"codonfall /dna/small/{GENE}", blind=True, hold=True):
    g = Run(rig.READY, CODONFALL, line)
    if blind: g.blind().em.blind[g.at["CF_DRAW"]] = 0
    g.frames(2)
    if hold: g.set("CF_HOLD", 1)
    return g


class Pair:
    """the program and the Python well side by side, always the same"""

    def __init__(self, gene, line=None, blind=True):
        self.g = start(line or f"codonfall /dna/small/{GENE}", blind)
        self.w = Well(gene)
        self.bad = []
        self.keyn = self.g.var("CF_KEYN")

    # --- setting a well up ---
    def reset(self, ts=(), rs=()):
        """an empty well, the stack as given, the gene back at its start"""
        self.w = Well(self.w.gene)
        self.w.ts, self.w.rs = [v & M64 for v in ts], [v & M64 for v in rs]
        g = self.g
        for i in range(W * H): g.em.wr(CELLS + i, 1, 0)
        for i, b in enumerate(self.w.q): g.em.wr(g.at["CF_Q"] + i, 1, b)
        for n, v in (("MODE", 0), ("SCORE", 0), ("CF_RUN", 0), ("CF_LEVEL", 1), ("CF_CHAIN", 0),
                     ("CF_LAST", 0), ("CF_LASTC", -1), ("CF_FIZZ", 0), ("CF_BONUS", 0),
                     ("CF_SWEPT", 0), ("CF_GRAV", 28), ("CF_GI", self.w.gi),
                     ("CF_PX", self.w.px), ("CF_PY", self.w.py), ("CF_PB", self.w.pb),
                     ("CF_TSN", len(ts)), ("CF_RSN", len(rs))):
            g.set(n, v)
        for i, v in enumerate(ts): g.set("CF_TS", v & M64, i)
        for i, v in enumerate(rs): g.set("CF_RS", v & M64, i)

    def place(self, r, c, v):
        """one cell, in both"""
        self.w.g[r][c] = v
        self.g.em.wr(CELLS + r * W + c, 1, v)

    def row(self, r, c, bases):
        for k, b in enumerate(bases): self.place(r, c + k, b + 1)

    def column(self, r, c, bases):
        for k, b in enumerate(bases): self.place(r + k, c, b + 1)

    def piece(self, col, base):
        self.w.px, self.w.pb = col, base
        self.g.set("CF_PX", col); self.g.set("CF_PB", base)

    # --- playing ---
    def press(self, k):
        self.keyn = self.g.var("CF_KEYN")
        self.g.em.type(k.encode("latin-1"))
        self.g.wait(lambda: not self.g.em.inp.buf)
        self.g.wait(lambda: self.g.var("CF_KEYN") > self.keyn, chunk=800)
        self.g.frames(1)

    def drop(self, col=None, base=None):
        if col is not None: self.piece(col, self.w.pb if base is None else base)
        self.press(" ")
        self.w.dropnow()

    def check(self, what):
        got = [self.g.var(v) for v in VARS]
        want = [self.w.mode, self.w.score, self.w.run, self.w.level, self.w.chain,
                len(self.w.ts), len(self.w.rs), self.w.last, self.w.lastc, self.w.fizz,
                self.w.bonus, self.w.swept, self.w.gi, self.w.px, self.w.py, self.w.pb,
                self.w.grav]
        if got != want:
            self.bad.append((what, {k: v for k, v in zip(VARS, got) if v != want[VARS.index(k)]},
                             {k: want[VARS.index(k)] for k in VARS if self.g.var(k) != want[VARS.index(k)]}))
        if self.g.bytes(CELLS, W * H) != self.w.cells():
            self.bad.append((what + ": the well itself", self.show(self.g.bytes(CELLS, W * H)), self.show(self.w.cells())))
        ts = [self.g.var("CF_TS", i) for i in range(len(self.w.ts))]
        if ts != [s64(v) for v in self.w.ts]: self.bad.append((what + ": the stack", ts, [s64(v) for v in self.w.ts]))
        rs = [self.g.var("CF_RS", i) for i in range(len(self.w.rs))]
        if rs != [s64(v) for v in self.w.rs]: self.bad.append((what + ": what is held", rs, [s64(v) for v in self.w.rs]))
        return self

    def show(self, cells):
        return "|".join("".join("." if v == 0 else ("#" if v == SCAR else B[v - 1])
                                for v in cells[r * W:r * W + W]) for r in range(H))


def clone(w):
    """a copy of the well, to try a drop in"""
    n = Well.__new__(Well)
    n.__dict__.update(w.__dict__)
    n.g = [row[:] for row in w.g]
    n.ts, n.rs, n.q = list(w.ts), list(w.rs), list(w.q)
    return n


def best(w):
    """the column a player would choose: run a codon, scar nothing, keep the well low"""
    pick, mark = 0, None
    for c in range(W):
        if w.g[0][c]: continue
        t = clone(w); t.px = c; t.dropnow()
        scars = sum(r.count(SCAR) for r in t.g) - sum(r.count(SCAR) for r in w.g)
        filled = sum(1 for r in t.g for v in r if v)
        m = (t.score - w.score) * 4 + (t.run - w.run) * 10 - scars * 30 - filled
        if mark is None or m > mark: pick, mark = c, m
    return pick


def codon_of(name): return CODONS[NAMES.index(name)]


def bases_of(codon):
    """the three bases of a codon, as fasta.inc codes them"""
    return [B.index(c) for c in codon]


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_tables():
    """the program's own tables are the assembler's genetic code"""
    g = start(blind=True)
    names = g.bytes("CF_NAMES", 512)
    kinds = list(g.bytes("CF_KINDS", 64))
    needs = list(g.bytes("CF_NEEDS", 64))
    alpha = list(g.bytes("CF_ALPHA", 4))
    mine = [names[i * 8:i * 8 + 8].decode().strip() for i in range(64)]
    return [(mine == NAMES, f"the 64 opcodes, codon by codon, are CODON_TO_OP's ({mine[:3]} ... {mine[-1]})"),
            (kinds == KINDS, f"29 run, 3 stop, 32 scar: {kinds.count(0)}, {kinds.count(2)}, {kinds.count(1)}"),
            (needs == NEEDS, "what each opcode needs on the stack"),
            (alpha == ALPHA, "T C A G read in alphabetical order"),
            ([CODONS[i] for i, k in enumerate(kinds) if k == 2] == ["TAA", "TAG", "TGA"],
             "the stop codons are biology's own TAA, TAG and TGA (HALT, RET, WAIT)")]


def t_codons():
    """every one of the 64 codons, completed across with a stack of three under it"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    stack = (7, 13, 5)
    for cod, name in zip(CODONS, NAMES):
        b = bases_of(cod)
        p.reset(ts=stack)
        p.row(H - 1, 0, b[:2])
        p.drop(2, b[2])
        p.check(f"{cod} {name}")
    kinds = [p.g.var("CF_LAST")]
    return [(not p.bad, f"all 64 codons, every number as in Python {p.bad[:2] or ''}"),
            (kinds[0] in (0, 1, 2), "and the last of them left a kind behind")]


def t_stacks():
    """the same 64, on an empty stack (a stall), and on a deep one"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    stalls = 0
    for cod, name in zip(CODONS, NAMES):
        b = bases_of(cod)
        p.reset()
        p.row(H - 1, 0, b[:2])
        p.drop(2, b[2])
        p.check(f"{cod} {name} on an empty stack")
        if p.w.fizz: stalls += 1
    deep = tuple(range(1, 15))
    for cod, name in zip(CODONS, NAMES):
        b = bases_of(cod)
        p.reset(ts=deep, rs=(99, 100))
        p.row(H - 1, 0, b[:2])
        p.drop(2, b[2])
        p.check(f"{cod} {name} on a stack of 14")
    return [(not p.bad, f"the 64 codons on an empty stack and on a deep one {p.bad[:2] or ''}"),
            (stalls == sum(1 for n in NAMES if RUNS.get(n, 0) > 0) + 1,
             f"{stalls} of them stall with nothing to work on: the 26 that need a number, and RFROM with nothing held")]


def t_edges():
    """dividing by zero and by -1, a PICK too deep, a shift of 70, and a stack that fills"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    cases = [("DIV", (7, 0)), ("DIV", (-9, -1)), ("MOD", (-9, 4)), ("MOD", (9, -1)),
             ("UDIVMOD", (100, 7)), ("UDIVMOD", (100, 0)), ("SAR", (-64, 2)),
             ("SHR", (-64, 2)), ("SHL", (3, 70)), ("PICK", (5, 9)), ("PICK", (5, 0)),
             ("PICK", (5, -1)), ("SUB", (3, 10)), ("LT", (-2, 1)), ("ULT", (-2, 1)),
             ("NEG", (-7,)), ("INV", (0,)), ("ROT", (1, 2, 3)), ("RFROM", ())]
    for name, ts in cases:
        b = bases_of(codon_of(name))
        p.reset(ts=ts)
        p.row(H - 1, 0, b[:2])
        p.drop(2, b[2])
        p.check(f"{name} on {ts}")
    p.reset(ts=tuple(range(16)))                    # a full stack: LIT has nowhere to go
    b = bases_of(codon_of("LIT"))
    p.row(H - 1, 0, b[:2]); p.drop(2, b[2]); p.check("LIT on a full stack")
    full = p.w.fizz
    p.reset(rs=tuple(range(8)))                     # ... and a full hold
    b = bases_of(codon_of("TOR"))
    p.reset(ts=(4,), rs=tuple(range(8)))
    p.row(H - 1, 0, b[:2]); p.drop(2, b[2]); p.check("TOR with nowhere to hold it")
    return [(not p.bad, f"the awkward cases, every number as in Python {p.bad[:2] or ''}"),
            (full and p.w.fizz, "a full stack and a full hold both stall")]


def t_down():
    """a codon read downwards, and one read across winning over it"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    down = codon_of("ADD")                          # AAG downwards
    b = bases_of(down)
    p.reset(ts=(6, 8))
    p.column(H - 2, 5, b[1:])                       # the base that lands is the top one
    p.drop(5, b[0])
    p.check("ADD read down a column")
    r = [(not p.bad and p.w.lastc == CODE[down], f"three in a column are read top down ({down} = ADD) {p.bad[:1] or ''}"),
         (p.g.var("CF_FD") == 1, "and the program says it read downwards")]
    # a well where one base finishes both a row and a column: the row wins
    across = codon_of("MUL")                        # ATA across
    ab, dn = bases_of(across), bases_of(codon_of("DUP"))     # ... and AGT down
    p.reset(ts=(3, 4))
    for c in (0, 1):
        p.place(H - 1, c, SCAR); p.place(H - 2, c, SCAR)     # something to stand on
    p.row(H - 3, 0, ab[:2])                         # AT_ waiting for an A
    p.column(H - 2, 2, dn[1:])                      # _GT waiting for an A on top
    p.drop(2, ab[2])
    p.check("a row and a column at once")
    r.append((p.w.lastc == CODE[across] and p.g.var("CF_FD") == 0,
              f"across is read before down ({across} = MUL, not {codon_of('DUP')})"))
    r.append((not p.bad, f"and every number agrees {p.bad[:1] or ''}"))
    return r


def t_scar():
    """a codon no game can run hardens, and scar never makes a codon again"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    b = bases_of(codon_of("INT"))                   # ACA
    p.reset()
    p.row(H - 1, 0, b[:2])
    p.drop(2, b[2])
    p.check("INT scars")
    scars = p.g.bytes(CELLS + (H - 1) * W, 3)
    r = [(scars == bytes([SCAR] * 3), f"the three bases turn to scar: {list(scars)}"),
         (p.w.score == 0 and p.w.run == 0, "nothing is scored and no codon has run")]
    # three scars in a line are not a codon; a base landing beside them does nothing
    b2 = bases_of(codon_of("ADD"))
    p.row(H - 2, 0, b2[:2])
    p.drop(2, b2[2])
    p.check("a codon above the scar")
    r.append((p.w.run == 1 and p.g.bytes(CELLS + (H - 1) * W, 3) == bytes([SCAR] * 3),
              "a codon above it clears, and the scar stays"))
    r.append((not p.bad, f"every number as in Python {p.bad[:2] or ''}"))
    return r


def t_stops():
    """TAA, TAG and TGA sweep the row or the column they finish"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    r = []
    for name in ("HALT", "RET", "WAIT"):
        cod = codon_of(name); b = bases_of(cod)
        p.reset()
        for c in range(3, W): p.place(H - 1, c, 2)      # a bottom row of C, and scar in it
        p.place(H - 1, 7, SCAR)
        p.row(H - 1, 0, b[:2])
        p.drop(2, b[2])
        p.check(f"{cod} {name} across")
        r.append((p.w.swept == W and p.g.var("CF_SWEPT") == W,
                  f"{cod} ({name}) read across empties its whole row, scar and all: {p.w.swept} cells, {p.w.score} points"))
    cod = codon_of("RET"); b = bases_of(cod)
    p.reset()
    p.place(H - 1, 4, SCAR)                         # scar at the bottom of the column
    p.column(H - 3, 4, b[1:])                       # the base that lands is the top one
    p.drop(4, b[0])
    p.check(f"{cod} down")
    r.append((p.w.swept == 4 and p.g.var("CF_SWEPT") == 4, f"read down, it empties the column: {p.w.swept} cells"))
    r.append((not p.bad, f"every number as in Python {p.bad[:2] or ''}"))
    return r


def t_chain():
    """one base that clears twice: the second clear is worth double"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    # bottom row: A A G waiting (ADD), and above the third column a pair that meets after gravity
    add = bases_of(codon_of("ADD"))
    mul = bases_of(codon_of("MUL"))
    p.reset(ts=(2, 3, 4))
    p.row(H - 1, 0, add[:2])
    p.row(H - 2, 0, mul[:2])                        # A T above A A
    p.place(H - 2, 2, mul[2] + 1)                   # ... and the A that finishes MUL is already there
    p.drop(2, add[2])
    p.check("a chain of two")
    return [(p.w.chain == 2 and p.g.var("CF_CHAIN") == 2, f"the chain is {p.w.chain}"),
            (p.w.run == 2, f"two codons ran: {p.w.run}"),
            (not p.bad, f"every number as in Python {p.bad[:2] or ''}")]


def t_gravity():
    """what is above a cleared codon falls, column by column"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    b = bases_of(codon_of("ADD"))
    p.reset()
    p.row(H - 1, 0, b[:2])
    p.place(H - 2, 0, 2); p.place(H - 3, 0, 2)      # two C and a scar over the left-hand base
    p.place(H - 4, 0, SCAR)                         # (three bases in a column would be a codon)
    p.place(H - 2, 1, SCAR)
    p.drop(2, b[2])
    p.check("the tower falls")
    col = [p.g.bytes(CELLS + r * W, 1)[0] for r in range(H)]
    return [(col[-3:] == [SCAR, 2, 2] and sum(1 for v in col if v) == 3,
             f"what stood over it falls to the floor: {[v for v in col if v]}"),
            (p.g.bytes(CELLS + (H - 1) * W + 1, 1) == bytes([SCAR]), "the scar beside it falls too"),
            (not p.bad, f"every number as in Python {p.bad[:2] or ''}")]


def t_keys():
    """left, right, down, the walls, and pause"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    p.reset()
    for k in range(3):
        p.press(rig.LEFT); p.w.moveby(-1); p.check(f"left {k + 1}")
    for k in range(9):
        p.press(rig.RIGHT); p.w.moveby(1); p.check(f"right {k + 1}")
    r = [(p.w.px == W - 1 and p.g.var("CF_PX") == W - 1, f"it stops at the right-hand wall: {p.w.px}")]
    for k in range(20): p.press(rig.RIGHT); p.w.moveby(1)
    p.check("against the wall")
    p.press("A"); p.w.moveby(-1); p.check("A moves left")
    p.press("D"); p.w.moveby(1); p.check("D moves right")
    for k in range(4):
        p.press(rig.DOWN)
        if p.w.canfall(): p.w.py += 1
        else: p.w.land()
        p.check(f"down {k + 1}")
    r.append((p.w.py == 4 and p.g.var("CF_PY") == 4, f"down drops it a row at a time: {p.w.py}"))
    p.press("P")
    r.append((p.g.var("MODE") == 1, "P pauses"))
    before = p.g.var("CF_PX")
    p.press(rig.LEFT)
    r.append((p.g.var("CF_PX") == before, "and nothing moves while it is paused"))
    p.press("P")
    r.append((p.g.var("MODE") == 0, "P plays on"))
    p.press(rig.LEFT); p.w.moveby(-1); p.check("moving again")
    r.append((not p.bad, f"every number as in Python {p.bad[:2] or ''}"))
    return r


def t_fall():
    """with the clock going again, the base falls on its own and lands"""
    g = start(hold=False)
    g.set("CF_PX", 3)
    y = g.var("CF_PY")
    g.wait(lambda: g.var("CF_PY") > y, chunk=800)
    r = [(g.var("CF_PY") == y + 1, "the clock moves it down a row")]
    g.wait(lambda: g.var("CF_PY") == 0 and g.var("CF_RUN") + sum(g.bytes(CELLS, W * H)) > 0, chunk=800)
    cells = sum(1 for v in g.bytes(CELLS, W * H) if v)
    r.append((cells >= 1, f"it lands at the bottom and a new one starts: {cells} cell(s) in the well"))
    r.append((g.var("CF_GRAV") == 28 and g.var("CF_LEVEL") == 1, "level 1 falls every 28 ticks"))
    return r


def t_gene():
    """the bases are the gene's own, in order, and wrap round at its end"""
    gene = parse(os.path.join(SMALL, GENE))
    g = start()
    r = [(g.var("CF_GENE") == 1, "it knows it is playing a gene"),
         (g.var("CF_PB") == gene[0] and g.var("CF_GI") == NQ + 1,
          f"the first base is the gene's first ({B[gene[0]]}), and six more wait"),
         (list(g.bytes("CF_Q", NQ)) == gene[1:1 + NQ],
          f"the bases waiting are the ones that follow: {''.join(B[b] for b in gene[1:1 + NQ])}")]
    seen = [g.var("CF_PB")]
    for k in range(6):
        g.em.type(b" "); g.wait(lambda: not g.em.inp.buf); g.frames(2)
        seen.append(g.var("CF_PB"))
    r.append((seen == gene[:7], f"and they go on in order: {''.join(B[b] for b in seen)}"))
    g.set("CF_GI", len(gene) - 1)
    for k in range(3):
        g.em.type(b" "); g.wait(lambda: not g.em.inp.buf); g.frames(2)
    r.append((g.var("CF_GI") == 2 and list(g.bytes("CF_Q", NQ))[-2:] == gene[:2],
              "at the end of the gene it begins again"))
    g.em.type(b"q"); g.ended()                      # one program at a time
    d = start("codonfall")
    r.append((d.var("CF_GENE") == 0 and 0 <= d.var("CF_PB") <= 3,
              f"with no file the bases are dice ({B[d.var('CF_PB')]})"))
    d.em.type(b"q"); d.ended()
    return r


def t_game():
    """120 drops down a real gene, anywhere at all, every number compared after each one"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    p.reset()
    rnd = random.Random(20261226)
    for n in range(120):
        if p.w.mode == 2: break
        p.drop(rnd.randrange(W))
        p.check(f"drop {n + 1}")
        if p.bad: break
    cells = p.g.bytes(CELLS, W * H)
    filled = sum(1 for v in cells if v)
    return [(not p.bad, f"120 drops where the dice say, every number as in Python {p.bad[:2] or ''}"),
            (p.w.run >= 8, f"{p.w.run} codons ran, score {p.w.score}, level {p.w.level}"),
            (filled > 40, f"dropping anywhere fills the well: {filled} cells, {sum(1 for v in cells if v == SCAR)} of them scar")]


def t_bot():
    """a player who looks where each base would go: far more codons, far less scar"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    p.reset()
    for n in range(120):
        if p.w.mode == 2: break
        p.drop(best(p.w))
        p.check(f"drop {n + 1}")
        if p.bad: break
    cells = p.g.bytes(CELLS, W * H)
    filled = sum(1 for v in cells if v)
    scars = sum(1 for v in cells if v == SCAR)
    return [(not p.bad, f"120 drops chosen with care, every number as in Python {p.bad[:2] or ''}"),
            (p.w.run >= 30, f"{p.w.run} codons ran, score {p.w.score}, level {p.w.level}"),
            (p.w.mode == 0 and filled < 80, f"and the well is still playable: {filled} cells, {scars} of them scar")]


def t_over():
    """a well that fills ends the game, and a key begins it again"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    p.reset()
    col = W // 2
    for r in range(H):                              # a tower of scar in the middle column
        p.place(r, col, SCAR)
    p.g.set("CF_PX", col); p.w.px = col
    p.press(" ")
    p.w.dropnow()
    p.check("the well is full")
    r = [(p.g.var("MODE") == 2, "the game is over when a base has nowhere to start"),
         (p.w.mode == 2, "and Python says the same")]
    p.press("X")
    r.append((p.g.var("MODE") == 0 and p.g.var("SCORE") == 0 and sum(p.g.bytes(CELLS, W * H)) == 0,
              "a key empties the well and begins again"))
    return r


def t_quit():
    """Q ends it and says how it went"""
    gene = parse(os.path.join(SMALL, GENE))
    p = Pair(gene)
    p.reset(ts=(1, 2))
    b = bases_of(codon_of("ADD"))
    p.row(H - 1, 0, b[:2]); p.drop(2, b[2]); p.check("one codon")
    p.g.em.type(b"q"); p.g.ended()
    said = p.g.said()
    return [("codons run 1" in said, f"Q says how it went: {said.strip()[:70]!r}"),
            ("score" in said and "level 1" in said, "with the score and the level")]


def t_picture():
    """the well is really drawn: the cells are the colours of their bases"""
    g = start(blind=False, hold=True)
    for i in range(W * H): g.em.wr(CELLS + i, 1, 0)
    for c, v in enumerate((1, 2, 3, 4, SCAR)): g.em.wr(CELLS + (H - 1) * W + c, 1, v)
    g.set("CF_PX", 8); g.set("CF_PB", 0)
    g.set("CF_STALE", 1); g.frames(3)
    pic = g.picture()
    cs, x0, y0 = g.var("CF_CS"), g.var("CF_X0"), g.var("CF_Y0")
    want = [0x4FC3F7, 0xFFD54F, 0x66BB6A, 0xEF5350, 0x55607A]
    got = [pic[y0 + (H - 1) * cs + 2][x0 + c * cs + 2] for c in range(5)]
    piece = pic[y0 + g.var("CF_PY") * cs + cs - 3][x0 + 8 * cs + 2]
    ink = [pic[y0 + (H - 1) * cs + y][x0 + 2 * cs + x] for y in range(cs) for x in range(cs)]
    return [(got == want, f"T C A G and scar are drawn in their own colours: {[hex(v) for v in got]}"),
            (piece == want[0], f"the falling base is drawn where it is: {hex(piece)}"),
            (ink.count(0x0E1024) > 8 and g.var("CF_LS") >= 1,
             f"the base's letter is written in it ({ink.count(0x0E1024)} dots of ink, letters {g.var('CF_LS')}x)"),
            (cs >= 3 and x0 > 0, f"a cell is {cs} dots on a screen {len(pic[0])} wide")]


def t_asm(): return rig.builds(rig.READY, "codonfall")


def boot():
    files = {"dna/small/" + GENE: open(os.path.join(SMALL, GENE), "rb").read()}
    rig.READY = rig.ready([CODONFALL], files, video=(640, 480),
                          sources=("codonfall.aa", "fasta.inc", "ui.inc", "play.inc", "hiscore.inc"))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
