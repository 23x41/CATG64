#!/usr/bin/env python3
"""Tests tank (examples/apps/tank.aa) and the genome machine under it (examples/apps/soup.inc).

The whole soup is kept a second time in Python -- the thousand cells, who owns each one,
every creature's genome, instruction pointer, stack, registers, energy, age, generation
and child buffer, and the dice that decide its mutations -- and the two are compared after
every tick: the ancestor replicating with no mutation at all, and a soup left to mutate
for hundreds of ticks until strains of several lengths are living in it at once.  Each of
the 64 codons is also run on its own, on a genome written for the purpose, and the tables
in soup.inc are held equal to OPDEF in CATG64.py.

    python3 tests/tanktest.py              (all of it, side by side)
    python3 tests/tanktest.py ancestor     (one test)
"""
import os, sys
import rig
from rig import APPS, Run
import CATG64 as C

TANK = os.path.join(APPS, "tank.aa")
ALPHA = "ACGT"
M64 = 2 ** 64 - 1

def tri(i): return ALPHA[i >> 4] + ALPHA[(i >> 2) & 3] + ALPHA[i & 3]
NAMES = [C.CODON_TO_OP[tri(i)] for i in range(64)]
OPC = {n: i for i, n in enumerate(NAMES)}

CELLS, MAX, GMAX, GMIN = 1024, 48, 64, 4
TSN, RSN, REGN = 16, 8, 8
SLICE, EMAX, DIVC, AGEMAX = 6, 500, 30, 4000
FREE = 255
START = OPC["START"]

# the 34 soup.inc runs itself, and what each wants on the stack
CORE = {"LIT": 0, "DUP": 1, "DROP": 1, "SWAP": 2, "OVER": 2, "ROT": 3, "PICK": 1,
        "TOR": 1, "RFROM": 0, "ADD": 2, "SUB": 2, "MUL": 2, "DIV": 2, "MOD": 2,
        "UDIVMOD": 2, "NEG": 1, "AND": 2, "OR": 2, "XOR": 2, "INV": 1, "SHL": 2,
        "SHR": 2, "SAR": 2, "EQ": 2, "LT": 2, "GT": 2, "ULT": 2, "NOT": 1,
        "START": 0, "JMP": 1, "JZ": 2, "JNZ": 2, "CALL": 1, "RET": 0}
# and the 13 the tank gives a meaning of its own
HOST = {"FETCH": 1, "STORE": 2, "FETCH8": 1, "STORE8": 2, "FETCH16": 1, "STORE16": 2,
        "MOVE": 2, "FILL": 1, "HALT": 0, "WAIT": 0, "INB": 1}
NEEDS = {**CORE, **HOST}

def gene(*words):
    return [OPC[w] if isinstance(w, str) else w for w in words]

ANCESTOR = gene("LIT", 1, "INB", "LIT", 0, "STORE",          # r0 = my length
                "LIT", 0, "FETCH", "FILL",                   # a child that long
                "LIT", 0, "LIT", 1, "STORE",                 # r1 = 0
                "LIT", 1, "FETCH", "DUP", "MOVE",            # copy codon r1
                "LIT", 1, "FETCH", "LIT", 1, "ADD", "LIT", 1, "STORE",
                "LIT", 1, "FETCH", "LIT", 0, "FETCH", "LT", "LIT", 15, "JNZ",
                "HALT")

FIELDS = ("ALIVE", "ORG", "LEN", "IP", "EN", "AGE", "GEN", "STR", "CORG", "CLEN",
          "COPD", "SN", "RN", "BORN", "STALLS")


def idiv(a, b):
    if b == 0: return 0
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
def imod(a, b): return 0 if b == 0 else a - idiv(a, b) * b


class Bug:
    __slots__ = ("org len ip energy age gen strain corg clen copied sn rn "
                 "born alive stalls stack rs reg").split()


class Tank:
    """the tank, by the same rules as tank.aa"""

    def __init__(self, seed=1, mut=64, ancestor=ANCESTOR):
        self.seed, self.mut, self.anc = seed, mut, list(ancestor)
        self.reset()

    # --- the dice of soup.inc ---
    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n

    def hash(self, org, n):
        h = 2166136261
        for k in range(n): h = (h ^ self.mem[org + k]) * 16777619 & 0xFFFFFFFF
        return (h ^ h >> 16) & 0xFFFF

    def reset(self):
        self.mem, self.own = [0] * CELLS, [FREE] * CELLS
        self.bugs = [None] * MAX
        self.tick = self.births = self.deaths = self.muts = self.popn = self.next = 0
        for at in (0, CELLS // 2): self.place(self.anc, at)

    def place(self, g, at, gen=0):
        i = self.freeslot(-1)
        for k, c in enumerate(g): self.mem[at + k], self.own[at + k] = c, i
        b = self.bugs[i] = Bug()
        b.org, b.len, b.energy, b.gen = at, len(g), EMAX, gen
        self.newborn(b)
        b.strain = self.hash(at, len(g))
        return i

    def newborn(self, b):
        b.ip = b.age = b.clen = b.copied = b.sn = b.rn = b.stalls = 0
        b.corg, b.alive, b.born = -1, 1, self.tick
        b.stack, b.rs, b.reg = [0] * TSN, [0] * RSN, [0] * REGN
        self.popn += 1

    def freeslot(self, but):
        for i in range(MAX):
            if self.bugs[i] is None or not self.bugs[i].alive: return i
        return self.reap(but)

    def reap(self, but):
        best, bage = -1, -1
        for i in range(MAX):
            b = self.bugs[i]
            if b is not None and b.alive and i != but and b.age > bage: best, bage = i, b.age
        if best >= 0: self.kill(best)
        return best

    def kill(self, i):
        b = self.bugs[i]
        if b is None or not b.alive: return
        b.alive = 0; self.popn -= 1; self.deaths += 1
        for k in range(CELLS):
            if self.own[k] == i: self.own[k] = FREE

    def alloc(self, i, n):
        n = max(GMIN, min(GMAX, n))
        for _try in range(5):
            for s in range(CELLS):
                at = (self.next + s) % CELLS
                if at + n > CELLS: continue
                if all(self.own[at + k] == FREE for k in range(n)):
                    self.next = (at + n) % CELLS
                    for k in range(n): self.own[at + k], self.mem[at + k] = i, START
                    return at
            if self.reap(i) < 0: return -1
        return -1

    # --- a creature's stack ---
    def push(self, b, v):
        if b.sn >= TSN: self.stall = 1; return
        b.stack[b.sn] = C.s64(v); b.sn += 1
    def take(self, b):
        if b.sn <= 0: self.stall = 1; return 0
        b.sn -= 1; return b.stack[b.sn]
    def wrap(self, b, off): return off % b.len
    def cell(self, b, off): return self.mem[b.org + self.wrap(b, off)]
    def nextc(self, b):
        c = self.cell(b, b.ip); b.ip = self.wrap(b, b.ip + 1); return c

    def step(self, i):
        """one codon of creature i; 0 when it is dead or resting"""
        b = self.bugs[i]
        self.stall, cost, yields = 0, 1, 0
        c = self.nextc(b)
        op = NAMES[c]
        if b.sn < NEEDS.get(op, 0):
            self.stall = 1
        elif op == "LIT": self.push(b, self.nextc(b))
        elif op == "DUP": self.push(b, b.stack[b.sn - 1])
        elif op == "DROP": b.sn -= 1
        elif op == "SWAP": b.stack[b.sn-1], b.stack[b.sn-2] = b.stack[b.sn-2], b.stack[b.sn-1]
        elif op == "OVER": self.push(b, b.stack[b.sn - 2])
        elif op == "ROT":
            x, y, z = b.stack[b.sn-3], b.stack[b.sn-2], b.stack[b.sn-1]
            b.stack[b.sn-3], b.stack[b.sn-2], b.stack[b.sn-1] = y, z, x
        elif op == "PICK":
            n = self.take(b)
            if 0 <= n < b.sn: self.push(b, b.stack[b.sn - 1 - n])
            else: self.stall = 1
        elif op == "TOR":
            if b.rn >= RSN: self.stall = 1
            else: b.rs[b.rn] = self.take(b); b.rn += 1
        elif op == "RFROM":
            if b.rn <= 0: self.stall = 1
            else: b.rn -= 1; self.push(b, b.rs[b.rn])
        elif op in ARITH: ARITH[op](self, b)
        elif op == "JMP": b.ip = self.wrap(b, self.take(b))
        elif op == "JZ":
            at = self.take(b)
            if not self.take(b): b.ip = self.wrap(b, at)
        elif op == "JNZ":
            at = self.take(b)
            if self.take(b): b.ip = self.wrap(b, at)
        elif op == "CALL":
            if b.rn >= RSN: self.stall = 1
            else:
                at = self.wrap(b, self.take(b))
                b.rs[b.rn] = b.ip; b.rn += 1; b.ip = at
        elif op == "RET":
            if b.rn <= 0: self.stall = 1
            else: b.rn -= 1; b.ip = self.wrap(b, b.rs[b.rn])
        elif op == "FETCH": self.push(b, b.reg[self.take(b) & 7])
        elif op == "STORE":
            r = self.take(b) & 7; b.reg[r] = self.take(b)
        elif op == "FETCH8": self.push(b, self.cell(b, self.take(b)))
        elif op == "STORE8":
            cost = 2; off = self.take(b)
            self.mem[b.org + self.wrap(b, off)] = self.take(b) & 63
        elif op == "FETCH16":
            off = self.take(b)
            self.push(b, self.mem[b.corg + off % b.clen] if b.corg >= 0 else 0)
        elif op == "STORE16":
            cost = 2; off = self.take(b); v = self.take(b) & 63
            if b.corg >= 0: self.mem[b.corg + off % b.clen] = v
        elif op == "MOVE":                                    # COPY
            cost = 2; dst, src = self.take(b), self.take(b)
            if b.corg < 0: self.stall = 1
            else:
                v = self.cell(b, src)
                if self.mut and self.rnd(self.mut) == 0:
                    v = self.rnd(64); self.muts += 1
                self.mem[b.corg + dst % b.clen] = v; b.copied += 1
        elif op == "FILL":                                    # ALLOC
            n = max(GMIN, min(GMAX, self.take(b)))
            if n >= b.energy: self.stall = 1
            else:
                if b.corg >= 0:
                    for k in range(b.clen): self.own[b.corg + k] = FREE
                    b.corg, b.clen = -1, 0
                at = self.alloc(i, n)
                if at < 0: self.stall = 1
                else: b.corg, b.clen, b.copied, cost = at, n, 0, n
        elif op == "HALT":                                    # DIVIDE
            if b.corg < 0 or b.copied < b.clen or b.energy < 2 * DIVC: self.stall = 1
            else:
                j = self.freeslot(i)
                for k in range(b.clen): self.own[b.corg + k] = j
                ch = self.bugs[j] = Bug()
                ch.org, ch.len, ch.gen = b.corg, b.clen, b.gen + 1
                ch.energy = (b.energy - DIVC) // 2
                self.newborn(ch)
                ch.strain = self.hash(ch.org, ch.len)
                self.births += 1
                cost = DIVC + ch.energy
                b.corg, b.clen, b.copied = -1, 0, 0
        elif op == "WAIT": yields = 1
        elif op == "INB":                                     # SENSE
            w = self.take(b) & 7
            if w == 0: v = b.energy
            elif w == 1: v = b.len
            elif w == 2: v = self.popn
            elif w == 3: v = self.rnd(64)
            elif w == 4: v = b.age
            elif w == 5: v = self.own.count(FREE)
            elif w == 6: v = b.gen
            else: v = b.copied
            self.push(b, v)
        if self.stall: b.stalls += 1
        b.energy -= cost
        if b.energy <= 0: self.kill(i); return 0
        return not yields

    def run(self, ticks=1):
        for _ in range(ticks):
            self.tick += 1
            for i in range(MAX):
                b = self.bugs[i]
                if b is None or not b.alive or b.born == self.tick: continue
                b.energy = min(EMAX, b.energy + b.len // 4); b.age += 1
                if b.age > AGEMAX: self.kill(i); continue
                for _s in range(SLICE):
                    if not b.alive or not self.step(i): break


def _bin(f):
    def g(self, b):
        y, x = self.take(b), self.take(b); self.push(b, C.s64(f(x, y)))
    return g
ARITH = {
    "ADD": _bin(lambda a, b: a + b), "SUB": _bin(lambda a, b: a - b),
    "MUL": _bin(lambda a, b: a * b), "DIV": _bin(idiv), "MOD": _bin(imod),
    "AND": _bin(lambda a, b: a & b), "OR": _bin(lambda a, b: a | b),
    "XOR": _bin(lambda a, b: a ^ b), "SHL": _bin(lambda a, b: a << (b & 63)),
    "SHR": _bin(lambda a, b: (a & M64) >> (b & 63)), "SAR": _bin(lambda a, b: a >> (b & 63)),
    "EQ": _bin(lambda a, b: int(a == b)), "LT": _bin(lambda a, b: int(a < b)),
    "GT": _bin(lambda a, b: int(a > b)), "ULT": _bin(lambda a, b: int((a & M64) < (b & M64))),
    "NEG": lambda s, b: s.push(b, -s.take(b)), "INV": lambda s, b: s.push(b, ~s.take(b)),
    "NOT": lambda s, b: s.push(b, int(not s.take(b))),
    "UDIVMOD": lambda s, b: (lambda y, x: [s.push(b, (x & M64) % (y & M64) if y else 0),
                                           s.push(b, (x & M64) // (y & M64) if y else 0)])(s.take(b), s.take(b)),
    "START": lambda s, b: None,
}


# ---------------------------------------------------------------------
# the program, and the two held side by side
# ---------------------------------------------------------------------
def boot():
    rig.READY = rig.ready([TANK], {"gene.fa": b">a genome\n" + anc_fa(ANCESTOR) + b"\n"},
                          sources=("tank.aa", "fasta.inc", "ui.inc", "play.inc", "soup.inc"))

def anc_fa(g):
    return "".join(tri(c) for c in g).encode()


class Live(rig.Game):
    """tank, held still, stepped a tick at a time"""
    def __init__(self, line="tank", seed=1, mut=64, em=None):
        super().__init__(TANK, line, em=em)
        self.set("TK_HOLD", 1)
        self.set("SO_SEED", seed); self.set("TK_MUT", mut)
        self.t = Tank(seed=seed, mut=mut)

    def tick(self, n=1):
        for _ in range(n):
            was = self.var("TICKN")
            self.set("TK_UPTO", was + 1)
            self.wait(lambda: self.var("TICKN") > was, chunk=800)
            self.t.run(1)

    def mem(self): return list(self.bytes("TK_MEM", CELLS))
    def own(self): return list(self.bytes("TK_OWN", CELLS))

    def differs(self):
        """what the two disagree about, if anything"""
        t = self.t
        if self.mem() != t.mem: return f"tick {t.tick}: the cells differ"
        if self.own() != t.own: return f"tick {t.tick}: who owns which cell differs"
        for n, want in (("TK_POP", t.popn), ("TK_BIRTHS", t.births),
                        ("TK_DEATHS", t.deaths), ("TK_MUTS", t.muts),
                        ("TK_NEXT", t.next), ("SO_SEED", t.seed), ("TICKN", t.tick)):
            got = self.var(n) if n != "SO_SEED" else self.var(n) & M64
            if got != (want & M64 if n == "SO_SEED" else want):
                return f"tick {t.tick}: {n} is {got}, not {want}"
        for i in range(MAX):
            b = t.bugs[i]
            got = {f: self.var("TK_" + f, i) for f in FIELDS}
            if b is None:
                if got["ALIVE"]: return f"tick {t.tick}: creature {i} is alive, and should not be"
                continue
            want = {"ALIVE": b.alive, "ORG": b.org, "LEN": b.len, "IP": b.ip,
                    "EN": b.energy, "AGE": b.age, "GEN": b.gen, "STR": b.strain,
                    "CORG": b.corg, "CLEN": b.clen, "COPD": b.copied, "SN": b.sn,
                    "RN": b.rn, "BORN": b.born, "STALLS": b.stalls}
            for f in FIELDS:
                if got[f] != want[f]:
                    return f"tick {t.tick}: creature {i} {f} is {got[f]}, not {want[f]}"
            if not b.alive: continue
            for k in range(b.sn):
                if self.var("TK_STK", i * TSN + k) != b.stack[k]:
                    return f"tick {t.tick}: creature {i} holds {self.var('TK_STK', i*TSN+k)} at {k}, not {b.stack[k]}"
            for k in range(REGN):
                if self.var("TK_REG", i * REGN + k) != b.reg[k]:
                    return f"tick {t.tick}: creature {i} register {k} differs"
            for k in range(b.rn):
                if self.var("TK_RS", i * RSN + k) != b.rs[k]:
                    return f"tick {t.tick}: creature {i} return stack {k} differs"
        return ""

    def install(self, i, genome, at=700, **fields):
        """creature i, with this genome, in both tanks"""
        t = self.t
        b = t.bugs[i] = Bug()
        for k in range(CELLS):
            if t.own[k] == i: t.own[k] = FREE
        for k, c in enumerate(genome):
            t.mem[at + k], t.own[at + k] = c, i
        b.org, b.len, b.energy, b.gen = at, len(genome), 400, 0
        t.newborn(b)
        b.born = -1
        b.strain = t.hash(at, len(genome))
        for f, v in fields.items(): setattr(b, f, v)
        for k in range(CELLS):
            self.em.wr(self.at["TK_MEM"] + k, 1, t.mem[k])
            self.em.wr(self.at["TK_OWN"] + k, 1, t.own[k])
        pairs = {"ALIVE": 1, "ORG": b.org, "LEN": b.len, "IP": b.ip, "EN": b.energy,
                 "AGE": b.age, "GEN": b.gen, "STR": b.strain, "CORG": b.corg,
                 "CLEN": b.clen, "COPD": b.copied, "SN": b.sn, "RN": b.rn,
                 "BORN": b.born, "STALLS": b.stalls}
        for f, v in pairs.items(): self.set("TK_" + f, v, i)
        for k in range(TSN): self.set("TK_STK", b.stack[k] if k < len(b.stack) else 0, i * TSN + k)
        for k in range(REGN): self.set("TK_REG", b.reg[k], i * REGN + k)
        for k in range(RSN): self.set("TK_RS", b.rs[k], i * RSN + k)
        self.set("TK_POP", t.popn)


def alone(p, keep=()):
    """nothing in the soup but the creatures named"""
    t = p.t
    for i in range(MAX):
        if i in keep: continue
        if t.bugs[i] is not None and t.bugs[i].alive:
            t.bugs[i].alive = 0; t.popn -= 1
            for k in range(CELLS):
                if t.own[k] == i: t.own[k] = FREE
        p.set("TK_ALIVE", 0, i)
    for k in range(CELLS):
        p.em.wr(p.at["TK_OWN"] + k, 1, t.own[k])
    p.set("TK_POP", t.popn)
    p.t.deaths = p.var("TK_DEATHS")


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_tables():
    """soup.inc's tables are CATG64.py's own"""
    p = rig.Game(TANK, "tank")
    out = []
    needs = list(p.bytes("SO_NEEDS", 64))
    out.append((needs == [NEEDS.get(NAMES[c], 0) for c in range(64)],
                "SO_NEEDS says what each of the 64 opcodes wants on the stack"))
    names = p.bytes("SO_NAMES", 64 * 8).decode("latin-1")
    out.append((all(names[8*c:8*c+8].strip() == NAMES[c] for c in range(64)),
                "SO_NAMES holds the 64 opcode names, as OPDEF spells them"))
    acts = [C.s64(p.em.rd(p.at["SO_ACTS"] + 8 * c, 8)) for c in range(64)]
    host = p.at["SO_HOST"]
    out.append((all((acts[c] == host) == (NAMES[c] not in CORE) for c in range(64)),
                f"{len(CORE)} codons run in the core and the other {64-len(CORE)} go to the host"))
    anc = list(p.bytes("TK_ANC", len(ANCESTOR)))
    out.append((anc == ANCESTOR and p.var("TK_AN") == len(ANCESTOR),
                f"the ancestor is {len(ANCESTOR)} codons: {''.join(tri(c) for c in ANCESTOR)[:24]}..."))
    out.append((all(0 <= c < 64 for c in anc), "and every codon of it is an opcode"))
    p.quit()
    return out

def t_ancestor():
    """with no mutation at all, the ancestor and its children, tick by tick"""
    p = Live(mut=0)
    out = [p.differs() == "" and (True, "the soup starts as it should") or (False, p.differs())]
    for _ in range(90):
        p.tick(4)
        d = p.differs()
        if d: return out + [(False, d)]
    out.append((p.t.births >= 4, f"{p.t.births} born and {p.t.deaths} dead by tick {p.t.tick}, "
                                 f"{p.t.popn} alive, all of them the same genome"))
    out.append((len({b.strain for b in p.t.bugs if b and b.alive}) == 1,
                "without mutation there is only ever the one strain"))
    out.append(p.sane())
    p.quit()
    return out

def t_mutants():
    """a soup left to mutate: the dice, the strains and the deaths all agree"""
    p = Live(mut=32, seed=7)
    for _ in range(100):
        p.tick(4)
        d = p.differs()
        if d: return [(False, d)]
    t = p.t
    lens = {b.len for b in t.bugs if b and b.alive}
    out = [(True, f"tick {t.tick}: {t.popn} alive, {t.births} born, {t.deaths} dead, "
                  f"{t.muts} mutations, lengths {sorted(lens)}")]
    out.append((t.muts > 10, "mutations happened, and both tanks made the same ones"))
    out.append((len({b.strain for b in t.bugs if b and b.alive}) > 1,
                "more than one strain is alive at the end"))
    out.append(p.sane())
    p.quit()
    return out

def t_opcodes():
    """every one of the 64 codons, on a genome written around it"""
    p = Live(mut=0)
    alone(p)
    bad = []
    for c in range(64):
        g = gene("LIT", 5, "LIT", 3, c) + [START] * 3
        p.install(0, g, at=700, energy=400)
        p.install(1, gene("LIT", 9, "LIT", 2, c) + [START] * 3, at=800, energy=400,
                  corg=900, clen=8, copied=0)
        for k in range(8): p.em.wr(p.at["TK_MEM"] + 900 + k, 1, START)
        for k in range(8): p.t.mem[900 + k] = START
        for k in range(900, 908): p.em.wr(p.at["TK_OWN"] + k, 1, 1); p.t.own[k] = 1
        p.tick(1)
        d = p.differs()
        if d: bad.append(f"{tri(c)} {NAMES[c]}: {d}")
    return [(not bad, f"all 64 codons run the same on both: {'; '.join(bad[:3])}"
             if bad else "all 64 codons leave the stack, the genome and the energy the same")]

def t_sense():
    """SENSE tells a creature about itself"""
    p = Live(mut=0)
    alone(p)
    g = gene("LIT", 0, "INB", "LIT", 1, "INB", "LIT", 2, "INB", "LIT", 4, "INB",
             "LIT", 6, "INB", "LIT", 7, "INB", "WAIT")
    p.install(0, g, at=600, energy=321, age=12, gen=5, copied=3)
    p.tick(4)                     # six codons a tick, and a sense is two of them
    d = p.differs()
    if d: return [(False, d)]
    got = [p.var("TK_STK", k) for k in range(6)]
    out = [(True, "the six senses answer as the model says"),
           (got[1] == len(g), f"SENSE 1 is the genome's own length ({got[1]})"),
           (got[2] == 1, "SENSE 2 is how many are alive, and it is alone"),
           (13 <= got[3] <= 16 and got[4] == 5, f"SENSE 4 is its age ({got[3]}) and SENSE 6 its generation ({got[4]})"),
           (got[5] == 3, "SENSE 7 is how many codons it has copied")]
    p.quit()
    return out

def t_divide():
    """a creature that allocates, copies and divides, step by step"""
    p = Live(mut=0)
    alone(p)
    p.install(0, ANCESTOR, at=300, energy=500)
    p.tick(120)
    d = p.differs()
    if d: return [(False, d)]
    t = p.t
    kids = [i for i, b in enumerate(t.bugs) if b and b.alive and b.gen == 1]
    out = [(len(kids) >= 1, f"the ancestor has divided: {len(kids)} child of generation 1")]
    if kids:
        ch = t.bugs[kids[0]]
        same = [t.mem[ch.org + k] for k in range(ch.len)] == ANCESTOR
        out.append((same, "and the child is the ancestor again, codon for codon"))
        out.append((ch.energy > 0 and t.bugs[0].energy > 0,
                    f"the energy was shared: {t.bugs[0].energy} to the parent, {ch.energy} to the child"))
    out.append(p.sane())
    p.quit()
    return out

def t_genefile():
    """tank FILE starts the soup from a genome on the disk"""
    p = rig.Game(TANK, "tank gene.fa")
    anc = list(p.bytes("TK_ANC", len(ANCESTOR)))
    out = [(p.var("TK_AN") == len(ANCESTOR) and anc == ANCESTOR,
            "the file's bases are read three at a time, as the codons they are")]
    out.append((p.var("TK_POP") == 2, "and two of it are put in the soup"))
    p.quit()
    return out

def t_save():
    """W writes the commonest genome as FASTA, and it can be read back"""
    p = Live(mut=0)
    p.tick(30)
    p.key("W", 2)
    p.frames(2)
    try: f = p.file("tank.fa")
    except Exception as e: return [(False, f"tank.fa was not written: {e}")]
    text = f.decode("latin-1")
    body = "".join(ln for ln in text.splitlines() if not ln.startswith(">"))
    out = [(text.startswith(">tank strain "), f"it starts with a title line: {text.splitlines()[0]!r}")]
    out.append((body == "".join(tri(c) for c in ANCESTOR),
                f"and holds the ancestor's {len(ANCESTOR)} codons as {len(body)} bases"))
    p.quit()
    return out

def t_keys():
    """pause, speed, mutation rate and a new soup"""
    p = rig.Game(TANK, "tank")
    p.set("TK_HOLD", 1)
    out = []
    p.key(" ", 2); out.append((p.var("MODE") == 1, "space pauses it"))
    p.key(" ", 2); out.append((p.var("MODE") == 0, "and space again plays on"))
    was = p.var("TK_SPEED")
    p.key("F", 2); out.append((p.var("TK_SPEED") == was * 2, "F doubles the speed"))
    p.key("S", 2); p.key("S", 2); out.append((p.var("TK_SPEED") == was // 2, "S halves it"))
    rates = []
    for _ in range(6):
        p.key("M", 2); rates.append(p.var("TK_MUT"))
    out.append((sorted(rates) == [0, 16, 32, 64, 128, 256],
                f"M goes round the mutation rates {rates}"))
    p.set("TK_UPTO", 20); p.wait(lambda: p.var("TICKN") >= 20, chunk=800)
    p.set("TK_UPTO", 0); p.key("R", 2)
    out.append((p.var("TICKN") == 0 and p.var("TK_POP") == 2, "R starts a new soup"))
    p.quit()
    return out

def t_picture():
    """the soup is drawn: a cell in a creature's colour, free cells dark"""
    p = rig.Game(TANK, "tank", blind=False)
    p.set("TK_HOLD", 1)
    p.frames(2)
    pic = p.picture()
    cs, x0, y0 = p.var("TK_CS"), p.var("TK_X0"), p.var("TK_Y0")
    own = list(p.bytes("TK_OWN", CELLS))
    def at(cell):
        return pic[y0 + (cell // 32) * cs + cs // 2][x0 + (cell % 32) * cs + cs // 2]
    live = [c for c in range(CELLS) if own[c] != FREE]
    free = [c for c in range(CELLS) if own[c] == FREE]
    pal = [C.s64(p.em.rd(p.at["TK_PAL"] + 8 * k, 8)) for k in range(12)]
    strain = p.var("TK_STR", own[live[0]])
    out = [(at(live[0]) == pal[strain % 12],
            f"cell {live[0]} is drawn in its strain's colour {pal[strain % 12]:#08x}")]
    out.append((at(free[-1]) == 0x0A0C18, "and a free cell is the colour of empty soup"))
    out.append((cs >= 2 and x0 > 0, f"the soup is {cs} dots a cell"))
    p.quit()
    return out

def t_builds():
    """the OS's own assembler builds it too"""
    return rig.builds(rig.READY, "tank")


TESTS = {"tables": t_tables, "ancestor": t_ancestor, "mutants": t_mutants,
         "opcodes": t_opcodes, "sense": t_sense, "divide": t_divide,
         "genefile": t_genefile, "save": t_save, "keys": t_keys,
         "picture": t_picture, "builds": t_builds}

if __name__ == "__main__":
    rig.main(TESTS, boot)
