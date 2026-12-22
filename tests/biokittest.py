#!/usr/bin/env python3
"""Tests the OS's DNA programs (gc, translate, orf, codonuse and kmers in
examples/apps, with fasta.inc and dna.inc): boots examples/kernel.aa in the
emulator with a disk that has them and the /dna genes, types the commands, and
checks every number against the playground's playground/bio.js (run with node),
or for kmers and dna.inc's random numbers against Python.  The machine boots
once; each file is then a fork of it, side by side.

    python3 tests/biokittest.py
"""
import collections, io, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E
from emu import ROOT
import CATG64 as C

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what); ok = ok and bool(cond)

# a file with what real files have: lower case, RNA's U, N, a ; comment, CR LF, two records
MIXED = (b"; made by hand\r\n>first record, lower case and U\r\naugGCCaun\r\nNNRYacgtTAGcc\r\n"
         b">second\r\nATGAAACCCGGGTTTTAA\r\n")
GENES = ["small/human-beta-globin.fa", "small/viroid-pstvd.fa", "medium/human-tp53.fa", "large/phage-t7.fa"]

apps = [os.path.join(ROOT, "examples", "apps", n) for n in ("orf.aa", "translate.aa", "gc.aa", "codonuse.aa", "kmers.aa")]
apps.append(os.path.join(ROOT, "tests", "dnaprog.aa"))
img, _ = C.make_disk(apps, dna=True)
fs = C.FS2(img); fs.add(fs.root, "mixed.fa", C.FS_FILE, MIXED)
fs.add(fs.root, "mixed2.fa", C.FS_FILE, MIXED.replace(b"TTTTAA", b"TTTCAA"))       # one base changed
src = fs.add(fs.root, "src", C.FS_DIR)                       # for the OS's own assembler
for n in ("codonuse.aa", "kmers.aa", "fasta.inc", "dna.inc"):
    fs.add(src, n, C.FS_FILE, open(os.path.join(ROOT, "examples", "apps", n), "rb").read())
img = fs.to_bytes()

jobs = []                                          # the commands of each fork
FRAMES = ("1", "+2", "3", "-1", "-2", "-3")
def frames(g): return ("-2",) if "large/" in g else FRAMES      # the emulator is slow: one frame of the big one
KS = (1, 3, 8)
def few(g): return "large/" in g
for g in ["mixed.fa"] + ["dna/" + g for g in GENES]:
    five = [f"gc {g}", f"orf {g} 30 0", f"codonuse {g}", f"codonuse {g} 2", f"dnaprog {g}"]
    jobs += [[c] for c in five] if few(g) else [five]              # (the big one's take minutes: a fork each)
    jobs.append([f"translate {g} {f}" for f in frames(g)] + [f"kmers {g} {k} 12" for k in (KS[1:2] if few(g) else KS)])
jobs.append(["orf dna/small/human-beta-globin.fa 50 1", "gc", "translate", "orf", "codonuse", "kmers", "gc nope.fa", "gc dna",
             "translate mixed.fa 4", "orf mixed.fa 0", "codonuse mixed.fa 0", "codonuse mixed.fa 9", "kmers mixed.fa 9", "kmers mixed.fa 3 101",
             "kmers dna/small/human-beta-globin.fa", "dnaprog mixed2.fa"])
OWN = ["codonuse", "kmers"]
jobs.append(["cd src"] + [f"asm {n}.aa" for n in OWN] + [f"{n} /dna/small/viroid-pstvd.fa" for n in OWN])

items, _, _ = C.load_program(E.KERNEL)
emu = C.Emulator(items, out=io.BytesIO(), inp=E.Keys([]), timer=5000, disk=img, bundle=C.build_bundle(C.load_program.meta.builtins))
class Prompt(E.Keys):
    def waiting(self, emu): return False           # nobody types: it idles at the prompt
emu.inp = Prompt([])
while "catg> " not in E.ANSI.sub("", emu.out.getvalue().decode("latin-1")):
    why = emu.run(emu.steps + 500_000)
    if not why.startswith("step limit") or emu.steps > 60_000_000: raise SystemExit(f"the kernel did not boot: {why}")

def typed(k):
    """types the commands of job k -> {command: the lines it printed}"""
    emu.out.seek(0); emu.out.truncate()
    emu.inp = io.BytesIO("".join(c + "\n" for c in jobs[k]).encode())
    why = emu.run(emu.steps + 20_000_000_000)
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", emu.out.getvalue().decode("latin-1")).replace("\r", "")
    if why != "input exhausted": return f"the kernel stopped: {why}\n{text[-3000:]}"
    parts = E.PROMPT.sub("catg> ", text).split("catg> ")
    return {c: rest.rstrip("\n").split("\n") if rest.strip() else []
            for c, _, rest in (p.partition("\n") for p in parts[-len(jobs[k]) - 1:-1])}

said, own = {}, {}                                 # command -> what it printed
for k, res in E.side_by_side(typed, range(len(jobs))):
    if isinstance(res, str): raise SystemExit(res)
    (own if k == len(jobs) - 1 else said).update(res)

# what the playground computes for the same files
js = r"""
const Bio = require(process.argv[1]), fs = require("fs");
const out = {};
for (const [name, file] of JSON.parse(process.argv[2])) {
  const p = Bio.parse(fs.readFileSync(file, "latin1")), s = p.seq, rc = Bio.revcomp(s), c = Bio.composition(s);
  const tr = {};
  for (const f of [1, 2, 3]) { tr[f] = Bio.translate(s, 1, f - 1); tr[-f] = Bio.translate(rc, 1, f - 1); }
  const use = [];
  for (const o of Bio.orfs(s, 20).slice(0, 2)) {
    const cs = Bio.orfProtein(s, o).codons, n = {};
    for (const c of cs) n[c] = (n[c] || 0) + 1;
    use.push({ o: [o.start, o.end, o.frame, o.aa], n, u: Bio.codonUsage(cs) });
  }
  const genes = Bio.orfs(s, 30).map(o => { const cs = Bio.orfProtein(s, o).codons; return [cs[0], cs[cs.length - 1], cs.length]; });
  out[name] = { seq: s, use, genes, title: p.records[0].name, n: s.length, other: p.other, counts: c.counts, tr,
                orfs: Bio.orfs(s, 30).map(o => [o.strand, o.frame, o.start, o.end, o.aa, !!o.open]),
                orfs0: Bio.orfs(s, 1).length };
}
console.log(JSON.stringify(out));
"""
mixed_path = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"biokit-mixed-{os.getpid()}.fa")
open(mixed_path, "wb").write(MIXED)
files = [["mixed.fa", mixed_path]] + [["dna/" + g, os.path.join(ROOT, "examples", "dna", g)] for g in GENES]
want = json.loads(subprocess.run(["node", "-e", js, os.path.join(ROOT, "playground", "bio.js"), json.dumps(files)],
                                 check=True, capture_output=True, text=True).stdout)
os.remove(mixed_path)

def pct(n, total): return f"{(n * 1000 + total // 2) // total // 10}.{(n * 1000 + total // 2) // total % 10}%"

for name, w in want.items():
    print(name)
    lines = said.get(f"gc {name}", [])
    cnt = w["counts"]
    title = [w["title"][:77]] if w["title"] else []
    head = f"{w['n']} bases" + (f", and {w['other']} other letters (N, R, Y, ...) left out" if w["other"] else "")
    rows = [f"  {b} {cnt[b]:>10}  {pct(cnt[b], w['n']):>6}" for b in "ACGT"]
    rows += [f"  GC{cnt['G'] + cnt['C']:>10}  {pct(cnt['G'] + cnt['C'], w['n']):>6}",
             f"  AT{cnt['A'] + cnt['T']:>10}  {pct(cnt['A'] + cnt['T'], w['n']):>6}"]
    check(lines == title + [head] + rows, f"gc: title, {w['n']} bases, {w['other']} others, A C G T, GC and AT")
    if lines != title + [head] + rows: print("\n".join(lines))
    bad = []
    for f in frames(name):
        lines = said.get(f"translate {name} {f}", [])
        k = int(f); prot = w["tr"][str(k)]
        top = [i for i, l in enumerate(lines) if l.startswith("frame ")]
        got = "".join(lines[top[0] + 1:-1]) if top else None
        c = prot.count("*"); stops = lines[-1] if lines else ""
        if (got != prot or lines[top[0]] != f"frame {'+' if k > 0 else ''}{k}: {len(prot)} codons"
                or not stops.startswith(f"{c} stop codon{'' if c == 1 else 's'} (*).") or any(len(l) > 60 for l in lines[top[0] + 1:-1])):
            bad.append(f)
    check(not bad, f"translate: frames {' '.join(frames(name))} match Bio.translate{' (not ' + ' '.join(bad) + ')' if bad else ''}")
    lines = said.get(f"orf {name} 30 0", [])
    n = len(w["orfs"])
    check(lines[:1] == [f"{name}: {w['n']} bases, {n} ORF{'' if n == 1 else 's'} of 30+ amino acids"],
          f"orf: {n} ORFs of 30+ amino acids")
    got = []
    for l in lines[2:]:
        m = re.match(r"\s*(\d+)\s+([+-])\s+(-?\d+)\s+(\d+)\s+(\d+)\s+(\d+)(  no stop: runs off the end)?$", l)
        got.append(m and [m[2], int(m[3]), int(m[4]), int(m[5]), int(m[6]), bool(m[7])])
    check(got == w["orfs"], "orf: strand, frame, start, end, length and no-stop of each, longest first, as Bio.orfs")
    if got != w["orfs"]: print(lines[:12], w["orfs"][:10])

CODE = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
def num(c): return "TCAG".index(c[0]) * 16 + "TCAG".index(c[1]) * 4 + "TCAG".index(c[2])
def tenths(n, w): return f"{n // 10}.{n % 10}".rjust(w)

def codonuse(title, w, n):
    """what codonuse FILE n should print"""
    if n > len(w["use"]): return None
    (start, end, frame, aa), cnt, u = (w["use"][n - 1][k] for k in ("o", "n", "u"))
    tot = u["total"]
    out = title + [f"bases {start} to {end}, frame {frame}: {aa} amino acids"]
    for a in "TCAG":
        out.append("")
        for c in "TCAG":
            row = ""
            for b in "TCAG":
                x, k = a + b + c, cnt.get(a + b + c, 0)
                row += f"{x} {CODE[num(x)]}{k:5}" + (" " * 9 if CODE[num(x)] == "*" else tenths((k * 10000 + tot // 2) // tot, 7) + "  ")
            out.append(row)
    gc3 = round(u["gc3"] * tot)
    return out + ["", f"{u['used']} of the 61 codons used, G or C at the third base {tenths((gc3 * 1000 + tot // 2) // tot, 0)}%"]

def kmers(title, seq, k, show):
    """what kmers FILE k show should print"""
    cnt, one, n = collections.Counter(seq[i:i + k] for i in range(len(seq) - k + 1)), collections.Counter(seq), len(seq)
    runs = n - k + 1
    out = title + [f"{runs} runs of {k}, {len(cnt)} of the {4 ** k} there can be", "    #  run          times   share   x chance"]
    for i, (x, t) in enumerate(sorted(cnt.items(), key=lambda e: (-e[1], ["TCAG".index(c) for c in e[0]]))[:show]):
        r = (t << 24) // runs
        for c in reversed(x): r = r * n // one[c]
        exact = t / runs
        for c in x: exact *= n / one[c]
        chance = (r * 10 + (1 << 23)) >> 24
        assert abs(chance - 10 * exact) < 0.51 + exact * 0.01        # the integers are close enough
        out.append(f"{i + 1:5}  {x:9}{t:9}{tenths((t * 1000 + runs // 2) // runs, 7)}%{tenths(chance, 10)}")
    return out

def rands(seq):
    """FA_SEED and 21 FA_RANDs"""
    m = (1 << 64) - 1
    h = 0xCBF29CE484222325
    for c in seq: h = (h ^ "TCAG".index(c)) * 0x100000001B3 & m
    out = []
    for n in [1000] * 20 + [0xFFFFFFFF]:
        h ^= h >> 12; h ^= h << 25 & m; h ^= h >> 27
        out.append(((h * 0x2545F4914F6CDD1D & m) >> 32) * n >> 32)
    return " ".join(map(str, out))

for name, w in want.items():
    print(name)
    title = [w["title"][:77]] if w["title"] else []
    for n, cmd in ((1, f"codonuse {name}"), (2, f"codonuse {name} 2")):
        exp, lines = codonuse(title, w, n), said[cmd]
        if exp is None: check(lines[-1].endswith("of 20+ amino acids in this file"), f"codonuse {n}: no such gene, and it says so")
        else:
            check([l.rstrip() for l in lines] == [l.rstrip() for l in exp], f"codonuse {n}: the gene, 64 codons, how many are used and GC at the third base")
            if [l.rstrip() for l in lines] != [l.rstrip() for l in exp]: print("\n".join(lines), "\nnot\n" + "\n".join(exp))
    for k in KS[1:2] if few(name) else KS:
        exp, lines = kmers(title, w["seq"], k, 12), said[f"kmers {name} {k} 12"]
        check(lines == exp, f"kmers {k}: how many, the first 12, their share and x chance")
        if lines != exp: print("\n".join(lines), "\nnot\n" + "\n".join(exp))
    lines = said[f"dnaprog {name}"]
    check(lines[0] == rands(w["seq"]), "dna.inc: the sequence's random numbers")
    check(lines[1:] == [f"{num(a)} {n} {num(b)}" for a, b, n in w["genes"]], f"dna.inc: the codons of its {len(w['genes'])} genes")

print("arguments and mistakes")
check(said["dnaprog mixed2.fa"][0].split()[:20] != said["dnaprog mixed.fa"][0].split()[:20], "one base changed: other random numbers")
check(len(said["kmers dna/small/human-beta-globin.fa"]) == 13, "kmers FILE: ten runs of 3")
for c in ("codonuse mixed.fa 0", "kmers mixed.fa 9", "kmers mixed.fa 3 101"):
    check(said[c][0].startswith("usage: " + c.split()[0]), f"{c}: usage")
check(said["codonuse mixed.fa 9"][-1].endswith("of 20+ amino acids in this file"), "a gene that is not there")
check(all(own[f"{n} /dna/small/viroid-pstvd.fa"] == said[f"{n} dna/small/viroid-pstvd.fa" + (" 3 12" if n == "kmers" else "")][:None if n == "codonuse" else 13]
          for n in OWN), "the OS's own assembler builds codonuse and kmers, and they say the same")
lines = said.get("orf dna/small/human-beta-globin.fa 50 1", [])
check(len(lines) == 4 and lines[3].startswith("... and 1 more:  orf dna/small/human-beta-globin.fa 50 0"),
      "orf FILE MIN SHOW: shows SHOW of them, says how to see the rest")
check(said.get("orf mixed.fa 0", [""])[0].startswith("usage: orf"), "orf MIN 0 is a mistake: usage")
check(said.get("translate mixed.fa 4", [""])[0].startswith("usage: translate"), "translate FRAME 4: usage")
for c in ("gc", "translate", "orf", "codonuse", "kmers"):
    check(said.get(c, [""])[0].startswith(f"usage: {c} FILE"), f"{c} alone: usage")
check(said.get("gc nope.fa") == ["no such file: nope.fa   (try ls, or ls dna/small)"], "a missing file")
check(said.get("gc dna") == ["dna is a folder, not a file"], "a folder")

print("all passed" if ok else "FAILED"); sys.exit(0 if ok else 1)
