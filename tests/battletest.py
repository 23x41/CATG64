#!/usr/bin/env python3
"""Tests battle (examples/apps/battle.aa): every fighter's numbers from its protein, and whole matches, move
by move with the same dice, against the same rules in Python.  With `balance` it prints how often each gene wins.

    python3 tests/battletest.py            (all of it, side by side)
"""
import collections, glob, os, random, sys
import rig
from rig import APPS, C, DOWN, UP, Run

BATTLE = os.path.join(APPS, "battle.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
KNOWN = [("silk", 1), ("fibroin", 1), ("lucifer", 2), ("luxa", 2), ("gfp", 2), ("dsred", 2), ("aequorin", 2), ("rhodopsin", 2), ("lysozyme", 3), ("defensin", 3), ("lactamase", 3), ("antifreeze", 4), ("reca", 5), ("dsup", 5), ("capsaicin", 6),
         ("conotoxin", 6), ("virus", 7), ("phage", 7), ("growth", 8), ("insulin", 8), ("erythropoietin", 8)]
FIELDS = "num max hp arm pow spd sting type pois dose blind skip own uses size".split()
M64 = 2 ** 64 - 1


def protein(path):
    """the longest open reading frame, ATG to the stop, of both strands (20 or more); of two as long, the first in FA_ORFS's order"""
    with open(path) as f: s = "".join(c for ln in f if ln[0] not in ">;" for c in ln.upper().replace("U", "T") if c in "ACGT")
    best = []
    for sign, t in enumerate((s, s[::-1].translate(str.maketrans("ACGT", "TGCA")))):
        for f in range(3):
            at = None; p = "".join(AA["TCAG".index(t[i]) * 16 + "TCAG".index(t[i + 1]) * 4 + "TCAG".index(t[i + 2])] for i in range(f, len(t) - 2, 3)) + "$"
            for i, c in enumerate(p):
                if c == "M" and at is None: at = i
                elif c in "*$":
                    if at is not None and i - at >= 20: best.append((-(i - at), len(best), p[at:i]))
                    at = None
    return min(best)[2] if len(s) >= 30 and best else None


class F:
    def __init__(self, path):
        p = protein(path); self.name = os.path.basename(path)[:-3]; self.ok = p is not None
        if not p: return
        n = min(len(p), 600); q = lambda k: 100 * sum(c in k for c in p) // len(p)
        self.size, self.arm, self.pow, self.spd, self.sting = len(p), min(40, max(0, q("GAS") - 15)), 10 + q("DEKR") // 2, 50 + q("FWY") - n // 15, q("C"); self.max = self.hp = 60 + n // 10
        t = [2 * (q("DE") - 10), 2 * (q("KR") - 10), q("ALIMFWPV") - 40, q("STNQHY") - 26]; self.type = t.index(max(t)); self.own = next((k for w, k in KNOWN if w in self.name), 0); self.fresh()
    def fresh(self): self.pois = self.dose = self.blind = self.skip = 0; self.uses = 2
    def state(self): return [getattr(self, k) for k in FIELDS[1:]]


class Match:
    """FIGHTERS of a folder in the disk's order, and the dice"""
    def __init__(self, you, others, seed): self.you, self.others, self.seed, self.round, self.mode = you, others, seed, 0, 1
    def dice(self, n): self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64; return (self.seed >> 33) % n
    def factor(self): return {1: 150, 3: 67}.get(self.d.type - self.a.type & 3, 100)
    def soften(self, x, pct): return x * 100 // (100 + self.d.arm * pct // 50)
    def hurt(self, x): self.done = min(self.d.hp, max(1, x * (85 + self.dice(31)) // 100)); self.d.hp -= self.done
    def heal(self, x): self.done = min(x, self.a.max - self.a.hp); self.a.hp += self.done
    def misses(self):
        if self.a.blind:
            self.a.blind -= 1
            if self.dice(100) < 60: return True
        return self.dice(16) == 0
    def act(self, a, d, m):
        self.a, self.d = a, d
        if a.skip: a.skip -= 1; return
        if m == 3 and a.sting < 4: a.arm = min(60, a.arm + 12); return
        if m == 4:
            if not a.uses: return
            a.uses -= 1; k = a.own
            if k == 0: self.heal(a.max // 4)
            elif k == 1: d.skip = 1; a.arm = min(60, a.arm + 10)
            elif k == 2: d.blind = 2
            elif k == 3: d.arm = 0; self.hurt(self.soften(a.pow, 100))
            elif k == 4: d.skip = 2
            elif k == 5: self.heal(a.max * 45 // 100)
            elif k == 6: self.hurt(self.soften(a.pow * 8 // 5, 100))
            elif k == 7: self.hurt(self.soften(a.pow, 100)); self.heal(self.done)
            else: a.pow = a.pow * 5 // 4
            return
        if self.misses(): return
        if m == 1: self.hurt(self.soften(a.pow, 100))
        elif m == 2: self.hurt(self.soften(a.pow * 8 * self.factor() // 1000, 50))
        else: self.hurt(self.soften(a.pow // 3, 100)); d.pois, d.dose = 4, a.sting // 2 + 2
    def choose(self, a, d):
        self.a, self.d = a, d
        if a.uses:
            if a.own in (0, 5, 7):
                if a.hp * 100 < a.max * 35: return 4
            elif self.dice(100) < 35: return 4
        if a.sting >= 4:
            if not d.pois and self.dice(100) < 50: return 3
        elif a.arm < 20 and self.dice(100) < 20: return 3
        return 2 if self.soften(a.pow, 100) < self.soften(a.pow * 8 * self.factor() // 1000, 50) else 1
    def nextfoe(self):
        if self.round == 6: self.mode = 5; return
        while True:
            i = self.dice(len(self.others)); foe = self.others[i]
            if foe.name != self.you.name:
                foe = F.__new__(F); foe.__dict__.update(self.others[i].__dict__)
                if foe.ok: break
        p = self.round * 7 + 76; foe.max = foe.hp = foe.max * p // 100; foe.pow = foe.pow * p // 100; self.foe = foe; self.you.fresh(); self.mode = 1
    def over(self):
        y, f = self.you, self.foe
        if y.hp < 1: self.mode = 4
        elif f.hp < 1: self.round += 1; self.a = y; self.heal(y.max * 3 // 4); y.pow = y.pow * 21 // 20; self.mode = 3
        return self.mode != 1
    def turn(self, m):
        y, f = self.you, self.foe; t = self.choose(f, y); order = [(y, f, m), (f, y, t)] if y.spd >= f.spd else [(f, y, t), (y, f, m)]
        for a, d, k in order:
            self.act(a, d, k)
            if self.over(): return
        for x in (y, f):
            if x.pois and x.hp >= 1: x.pois -= 1; x.hp -= min(x.hp, x.dose)
        self.over()


FILES = sorted(os.path.basename(p) for p in glob.glob(SMALL + "/*.fa"))
def read(g, who): return [g.var(who, k) for k in range(1, 15)]
def name(g, who): return g.bytes(g.at[who] + 128, 40).split(b"\0")[0].decode()
def start(seed=1):
    g = Run(rig.READY, BATTLE, "battle /small").blind(); g.em.blind[g.at["DRAW"]] = 0; g.frames(2); g.set("PL_SEED", seed); return g


def fighters(part):
    g, r, bad = start(), [], []; seen = collections.Counter(); r.append((g.var("COUNT") == len(FILES), f"{len(FILES)} genes in the list"))
    for i, n in list(enumerate(FILES))[part::4]:
        g.set("SEL", max(0, i - 1)); g.key(DOWN if i else UP, 2); f = F(os.path.join(SMALL, n)); got = read(g, "YOU")
        if bool(g.var("GOOD")) != f.ok or f.ok and (got != f.state() or name(g, "YOU") != f.name): bad.append((n, got, f.ok and f.state()))
        seen[f.type if f.ok else "no protein"] += 1
    r.append((not bad, f"{sum(seen.values())} fighters, each number as in Python {bad[:2] or ''}")); g.em.type(b"q"); g.ended(); return r


def match(gene, seed, policy):
    """a whole match, the state after every turn against Python"""
    g = start(); sel = next(i for i, n in enumerate(FILES) if gene in n); g.set("SEL", sel - 1); g.key(DOWN, 2); g.set("PL_SEED", seed); R = random.Random(seed)
    m = Match(F(os.path.join(SMALL, FILES[sel])), [F(os.path.join(SMALL, n)) for n in FILES], seed); m.nextfoe(); g.key("\n", 2); turns = 0; bad = []; fights = []
    while m.mode in (1, 3) and not bad:
        got = [read(g, "YOU"), read(g, "FOE"), g.var("MODE"), name(g, "FOE")]
        if got != [m.you.state(), m.foe.state(), m.mode, m.foe.name]: bad.append((turns, got, [m.you.state(), m.foe.state(), m.mode, m.foe.name])); break
        if m.mode == 3: m.nextfoe(); fights.append(m.foe.name); g.kernel("__TICKS", g.kernel("__TICKS") + 60); g.key("\n", 2); continue
        k = policy(m, R); m.turn(k); g.key(str(k), 1); turns += 1
        while g.var("MODE") == 2: g.kernel("__TICKS", g.kernel("__TICKS") + 80); g.frames(1)
    end = g.var("MODE"); g.frames(1); return [(not bad and end == m.mode, f"{gene}: {turns} turns, {m.round} fights won, each number as in Python {bad[:1] or ''}")], m, g


def clever(m, R):
    """not a bad player: heals when low, stings first, else the harder blow"""
    y, f = m.you, m.foe; s = m.seed; m.a, m.d = y, f; best = 2 if m.soften(y.pow, 100) < m.soften(y.pow * 8 * m.factor() // 1000, 50) else 1; m.seed = s
    if y.uses and (y.own not in (0, 5, 7) or y.hp * 100 < y.max * 45): return 4
    if y.sting >= 4 and not f.pois: return 3
    return best
def anything(m, R): return R.randrange(1, 5)


def t_fighters1(): return fighters(0)
def t_fighters2(): return fighters(1)
def t_fighters3(): return fighters(2)
def t_fighters4(): return fighters(3)
def t_silk(): return match("spider-silk", 7, clever)[0]
def t_snail(): return match("conotoxin", 8, clever)[0]
def t_wild():
    r = []
    for gene, seed in (("firefly", 3), ("phage-ms2", 4), ("chicken-lysozyme", 6)): a, m, g = match(gene, seed, anything); r += a; g.em.type(b"q"); g.ended()
    r.append(("battle: " in g.said() and "won" in g.said(), "Q ends it")); return r
def t_rules():
    """in Python only: what the plan asks for, and that nobody always wins"""
    fs = {n[:-3]: F(os.path.join(SMALL, n)) for n in FILES}; good = {k: f for k, f in fs.items() if f.ok}; r = [(good["spider-silk"].arm >= 35 and max(good.values(), key=lambda f: f.sting).name == "cone-snail-conotoxin", "silk is armour, conotoxin is poison")]
    r.append((set(f.type for f in good.values()) == {0, 1, 2, 3}, f"all four types: {sorted(collections.Counter(f.type for f in good.values()).items())}")); wins = balance(12); each = [sum(w == 6 for w in v) / len(v) for v in wins.values()]
    r.append((.15 < sum(each) / len(each) < .5, f"played well, a gene beats all six in {100 * sum(each) / len(each):.0f} % of matches, {sum(e == 0 for e in each)} genes never")); return r
def balance(n):
    out = {}
    for f in FILES:
        if not F(os.path.join(SMALL, f)).ok: continue
        out[f] = []
    fs = [F(os.path.join(SMALL, n)) for n in FILES]
    for f in out:
        for k in range(n):
            you = F.__new__(F); you.__dict__.update(next(x for x in fs if x.name == f[:-3]).__dict__); m = Match(you, fs, k * 977 + 5); R = random.Random(k); m.nextfoe()
            while m.mode in (1, 3): m.nextfoe() if m.mode == 3 else m.turn(clever(m, R))
            out[f].append(m.round)
    return out
def t_asm(): return rig.builds(rig.READY, "battle")


def boot(): rig.READY = rig.ready([BATTLE], folders=[SMALL], sources=("battle.aa", "fasta.inc", "dna.inc", "ui.inc", "play.inc"), video=(200, 150))


if __name__ == "__main__":
    if sys.argv[1:] == ["balance"]:
        for k, v in sorted(balance(40).items(), key=lambda x: sum(x[1])): print(f"{k[:-3]:28} {sum(w == 6 for w in v) * 100 // len(v):3} %  {sum(v) / len(v):.1f}  {F(os.path.join(SMALL, k)).state()[1:7]}")
    else: rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
