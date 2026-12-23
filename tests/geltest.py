#!/usr/bin/env python3
"""Tests gel (examples/apps/gel.aa), which cuts DNA with EcoRI and BamHI.

    python3 tests/geltest.py             (all of it, side by side)
    python3 tests/geltest.py lambda save (only those)

The pieces are worked out here with string searches, and for phage lambda they
are also the sizes every catalogue prints.  Then the bands are looked for in
the pixels: each where its size puts it, and nothing glowing in between.
"""
import os, random, re
import rig
from rig import APPS, C, E, Run

GEL = os.path.join(APPS, "gel.aa")
LANES = [None, (), ("GAATTC",), ("GGATCC",), ("GAATTC", "GGATCC")]
LADDER = [10000, 8000, 6000, 5000, 4000, 3000, 2500, 2000, 1500, 1000, 750, 500, 250]
KS = [6000, 3000, 1000]
rnd = random.Random("gel")
def dna(n): return "".join(rnd.choice("ACGT") for _ in range(n)).replace("GAATTC", "GAATTG").replace("GGATCC", "GGATCG")
# sites side by side, and one that is only there when the ends are joined
MADE = "TTC" + dna(400) + "GAATTC" + dna(90) + "GGATCC" + "GAATTC" + dna(1200) + "GGATCC" + dna(300) + "GAA"
with open(os.path.join(E.ROOT, "examples/dna/large/phage-lambda.fa"), "rb") as f: LAMBDA = f.read()


def seq(b): return "".join(x.strip() for x in b.decode().split("\n") if x[:1] != ">").upper()


def pieces(s, sites, ring=False):
    n = len(s); t = s + s[:5] if ring else s
    cuts = sorted(m.start() + 1 for x in sites for m in re.finditer(f"(?={x})", t))
    if not ring: ends = [0, *cuts, n]; r = [(a, b - a) for a, b in zip(ends, ends[1:])]
    elif not cuts: r = [(0, n)]
    else: r = [(a % n, b - a) for a, b in zip(cuts, [*cuts[1:], cuts[0] + n])]
    return sorted(r, key=lambda p: (-p[1], p[0]))


def got(p, lane):
    n = p.var("COUNTS", lane); a = 0xC00000 + 48000 * lane
    q = lambda k, i: C.s64(p.em.rd(a + 24 * k + 8 * i, 8))
    return sorted([(q(k, 0), q(k, 1)) for k in range(n)], key=lambda x: (-x[1], x[0])), [q(k, 1) for k in range(n)], [q(k, 2) for k in range(n)]


def run(line): p = Run(rig.READY, GEL, line); p.frames(1); return p


def cuts(p, s, ring, what):
    bad = []
    for lane in range(1, 5):
        g, sizes, _ = got(p, lane)
        if g != pieces(s, LANES[lane], ring) or sizes != sorted(sizes, reverse=True): bad.append((lane, g[:4], pieces(s, LANES[lane], ring)[:4]))
    return not bad, f"{what}: pieces of every lane, {[len(pieces(s, x, ring)) for x in LANES[1:]]} {bad[:1] or ''}"


def t_lambda():
    p = run("gel lambda.fa"); s = seq(LAMBDA)
    return [cuts(p, s, False, "phage lambda"),
            (got(p, 2)[1] == [21226, 7421, 5804, 5643, 4878, 3530], "EcoRI: 21226 7421 5804 5643 4878 3530, as in the catalogue"),
            (got(p, 3)[1] == [16841, 7233, 6770, 6527, 5626, 5505], "BamHI: 16841 7233 6770 6527 5626 5505")]


def t_ring():
    p = run("gel made.fa"); r = [cuts(p, MADE, False, "a straight piece")]
    p.key("c"); r.append(cuts(p, MADE, True, "as a ring, with a site over the join"))
    p.key("c"); r.append(cuts(p, MADE, False, "and straight again"))
    return r


def t_bands():
    p = run("gel made.fa"); out = []
    for agar, key in ((1, ""), (2, "+"), (1, "-"), (0, "-")):
        if key: p.key(key)
        p.set("AUTO", 0); p.set("RUN", 1000); p.frames(2)
        pix = p.picture(); well, deep = p.var("WELL"), p.var("DEEP"); wrong = []; n = 0
        for lane in range(5):
            sizes = LADDER if lane == 0 else [b for _, b in pieces(MADE, LANES[lane])]
            ys = [well + deep * KS[agar] * 1000 // (KS[agar] + b) // 1000 for b in sizes]
            if ys != got(p, lane)[2]: wrong.append((lane, "rows", ys, got(p, lane)[2]))
            x = p.var("GX0") + lane * p.var("LANEW") + p.var("LANEW") // 2; n += len(ys)
            for y in range(well, p.var("UI_AH") - 4):
                lit = (pix[y][x] >> 16) > 0x40; near = min(abs(y - v) for v in ys)
                if near == 0 and not lit or near > 3 and pix[y][x] != 0x1A0A14: wrong.append((lane, y, hex(pix[y][x])))
        out.append((not wrong, f"{('0.7', '1', '2')[agar]}% agarose: {n} bands glow where their sizes put them, and nothing else does {wrong[:2] or ''}"))
    p.set("RUN", 0); p.set("AUTO", 1); a = p.var("RUN"); p.frames(6)
    out.append((p.var("RUN") > a, "it runs by itself")); p.key(" "); a = p.var("RUN"); p.frames(3); out.append((p.var("RUN") == a, "space stops it"))
    p.key("r"); out.append((p.var("RUN") < 100, "R runs it again"))
    return out


def t_save():
    p = run("gel made.fa"); p.set("RUN", 1000); p.key("c"); p.set("RUN", 1000); r = []
    p.key("\x1b[D"); p.key("\x1b[D"); p.key("s"); r.append(("not yours" in p.bytes("NOTE", 60).split(b"\0")[0].decode(), "the ladder cannot be cut out"))
    p.key("\x1b[C"); p.key("\x1b[C"); p.key("\x1b[B"); p.key("s"); p.key("\x1b[A"); p.key("s")
    n = len(MADE)
    for name, band in (("cut1.fa", 1), ("cut2.fa", 0)):
        at, b = got(p, 2)[0][band]; f = p.file(name)
        r.append((seq(f) == (MADE * 2)[at:at + b] and all(len(x) <= 60 for x in f.decode().split("\n")[1:]) and f"{at + 1} to {(at + b - 1) % n + 1} of".encode() in f,
                  f"{name}: band {band + 1} of EcoRI, {b} bases{', over the join' if at + b > n else ''}"))
    x = p.var("GX0") + 4 * p.var("LANEW") + 5; ys = got(p, 4)[2]
    p.click(x, ys[2] + 1); r.append(((p.var("SEL"), p.var("BAND")) == (4, 2), "a click chooses the band under it"))
    p.em.type(b"q"); p.ended(); r.append((True, "q ends it"))
    return r


def t_words():
    p = Run(rig.READY, GEL, "gel"); p.ended(); a = p.said(); p = Run(rig.READY, GEL, "gel tiny.fa"); p.ended()
    raw, text = E.boot(E.disk_of(GEL, "examples/dna/small/viroid-pstvd.fa"), [(0, b"gel viroid-pstvd.fa\n")])
    return [("usage: gel FILE" in a, "without a file it says how it is used"), ("12 bases at least" in p.said(), "a file too short"),
            ("this screen is text only" in E.typed(text, "gel viroid-pstvd.fa"), "no pixels: it says so and ends")]


def t_asm(): return rig.builds(rig.READY, "gel")


def boot():
    rig.READY = rig.ready([GEL], {"lambda.fa": LAMBDA, "made.fa": f">made\n{MADE}\n".encode(), "tiny.fa": b">t\nGAATTC\n"},
                          sources=("gel.aa", "fasta.inc", "ui.inc"))


if __name__ == "__main__":
    rig.main({"lambda": t_lambda, "ring": t_ring, "bands": t_bands, "save": t_save, "words": t_words, "asm": t_asm}, boot)
