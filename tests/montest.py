#!/usr/bin/env python3
"""Tests the OS monitor's stack view (lib/mon.aa, the `st` command): boots
examples/kernel.aa in the emulator with a disk of small programs, debugs each
one, and checks that `st` prints the data stack the monitor's own `=>` line
says is there.

    python3 tests/montest.py

`st` used to print its "top first:" header and nothing else, whatever the stack
held: its loop tested `i < i` instead of `i < n`, so it ended on the first test.
"""
import io, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)

PROGS = {
    "two":   "K 111\nK 222\nHALT\n",
    "one":   "K 7\nHALT\n",
    "many":  "".join(f"K {1000 + i}\n" for i in range(70)) + "HALT\n",
}
# where each program's HALT lands, so a breakpoint can skip stepping there
def halt_addr(src):
    p = C.assemble(src, "<montest>")
    addrs = C.layout(p.items, C.APP_BASE)
    i = next(k for k, it in enumerate(p.items) if it.kind == "op" and it.name == "HALT")
    return addrs[i]

with tempfile.TemporaryDirectory() as d:
    paths = []
    for name, src in PROGS.items():
        q = os.path.join(d, name + ".aa")
        open(q, "w").write(src)
        paths.append(q)
    img, _ = C.make_disk(paths, dna=False)

cmds = ["debug one", "st", "s", "st", "q",
        "debug two", "s", "s", "st", "q",
        "debug many", f"b {halt_addr(PROGS['many']):#x}", "c", "st", "q"]

items, _, _ = C.load_program(os.path.join(ROOT, "examples", "kernel.aa"))
bundle = C.build_bundle(C.load_program.meta.builtins)
out = io.BytesIO()
emu = C.Emulator(items, out=out, inp=io.BytesIO("".join(c + "\n" for c in cmds).encode()),
                 timer=5000, disk=img, bundle=bundle)
why = emu.run(20_000_000_000)
text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.getvalue().decode("latin-1")).replace("\r", "")
if why != "input exhausted":
    print(text[-3000:]); raise SystemExit(f"the kernel stopped: {why}")

# everything each `st` printed, in order
blocks = [b.split("mon>")[0].strip() for b in text.split("mon> st\n")[1:]]
check(len(blocks) == 4, f"four `st` commands ran ({len(blocks)})")

e, one, two, many = (blocks + [""] * 4)[:4]
check("the data stack is empty" in e, "an empty stack says so instead of printing a header")
check("top first" not in e, "and prints no header")

check(one.startswith("top first:") and re.search(r"^\s*0: 7\b", one, re.M),
      f"one item: 0: 7 ({one.splitlines()[1:2]})")  # the old bug printed the header and stopped
check(len([l for l in one.splitlines() if re.match(r"\s*\d+:", l)]) == 1, "and only one row")

rows = [l.strip() for l in two.splitlines() if re.match(r"\s*\d+:", l)]
check(rows == ["0: 222 0xde", "1: 111 0x6f"],
      f"two items, top first: the last pushed is index 0 ({rows})")

# the monitor's own one-line summary must agree with what `st` listed
summaries = re.findall(r"stack: (\d+) items?\s+\(top last\): ([^\n]*)", text)
check(summaries and summaries[-2][1].split() == ["111", "222"],
      f"the `=>` line and `st` agree on the same two values ({summaries[-2:] and summaries[-2]})")

mrows = [l.strip() for l in many.splitlines() if re.match(r"\s*\d+:", l)]
check(len(mrows) == 64, f"70 items: exactly 64 rows are listed ({len(mrows)})")
check(len(mrows) > 1 and mrows[0].startswith("0: 1069") and mrows[-1].startswith("63: 1006"),
      f"top first again, from the last pushed down ({mrows[:1]} ... {mrows[-1:]})")
check("... 6 more" in many, f"and the rest are counted, not dropped silently ({many.splitlines()[-1:]})")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
