#!/usr/bin/env python3
"""Tests crispr (examples/apps/crispr.aa): the same CRISPR rules in Python -- PAM sites, guides,
off-target counting, where Cas9 cuts, NHEJ and HDR repair and the protein that comes out -- and a
bot that plays all four jobs and wins them.

    python3 tests/crisprtest.py            (all of it, side by side)
"""
import os, sys
import rig
from rig import APPS, Run

CRISPR = os.path.join(APPS, "crispr.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
B = "TCAG"
AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
EDIT = 0xA00000
M64 = 2 ** 64 - 1
SEED, MAXMM, SEEDMM, MAXOFF, HDRFAR = 10, 8, 1, 3, 12
#            file                   codon base healthy ill repair     (healthy and ill: code + 1)
JOBS = [("human-beta-globin.fa",      7, 1, 3, 1, 2),
        ("ecoli-lacz.fa",            10, 1, 0, 0, 1),
        ("human-apoe.fa",           130, 0, 1, 2, 2),
        ("hepatitis-b-virus.fa",     10, 1, 0, 0, 1)]
GENES = sorted(set(j[0] for j in JOBS))


def parse(path):
    """the file's bases as fasta.inc reads them: T=0 C=1 A=2 G=3"""
    with open(path) as f:
        return [B.index(c) for ln in f if ln[:1] not in (">", ";")
                for c in ln.upper().replace("U", "T") if c in B]


def codon(s, i): return s[i] * 16 + s[i + 1] * 4 + s[i + 2]


def orfs(s, mn=20):
    """FA_ORFS: every reading frame of both strands, longest first, equal ones in this order"""
    rc = [b ^ 2 for b in reversed(s)]
    out = []
    for seq, sign in ((s, 1), (rc, -1)):
        for f in range(3):
            op, i = -1, f
            while i + 3 <= len(seq):
                c = codon(seq, i)
                if op < 0 and c == 35: op = i
                elif AA[c] == "*":
                    if op >= 0 and (i + 3 - op) // 3 >= mn: out.append(((i + 3 - op) // 3 - 1, sign, f, op, i + 3))
                    op = -1
                i += 3
            if op >= 0 and (len(seq) - op) // 3 >= mn: out.append(((len(seq) - op) // 3, sign, f, op, op + 3 * ((len(seq) - op) // 3)))
    rec = []
    for aa, sign, f, a, b in out:
        rec.append((aa, sign, (f + 1) * sign, a + 1, b) if sign > 0 else (aa, sign, (f + 1) * sign, len(s) - a, len(s) - b + 1))
    rec.sort(key=lambda r: -r[0])              # a stable sort, as FO_SORT is
    return rec


class Job:
    """one job of crispr, played the same way"""
    def __init__(self, n):
        name, self.codon, self.base, self.well, self.ill, self.want = JOBS[n - 1]
        s = parse(os.path.join(SMALL, name))
        aa, sign, frame, start, end = orfs(s)[0]
        self.orfa, self.orfb, self.seq = start - 1, end, list(s)
        self.target = self.orfa + (self.codon - 1) * 3 + self.base
        self.mode = self.offs = self.cut = self.dele = self.how = self.won = 0
        self.len0, self.prot0 = self.translate()
        if self.ill: self.seq[self.target] = self.ill - 1
        self.cur = max(0, self.target - 40)
        self.guide, self.score, self.len1, self.prot1 = -1, 100, 0, ""
        self._s = self._g = None
        self.nextpam()

    # --- the gene ---
    def translate(self):
        p = ""
        i = self.orfa
        while i + 2 < len(self.seq) - self.dele:
            c = AA[codon(self.seq, i)]
            if c == "*": break
            p += c; i += 3
        return len(p), p

    def pamat(self, i):
        """1 at an NGG site, 2 at a CCN one, 0 where a guide does not fit"""
        n = len(self.seq) - self.dele
        if i < 20 or i + 2 >= n: return 0
        if self.seq[i + 1] == 3 and self.seq[i + 2] == 3: return 1
        if self.seq[i] == 1 and self.seq[i + 1] == 1 and i + 22 < n: return 2
        return 0

    def guideof(self, i):
        if self.pamat(i) == 2: return [self.seq[i + 22 - j] ^ 2 for j in range(20)]
        return [self.seq[i - 20 + j] for j in range(20)]

    def cutof(self, i): return i + 6 if self.pamat(i) == 2 else i - 3

    def guides(self):
        """every site and its guide, worked out once"""
        if self._g is None: self._g = [(i, self.guideof(i)) for i in self.sites()]
        return self._g

    def countoff(self, at):
        """other sites the guide would cut too: 3 mismatches at most, 1 of them in the seed"""
        g, k = self.guideof(at), 0
        for i, o in self.guides():
            if i == at: continue
            mm = [j for j in range(20) if g[j] != o[j]]
            if len(mm) <= MAXMM and sum(j >= 20 - SEED for j in mm) <= SEEDMM: k += 1
        return k

    def sites(self):
        if self._s is None: self._s = [i for i in range(len(self.seq) - self.dele) if self.pamat(i)]
        return self._s

    # --- playing ---
    def nextpam(self):
        for i in range(self.cur + 1, len(self.seq) - self.dele):
            if self.pamat(i): self.cur = i; return
    def prevpam(self):
        for i in range(self.cur - 1, -1, -1):
            if self.pamat(i): self.cur = i; return
    def by(self, d): self.cur = min(max(self.cur + d, 0), len(self.seq) - self.dele - 1)

    def take(self):
        if self.mode > 2 or not self.pamat(self.cur): return
        self.guide, self.strand = self.cur, self.pamat(self.cur)
        self.gbuf = self.guideof(self.cur); self.cut = self.cutof(self.cur)
        self.offs = self.countoff(self.cur); self.mode, self.dele = 1, 0

    def docut(self):
        if self.mode == 1: self.mode = 2

    def repair(self, how, rnd):
        if self.mode != 2: return
        self.how = how
        if how == 1:
            self.dele = rnd(3) + 1
            self._s = self._g = None
            del self.seq[self.cut:self.cut + self.dele]
            self.seq += [0] * self.dele                  # (EDIT keeps its old tail; DEL hides it)
        elif abs(self.cut - self.target) <= HDRFAR and self.ill:
            self.seq[self.target] = self.well - 1
        self.judge()

    def judge(self):
        self.len1, self.prot1 = self.translate()
        self.score = max(0, self.score - 12 * self.offs)
        if self.how != self.want: self.score = max(0, self.score - 20)
        if self.want == 2: self.won = int(self.len1 == self.len0 and self.prot1 == self.prot0)
        else: self.won = int(5 * self.len1 < 3 * self.len0)
        if self.offs > MAXOFF or self.score < 1: self.won = 0
        self.mode = 4 if self.won else 5
        if not self.won: self.score = 0


VARS = "MODE CUR GUIDE GSTRAND CUT OFFS DEL SCORE WON LEN0 LEN1 TARGET ORFA ORFB".split()


def rnd_of(g):
    """PL_RND, rolled here from the seed the program has, and never written back"""
    st = [g.var("PL_SEED")]
    def roll(n):
        st[0] = (st[0] * 6364136223846793005 + 1442695040888963407) & M64
        return (st[0] >> 33) % n
    return roll


def start(n, seed=12345):
    g = Run(rig.READY, CRISPR, f"crispr {n}").blind()
    g.em.blind[g.at["DRAW"]] = 0; g.frames(2); g.set("PL_SEED", seed)
    return g


def same(g, j, what, bad):
    got = [g.var(v) for v in VARS]
    want = [j.mode, j.cur, j.guide, getattr(j, "strand", 0), j.cut, j.offs, j.dele,
            j.score, j.won, j.len0, j.len1, j.target, j.orfa, j.orfb]
    if got != want: bad.append((what, dict(zip(VARS, got)), dict(zip(VARS, want))))
    n = len(j.seq) - j.dele
    if g.bytes(EDIT, n) != bytes(j.seq[:n]): bad.append((what + ": the gene itself", "", ""))


def play(n, moves, seed=12345):
    """the moves, with the state checked after each"""
    g, j = start(n, seed), Job(n); roll = rnd_of(g); bad = []
    same(g, j, "at the start", bad)
    for k in moves:
        if k in ("1", "2"): j.repair(int(k), roll)      # (the dice, before the program rolls them)
        g.key(k, 2)
        if k == "n": j.nextpam()
        elif k == "p": j.prevpam()
        elif k == " ": j.take()
        elif k == "c": j.docut()
        elif k == rig.RIGHT: j.by(1)
        elif k == rig.LEFT: j.by(-1)
        same(g, j, f"after {k!r}", bad)
    return g, j, bad


def tosite(j, want):
    """n (or p) presses from where the cursor is to the first site `want` likes"""
    at = [i for i in j.sites() if i > j.cur]
    for k, i in enumerate(at):
        if want(i): return ["n"] * (k + 1), i
    raise AssertionError("no site for this job")


def hdr(n):
    """mend the letter: a guide that reaches it and cuts nowhere else"""
    j = Job(n); keys, i = tosite(j, lambda i: abs(j.cutof(i) - j.target) <= HDRFAR and not j.countoff(i))
    g, j, bad = play(n, keys + [" ", "c", "2"])
    r = [(not bad, f"job {n}: HDR at site {i}, every number as in Python {bad[:1] or ''}")]
    r.append((j.won and j.score == 100 and g.var("MODE") == 4, f"job {n}: mended, {j.len1} amino acids, score {j.score}"))
    r.append((g.bytes(0xA60000, j.len1) == j.prot1.encode(), f"job {n}: the protein is {j.prot1[:12]}..."))
    return r


def nhej(n):
    """knock it out: the first guide that cuts only here, then let the cell join it badly"""
    j = Job(n); keys, i = tosite(j, lambda i: not j.countoff(i))
    g, j, bad = play(n, keys + [" ", "c", "1"])
    r = [(not bad, f"job {n}: NHEJ at site {i}, every number as in Python {bad[:1] or ''}")]
    r.append((j.won and j.dele in (1, 2, 3) and g.var("MODE") == 4, f"job {n}: {j.len0} amino acids cut to {j.len1}, {j.dele} bases lost"))
    return r


def t_job1(): return hdr(1)
def t_job2(): return nhej(2)
def t_job3(): return hdr(3)
def t_job4(): return nhej(4)


def t_moves():
    """the cursor, the PAM hunt, and a site Cas9 cannot use"""
    j = Job(1); g, j, bad = play(1, ["n", "n", "p", "p", rig.RIGHT, rig.RIGHT, rig.RIGHT, rig.LEFT])
    r = [(not bad, f"job 1: n p and the arrows {bad[:1] or ''}")]
    while j.pamat(j.cur): g.key(rig.RIGHT, 2); j.by(1)
    g.key(" ", 2)
    r.append((g.var("MODE") == 0 and g.var("GUIDE") == -1, "no guide without a PAM"))
    r.append((b"No PAM here" in g.bytes("MSG", 60), "and it says why"))
    return r


def t_offtarget():
    """a guide that fits somewhere else too: every cut it makes there costs 12"""
    j = Job(2); i = next(k for k, _ in j.guides() if j.countoff(k) > 0)
    g = start(2); roll = rnd_of(g); g.set("CUR", i); j.cur = i; bad = []
    g.key(" ", 2); j.take(); same(g, j, "the guide", bad)
    g.key("c", 2); j.docut(); same(g, j, "the cut", bad)
    j.repair(1, roll); g.key("1", 2); same(g, j, "the repair", bad)
    return [(not bad and j.offs > 0, f"job 2: a guide at {i} with {j.offs} off-target cuts {bad[:1] or ''}"),
            (j.score == 100 - 12 * j.offs, f"each one costs 12: the score is {j.score}")]


def t_wrong():
    """the repair the job did not ask for: 20 off, and the protein is not what it wanted"""
    j = Job(1); keys, i = tosite(j, lambda i: abs(j.cutof(i) - j.target) <= HDRFAR and not j.countoff(i))
    g, j, bad = play(1, keys + [" ", "c", "1"])
    return [(not bad, f"job 1 by NHEJ: as in Python {bad[:1] or ''}"),
            (not j.won and g.var("MODE") == 5 and g.var("SCORE") == 0, "it fails, and the score is 0")]


def t_sites():
    """the PAM sites of all four genes, and the guides and cuts of the first of them"""
    r = []
    for n in (1, 2, 3, 4):
        j = Job(n); s = j.sites()
        r.append((len(s) > 50, f"job {n}: {len(s)} PAM sites in {len(j.seq)} bases"))
    j = Job(1); g = start(1); good = True
    for i in j.sites()[:6]:
        g.set("CUR", i); g.key(" ", 2)
        if [g.var("CUT"), g.var("GSTRAND"), list(g.bytes("GBUF", 20))] != [j.cutof(i), j.pamat(i), j.guideof(i)]: good = False
        g.set("MODE", 0)
    r.append((good, "the guide, the strand and the cut of the first six sites"))
    return r


def t_quit():
    g, j, bad = play(1, ["n", " "])
    g.em.type(b"q"); g.ended()
    return [("crispr: job 1" in g.said(), f"Q ends it: {g.said().strip()[:60]!r}")]


def t_asm(): return rig.builds(rig.READY, "crispr")


def boot():
    files = {"dna/small/" + n: open(os.path.join(SMALL, n), "rb").read() for n in GENES}
    rig.READY = rig.ready([CRISPR], files, video=(200, 150),
                          sources=("crispr.aa", "fasta.inc", "dna.inc", "ui.inc", "play.inc"))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
