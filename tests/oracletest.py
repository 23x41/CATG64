#!/usr/bin/env python3
"""Tests oracle (examples/apps/oracle.aa): a poem and a story out of a gene.

    python3 tests/oracletest.py          (all of it, side by side)

The grammar is read out of the program's source and followed here again, a
codon for every choice, and every word, its colour and the line it is on are
compared with what the program prints.
"""
import itertools, os, random, re
import rig
from rig import APPS, C, E, Run

ORACLE = os.path.join(APPS, "oracle.aa")
CODONS = ["".join(c) for c in itertools.product("TCAG", repeat=3)]
CODE = dict(zip(CODONS, "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))
INK = {a: k for k, s in ((1, "AVLIMFW"), (2, "DE"), (3, "KRH"), (4, "STNQ"), (0, "CGPY*")) for a in s}
ESC = ["97", "93", "91", "94", "92"]
SRC = open(ORACLE, encoding="utf-8").read()
RULES = {m[1]: m[2].replace('\\"', '"') for m in re.finditer(r'^:(\w+)\s+\.string "((?:[^"\\]|\\.)*)"', SRC, re.M)}
KEEP = re.search(r":KEEPR\s+\.quad (.*)", SRC)[1].split()
rnd = random.Random("oracle")
sense = [c for c in CODONS if CODE[c] != "*"]
def gene(n): return "ATG" + "".join(rnd.choice(sense) for _ in range(n - 1))
GENES = [gene(300 - 7 * i) for i in range(12)]
FILES = {f"g{i}.fa": f">g{i}\n{g}TAA\n".encode() for i, g in enumerate(GENES)}
FILES["short.fa"] = f">short\n{gene(12)}TAA\n".encode()
FILES["none.fa"] = b">none\n" + b"CCT" * 30 + b"\n"
FILES["tiny.fa"] = b">tiny\nAC\n"


class Teller:
    """the text, and (word, colour) of each of its letters"""
    def __init__(self, codons): self.codons, self.used, self.ink, self.kept, self.out = codons, 0, 0, {}, []

    def choose(self, n):
        c = self.codons[self.used % len(self.codons)]; self.used += 1; self.ink = INK[CODE[c]]
        return CODONS.index(c) * n >> 6

    def rule(self, name): alts = RULES[name].split("|"); self.text(alts[self.choose(len(alts))])

    def text(self, t):
        i = 0
        while i < len(t):
            if t[i] != "<": self.out.append((t[i], self.ink)); i += 1; continue
            x, was = t[i + 1], self.ink; i += 2
            if x.isdigit():
                alts = RULES[KEEP[int(x) - 1]].split("|")
                if x not in self.kept: self.kept[x] = alts[self.choose(len(alts))], self.ink
                w, self.ink = self.kept[x]; self.text(w)
            else: self.rule(("R" if x.isupper() else "S") + x.upper())
            self.ink = was

    def tell(self, start):
        self.rule(start); done, article, caps = [], False, True
        for ch, ink in self.out:
            if ch == "~": ch, article = "a", True
            elif article:
                if ch.lower() in "aeiou": done.append(("n", ink))
                done.append((" ", ink)); article = False
            if ch == "_": done.append(("\n", ink)); caps = True; continue
            if caps and ch.islower(): ch = ch.upper()
            if ch not in ' "': caps = ch in ".?!"
            done.append((ch, ink))
        lines, width = [], 72
        for para in "".join(c for c, _ in done).split("\n"):
            row = ""
            for w in para.split(): row = w if not row else row + " " + w if len(row) + 1 + len(w) <= width else (lines.append(row) or w)
            lines.append(row)
        return "\n".join(lines).strip("\n"), [k for k in done if k[0] not in " \n"]


def printed(p):
    """what it said last -> (its text, [(letter, colour)])"""
    raw = p.em.out.getvalue().decode("latin-1").replace("\r", ""); raw = raw[raw.rindex("\x1b[90mgene ") if "gene " in raw else 0:]
    raw = raw[raw.index("\x1b[0m\n") + 5:]; raw = raw[:raw.index("\x1b[90m")]
    ink, letters = None, []
    for m in re.finditer(r"\x1b\[(\d+)m|(.)", raw, re.S):
        if m[1]: ink = m[1]
        elif m[2] not in " \n": letters.append((m[2], ESC.index(ink)))
    return E.ANSI.sub("", raw).strip("\n"), letters


def tells(names, args, start):
    r = []; bad = []
    for n in names:
        p = Run(rig.READY, ORACLE, f"oracle {n}.fa {args}"); p.ended()
        g = re.sub(r">.*\n|\n", "", FILES[n + ".fa"].decode())[:-3]; t = Teller([g[i:i + 3] for i in range(0, len(g), 3)]); want = t.tell(start)
        if printed(p) != want or f"{t.used} codons of {len(g) // 3} chose" not in p.said(): bad.append((n, printed(p)[0][:200], want[0][:200]))
    return [(not bad, f"{len(names)} genes: every word, its colour and its line {bad[:1] or ''}")]


def t_short(): r = tells(["short"], "poem", "POEM"); return r + [("more than once" in rig.READY.said(), "a gene that is over before the poem is read again")]


def t_grammar():
    """thousands of made-up genes: nothing is left unsaid"""
    bad, seen, lens = [], set(), []
    for i in range(6000):
        t = Teller([rnd.choice(CODONS) for _ in range(300)]); s, _ = t.tell(("POEM", "STORY")[i % 2]); seen.add(s); lens.append(t.used)
        if re.search(r"[<|~_\d]|  |\ba [aeiou]|\ban [^aeiou]| [,.]", s, re.I): bad.append(s)
    used = {r for s in RULES.values() for r in re.findall(r"<([A-Za-z])", s)}; empty = [x for x in used if not RULES[("R" if x.isupper() else "S") + x.upper()]]
    return [(not bad, f"no rule is left in a text, a and an are right {bad[:1] or ''}"), (not empty, f"every rule that is used says something {empty or ''}"),
            (len(seen) > 5990, f"6000 genes, {len(seen)} different texts, of {min(lens)} to {max(lens)} choices")]


def t_words():
    r = []
    for line, want in (("oracle", "usage: oracle FILE"), ("oracle tiny.fa", "too short to say anything"), ("oracle none.fa", "no gene in it"), ("oracle g0.fa story 9", "gene ")):
        p = Run(rig.READY, ORACLE, line); p.ended(); r.append((want in p.said(), f"{line}: {want}"))
    return r


def t_asm(): return rig.builds(rig.READY, "oracle")
def boot(): rig.READY = rig.ready([ORACLE], FILES, video=(1024, 768), sources=("oracle.aa", "fasta.inc", "dna.inc"))


if __name__ == "__main__":
    rig.main({**{f"{k}{i // 3}": (lambda k=k, i=i: tells([f"g{j}" for j in range(i, i + 3)], k, k.upper())) for k in ("poem", "story") for i in range(0, 12, 3)},
              "short": t_short, "grammar": t_grammar, "words": t_words, "asm": t_asm}, boot)
