#!/usr/bin/env python3
"""Tests the OS's DNA programs (examples/apps/gc.aa, translate.aa, orf.aa and
their fasta.inc): boots examples/kernel.aa in the emulator with a disk that has
them and the /dna genes, types the commands, and checks every number against
the playground's playground/bio.js (run with node).

    python3 tests/biokittest.py
"""
import io, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what); ok = ok and bool(cond)

# a file with what real files have: lower case, RNA's U, N, a ; comment, CR LF, two records
MIXED = (b"; made by hand\r\n>first record, lower case and U\r\naugGCCaun\r\nNNRYacgtTAGcc\r\n"
         b">second\r\nATGAAACCCGGGTTTTAA\r\n")
GENES = ["small/human-beta-globin.fa", "small/viroid-pstvd.fa", "medium/human-tp53.fa", "large/phage-t7.fa"]

apps = [os.path.join(ROOT, "examples", "apps", n) for n in ("orf.aa", "translate.aa", "gc.aa")]
img, _ = C.make_disk(apps, dna=True)
fs = C.FS2(img); fs.add(fs.root, "mixed.fa", C.FS_FILE, MIXED); img = fs.to_bytes()

cmds = []
FRAMES = ("1", "+2", "3", "-1", "-2", "-3")
def frames(g): return ("-2",) if "large/" in g else FRAMES      # the emulator is slow: one frame of the big one
for g in ["mixed.fa"] + ["dna/" + g for g in GENES]:
    cmds += [f"gc {g}", f"orf {g} 30 0"] + [f"translate {g} {f}" for f in frames(g)]
cmds += ["orf dna/small/human-beta-globin.fa 50 1", "gc", "translate", "orf", "gc nope.fa", "gc dna",
         "translate mixed.fa 4", "orf mixed.fa 0"]

items, _, _ = C.load_program(os.path.join(ROOT, "examples", "kernel.aa"))
bundle = C.build_bundle(C.load_program.meta.builtins)
out = io.BytesIO()
emu = C.Emulator(items, out=out, inp=io.BytesIO("".join(c + "\n" for c in cmds).encode()), timer=5000,
                 disk=img, bundle=bundle)
why = emu.run(20_000_000_000)
text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.getvalue().decode("latin-1")).replace("\r", "")
text = re.sub(r"(?m)^[^\n]*catg> ", "catg> ", text)          # the prompt: "◈ /folder catg> "
if why != "input exhausted": print(text[-3000:]); raise SystemExit(f"the kernel stopped: {why}")
said = {}                                          # command -> what it printed
for part in text.split("catg> ")[1:]:
    line, _, rest = part.partition("\n")
    said[line.strip()] = rest.rstrip("\n").split("\n") if rest.strip() else []

# what the playground computes for the same files
js = r"""
const Bio = require(process.argv[1]), fs = require("fs");
const out = {};
for (const [name, file] of JSON.parse(process.argv[2])) {
  const p = Bio.parse(fs.readFileSync(file, "latin1")), s = p.seq, rc = Bio.revcomp(s), c = Bio.composition(s);
  const tr = {};
  for (const f of [1, 2, 3]) { tr[f] = Bio.translate(s, 1, f - 1); tr[-f] = Bio.translate(rc, 1, f - 1); }
  out[name] = { title: p.records[0].name, n: s.length, other: p.other, counts: c.counts, tr,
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

print("arguments and mistakes")
lines = said.get("orf dna/small/human-beta-globin.fa 50 1", [])
check(len(lines) == 4 and lines[3].startswith("... and 1 more:  orf dna/small/human-beta-globin.fa 50 0"),
      "orf FILE MIN SHOW: shows SHOW of them, says how to see the rest")
check(said.get("orf mixed.fa 0", [""])[0].startswith("usage: orf"), "orf MIN 0 is a mistake: usage")
check(said.get("translate mixed.fa 4", [""])[0].startswith("usage: translate"), "translate FRAME 4: usage")
for c in ("gc", "translate", "orf"):
    check(said.get(c, [""])[0].startswith(f"usage: {c} FILE"), f"{c} alone: usage")
check(said.get("gc nope.fa") == ["no such file: nope.fa   (try ls, or ls dna/small)"], "a missing file")
check(said.get("gc dna") == ["dna is a folder, not a file"], "a folder")

print("all passed" if ok else "FAILED"); sys.exit(0 if ok else 1)
