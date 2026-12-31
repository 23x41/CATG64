#!/usr/bin/env python3
"""Tests playground/art.js, the pictures of the playground's Art tab, without a browser.

    python3 tests/arttest.py            (needs node)

The page draws lens, garden and creatures itself.  What a gene grows into there has to be what it
grows into in the OS, so art.js is compared with the models that test those programs
(gardentest.build, creaturestest.Animal and breed): every part of every plant and animal, for every
file in examples/dna/small and made-up ones.  lens is worked out here once more.
"""
import glob, itertools, json, math, os, random, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creaturestest as Z  # noqa: E402
import gardentest as G  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RC = str.maketrans("ACGT", "TGCA")
JS = r"""
const A = require(process.argv[1] + "/playground/art.js"), q = JSON.parse(require("fs").readFileSync(0, "utf8")), out = {};
const an = a => a && { seq: a.seq, reg: a.reg, k: a.k, read: a.read, col: a.col, col2: a.col2, stop: a.stop, shapes: [0, 137, 480, 901].map(s => A.shape(a, s)) };
out.files = q.files.map(s => { const g = A.genes(s); return { n: g.length, seed: String(A.seed(s)), genes: g.slice(0, 5).map(x => ({ ...x, plant: A.plant(x.seq) })), animal: an(A.firstAnimal(s)) }; });
out.families = q.families.map(([a, b, story]) => { const r = [], f = A.family(a, b, ""); r.push([f.who.map(an), f.of, f.says]); for (const c of story) { f.step(c); r.push([f.who.map(an), f.of, f.says]); } const again = A.family(a, b, f.story);
  return { steps: r, story: f.story, same: JSON.stringify(again.who.map(an)) === JSON.stringify(f.who.map(an)) && again.says === f.says }; });
out.edits = q.edits.map(([s, e]) => { const [now, says] = A.editPlant(s, e); return { now, says, plant: A.plant(now) }; });
out.fractal = q.lens.map(([s, k]) => { const f = A.fractal(s, k), o = []; f.grid.forEach((n, i) => { if (n) o.push([i % f.n, Math.floor(i / f.n), n]); }); return o; });
out.walk = q.lens.map(([s]) => { const w = A.walk(s); return [[...w.xs], [...w.ys]]; });
out.dots = q.dots.map(([a, b, k]) => { const o = []; A.dots(a, b, k, (i, j, t) => o.push([i, j, t])); return o; });
out.glass = q.glass.map(s => A.glass(s));
process.stdout.write(JSON.stringify(out));
"""
bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what); bad += not cond


def near(a, b, far=1e-6): return len(a) == len(b) and all(abs(x - y) <= far for x, y in zip(a, b))


def same_plant(got, seq):
    want = G.build(seq)
    if len(got) != len(want): return f"{len(got)} parts, not {len(want)}"
    for n, (g, w) in enumerate(zip(got, want)):
        if (g["kind"], g["codon"], g["depth"]) != (w[0], w[1], w[6]) or abs(g["size"] - w[5]) > 1e-9 or not near(g["p"], w[2]) or not near(g["a"], w[3]) or (w[4] and not near(g["b"], w[4])):
            return f"part {n}: {g} not {w}"
    return ""


def same_animal(got, want):
    if (got is None) != (want is None): return "one is missing"
    if got is None: return ""
    for n, w in zip(("reg", "k", "read", "col", "col2", "stop"), want.numbers()):
        if got[n] != w: return f"{n}: {got[n]} not {w}"
    if got["seq"] != want.seq: return "other bases"
    for step, shape in zip((0, 137, 480, 901), got["shapes"]):
        w = want.shape(step)
        if len(w) != len(shape): return f"step {step}: {len(shape)} parts, not {len(w)}"
        for n, (g, (kind, at, r, c)) in enumerate(zip(shape, w)):
            if g["kind"] != ("ball", "rod", "cone", "tri")[kind] or not near(g["at"], at) or g["c"] != c or (r is not None and abs(g["r"] - r) > 1e-9): return f"step {step}, part {n}: {g} not {(kind, at, r, c)}"
    return ""


def first(s):
    """the animal of the longest gene"""
    aa, sign, start, _ = G.genes(s)[0]; t = (s if sign > 0 else s[::-1].translate(RC))[start:start + 3 * min(Z.MOST, aa + 1)]
    return Z.Animal(t[:len(t) // 3 * 3])


rnd = random.Random("art")
names = sorted(glob.glob(os.path.join(ROOT, "examples", "dna", "small", "*.fa")))
files = {os.path.basename(p)[:-3]: Z.dna(os.path.basename(p)[:-3]) for p in names}
files.update(G.MADE); files.update({"z-" + n: s for n, s in Z.MADE.items()})
for n in range(12): files[f"random {n}"] = "".join(rnd.choice("ACGT") for _ in range(rnd.randrange(300, 4000)))

PAIRS = [("human-beta-globin", "cat-agouti"), ("human-insulin", "jellyfish-gfp"), ("spider-silk", "phage-phix174"), ("z-long", "z-tiny"), ("random 1", "random 2")]
STORY = "bbx1bzyyYb2xxxXbzZ1xb"
gene = G.genes(files["edge"])[0][3]; edits = []
for at in range(3, len(G.protein(gene)) * 3): edits += [[gene, {"i": at, "b": b}] for b in "ACGT" if b != gene[at]] + [[gene, {"i": at, "del": 1}]]
edits = rnd.sample(edits, 150)
lens = [[files["human-insulin"], 3], [files["human-beta-globin"], 5], ["ACGTTGCA" * 9, 1], [files["random 3"], 8]]
a, b = files["random 4"][:600], files["random 5"][:300] + files["random 4"][100:180] + files["random 4"][200:260][::-1].translate(RC)
dots = [[a, b, 4], [a, b, 9], [a, a, 12], [b, a, 16]]
panes = [G.genes(files[n])[0] for n in ("human-insulin", "human-beta-globin")]; panes = [g[3][:3 * g[0] + 3] for g in panes]

r = subprocess.run(["node", "-e", JS, ROOT], input=json.dumps({"files": list(files.values()), "families": [[files[x], files[y], STORY] for x, y in PAIRS],
                   "edits": edits, "lens": lens, "dots": dots, "glass": panes}), capture_output=True, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
got = json.loads(r.stdout)

# plants and animals of every file
plants = parts = animals = 0; wrong = []
for (n, s), g in zip(files.items(), got["files"]):
    want = G.genes(s)
    if g["n"] != len(want) or int(g["seed"]) != Z.seed(s): wrong.append((n, "genes or seed"))
    for x, (aa, sign, start, seq) in zip(g["genes"], want):
        whole = (s if sign > 0 else s[::-1].translate(RC))[start:start + 3 * aa + 3]
        if (x["aa"], x["sign"], x["start"], x["seq"]) != (aa, sign, start, whole): wrong.append((n, "another gene"))
        w = same_plant(x["plant"], seq); plants += 1; parts += len(x["plant"])
        if w: wrong.append((n, w))
    w = same_animal(g["animal"], first(s) if want else None)
    animals += bool(want)
    if w: wrong.append((n, w))
ok(not wrong and plants > 60, f"{plants} plants of {parts} parts, from {len(files)} files {wrong[:2] or ''}")
ok(not wrong, f"{animals} animals, each at four moments of its step")

# families
for (x, y), f in zip(PAIRS, got["families"]):
    d = Z.Dice((Z.seed(files[x]) * 3 % 2 ** 64 ^ Z.seed(files[y])) | 1); who = [first(files[x]), None, first(files[y])]; was = list(who); wrong = []
    for n, c in enumerate("b" + STORY):
        if c == "b": who[1], of, _ = Z.breed(who[0], who[2], d); was[1] = who[1]
        elif c in "12" and who[1]: p = 0 if c == "1" else 2; who[p] = was[p] = who[1]; who[1] = was[1] = None
        elif c in "xyz" and who["xyz".index(c)]:
            i = "xyz".index(c); now, at = Z.change(who[i].seq, d); say = Z.says(who[i], who[i].seq, now, at); who[i] = Z.Animal(now, who[i].reg)
            if f["steps"][n][2] != say: wrong.append((n, f["steps"][n][2], say))
        elif c in "XYZ" and who["XYZ".index(c)]: i = "XYZ".index(c); who[i] = was[i]
        if c == "b" and f["steps"][n][1] != of: wrong.append((n, "regions from others"))
        wrong += [(n, c, w) for g, h in zip(f["steps"][n][0], who) if (w := same_animal(g, h))]
    ok(not wrong and f["same"], f"{x} and {y}: {len(STORY)} steps, and their letters alone ({f['story']}) give the same family {wrong[:1] or ''}")

# mutations of a plant
wrong = []; kinds = set()
for (s, e), g in zip(edits, got["edits"]):
    at = e["i"]
    if "del" in e: now = s[:at] + s[at + 1:]; say = f"base {at + 1} ({s[at]}) is gone: every codon from number {at // 3 + 1} on is read differently"; kinds.add("gone")
    else:
        now = s[:at] + e["b"] + s[at + 1:]; c = at // 3 * 3; o, n = s[c:c + 3], now[c:c + 3]; k = G.kind_of(o, n); kinds.add(k)
        name = lambda x: f"{x} ({G.CODE[x].replace('*', 'stop')})"
        say = f"base {at + 1}: codon {at // 3 + 1} {name(o)} becomes {name(n)}, " + ("still a stop" if G.CODE[o] == G.CODE[n] == "*" else
              {"same": "the same amino acid: only a shade changes", "cut": "a stop: the plant is cut short", "on": "and the stop is gone: it grows on", "other": "another amino acid"}[k])
    if g["now"] != now or g["says"] != say or same_plant(g["plant"], now): wrong.append((e, g["says"], say))
ok(not wrong and len(kinds) == 5, f"{len(edits)} changes to one gene, of {len(kinds)} sorts: the plant and the sentence {wrong[:1] or ''}")

# lens
for (s, k), g, w in zip(lens, got["fractal"], got["walk"]):
    corner = {"A": (0, 0), "C": (0, 1), "G": (1, 1), "T": (1, 0)}; x = y = .5; often = {}; n = 2 ** k
    for i, c in enumerate(s):
        x, y = (x + corner[c][0]) / 2, (y + corner[c][1]) / 2
        if i >= k - 1: p = int(x * n), int(y * n); often[p] = often.get(p, 0) + 1
    path = list(itertools.accumulate(({"A": -1j, "C": 1j, "G": 1, "T": -1}[c] for c in s), initial=0j))
    ok({(x, y): m for x, y, m in g} == often, f"chaos game: {len(often)} squares of K {k}, each as often as its run comes")
    ok(w == [[int(p.real) for p in path], [int(p.imag) for p in path]], f"walk of {len(s)} steps")
for (a, b, k), g in zip(dots, got["dots"]):
    want = {(i, j, t) for t, s in ((0, b), (1, b[::-1].translate(RC))) for j in range(len(s) - k + 1) for i in range(len(a) - k + 1) if a[i:i + k] == s[j:j + k]}
    ok({tuple(p) for p in g} == want and len(g) == len(want), f"dot plot, K {k}: {len(want)} runs that both have")
kind = {a: c for c, s in ((0xFF3048, "DE"), (0x4A6CFF, "KRH"), (0x30D060, "STNQCY"), (0xFFB020, "AVLIMFW"), (0xC050F0, "GP"), (0xFFFFFF, "*")) for a in s}
for s, g in zip(panes, got["glass"]):
    n = len(s) // 3; rings = next(r for r in itertools.count(1) if 1 + 3 * r * (r - 1) >= n); p = g["panes"]
    want = [Z.dim(kind[G.CODE[c]], 184 + 24 * "TCAG".index(c[2])) for c in (s[i:i + 3] for i in range(0, 3 * n, 3))]
    ok(g["rings"] == rings and len(p) == 1 + 3 * rings * (rings - 1) and [x["colour"] for x in p[:n]] == want and all(x["colour"] == 0x1A1638 for x in p[n:])
       and all(abs((x["from"] + x["to"]) / 2 - (q + .5 - .5 * (r % 2)) / (6 * r)) < 1e-9 for r in range(1, rings) for q, x in enumerate([x for x in p if x["ring"] == r])), f"glass: {n} panes in {rings} rings")
print("all passed" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
