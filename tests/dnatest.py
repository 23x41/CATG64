#!/usr/bin/env python3
"""dna X.aa: the kernel writes a program as DNA (X.fa).

The genome must decode (in the kernel, and on the host) to the very machine
code the kernel's assembler built, and run the same."""
import io, os, struct, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok &= bool(cond)

MIX = r'''# labels before and after, strings, data, .quad of labels, zeros, alignment
  "mix: " TABLE F PUTN K 32 PUTC
  TABLE K 8 A F C                   # call through a .quad
  &"twice" D PUTS K 32 PUTC PUTS CR  # the same text once in the pool
  BYTES K 2 A FETCH8 PUTN K 32 PUTC
  -7 PUTN K 32 PUTC 0x7FFFFFFFFFFF PUTN K 32 PUTC
  LATER C FIN B
:SAYHI  "hi " R
:LATER  K 0x41 PUTC CR R
:FIN    "end" CR H
:TABLE  .quad 1234 SAYHI LATER
:BYTES  .byte 7 8 9 "abc"
:NEXTB  .byte 1
        .zero 40
        .align 16
:WORDS  .word 513 .dword 70000
'''
PROGS = {"mix.aa": MIX}
for n in ("hello.aa", "primes.aa"):
    PROGS[n] = open(os.path.join(os.path.dirname(HERE), "examples", "apps", n)).read()
ARGS = {"primes": " 60"}

keys = ""
for n in PROGS:
    b = n[:-3]
    keys += f"dna {n}\n{b}.fa{ARGS.get(b, '')}\n{n}{ARGS.get(b, '')}\nasm {n} {b}bin\n"
keys += "dna mix.aa other.fa\ndna nope.aa\ndna hello.fa\n"

with tempfile.TemporaryDirectory() as d:
    paths = []
    for n, s in PROGS.items():
        p = os.path.join(d, n); open(p, "w").write(s); paths.append(p)
    img, _ = C.make_disk(paths, keep_src=True)
items, _, _ = C.load_program(E.KERNEL)
bundle = C.build_bundle(C.load_program.meta.builtins)
out = io.BytesIO()
em = C.Emulator(items, out=out, inp=E.Keys(E.lines(keys)), timer=5000, disk=img, bundle=bundle)
why = em.run(6_000_000_000)
text = E.PROMPT.sub("catg> ", E.ANSI.sub("", out.getvalue().decode("latin-1").replace("\r", "")))
check(why in ("halted", "input exhausted"), f"the kernel ran ({why})")
fs = C.FS2(bytes(em.ata.d))

for n in PROGS:
    b = n[:-3]; a = ARGS.get(b, "")
    said = E.typed(text, f"dna {n}")
    check("checked: it decodes to the same machine code" in said, f"dna {n}: {said.strip()[:110]!r}")
    run_fa, run_aa = E.typed(text, f"{b}.fa{a}"), E.typed(text, f"{n}{a}")
    check(run_fa.strip() and run_fa == run_aa, f"{b}.fa runs as {n} does: {run_fa.strip()[:60]!r}")
    try:
        dna, built = fs.read(f"/{b}.fa").decode(), fs.read(f"/{b}bin")
    except Exception as e:
        check(False, f"{b}: {e}"); continue
    check(dna.startswith(f">CATG64 genome from {n} (") and all(len(l) <= 60 for l in dna.splitlines()[1:]),
          f"{b}.fa is FASTA: a header, lines of 60")
    bases = C.strip_to_bases(dna)
    body = C.packed_body(bases)
    check(body is not None, f"{b}.fa is a packed genome the host reads")
    if body is None: continue
    host = C.codons_to_items(body)
    code, _ = C.codegen(host, C.APP_BASE)
    check(code == built, f"the host decodes {b}.fa to the kernel's own {len(built)} bytes")
    check(len(bases) // 3 == int(dna.split("(")[1].split()[0]), f"{b}.fa: the header counts its codons")

check("checked" in E.typed(text, "dna mix.aa other.fa") and fs.lookup("/other.fa"), "dna X.aa OUT.fa names the file")
check("no such file" in E.typed(text, "dna nope.aa"), "dna nope.aa: no such file")
check("not CATG64 source" in E.typed(text, "dna hello.fa"), "dna hello.fa: only source becomes DNA")

print("the desktop: d on a source tile")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "mix.aa"); open(p, "w").write(MIX)
    img, _ = C.make_disk([p], keep_src=True)

class Feed:
    def __init__(self): self.buf = b""
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b

feed, gout, steps = Feed(), io.BytesIO(), 0
g = C.Emulator(items, out=gout, inp=feed, timer=5000, disk=img, bundle=bundle, video=(1024, 768))
def gtext(): return E.ANSI.sub("", gout.getvalue().decode("latin-1").replace("\r", ""))
def until(marker, after=0, budget=3_000_000_000):
    global steps
    end = steps + budget
    while marker not in gtext()[after:] and steps < end:
        steps += 5_000_000
        why = g.run(steps)
        if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}")
    steps += 5_000_000; g.run(steps)
    return marker in gtext()[after:]
def press(keys, marker):
    mark = len(gtext()); feed.buf += keys.encode("latin-1"); return until(marker, mark)

until("catg> ")
check(press("gui\n", "items\n"), "the desktop lists /")
before = int(gtext().split("gui: / ")[-1].split()[0])
for _ in range(12):
    if "mix.aa" in gtext().splitlines()[-1] or press("\x1b[C", "gui: sel") and "mix.aa" in gtext().splitlines()[-1]: break
check("mix.aa" in gtext().splitlines()[-1], "the arrows reach the mix.aa tile")
mark = len(gtext())
check(press("d", "gui: done"), "d translates it in a window")
check("gui: run mix.aa" in gtext()[mark:] and "checked: it decodes to the same machine code" in gtext()[mark:],
      "the window shows dna's report")
check(until(f"gui: / {before + 1} items", mark), f"and the desktop has a new tile ({before} -> {before + 1})")
check(C.FS2(bytes(g.ata.d)).lookup("/mix.fa") is not None, "mix.fa is on the disk")

print("the desktop with several windows: d while another program runs")
C.EMU_MEM = 512 << 20                                    # room for lib/task.aa: every program in a task
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "mix.aa"); open(p, "w").write(MIX)
    img, _ = C.make_disk([p, os.path.join(os.path.dirname(HERE), "examples", "apps", "neon.aa")], keep_src=True)
feed, gout, steps = Feed(), io.BytesIO(), 0
g = C.Emulator(items, out=gout, inp=feed, timer=5000, disk=img, bundle=bundle, video=(1024, 768))
def poke(name, v): struct.pack_into("<Q", g.mem, g.addrs[C.load_program.meta.labels[name]], v)
until("catg> ")
check(press("gui\n", "items\n"), "the desktop lists /")
for _ in range(12):
    if gtext().splitlines()[-1].endswith(" neon") or press("\x1b[C", "gui: sel") and gtext().splitlines()[-1].endswith(" neon"): break
mark = len(gtext())
check(press("\n", "gui: open neon in 1"), "neon runs in a window, waiting for a key (its window has the keys)")
steps += 300_000_000; g.run(steps)
mark = len(gtext())
poke("__T_MX", 62); poke("__T_MY", 146)                  # onto the first tile, left of neon's window
check(until("gui: focus 0", mark, 600_000_000), "the pointer picking a tile on the desktop gives the keys back to it")
for _ in range(12):
    if "mix.aa" in gtext().splitlines()[-1] or press("\x1b[C", "gui: sel") and "mix.aa" in gtext().splitlines()[-1]: break
check("mix.aa" in gtext().splitlines()[-1], "the arrows (the desktop's now) reach mix.aa")
mark = len(gtext())
check(press("d", "gui: done 2"), "d translates it in a window of its own, beside neon")
check("checked: it decodes to the same machine code" in gtext()[mark:] and "gui: done 1" not in gtext()[mark:],
      "dna's report is there, and neon is still waiting")
check(until("gui: / 13 items", mark), "the desktop shows the new mix.fa tile without leaving the folder")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
