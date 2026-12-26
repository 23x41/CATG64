#!/usr/bin/env python3
"""Tests war (examples/apps/war.aa): two genomes fighting in one arena.

The whole arena is kept a second time in Python -- all 512 cells, who owns each one,
every process of both warriors with its pointer, stack, return stack and registers, and
the counters -- and the two are compared after every tick, for whole battles between the
four warriors that are built in, until one of them has no processes left.  The four
genomes are assembled here from opcode names and held equal to the tables in war.aa, each
of the 64 codons is run on a process written around it, and the OS's own assembler has to
build the program byte for byte.

    python3 tests/wartest.py             (all of it, side by side)
    python3 tests/wartest.py dwarf       (one test)
"""
import os, sys
import rig
from rig import APPS
import CATG64 as C

WAR = os.path.join(APPS, "war.aa")
ALPHA = "ACGT"
M64 = 2 ** 64 - 1
def tri(i): return ALPHA[i >> 4] + ALPHA[(i >> 2) & 3] + ALPHA[i & 3]
NAMES = [C.CODON_TO_OP[tri(i)] for i in range(64)]
OPC = {n: i for i, n in enumerate(NAMES)}
START = OPC["START"]

ARENA, PMAX, TSN, RSN, REGN = 512, 8, 16, 8, 8
HALT = OPC["HALT"]

def asm(*words):
    """codons from op names, numbers, :labels and ("GOTO"|"IFGO", label), which jump
    by way of r0 -- a warrior does not know where it was loaded until it asks"""
    out, fix, lab = [], [], {}
    for w in words:
        if isinstance(w, str) and w.startswith(":"): lab[w[1:]] = len(out); continue
        if isinstance(w, tuple):
            kind, name = w
            fix.append((len(out) + 1, name))
            out += [OPC["LIT"], 0, OPC["LIT"], 0, OPC["FETCH"], OPC["ADD"],
                    OPC["JMP" if kind == "GOTO" else "JNZ"]]
            continue
        out.append(OPC[w] if isinstance(w, str) else w)
    for at, name in fix: out[at] = lab[name]
    return out

HERE = ("LIT", 0, "INB", "LIT", 3, "SUB", "LIT", 0, "STORE")      # r0 = where I begin

# the four warriors
DWARF = asm(*HERE,
            ":loop",
            "LIT", 0, "FETCH", "LIT", 32, "LIT", 1, "SHL", "ADD",   # r0 + 64
            "LIT", 1, "FETCH", "ADD",                               # + r1
            "LIT", HALT, "SWAP", "STORE8",                          # a stop codon falls there
            "LIT", 1, "FETCH", "LIT", 5, "ADD",
            "LIT", 50, "LIT", 3, "SHL", "MOD", "LIT", 1, "STORE",   # r1 = (r1 + 5) mod 400
            ("GOTO", "loop"))

def mover(split):
    """gemini, which moves house, or mice, which leaves a child behind in the old one"""
    tail = ["LIT", 0, "FETCH", "LIT", 48, "LIT", 3, "SHL", "ADD"]   # r0 + 384
    tail += (["DUP", "FILL", "LIT", 0, "STORE", ("GOTO", "loop0")] if split else ["JMP"])
    return asm(*HERE,
               ":loop0",
               "LIT", 0, "LIT", 1, "STORE",                         # r1 = 0
               ":loop",
               "LIT", 0, "FETCH", "LIT", 1, "FETCH", "ADD",         # src = r0 + r1
               "DUP", "LIT", 48, "LIT", 3, "SHL", "ADD",            # dst = src + 384
               "MOVE",
               "LIT", 1, "FETCH", "LIT", 1, "ADD", "LIT", 1, "STORE",
               "LIT", 1, "FETCH", "LIT", 40, "LIT", 1, "SHL", "LT", ("IFGO", "loop"),
               *tail)

GEMINI, MICE = mover(False), mover(True)

SCANNER = asm(*HERE,
              ":loop",
              "LIT", 1, "FETCH", "LIT", 5, "ADD", "LIT", 1, "STORE",     # r1 += 5
              "LIT", 0, "FETCH", "LIT", 1, "FETCH", "ADD",               # at = r0 + r1
              "DUP", "FETCH16", "LIT", 2, "EQ", ("IFGO", "bomb"),
              "DROP", ("GOTO", "loop"),
              ":bomb",
              "LIT", HALT, "SWAP", "STORE8",
              ("GOTO", "loop"))

WARRIORS = {"dwarf": DWARF, "gemini": GEMINI, "mice": MICE, "scanner": SCANNER}


class Proc:
    __slots__ = "ip sp rsp stack rs reg alive".split()


class War:
    def __init__(self, a="dwarf", b="gemini", seed=1, at=(16, 272)):
        self.seed = seed
        self.mem = [OPC["START"]] * ARENA
        self.own = [0] * ARENA
        self.procs = [[], []]
        self.names = [a, b]
        self.wrote = [0, 0]
        self.turn = [0, 0]
        self.tick = 0
        self.winner = -1
        for w, (name, org) in enumerate(zip((a, b), at)):
            g = WARRIORS[name]
            for k, c in enumerate(g):
                self.mem[(org + k) % ARENA] = c
                self.own[(org + k) % ARENA] = w + 1
            self.procs[w] = [self.newproc(org)]

    def newproc(self, ip):
        p = Proc()
        p.ip, p.sp, p.rsp, p.alive = ip % ARENA, 0, 0, 1
        p.stack, p.rs, p.reg = [0] * TSN, [0] * RSN, [0] * REGN
        return p

    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n

    # --- the machine ---
    def push(self, p, v):
        if p.sp >= TSN: self.stall = 1; return
        p.stack[p.sp] = C.s64(v); p.sp += 1
    def take(self, p):
        if p.sp <= 0: self.stall = 1; return 0
        p.sp -= 1; return p.stack[p.sp]
    def nextc(self, p):
        c = self.mem[p.ip % ARENA]; p.ip = (p.ip + 1) % ARENA; return c

    def step(self, w, p):
        """one codon of this process; 0 if the process is dead after it"""
        self.stall, c = 0, self.nextc(p)
        op = NAMES[c]
        if p.sp < NEEDS.get(op, 0): self.stall = 1
        elif op == "LIT": self.push(p, self.nextc(p))
        elif op == "DUP": self.push(p, p.stack[p.sp - 1])
        elif op == "DROP": p.sp -= 1
        elif op == "SWAP": p.stack[p.sp-1], p.stack[p.sp-2] = p.stack[p.sp-2], p.stack[p.sp-1]
        elif op == "OVER": self.push(p, p.stack[p.sp - 2])
        elif op == "ROT":
            x, y, z = p.stack[p.sp-3], p.stack[p.sp-2], p.stack[p.sp-1]
            p.stack[p.sp-3], p.stack[p.sp-2], p.stack[p.sp-1] = y, z, x
        elif op == "PICK":
            n = self.take(p)
            if 0 <= n < p.sp: self.push(p, p.stack[p.sp - 1 - n])
            else: self.stall = 1
        elif op == "TOR":
            if p.rsp >= RSN: self.stall = 1
            else: p.rs[p.rsp] = self.take(p); p.rsp += 1
        elif op == "RFROM":
            if p.rsp <= 0: self.stall = 1
            else: p.rsp -= 1; self.push(p, p.rs[p.rsp])
        elif op in ARITH: ARITH[op](self, p)
        elif op == "JMP": p.ip = self.take(p) % ARENA
        elif op == "JZ":
            at = self.take(p)
            if not self.take(p): p.ip = at % ARENA
        elif op == "JNZ":
            at = self.take(p)
            if self.take(p): p.ip = at % ARENA
        elif op == "CALL":
            if p.rsp >= RSN: self.stall = 1
            else:
                at = self.take(p) % ARENA; p.rs[p.rsp] = p.ip; p.rsp += 1; p.ip = at
        elif op == "RET":
            if p.rsp <= 0: self.stall = 1
            else: p.rsp -= 1; p.ip = p.rs[p.rsp] % ARENA
        elif op == "FETCH": self.push(p, p.reg[self.take(p) & 7])
        elif op == "STORE":
            r = self.take(p) & 7; p.reg[r] = self.take(p)
        elif op == "FETCH8": self.push(p, self.mem[self.take(p) % ARENA])
        elif op == "STORE8":
            at = self.take(p) % ARENA; self.mem[at] = self.take(p) & 63
            self.own[at] = w + 1; self.wrote[w] += 1
        elif op == "MOVE":
            dst, src = self.take(p) % ARENA, self.take(p) % ARENA
            self.mem[dst] = self.mem[src]; self.own[dst] = w + 1; self.wrote[w] += 1
        elif op == "FETCH16":                      # whose cell is it?  0, mine 1, the other 2
            o = self.own[self.take(p) % ARENA]
            self.push(p, 0 if o == 0 else (1 if o == w + 1 else 2))
        elif op == "FILL":                         # SPLIT
            at = self.take(p) % ARENA
            if len(self.procs[w]) >= PMAX: self.stall = 1
            else: self.procs[w].append(self.newproc(at))
        elif op == "HALT":
            p.alive = 0
        elif op == "INB":
            what = self.take(p) & 7
            if what == 0: v = p.ip
            elif what == 1: v = ARENA
            elif what == 2: v = len(self.procs[w])
            elif what == 3: v = self.rnd(64)
            elif what == 4: v = self.tick & 63
            elif what == 5: v = self.wrote[w]
            elif what == 6: v = len(self.procs[1 - w])
            else: v = 0
            self.push(p, v)
        return p.alive

    def run(self, ticks=1):
        for _ in range(ticks):
            if self.winner >= 0: return
            self.tick += 1
            for w in (0, 1):
                ps = self.procs[w]
                if not ps: continue
                self.turn[w] %= len(ps)
                p = ps[self.turn[w]]
                if not self.step(w, p):
                    ps.pop(self.turn[w])
                else:
                    self.turn[w] = (self.turn[w] + 1) % max(1, len(ps))
            if not self.procs[0] or not self.procs[1]:
                self.winner = 0 if self.procs[0] else (1 if self.procs[1] else 2)


def idiv(a, b):
    if b == 0: return 0
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
def imod(a, b): return 0 if b == 0 else a - idiv(a, b) * b
def _bin(f):
    def g(s, p):
        y, x = s.take(p), s.take(p); s.push(p, C.s64(f(x, y)))
    return g
ARITH = {
    "ADD": _bin(lambda a, b: a + b), "SUB": _bin(lambda a, b: a - b),
    "MUL": _bin(lambda a, b: a * b), "DIV": _bin(idiv), "MOD": _bin(imod),
    "AND": _bin(lambda a, b: a & b), "OR": _bin(lambda a, b: a | b),
    "XOR": _bin(lambda a, b: a ^ b), "SHL": _bin(lambda a, b: a << (b & 63)),
    "SHR": _bin(lambda a, b: (a & M64) >> (b & 63)), "SAR": _bin(lambda a, b: a >> (b & 63)),
    "EQ": _bin(lambda a, b: int(a == b)), "LT": _bin(lambda a, b: int(a < b)),
    "GT": _bin(lambda a, b: int(a > b)), "ULT": _bin(lambda a, b: int((a & M64) < (b & M64))),
    "NEG": lambda s, p: s.push(p, -s.take(p)), "INV": lambda s, p: s.push(p, ~s.take(p)),
    "NOT": lambda s, p: s.push(p, int(not s.take(p))),
    "UDIVMOD": lambda s, p: (lambda y, x: [s.push(p, (x & M64) % (y & M64) if y else 0),
                                           s.push(p, (x & M64) // (y & M64) if y else 0)])(s.take(p), s.take(p)),
    "START": lambda s, p: None,
}
NEEDS = {"DUP":1,"DROP":1,"SWAP":2,"OVER":2,"ROT":3,"PICK":1,"TOR":1,"ADD":2,"SUB":2,
         "MUL":2,"DIV":2,"MOD":2,"UDIVMOD":2,"NEG":1,"AND":2,"OR":2,"XOR":2,"INV":1,
         "SHL":2,"SHR":2,"SAR":2,"EQ":2,"LT":2,"GT":2,"ULT":2,"NOT":1,"JMP":1,"JZ":2,
         "JNZ":2,"CALL":1,"FETCH":1,"STORE":2,"FETCH8":1,"STORE8":2,"FETCH16":1,
         "MOVE":2,"FILL":1,"INB":1}



# ---------------------------------------------------------------------
# the program, and the two held side by side
# ---------------------------------------------------------------------
NAMES4 = ("dwarf", "gemini", "mice", "scanner")


def boot():
    rig.READY = rig.ready([WAR], {"gene.fa": b">a warrior\n" +
                                  "".join(tri(c) for c in DWARF).encode() + b"\n"},
                          sources=("war.aa", "fasta.inc", "ui.inc", "play.inc", "soup.inc"))


class Live(rig.Game):
    """war, held still, stepped a tick at a time"""
    def __init__(self, a="dwarf", b="scanner", line=None, seed=1):
        super().__init__(WAR, line or f"war {a} {b}")
        self.set("WR_HOLD", 1)
        self.set("SO_SEED", seed)
        self.w = War(a, b, seed=seed)

    def tick(self, n=1):
        was = self.var("TICKN")
        self.set("WR_UPTO", was + n)
        self.wait(lambda: self.var("TICKN") >= was + n or self.var("WR_WINNER") >= 0, chunk=800)
        self.w.run(self.var("TICKN") - was)

    def differs(self):
        w = self.w
        if list(self.bytes("WR_MEM", ARENA)) != w.mem: return f"tick {w.tick}: the cells differ"
        if list(self.bytes("WR_OWN", ARENA)) != w.own: return f"tick {w.tick}: who owns which cell differs"
        if self.var("TICKN") != w.tick: return f"tick {w.tick}: the program is at tick {self.var('TICKN')}"
        want = w.winner if w.winner >= 0 else (3 if w.tick >= 6000 else -1)
        if self.var("WR_WINNER") != want:
            return f"tick {w.tick}: the winner is {self.var('WR_WINNER')}, not {want}"
        for k in (0, 1):
            for n, v in (("WR_PROCS", len(w.procs[k])), ("WR_TURN", w.turn[k]),
                         ("WR_WROTE", w.wrote[k])):
                if self.var(n, k) != v: return f"tick {w.tick}: {n}[{k}] is {self.var(n, k)}, not {v}"
            for j, p in enumerate(w.procs[k]):
                i = k * 8 + j
                for n, v in (("WR_IP", p.ip), ("WR_SN", p.sp), ("WR_RN", p.rsp)):
                    if self.var(n, i) != v:
                        return f"tick {w.tick}: warrior {k} process {j} {n} is {self.var(n, i)}, not {v}"
                for c in range(p.sp):
                    if self.var("WR_STK", i * 16 + c) != p.stack[c]:
                        return f"tick {w.tick}: warrior {k} process {j} holds {self.var('WR_STK', i*16+c)} at {c}, not {p.stack[c]}"
                for c in range(REGN):
                    if self.var("WR_REG", i * REGN + c) != p.reg[c]:
                        return f"tick {w.tick}: warrior {k} process {j} register {c} differs"
                for c in range(p.rsp):
                    if self.var("WR_RS", i * RSN + c) != p.rs[c]:
                        return f"tick {w.tick}: warrior {k} process {j} return stack {c} differs"
        return ""

    def install(self, g, at=400):
        """red is one process, running this little genome, in both wars"""
        w = self.w
        for k, c in enumerate(g):
            cell = (at + k) % ARENA
            w.mem[cell], w.own[cell] = c, 1
            self.em.wr(self.at["WR_MEM"] + cell, 1, c)
            self.em.wr(self.at["WR_OWN"] + cell, 1, 1)
        w.procs[0], w.turn[0] = [w.newproc(at)], 0
        self.set("WR_PROCS", 1, 0); self.set("WR_TURN", 0, 0)
        self.set("WR_IP", at, 0); self.set("WR_SN", 0, 0); self.set("WR_RN", 0, 0)
        for c in range(TSN): self.set("WR_STK", 0, c)
        for c in range(REGN): self.set("WR_REG", 0, c)
        for c in range(RSN): self.set("WR_RS", 0, c)

    def battle(self, every=1, most=4000):
        """fight, comparing as they go; what happened, or what differs"""
        while self.w.winner < 0 and self.w.tick < most:
            self.tick(every)
            d = self.differs()
            if d: return d
        return ""


def t_warriors():
    """the four genomes in the program are the four assembled here"""
    p = rig.Game(WAR, "war")
    out = []
    for k, n in enumerate(NAMES4):
        g = WARRIORS[n]
        at = C.s64(p.em.rd(p.at["WR_CODES"] + 8 * k, 8))
        got = list(p.bytes(at, len(g)))
        ln = C.s64(p.em.rd(p.at["WR_LENS"] + 8 * k, 8))
        out.append((got == g and ln == len(g),
                    f"{n} is {len(g)} codons, and the program holds the same ones"))
        out.append((all(0 <= c < 64 for c in got), f"and every codon of {n} is an opcode"))
    out.append((p.var("WR_PROCS") == 1 and p.var("WR_PROCS", 1) == 1,
                "both warriors start with one process"))
    p.quit()
    return out


def t_dwarf():
    """dwarf against gemini, tick by tick, to the end"""
    p = Live("dwarf", "gemini")
    d = p.battle()
    if d: return [(False, d)]
    w = p.w
    out = [(w.winner == 0, f"dwarf wins at tick {w.tick}, with {len(w.procs[0])} process left "
                           f"and {w.wrote[0]} cells written")]
    out.append((p.var("WR_WINS") == 1, "and the round is counted to red"))
    out.append(p.sane())
    p.quit()
    return out


def t_scanner():
    """scanner against mice, tick by tick"""
    p = Live("scanner", "mice")
    d = p.battle()
    if d: return [(False, d)]
    w = p.w
    out = [(w.winner == 0, f"scanner wins at tick {w.tick}: it bombs what it finds")]
    out.append(p.sane())
    p.quit()
    return out


def t_mice():
    """mice and gemini copy themselves about, and mice splits"""
    p = Live("mice", "gemini")
    d = p.battle(every=4, most=2600)
    if d: return [(False, d)]
    w = p.w
    out = [(len(w.procs[0]) > 1, f"mice has split: {len(w.procs[0])} processes at tick {w.tick}")]
    out.append((w.wrote[0] > 80 and w.wrote[1] > 80,
                f"both have copied themselves about: {w.wrote} cells written"))
    out.append((w.own.count(1) > 60 and w.own.count(2) > 60,
                f"and both hold a good part of the arena: {w.own.count(1)} to {w.own.count(2)} cells"))
    out.append(p.sane())
    p.quit()
    return out


def t_opcodes():
    """every one of the 64 codons, on a process written around it"""
    p = Live("dwarf", "gemini")
    bad = []
    for c in range(64):
        g = [OPC["LIT"], 5, OPC["LIT"], 3, c] + [START] * 3
        p.install(g)
        p.tick(1)
        d = p.differs()
        if d: bad.append(f"{tri(c)} {NAMES[c]}: {d}")
    p.quit()
    return [(not bad, "; ".join(bad[:3]) if bad else
             "all 64 codons leave the arena, the stack and the processes the same")]


def t_file():
    """war FILE takes a warrior off the disk"""
    p = rig.Game(WAR, "war gene.fa scanner")
    out = [(C.s64(p.em.rd(p.at["WR_WHO"], 8)) == 4,
            "the first warrior is the file's genome")]
    at = C.s64(p.em.rd(p.at["WR_ORGS"], 8))
    out.append((list(p.bytes("WR_MEM", len(DWARF)))[:len(DWARF)] == DWARF if at == 0 else
                list(p.bytes(p.at["WR_MEM"] + at, len(DWARF))) == DWARF,
                "and its codons are in the arena where red begins"))
    out.append((C.s64(p.em.rd(p.at["WR_FLEN"], 8)) == len(DWARF),
                f"all {len(DWARF)} of them"))
    p.quit()
    return out


def t_keys():
    """the warriors, the rounds, the speed and the pause"""
    p = rig.Game(WAR, "war")
    p.set("WR_HOLD", 1)
    out = []
    p.key(" ", 2); out.append((p.var("MODE") == 1, "space pauses it"))
    p.key(" ", 2); out.append((p.var("MODE") == 0, "and space again plays on"))
    who = [C.s64(p.em.rd(p.at["WR_WHO"], 8))]
    for _ in range(4):
        p.key("A", 2); who.append(C.s64(p.em.rd(p.at["WR_WHO"], 8)))
    out.append((who == [0, 1, 2, 3, 0], f"A goes round red's four warriors {who}"))
    p.key("B", 2)
    out.append((C.s64(p.em.rd(p.at["WR_WHO"] + 8, 8)) == 0, "B changes blue's"))
    was = p.var("WR_SPEED")
    p.key("F", 2); out.append((p.var("WR_SPEED") == was * 2, "F doubles the speed"))
    p.key("S", 2); p.key("S", 2); out.append((p.var("WR_SPEED") == was // 2, "S halves it"))
    p.set("WR_UPTO", 40); p.wait(lambda: p.var("TICKN") >= 40, chunk=800)
    p.set("WR_UPTO", 0); p.key("R", 2)
    out.append((p.var("TICKN") == 0 and p.var("WR_PROCS") == 1, "R starts another round"))
    p.quit()
    return out


def t_picture():
    """the arena is drawn: red's cells, blue's cells and the empty ones"""
    p = rig.Game(WAR, "war", blind=False)
    p.set("WR_HOLD", 1)
    p.frames(2)
    pic = p.picture()
    cs, x0, y0 = p.var("WR_CS"), p.var("WR_X0"), p.var("WR_Y0")
    own = list(p.bytes("WR_OWN", ARENA))
    def at(cell):
        return pic[y0 + (cell // 32) * cs + cs // 2][x0 + (cell % 32) * cs + cs // 2]
    red = [c for c in range(ARENA) if own[c] == 1]
    blue = [c for c in range(ARENA) if own[c] == 2]
    free = [c for c in range(ARENA) if own[c] == 0]
    pal = [C.s64(p.em.rd(p.at["WR_PAL"] + 8 * k, 8)) for k in range(2)]
    out = [(at(red[1]) == pal[0], f"red's cells are {pal[0]:#08x}"),
           (at(blue[1]) == pal[1], f"blue's are {pal[1]:#08x}"),
           (at(free[-1]) == 0x12141E, "and an empty cell is the colour of the arena")]
    p.quit()
    return out


def t_builds():
    """the OS's own assembler builds it too"""
    return rig.builds(rig.READY, "war")


TESTS = {"warriors": t_warriors, "dwarf": t_dwarf, "scanner": t_scanner, "mice": t_mice,
         "opcodes": t_opcodes, "file": t_file, "keys": t_keys, "picture": t_picture,
         "builds": t_builds}

if __name__ == "__main__":
    rig.main(TESTS, boot)
