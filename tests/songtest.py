#!/usr/bin/env python3
"""Tests the styles, scales and duets of dnasong (examples/apps/dnasong.aa).
Its plain sounds, and what the card plays, are in soundtest.py.

    python3 tests/songtest.py            (all of it, side by side)

Every sound the program asks the kernel for is compared with the same rules
followed here in Python: for all 64 codons in each style, for the notes of each
scale, and for duets of real genes and of genes made with known differences.
"""
import os, random, re, sys
import rig
from rig import APPS, C, E, Run

SONG = os.path.join(APPS, "dnasong.aa")
CODONS = [a + b + c for a in "TCAG" for b in "TCAG" for c in "TCAG"]
AMINO = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
CODE = dict(zip(CODONS, AMINO))
MINOR = [11000, 13081, 14683, 16481, 19600, 22000, 26163, 29366, 32963, 39200, 44000, 52325, 58733, 65926, 78399, 88000]
SEMI = [11000, 11654, 12347, 13081, 13859, 14683, 15556, 16481, 17461, 18500, 19600, 20765]
STEPS = {"major": [0, 2, 4, 7, 9], "blues": [0, 3, 5, 6, 7, 10], "dorian": [0, 2, 3, 5, 7, 9, 10], "whole": [0, 2, 4, 6, 8, 10]}
PACE = {"classic": 14, "ambient": 45, "chiptune": 9, "drums": 10}
VOICE = {"ambient": [(4, 130, -1, 60), (20, 90, 0, 50), (21, 60, 0, 60), (20, 150, -1, 70)],
         "chiptune": [(2, 190, -1, 10), (0, 90, 1, 12), (1, 100, 0, 16), (18, 220, -1, 10)]}


def hz(scale, n):
    if scale == "minor": return MINOR[n]
    s = STEPS[scale]; o, k = divmod(n, len(s)); k = s[k] + 12 * o
    return SEMI[k % 12] << k // 12


def sound(codon, style, scale):
    """what a codon other than ATG and the stops asks for; BEND without its voice"""
    i = CODONS.index(codon); f, n, d = i >> 4, i & 15, PACE[style]; h = hz(scale, n)
    if style != "drums":
        w, v, o, ms = VOICE[style][f]
        return [("SOUND", w, h << o if o >= 0 else h >> -o, v, min(max(d * ms, 60), 4000))]
    return [[("SOUND", 4, 11000 + 600 * n, 255, 200), ("BEND", 3500)], [("SOUND", 6, 900000 + 60000 * n, 90, 30 + 6 * n)],
            [("SOUND", 6, 350000 + 20000 * n, 140, 150), ("SOUND", 2, 19000, 120, 80)], [("SOUND", 4, h, 170, 260), ("BEND", h >> 1)]][f]


SPECIAL = ("ATG", "TAA", "TAG", "TGA")
def calls(p): return [c[:2] if c[0] == "BEND" else c for c in p.em.calls if c[0] in ("SOUND", "BEND")]
def play(line, keys=""):
    if SONG in rig._labels:                      # what the run before left behind
        for n in ("NOW", "NEXT", "FILE2"): rig.READY.wr(rig._labels[SONG][n], 8, 0)
    p = Run(rig.READY, SONG, line)
    if keys: p.key(keys, 0)
    hurry(p); return p


def hurry(p):
    """no waiting: the next codon is due at once, and q ends the ringing after the last"""
    rang = [0]
    def step():
        if p.em.said().count("catg> ") > p.prompts: return True
        v = p.var
        if not v("NEXT") and not v("NOW"): return False                # (not begun)
        over = v("AT1") + 3 > v("LENA") or v("AT2") + 3 > v("LENB") if v("FILE2") else v("NOW") >= v("CODONS")
        if not over: p.set("NEXT", 0 if v("NOW") else 1)
        rang[0] += over
        if rang[0] == 5: p.em.type(b"q")
    p.wait(step)


def style(s):
    r, plain = [], [c for c in CODONS if c not in SPECIAL]
    got = calls(play(f"dnasong plain.fa {s}")); want = [x for c in plain for x in sound(c, s, "minor")]
    r.append((got == want, f"{s}: 60 codons, each with its own sound {next(((a, b) for a, b in zip(got, want) if a != b), (len(got), len(want))) if got != want else ''}"))
    r.append((len({tuple(sound(c, s, "minor")) for c in plain}) == 60, "no two of them alike"))
    p = play(f"dnasong special.fa {s}"); a = calls(p); q = play("dnasong special.fa"); b = calls(q)
    r.append((len(a) == len(b) == 16 and [x[:3] for x in a] == [x[:3] for x in b], "ATG and the stops keep their fanfare and their falls"))
    return r


def t_scales():
    r = []
    for n in STEPS:
        p = play(f"dnasong gs.fa chiptune {n}"); got = calls(p); want = [x for k in range(16) for x in sound(CODONS[48 + k], "chiptune", n)]
        r.append((got == want and f"[chiptune, {n}]" in p.said(), f"{n}: {' '.join(str(round(c[2] / 50)) for c in got)} Hz"))
    a, b = calls(play("dnasong gs.fa blues ambient")), [x for k in range(16) for x in sound(CODONS[48 + k], "ambient", "blues")]
    return r + [(a == b, "the words in any order")]


def longest(s):
    """the longest open reading frame from ATG with its stop; the first of equals"""
    s = s.upper(); best = ""
    for t in (s, s[::-1].translate(str.maketrans("ACGT", "TGCA"))):
        for f in range(3):
            o = None
            for i in range(f, len(t) - 2, 3):
                c = t[i:i + 3]
                if c == "ATG" and o is None: o = i
                if CODE[c] == "*" and o is not None:
                    if i + 3 - o > len(best) and (i - o) // 3 >= 20: best = t[o:i + 3]
                    o = None
            if o is not None: n = (len(t) - o) // 3 * 3; best = t[o:o + n] if n > len(best) and n >= 60 else best
    return best or s[:len(s) // 3 * 3]


def duet(a, b):
    """-> the words shown and the four counts"""
    i = j = 0; out, n = [], [0, 0, 0, 0]
    def alike(x, y): return x + 12 <= len(a) and y + 12 <= len(b) and a[x:x + 12] == b[y:y + 12]
    while i + 3 <= len(a) and j + 3 <= len(b):
        x, y = a[i:i + 3], b[j:j + 3]
        if x == y: out.append(x); n[0] += 1
        elif not alike(i + 3, j + 3) and (g := next(((d, w) for d in range(1, 61) for w in (0, 1) if alike(i + d * (not w), j + d * w)), None)):
            out.append(f"+{g[0]}"); n[3] += 1
            if g[1]: j += g[0]
            else: i += g[0]
            continue
        else: out.append(x + "/" + y); n[1 if CODE[x] == CODE[y] else 2] += 1
        i += 3; j += 3
    return out, n


def pair(names, words=""):
    r = []
    p = play(f"dnasong {names[0]} {names[1]} {words}", "+++++"); a, b = (longest("".join(FILES[n].decode().split("\n")[1:])) for n in names)
    out, n = duet(a, b); text = re.sub(r"\x1b\[[0-9;]*m", "", p.said()); body = text[text.index("]") + 1:text.index("played")].split()
    r.append((body == out, f"{names[0]} and {names[1]}: {len(out)} steps {'' if body == out else [(k, x, y) for k, (x, y) in enumerate(zip(body, out)) if x != y][:3] or (len(body), len(out))}"))
    tail = f"{n[0]} the same, {n[1]} differ but mean the same, {n[2]} mean another amino acid, {n[3]} gaps"
    r.append((tail in " ".join(text.split()), tail))
    clang = sum(c == ("SOUND", 7, 22000, 90, 120) for c in p.em.calls); slide = sum(c[0] == "SOUND" and c[1:3] in ((2, 40000), (2, 120000)) and c[3:] == (150, 300) for c in p.em.calls)
    r.append(((clang, slide) == (n[1] + n[2], n[3]), f"{clang} clangs and {slide} slides"))
    return r


def t_keys():
    p = Run(rig.READY, SONG, "dnasong plain.fa"); r = []
    for k, want in (("s", "[classic, major]"), ("t", "[ambient, major]"), ("ssss", "[ambient, minor]"), ("ttt", "[classic, minor]")):
        p.key(k, 0); p.wait(lambda: want in p.said()); r.append((True, f"{k}: {want}"))
    p.key("q", 0); p.ended(); r.append(("played" in p.said(), "q stops")); return r


def t_bad():
    r = []
    for line, want in (("dnasong plain.fa nothing.fa", "nothing.fa"), ("dnasong nothing.fa drums", "nothing.fa")):
        p = play(line); r.append((want in p.said().split("\n", 1)[1] and "exception" not in p.said() and not calls(p), f"{line}: {' '.join(p.said().split()[-6:-1])}"))
    return r


def dna(n): return open(os.path.join(E.ROOT, "examples/dna/small", n), "rb").read()
def fa(s): return (">x\n" + s + "\n").encode()
_r = random.Random(18)
_g = "ATG" + "".join(_r.choice([c for c in CODONS if CODE[c] != "*"]) for _ in range(150)) + "TAA"
_m = _g[:60] + "GAC" * 3 + _g[60:200] + _g[209:300] + {"A": "C", "C": "A", "G": "T", "T": "G"}[_g[300]] + _g[301:400] + _g[401:]      # 9 more, 9 fewer, one other, 1 fewer
FILES = {"plain.fa": fa("".join(c for c in CODONS if c not in SPECIAL)), "gs.fa": fa("".join(CODONS[48:])), "special.fa": fa("".join(SPECIAL)),
         "made.fa": fa(_g), "mutant.fa": fa(_m), "human.fa": dna("human-insulin.fa"), "mouse.fa": dna("mouse-insulin-2.fa"), "fish.fa": dna("zebrafish-insulin.fa"),
         "alpha.fa": dna("human-alpha-globin.fa"), "beta.fa": dna("human-beta-globin.fa")}


def boot(): rig.READY = rig.ready([SONG], FILES, video=None, sources=("dnasong.aa", "fasta.inc", "dna.inc"), card=True)


if __name__ == "__main__":
    rig.main({**{s: (lambda s=s: style(s)) for s in ("ambient", "chiptune", "drums")}, "scales": t_scales, "keys": t_keys, "bad": t_bad,
              "made": lambda: pair(("made.fa", "mutant.fa")), "same": lambda: pair(("made.fa", "made.fa"), "drums"), "mouse": lambda: pair(("human.fa", "mouse.fa"), "chiptune blues"),
              "fish": lambda: pair(("human.fa", "fish.fa")), "globins": lambda: pair(("alpha.fa", "beta.fa"), "chiptune"), "asm": lambda: rig.builds(rig.READY, "dnasong")}, boot)
