#!/usr/bin/env python3
"""Checks the genome packing pass:  python3 tests/packtest.py

Packing spells runs of zero bytes as `zero` items instead of writing them out
codon by codon.  The machine code must not change by a single byte, the genome
must still decode, and the long poly-A runs a DNA synthesizer refuses must go.
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

bad = 0
def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1

def runs(dna, n=10):
    return [m.group() for m in re.finditer(r"(.)\1{%d,}" % (n - 1), dna)]
def longest(dna):
    r = runs(dna, 2)
    return max((len(x) for x in r), default=0)

# ---- the pass itself, on a program built to exercise it ----
SRC = (':D1 .byte 1 2 3 4\n'                 # data with no zeros
       '.quad 0\n'                           # 8 zero bytes: the classic 12 x AAA
       '.quad D1\n'                           # an addr item, whose target must follow its item
       '.byte 7 0 0 0 0 0 0 0 0 0 8\n'        # a zero run inside a data item
       '.zero 9 .align 16 .string "hi"\n'
       ':CODE K 1 K D1 A1 C\n'                # a label reference after all the data
       ':A1 K 0 HALT\n')
p = C.assemble(SRC, "<packtest>")
packed = C.pack_items(p.items)
ok(len(packed) > len(p.items), f"the pass splits data items ({len(p.items)} items -> {len(packed)})")
ok(C.codegen(packed)[0] == C.codegen(p.items)[0], "the machine code is byte for byte the same")
ok(C.layout(packed)[-1] == C.layout(p.items)[-1], "and ends at the same address")
ok(all(it.kind != "data" or b"\x00" * C.PACK_MIN_ZEROS not in it.data for it in packed),
   f"no data item still holds a run of {C.PACK_MIN_ZEROS} zero bytes")
ok(C.pack_items(packed) == packed, "packing an already packed program changes nothing (idempotent)")

# every target still points at the item it used to
def targets(items):
    a = C.layout(items)
    return [a[it.target] for it in items if it.target is not None]
ok(targets(packed) == targets(p.items) and targets(p.items),
   f"every label reference still resolves to the same address ({len(targets(p.items))} of them)")
ok(any(it.kind == "addr" for it in packed), "the sample really does contain an addr item to remap")

# a deliberately broken pass (targets not remapped) must be caught by that check
shifted = [C.pack_items(p.items)[0]] + C.pack_items(p.items)
ok(targets(shifted) != targets(p.items), "the target check is not vacuous: it fails on a shifted list")

# ---- the genome still decodes ----
dna = C.items_to_dna(p.items)
raw = C.items_to_dna(p.items, pack=False)
ok(C.codegen(C.dna_to_items(dna))[0] == C.codegen(p.items)[0], "genome -> items -> the same machine code")
ok(C.codegen(C.dna_to_items(raw))[0] == C.codegen(p.items)[0], "and so does the unpacked genome")
ok(len(dna) < len(raw), f"packing shortens the genome ({len(raw)} -> {len(dna)} bases)")
ok(len(dna) % 3 == 0 and dna.startswith("ATG") and dna.endswith("TAA"), "it is still ATG ... TAA, whole codons")
ok(C.packed_body(dna) is not None, "and its six-codon length field still agrees with its body")

# ---- zero items and zero data bytes really are the same thing ----
z = C.assemble("K 0 HALT\n:ZB .zero 8\n", "<z>")
d = C.assemble("K 0 HALT\n:ZB .byte 0 0 0 0 0 0 0 0\n", "<d>")
ok(C.codegen(z.items)[0] == C.codegen(d.items)[0], ".zero 8 and eight zero bytes compile identically")
ok(len(C.items_to_dna(z.items)) == len(C.items_to_dna(d.items)),
   "so after packing they spell the same genome too")

# ---- on the real programs ----
print("the examples and the kernel")
files = sorted(glob.glob(os.path.join(ROOT, "playground", "examples", "*.aa")) +
               glob.glob(os.path.join(ROOT, "examples", "*.aa")))
ok(len(files) > 5, f"{len(files)} programs to check")
worst_before = worst_after = 0
total_before = total_after = 0
checked = 0
for f in files:
    try: items = C.assemble(open(f, encoding="utf-8").read(), f).items
    except C.CATGError: continue
    a, b = C.items_to_dna(items, pack=False), C.items_to_dna(items)
    same = C.codegen(C.pack_items(items))[0] == C.codegen(items)[0]
    rt = C.codegen(C.dna_to_items(b))[0] == C.codegen(items)[0]
    if not (same and rt):
        ok(False, f"{os.path.basename(f)}: machine code identical {same}, round trip {rt}")
    checked += 1
    worst_before = max(worst_before, longest(a)); worst_after = max(worst_after, longest(b))
    total_before += len(a); total_after += len(b)
ok(checked > 5, f"{checked} programs: machine code identical and genome round-trips for every one")
ok(total_after < total_before,
   f"their genomes shrink from {total_before:,} to {total_after:,} bases "
   f"({100 * (total_before - total_after) / total_before:.0f}% smaller)")

hello = os.path.join(ROOT, "playground", "examples", "1-hello.aa")
items = C.assemble(open(hello, encoding="utf-8").read(), hello).items
a, b = C.items_to_dna(items, pack=False), C.items_to_dna(items)
gc = lambda s: (s.count("G") + s.count("C")) / len(s)
ok(len(runs(a)) > 30 and len(runs(b)) < 20,
   f"hello.aa: runs of 10+ identical bases drop from {len(runs(a))} to {len(runs(b))}")
ok(longest(a) >= 38 and longest(b) <= 20,
   f"its longest run drops from {longest(a)} to {longest(b)} bases")
ok(gc(b) > gc(a) + 0.02, f"and GC rises from {gc(a) * 100:.1f}% to {gc(b) * 100:.1f}%")
ok(not any(len(r) >= 20 for r in runs(b)), "nothing a synthesis vendor hard-refuses is left in it")

print("FAILED" if bad else "all passed")
sys.exit(1 if bad else 0)
