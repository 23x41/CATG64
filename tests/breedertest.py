#!/usr/bin/env python3
"""Tests breeder (examples/apps/breeder.aa): a genetic algorithm over codon genomes.

The whole breeder is kept a second time in Python -- all 32 genomes, their lengths, the
sandbox each is run in (150 codons, its own stack, eight registers, and the dice it is
given), what each emits, what each scores, the sort, the tournaments, the crossovers, the
mutations and the strangers -- and the two are compared after every generation, for whole
runs until a goal is solved.  The tables and the targets in the program are held equal to
the ones here, and the OS's own assembler has to build it byte for byte.

    python3 tests/breedertest.py            (all of it, side by side)
    python3 tests/breedertest.py number     (one test)
"""
import os, sys
import rig
from rig import APPS
import CATG64 as C

BREEDER = os.path.join(APPS, "breeder.aa")
ALPHA = "ACGT"
M64 = 2 ** 64 - 1
def tri(i): return ALPHA[i >> 4] + ALPHA[(i >> 2) & 3] + ALPHA[i & 3]
NAMES = [C.CODON_TO_OP[tri(i)] for i in range(64)]
OPC = {n: i for i, n in enumerate(NAMES)}

POP, GMAX, GMIN, STEPS, OUTN, KEEP, NEW = 32, 32, 4, 150, 8, 4, 2
TSN, RSN, REGN = 16, 8, 8

GOALS = ("number", "count", "shape", "tune")
TARGETS = {
    "count": [0, 1, 2, 3, 4, 5, 6, 7],
    "shape": [0, 9, 18, 27, 36, 45, 54, 63],
    "tune":  [0, 2, 4, 6, 8, 10, 12, 14],
}
NEEDS = {"DUP":1,"DROP":1,"SWAP":2,"OVER":2,"ROT":3,"PICK":1,"TOR":1,"ADD":2,"SUB":2,
         "MUL":2,"DIV":2,"MOD":2,"UDIVMOD":2,"NEG":1,"AND":2,"OR":2,"XOR":2,"INV":1,
         "SHL":2,"SHR":2,"SAR":2,"EQ":2,"LT":2,"GT":2,"ULT":2,"NOT":1,"JMP":1,"JZ":2,
         "JNZ":2,"CALL":1,"FETCH":1,"STORE":2,"FETCH8":1,"STORE8":2,"FETCH16":1,
         "STORE16":2,"MOVE":2,"FILL":1,"INB":1}   # soup.inc's own table: OUTB wants nothing

def idiv(a, b):
    if b == 0: return 0
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
def imod(a, b): return 0 if b == 0 else a - idiv(a, b) * b


class Run:
    """one genome, run in the sandbox"""
    def __init__(self, g, seed):
        self.g, self.seed = g, seed
        self.st, self.sn, self.rs, self.rn = [0]*TSN, 0, [0]*RSN, 0
        self.reg, self.out, self.ip = [0]*REGN, [], 0
        self.steps = 0

    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n
    def push(self, v):
        if self.sn < TSN: self.st[self.sn] = C.s64(v); self.sn += 1
    def take(self):
        if self.sn <= 0: return 0
        self.sn -= 1; return self.st[self.sn]
    def cell(self, off): return self.g[off % len(self.g)]
    def nextc(self):
        c = self.cell(self.ip); self.ip = (self.ip + 1) % len(self.g); return c

    def go(self):
        while self.steps < STEPS:
            self.steps += 1
            c = self.nextc(); op = NAMES[c]
            if self.sn < NEEDS.get(op, 0): continue
            if op == "LIT": self.push(self.nextc())
            elif op == "DUP": self.push(self.st[self.sn-1])
            elif op == "DROP": self.sn -= 1
            elif op == "SWAP": self.st[self.sn-1], self.st[self.sn-2] = self.st[self.sn-2], self.st[self.sn-1]
            elif op == "OVER": self.push(self.st[self.sn-2])
            elif op == "ROT":
                x, y, z = self.st[self.sn-3], self.st[self.sn-2], self.st[self.sn-1]
                self.st[self.sn-3], self.st[self.sn-2], self.st[self.sn-1] = y, z, x
            elif op == "PICK":
                n = self.take()
                if 0 <= n < self.sn: self.push(self.st[self.sn-1-n])
            elif op == "TOR":
                if self.rn < RSN: self.rs[self.rn] = self.take(); self.rn += 1
            elif op == "RFROM":
                if self.rn > 0: self.rn -= 1; self.push(self.rs[self.rn])
            elif op in ARITH: ARITH[op](self)
            elif op == "JMP": self.ip = self.take() % len(self.g)
            elif op == "JZ":
                at = self.take()
                if not self.take(): self.ip = at % len(self.g)
            elif op == "JNZ":
                at = self.take()
                if self.take(): self.ip = at % len(self.g)
            elif op == "CALL":
                if self.rn < RSN:
                    at = self.take() % len(self.g); self.rs[self.rn] = self.ip; self.rn += 1; self.ip = at
            elif op == "RET":
                if self.rn > 0: self.rn -= 1; self.ip = self.rs[self.rn] % len(self.g)
            elif op == "FETCH": self.push(self.reg[self.take() & 7])
            elif op == "STORE":
                r = self.take() & 7; self.reg[r] = self.take()
            elif op == "FETCH8": self.push(self.cell(self.take() % len(self.g)))
            elif op == "OUTB":
                if self.sn <= 0: continue          # nothing on the stack: nothing is emitted
                v = self.take()
                if len(self.out) < OUTN: self.out.append(v)
                if len(self.out) >= OUTN: return
            elif op == "INB":
                w = self.take() & 7
                self.push(len(self.g) if w == 0 else len(self.out) if w == 1 else self.rnd(64) if w == 2 else 0)
            elif op == "HALT": return
        return

def _bin(f):
    def g(s):
        y, x = s.take(), s.take(); s.push(C.s64(f(x, y)))
    return g
ARITH = {
    "ADD": _bin(lambda a,b: a+b), "SUB": _bin(lambda a,b: a-b), "MUL": _bin(lambda a,b: a*b),
    "DIV": _bin(idiv), "MOD": _bin(imod), "AND": _bin(lambda a,b: a&b), "OR": _bin(lambda a,b: a|b),
    "XOR": _bin(lambda a,b: a^b), "SHL": _bin(lambda a,b: a << (b & 63)),
    "SHR": _bin(lambda a,b: (a & M64) >> (b & 63)), "SAR": _bin(lambda a,b: a >> (b & 63)),
    "EQ": _bin(lambda a,b: int(a==b)), "LT": _bin(lambda a,b: int(a<b)), "GT": _bin(lambda a,b: int(a>b)),
    "ULT": _bin(lambda a,b: int((a & M64) < (b & M64))),
    "NEG": lambda s: s.push(-s.take()), "INV": lambda s: s.push(~s.take()),
    "NOT": lambda s: s.push(int(not s.take())), "START": lambda s: None,
    "UDIVMOD": lambda s: (lambda y, x: [s.push((x & M64) % (y & M64) if y else 0),
                                        s.push((x & M64) // (y & M64) if y else 0)])(s.take(), s.take()),
}


class Breeder:
    def __init__(self, goal="number", target=42, seed=1, mut=10):
        self.goal, self.target, self.seed, self.mut = goal, target, seed, mut
        self.gen = 0
        self.pop = [self.random_genome() for _ in range(POP)]
        self.out = [[] for _ in range(POP)]
        self.score = [0] * POP
        self.best = self.bestscore = 0
        self.solved = -1
        self.judge()

    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n

    def random_genome(self):
        n = GMIN + self.rnd(GMAX - GMIN + 1)
        return [self.rnd(64) for _ in range(n)]

    def fitness(self, out):
        if self.goal == "number":
            if not out: return 0
            t = max(1, abs(self.target))
            d = min(abs(out[0] - self.target), t)        # how far out, as a part of the whole
            return 1000 - d * 1000 // t
        t, sc = TARGETS[self.goal], 0
        for k in range(8):
            if k >= len(out): break
            d = abs(out[k] - t[k])
            sc += max(0, 125 - 15 * d)          # near is worth something: that is the gradient
        return sc

    def judge(self):
        for i, g in enumerate(self.pop):
            r = Run(g, self.seed ^ (i + 1))
            r.go()
            self.out[i] = r.out
            self.score[i] = self.fitness(r.out)
        self.best = max(range(POP), key=lambda i: (self.score[i], -i))
        self.bestscore = self.score[self.best]
        if self.bestscore >= 1000 and self.solved < 0: self.solved = self.gen

    def step(self):
        """one generation: the best few live on, the rest are children and strangers"""
        if self.solved >= 0: return
        order = sorted(range(POP), key=lambda i: (-self.score[i], i))
        new = [list(self.pop[i]) for i in order[:KEEP]]
        while len(new) < POP - NEW:
            a = self.pop[self.pick()]
            if self.rnd(4) == 0:                       # a crossover
                b = self.pop[self.pick()]
                cut = 1 + self.rnd(min(len(a), len(b)) - 1) if min(len(a), len(b)) > 1 else 1
                child = list(a[:cut]) + list(b[cut:])
            else:
                child = list(a)
            new.append(self.mutate(child))
        while len(new) < POP:
            new.append(self.random_genome())           # strangers, to keep the pot stirred
        self.pop = new
        self.gen += 1
        self.judge()

    def pick(self):
        """a tournament of three"""
        best = self.rnd(POP)
        for _ in range(2):
            k = self.rnd(POP)
            if self.score[k] > self.score[best]: best = k
        return best

    def mutate(self, g):
        g = list(g)
        for k in range(len(g)):
            if self.rnd(100) < self.mut: g[k] = self.rnd(64)
        if self.rnd(100) < 10 and len(g) < GMAX: g.insert(self.rnd(len(g) + 1), self.rnd(64))
        if self.rnd(100) < 10 and len(g) > GMIN: g.pop(self.rnd(len(g)))
        return g




# ---------------------------------------------------------------------
# the program, and the two held side by side
# ---------------------------------------------------------------------
def boot():
    rig.READY = rig.ready([BREEDER], {},
                          sources=("breeder.aa", "fasta.inc", "ui.inc", "play.inc", "soup.inc"))


class Live(rig.Game):
    """breeder, held still, bred a generation at a time"""
    def __init__(self, goal="number", target=42, seed=1):
        line = "breeder" if goal == "number" and target == 42 else (
               f"breeder {goal} {target}" if goal == "number" else f"breeder {goal}")
        super().__init__(BREEDER, line)
        self.set("BR_HOLD", 1)              # R begins again, with the seed asked for, at generation 0
        self.set("BR_UPTO", 0); self.set("BR_SEED", seed - 1); self.key("R", 3)
        self.b = Breeder(goal, target, seed=seed)

    def gen(self, n=1):
        was = self.var("TICKN")
        self.set("BR_UPTO", was + n)
        self.wait(lambda: self.var("TICKN") >= was + n or self.var("BR_SOLVED") >= 0, chunk=800)
        for _ in range(self.var("TICKN") - was): self.b.step()

    def genomes(self):
        m = self.bytes("BR_GEN", POP * GMAX)
        return [list(m[i * GMAX:i * GMAX + self.var("BR_LEN", i)]) for i in range(POP)]

    def differs(self):
        b = self.b
        if self.var("TICKN") != b.gen: return f"generation {b.gen}: the program is at {self.var('TICKN')}"
        got = self.genomes()
        for i in range(POP):
            if self.var("BR_LEN", i) != len(b.pop[i]):
                return f"generation {b.gen}: genome {i} is {self.var('BR_LEN', i)} codons, not {len(b.pop[i])}"
            if got[i] != b.pop[i]:
                return f"generation {b.gen}: genome {i} differs"
            if self.var("BR_SC", i) != b.score[i]:
                return f"generation {b.gen}: genome {i} scores {self.var('BR_SC', i)}, not {b.score[i]}"
            if self.var("BR_ON", i) != len(b.out[i]):
                return f"generation {b.gen}: genome {i} said {self.var('BR_ON', i)} things, not {len(b.out[i])}"
            for k in range(len(b.out[i])):
                if self.var("BR_OUT", i * OUTN + k) != b.out[i][k]:
                    return (f"generation {b.gen}: genome {i} said {self.var('BR_OUT', i * OUTN + k)} "
                            f"at {k}, not {b.out[i][k]}")
        if self.var("BR_BI") != b.best: return f"generation {b.gen}: the best is {self.var('BR_BI')}, not {b.best}"
        if self.var("BR_BEST") != b.bestscore: return f"generation {b.gen}: the best score differs"
        if self.var("SO_SEED") & M64 != b.seed: return f"generation {b.gen}: the dice have gone apart"
        if self.var("BR_SOLVED") != b.solved: return f"generation {b.gen}: solved is {self.var('BR_SOLVED')}, not {b.solved}"
        return ""

    def breed(self, most, every=1):
        """breed, comparing as it goes; what differs, or nothing"""
        while self.b.solved < 0 and self.b.gen < most:
            self.gen(every)
            d = self.differs()
            if d: return d
        return ""


def t_tables():
    """the targets and the codon colours are the ones here"""
    p = rig.Game(BREEDER, "breeder")
    out = []
    for k, goal in enumerate(("count", "shape", "tune")):
        got = [C.s64(p.em.rd(p.at["BR_TARGS"] + 64 * k + 8 * j, 8)) for j in range(8)]
        out.append((got == TARGETS[goal], f"the {goal} goal wants {got}"))
    kind = list(p.bytes("BR_KIND", 64))
    want = [0 if NAMES[c] in CORE else 1 if NAMES[c] in CTRL else 2 if NAMES[c] in HOSTOPS else 3
            for c in range(64)]
    out.append((kind == want, "every codon is coloured by what it is in the sandbox"))
    out.append((p.var("BR_TARGET") == 42 and p.var("BR_GOAL") == 0,
                "and with no arguments the goal is to leave 42 where it can be seen"))
    p.quit()
    return out


def t_number():
    """the first goal, generation by generation, until it is solved"""
    p = Live("number", 42, seed=1)
    d = p.breed(80)
    if d: return [(False, d)]
    b = p.b
    out = [(b.solved >= 0, f"42 is found at generation {b.solved}")]
    out.append((p.var("BR_SOLVED") == b.solved and p.var("BR_BEST") == 1000,
                "and the program knows it is solved"))
    out.append((b.out[b.best][0] == 42, f"the winner says {b.out[b.best][:4]}"))
    out.append(p.sane())
    p.quit()
    return out


def t_target():
    """breeder number N asks for another number"""
    p = Live("number", 1234, seed=3)
    out = [(p.var("BR_TARGET") == 1234, "the number on the command line is the one it is after")]
    d = p.breed(40)
    if d: return out + [(False, d)]
    out.append((p.b.bestscore > 0, f"after {p.b.gen} generations the best is {p.b.bestscore} "
                                   f"of 1000, saying {p.b.out[p.b.best][:3]}"))
    out.append(p.sane())
    p.quit()
    return out


def t_count():
    """counting 0 to 7: scores climb, and the two breeders agree all the way"""
    p = Live("count", 0, seed=5)
    first = p.b.bestscore
    d = p.breed(50)
    if d: return [(False, d)]
    b = p.b
    out = [(b.bestscore >= first, f"the best score has gone from {first} to {b.bestscore} "
                                  f"in {b.gen} generations, saying {b.out[b.best][:8]}")]
    out.append((b.gen == p.var("TICKN"), "and both are at the same generation"))
    out.append(p.sane())
    p.quit()
    return out


def t_tune():
    """the tune goal, and the codons the sandbox saw"""
    p = Live("tune", 0, seed=1)
    seen = set()
    for _ in range(20):
        p.gen(1)
        d = p.differs()
        if d: return [(False, d)]
        for g in p.b.pop: seen.update(g)
    out = [(len(seen) == 64, f"{len(seen)} of the 64 codons have been bred and run")]
    out.append((p.b.bestscore > 0, f"the best scores {p.b.bestscore} of 1000: {p.b.out[p.b.best][:8]}"))
    out.append(p.sane())
    p.quit()
    return out


def t_save():
    """W writes the best genome as FASTA"""
    p = Live("number", 42, seed=1)
    p.gen(6)
    d = p.differs()
    if d: return [(False, d)]
    p.key("W", 2); p.frames(2)
    try: f = p.file("breeder.fa")
    except Exception as e: return [(False, f"breeder.fa was not written: {e}")]
    text = f.decode("latin-1")
    body = "".join(ln for ln in text.splitlines() if not ln.startswith(">"))
    want = "".join(tri(c) for c in p.b.pop[p.b.best])
    out = [(text.startswith(">breeder number"), f"a title line: {text.splitlines()[0]!r}")]
    out.append((body == want, f"and the best genome, {len(want) // 3} codons, as bases"))
    p.quit()
    return out


def t_keys():
    """the goals, the speed, beginning again"""
    p = rig.Game(BREEDER, "breeder")
    p.set("BR_HOLD", 1)
    out = []
    p.key(" ", 2); out.append((p.var("MODE") == 1, "space pauses it"))
    p.key(" ", 2); out.append((p.var("MODE") == 0, "and space again breeds on"))
    goals = [p.var("BR_GOAL")]
    for _ in range(4):
        p.key("G", 3); goals.append(p.var("BR_GOAL"))
    out.append((goals == [0, 1, 2, 3, 0], f"G goes round the four goals {goals}"))
    was = p.var("BR_SPEED")
    p.key("F", 2); out.append((p.var("BR_SPEED") == was * 2, "F doubles the speed"))
    p.key("S", 2); out.append((p.var("BR_SPEED") == was, "S halves it"))
    seed = p.var("BR_SEED")
    p.key("R", 3)
    out.append((p.var("BR_SEED") == seed + 1 and p.var("TICKN") == 0,
                "R begins again with the next seed"))
    p.quit()
    return out


def t_picture():
    """the population is drawn, a row a genome and a cell a codon"""
    p = rig.Game(BREEDER, "breeder", blind=False)
    p.set("BR_HOLD", 1)
    p.frames(2)
    pic = p.picture()
    cs, x0, y0 = p.var("BR_CS"), p.var("BR_X0"), p.var("BR_Y0")
    pal = [C.s64(p.em.rd(p.at["BR_PAL"] + 8 * k, 8)) for k in range(4)]
    kind = list(p.bytes("BR_KIND", 64))
    m = p.bytes("BR_GEN", POP * GMAX)
    good = bad = 0
    for i in range(POP):
        for k in range(p.var("BR_LEN", i)):
            want = pal[kind[m[i * GMAX + k]]]
            got = pic[y0 + i * cs + cs // 2][x0 + k * cs + cs // 2]
            if i == p.var("BR_BI"): continue              # the winner's row is boxed
            if got == want: good += 1
            else: bad += 1
    out = [(bad == 0 and good > 200, f"{good} codons are drawn in the colour of what they are, {bad} are not")]
    out.append((cs >= 2, f"the population is {cs} dots a codon"))
    p.quit()
    return out


def t_builds():
    """the OS's own assembler builds it too"""
    return rig.builds(rig.READY, "breeder")


CORE = set("LIT DUP DROP SWAP OVER ROT PICK TOR RFROM ADD SUB MUL DIV MOD UDIVMOD NEG AND "
           "OR XOR INV SHL SHR SAR EQ LT GT ULT NOT START".split())
CTRL = set("JMP JZ JNZ CALL RET".split())
HOSTOPS = {"FETCH", "STORE", "FETCH8", "OUTB", "INB", "HALT"}

TESTS = {"tables": t_tables, "number": t_number, "target": t_target, "count": t_count,
         "tune": t_tune, "save": t_save, "keys": t_keys, "picture": t_picture,
         "builds": t_builds}

if __name__ == "__main__":
    rig.main(TESTS, boot)
