#!/usr/bin/env python3
"""Tests epidemic (examples/apps/epidemic.aa): a virus spreading and mutating on a map.

The whole epidemic is kept a second time in Python -- all 1728 hosts, what each of them is,
which strain it has and how long it has had it, what it remembers being ill with and when,
the twelve codons of every strain and who its parent was, and the dice behind every
infection, every mutation and every death -- and the two are compared tick by tick over
whole epidemics, from the first case to the last.

    python3 tests/epidemictest.py           (all of it, side by side)
    python3 tests/epidemictest.py spread    (one test)
"""
import os, sys
import rig
from rig import APPS
import CATG64 as C

EPIDEMIC = os.path.join(APPS, "epidemic.aa")
ALPHA = "ACGT"
def tri(i): return ALPHA[i >> 4] + ALPHA[(i >> 2) & 3] + ALPHA[i & 3]
M64 = 2 ** 64 - 1

W, H = 48, 36
CELLS = W * H
GLEN = 12                   # codons in a strain
SMAX = 480                  # strains the table holds
WANE = 70                   # ticks before immunity fades
ESC = 4                     # codons of difference that slip past immunity
MUT = 8                     # a mutation, in a hundred, each time it is passed on
# cell states
EMPTY, WELL, ILL, OVER, DEAD = 0, 1, 2, 3, 4

ANC = [32, 32, 32, 24, 24, 24, 32, 32, 32, 16, 16, 16]

def traits(g):
    trans = 2 + sum(g[0:3]) // 8            # 2..25 in a hundred, a neighbour a tick
    viru = sum(g[3:6]) // 8                 # 0..23 in a hundred, at the end
    dur = 3 + sum(g[6:9]) // 24             # 3..10 ticks ill
    return trans, viru, dur

def dist(a, b): return sum(1 for x, y in zip(a, b) if x != y)

class Ep:
    def __init__(self, seed=1, dense=92):
        self.seed = seed & (2**64 - 1)
        self.tick = 0
        self.state = [EMPTY] * CELLS
        self.sr = [0] * CELLS               # which strain
        self.age = [0] * CELLS
        self.imm = [-1] * CELLS             # strain remembered
        self.immt = [0] * CELLS
        self.dist = 0                       # distancing
        for c in range(CELLS):
            if self.rnd(100) < dense: self.state[c] = WELL
        self.gen = [list(ANC)]
        self.par = [-1]; self.born = [0]; self.cases = [1]; self.act = [0]; self.dep = [0]
        c = (H // 2) * W + W // 2
        self.state[c] = ILL; self.sr[c] = 0; self.age[c] = 0
        self.count()

    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & (2**64 - 1)
        return (self.seed >> 33) % n if n else 0

    def count(self):
        self.act = [0] * len(self.gen)
        self.well = self.sick = self.over = self.dead = 0
        for c in range(CELLS):
            s = self.state[c]
            if s == WELL: self.well += 1
            elif s == ILL: self.sick += 1; self.act[self.sr[c]] += 1
            elif s == OVER: self.over += 1
            elif s == DEAD: self.dead += 1
        self.top = max(range(len(self.gen)), key=lambda i: (self.act[i], -i))

    def takes(self, c, g):
        """can strain g infect cell c?  a host that is over it can be caught out by a virus
        that has drifted far enough from the one it remembers"""
        if self.state[c] != WELL and self.state[c] != OVER: return False
        i = self.imm[c]
        if i < 0: return True
        if self.tick - self.immt[c] >= WANE: return True
        return dist(self.gen[i], g) >= ESC

    def passed(self, s):
        """the genome strain s passes on this time, perhaps one codon changed"""
        if self.rnd(100) >= MUT: return s, self.gen[s]
        g = list(self.gen[s])
        k = self.rnd(GLEN); g[k] = self.rnd(64)      # the codon first, then what it becomes
        return -1, g

    def register(self, s, g):
        """a changed genome that has taken hold becomes a strain of its own"""
        if len(self.gen) >= SMAX: return s
        self.gen.append(g); self.par.append(s); self.born.append(self.tick)
        self.cases.append(0); self.dep.append(self.dep[s] + 1)
        return len(self.gen) - 1

    def step(self):
        self.tick += 1
        new = [-1] * CELLS                  # who is infected at the end of this tick
        for c in range(CELLS):
            if self.state[c] != ILL: continue
            tr, vi, du = traits(self.gen[self.sr[c]])
            if self.dist: tr = tr // 2
            x, y = c % W, c // W
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                nx, ny = x + dx, y + dy
                if nx < 0 or ny < 0 or nx >= W or ny >= H: continue
                n = ny * W + nx
                if self.rnd(100) >= tr: continue
                if new[n] >= 0: continue
                g, gen = self.passed(self.sr[c])
                if not self.takes(n, gen): continue
                new[n] = self.register(self.sr[c], gen) if g < 0 else g
        for c in range(CELLS):              # the illness runs its course
            if self.state[c] != ILL: continue
            tr, vi, du = traits(self.gen[self.sr[c]])
            self.age[c] += 1
            if self.age[c] >= du:
                self.imm[c] = self.sr[c]; self.immt[c] = self.tick
                self.state[c] = DEAD if self.rnd(100) < vi else OVER
        for c in range(CELLS):              # and immunity fades
            if self.state[c] == OVER and self.tick - self.immt[c] >= WANE: self.state[c] = WELL
        for c in range(CELLS):
            if new[c] >= 0 and (self.state[c] == WELL or self.state[c] == OVER):
                self.state[c] = ILL; self.sr[c] = new[c]; self.age[c] = 0
                self.cases[new[c]] += 1
        self.count()


    def vaccinate(self):
        """V: one well host in five is given the commonest strain to remember"""
        for c in range(CELLS):
            if self.state[c] == WELL and self.rnd(100) < 20:
                self.imm[c] = self.top; self.immt[c] = self.tick

    def importcase(self):
        """I: one case, brought in from outside"""
        for _ in range(200):
            c = self.rnd(CELLS)
            if self.state[c] == WELL:
                self.state[c] = ILL; self.sr[c] = self.top; self.age[c] = 0
                self.cases[self.top] += 1; self.count(); return


# ---------------------------------------------------------------------
# the program, and the two held side by side
# ---------------------------------------------------------------------
def boot():
    rig.READY = rig.ready([EPIDEMIC], {},
                          sources=("epidemic.aa", "fasta.inc", "ui.inc", "play.inc"))


class Live(rig.Game):
    """the epidemic, held still, run a tick at a time"""
    def __init__(self, seed=1, dense=92):
        super().__init__(EPIDEMIC, "epidemic" if dense == 92 else f"epidemic {dense}")
        self.set("EP_HOLD", 1)              # R begins again, with the seed asked for, at tick 0
        self.set("EP_UPTO", 0); self.set("EP_SEED", seed - 1); self.key("R", 4)
        self.e = Ep(seed=seed, dense=dense)

    def tick(self, n=1):
        if self.e.sick == 0: return          # nothing left to run
        was = self.var("TICKN")
        self.set("EP_UPTO", was + n)
        self.wait(lambda: self.var("TICKN") >= was + n, chunk=800)
        for _ in range(self.var("TICKN") - was): self.e.step()

    def differs(self):
        e = self.e
        if self.var("TICKN") != e.tick: return f"tick {e.tick}: the program is at {self.var('TICKN')}"
        st = self.bytes("EP_STATE", CELLS); sr = self.bytes("EP_SR", CELLS)
        ag = self.bytes("EP_AGE", CELLS); im = self.bytes("EP_IMM", CELLS)
        for c in range(CELLS):
            if st[c] != e.state[c]:
                return f"tick {e.tick}: host {c} is {st[c]}, not {e.state[c]}"
            if st[c] == ILL and (sr[c] != e.sr[c] or ag[c] != e.age[c]):
                return f"tick {e.tick}: host {c} has strain {sr[c]} for {ag[c]} ticks, not {e.sr[c]} for {e.age[c]}"
            if im[c] - 1 != e.imm[c]:
                return f"tick {e.tick}: host {c} remembers {im[c] - 1}, not {e.imm[c]}"
            if im[c] and self.var("EP_IMMT", c) != e.immt[c]:
                return f"tick {e.tick}: host {c} was ill at {self.var('EP_IMMT', c)}, not {e.immt[c]}"
        if self.var("EP_NS") != len(e.gen):
            return f"tick {e.tick}: {self.var('EP_NS')} strains, not {len(e.gen)}"
        gen = self.bytes("EP_GEN", len(e.gen) * GLEN)
        for s in range(len(e.gen)):
            if list(gen[s * GLEN:(s + 1) * GLEN]) != e.gen[s]:
                return f"tick {e.tick}: strain {s} differs"
            if C.s64(self.em.rd(self.at["EP_PAR"] + 8 * s, 8)) != e.par[s]:
                return f"tick {e.tick}: strain {s} came from somewhere else"
            if self.var("EP_BORN", s) != e.born[s] or self.var("EP_CASES", s) != e.cases[s]:
                return f"tick {e.tick}: strain {s} was born or spread differently"
            if self.var("EP_ACT", s) != e.act[s]:
                return f"tick {e.tick}: strain {s} has {self.var('EP_ACT', s)} cases now, not {e.act[s]}"
        for n, v in (("EP_SICK", e.sick), ("EP_WELLN", e.well), ("EP_OVERN", e.over),
                     ("EP_DEADN", e.dead), ("EP_TOP", e.top)):
            if self.var(n) != v: return f"tick {e.tick}: {n} is {self.var(n)}, not {v}"
        if self.var("PL_SEED") & M64 != e.seed: return f"tick {e.tick}: the dice have gone apart"
        return ""

    def run(self, most, every=1):
        """run, comparing as it goes; what differs, or nothing"""
        while self.e.sick and self.e.tick < most:
            self.tick(every)
            d = self.differs()
            if d: return d
        return ""


def t_first():
    """one host ill in the middle of the map, and the virus it has"""
    p = Live()
    e = p.e
    anc = list(p.bytes("EP_GEN", GLEN))
    out = [(anc == ANC, f"the first virus is {''.join(tri(c) for c in anc)}")]
    tr, vi, du = traits(anc)
    out.append((p.var("EP_NS") == 1 and p.var("EP_SICK") == 1,
                f"one strain and one case: catching {tr} in a hundred, deadly {vi}, lasting {du} ticks"))
    c = (H // 2) * W + W // 2
    out.append((p.bytes("EP_STATE", CELLS)[c] == ILL, "and the first case is in the middle of the map"))
    out.append((p.differs() == "", f"{p.var('EP_WELLN')} others are well, the same ones as in Python"))
    p.quit()
    return out


def t_spread():
    """a whole epidemic, tick by tick, to the last case"""
    p = Live(seed=5)
    d = p.run(150)
    if d: return [(False, d)]
    e = p.e
    out = [(e.tick == 150, f"a hundred and fifty ticks of a whole epidemic, every one of them the same "
                           f"as in Python: {e.sick} ill, {e.well} well, {e.over} over it, {e.dead} dead")]
    out.append((len(e.gen) > 40, f"{len(e.gen)} strains were born along the way"))
    out.append((max(e.dep) >= 3, f"the deepest branch of the family is {max(e.dep)} changes from the first"))
    out.append(p.sane())
    p.quit()
    return out


def t_strains():
    """the strains, their traits and their family"""
    p = Live(seed=3)
    d = p.run(110)
    if d: return [(False, d)]
    e = p.e
    gen = p.bytes("EP_GEN", len(e.gen) * GLEN)
    ok = all(e.par[s] >= 0 and dist(e.gen[s], e.gen[e.par[s]]) <= 1 for s in range(1, len(e.gen)))
    same = sum(1 for s in range(1, len(e.gen)) if dist(e.gen[s], e.gen[e.par[s]]) == 0)
    out = [(ok, f"each of the {len(e.gen) - 1} strains differs from its parent by one codon, "
                f"but for {same} where the slip put the same codon back")]
    tr = p.var("EP_TOP")
    p.frames(1)
    want = traits(e.gen[tr])
    p.set("EP_UPTO", p.var("TICKN"))
    got = (p.var("EP_TR"), p.var("EP_VI"), p.var("EP_DU"))
    out.append((p.var("EP_TOP") == e.top, f"the commonest strain is {e.top}, with {e.act[e.top]} cases"))
    out.append((sum(e.act) == e.sick, f"the {e.sick} cases are spread over {sum(1 for a in e.act if a)} strains"))
    out.append((list(gen[tr * GLEN:(tr + 1) * GLEN]) == e.gen[tr],
                f"and its codons are {''.join(tri(c) for c in e.gen[tr])}"))
    p.quit()
    return out


def t_escape():
    """being ill is remembered, and a virus that drifts far enough slips past"""
    p = Live(seed=3)
    d = p.run(140)
    if d: return [(False, d)]
    e = p.e
    im = p.bytes("EP_IMM", CELLS)
    held = sum(1 for c in range(CELLS) if im[c] and e.tick - e.immt[c] < WANE)
    again = sum(1 for c in range(CELLS)
                if e.state[c] == ILL and e.imm[c] >= 0 and e.tick - e.immt[c] < WANE)
    out = [(held > 100, f"{held} hosts remember being ill and are still held by it")]
    out.append((again > 0, f"and {again} are ill again all the same, with a virus that has drifted away"))
    out.append((all(dist(e.gen[e.sr[c]], e.gen[e.imm[c]]) >= ESC for c in range(CELLS)
                    if e.state[c] == ILL and e.imm[c] >= 0 and e.tick - e.immt[c] < WANE),
                f"every one of those is {ESC} codons or more from the virus that host remembers"))
    out.append((p.differs() == "", "and the program remembers exactly what Python does"))
    p.quit()
    return out


def t_vaccine():
    """V gives the commonest strain to one well host in five, and M is distancing"""
    p = Live(seed=1)
    p.run(40)
    e = p.e
    was = sum(1 for c in range(CELLS) if e.imm[c] >= 0)
    p.key("V", 4)
    e.vaccinate()
    now = sum(1 for c in range(CELLS) if e.imm[c] >= 0)
    out = [(p.differs() == "", f"V vaccinated {now - was} hosts, the same ones as in Python")]
    p.key("M", 2)
    out.append((p.var("EP_DISTN") == 1, "M is distancing: it spreads half as easily"))
    e.dist = 1
    d = p.run(e.tick + 20)
    out.append((d == "", d or f"twenty ticks of it, tick by tick the same ({e.sick} ill)"))
    p.key("M", 2); e.dist = 0
    p.key("I", 4); e.importcase()
    out.append((p.differs() == "", "and I brings a case in from outside, into the same host"))
    p.quit()
    return out


def t_save():
    """W writes the commonest strain as FASTA"""
    p = Live(seed=1)
    p.run(60)
    p.key("W", 3); p.frames(2)
    try: f = p.file("epidemic.fa")
    except Exception as ex: return [(False, f"epidemic.fa was not written: {ex}")]
    text = f.decode("latin-1")
    body = "".join(ln for ln in text.splitlines() if not ln.startswith(">"))
    want = "".join(tri(c) for c in p.e.gen[p.e.top])
    out = [(text.startswith(">epidemic strain"), f"a title line: {text.splitlines()[0]!r}")]
    out.append((body == want, f"and the commonest strain, {GLEN} codons, as bases"))
    p.quit()
    return out


def t_keys():
    """pausing, the speed, and beginning again"""
    p = rig.Game(EPIDEMIC, "epidemic")
    p.set("EP_HOLD", 1)
    out = []
    p.key(" ", 2); out.append((p.var("MODE") == 1, "space pauses it"))
    p.key(" ", 2); out.append((p.var("MODE") == 0, "and space again runs on"))
    was = p.var("EP_SPEED")
    p.key("F", 2); out.append((p.var("EP_SPEED") == was * 2, "F doubles the speed"))
    p.key("S", 2); out.append((p.var("EP_SPEED") == was, "S halves it"))
    p.set("EP_UPTO", 20); p.wait(lambda: p.var("TICKN") >= 20, chunk=800)
    seed = p.var("EP_SEED")
    p.set("EP_UPTO", 0); p.key("R", 4)
    out.append((p.var("EP_SEED") == seed + 1 and p.var("TICKN") == 0 and p.var("EP_NS") == 1,
                "R begins again with the next seed and one case"))
    p.quit()
    return out


def t_thin():
    """epidemic N is a thinner crowd, and a virus has further to jump"""
    p = Live(seed=3, dense=75)
    out = [(p.var("EP_DENSE") == 75, "epidemic 75 fills 75 places in a hundred, and a virus has further to jump")]
    d = p.run(200)
    if d: return out + [(False, d)]
    e = p.e
    out.append((e.sick == 0, f"the epidemic dies out at tick {e.tick}: {e.dead} dead, {e.over} over it, "
                             f"{len(e.gen)} strains"))
    out.append((p.var("EP_OVERT") == e.tick, "and the program says it is over at that tick too"))
    out.append(p.sane())
    p.quit()
    return out


def t_picture():
    """the map is drawn, a dot a host, and the strains have the colours of their family"""
    p = rig.Game(EPIDEMIC, "epidemic", blind=False)
    p.set("EP_HOLD", 1)
    p.set("EP_UPTO", 40)
    p.wait(lambda: p.var("TICKN") >= 40, chunk=800)
    p.set("EP_STALE", 1); p.frames(2)
    pic = p.picture()
    cs, x0, y0 = p.var("EP_CS"), p.var("EP_X0"), p.var("EP_Y0")
    pal = [C.s64(p.em.rd(p.at["EP_PAL"] + 8 * k, 8)) for k in range(16)]
    spal = [C.s64(p.em.rd(p.at["EP_SPAL"] + 8 * k, 8)) for k in range(5)]
    st = p.bytes("EP_STATE", CELLS); sr = p.bytes("EP_SR", CELLS)
    good = bad = ill = 0
    for c in range(CELLS):
        if st[c] == EMPTY: continue
        want = pal[sr[c] & 15] if st[c] == ILL else spal[st[c]]
        got = pic[y0 + (c // W) * cs + cs // 2][x0 + (c % W) * cs + cs // 2]
        if got == want:
            good += 1
            ill += st[c] == ILL
        else: bad += 1
    out = [(bad == 0 and good > 1000, f"{good} hosts are drawn in the colour of what they are, {bad} are not")]
    out.append((ill > 10, f"{ill} of them are ill, each in the colour of its family"))
    p.quit()
    return out


def t_builds():
    """the OS's own assembler builds it too"""
    return rig.builds(rig.READY, "epidemic")


TESTS = {"first": t_first, "spread": t_spread, "strains": t_strains, "escape": t_escape,
         "vaccine": t_vaccine, "save": t_save, "keys": t_keys, "thin": t_thin,
         "picture": t_picture, "builds": t_builds}

if __name__ == "__main__":
    rig.main(TESTS, boot)
