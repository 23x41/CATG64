#!/usr/bin/env python3
"""playground/x86.js, the real x86-64 interpreter, against CATG64.py's emulator.

Every example, tests/hwtest.aa (interrupts, page faults, the timer, task
switches) and real genes run on both.  At every opcode boundary RIP, RBX
and RSP must agree, the opcode counts must agree and the output must be the
same (x86 may add the runtime's own exception report after it).  Also: the
whole runtime and all 64 opcode templates decode, and safety-off genes run.

    python3 tests/x86test.py
Needs node.
"""
import glob, io, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
os.chdir(ROOT)
import pg, CATG64 as C  # noqa: E402

LOCK = 300_000
fails = 0
def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""))
    if not ok: fails += 1

def model(src, mode, stdin=""):
    items, labels, kind, _ = pg._load(src, mode)
    emu = pg.TraceEmu(items, out=io.BytesIO(), inp=io.BytesIO(stdin.encode("latin-1")), recover=kind == "raw",
                      labels=labels, timer=pg.TIMER_STEPS)
    emu.lock, emu.lock_n = [], LOCK
    why = emu.run(2_000_000 if kind == "raw" else 3_000_000)
    return emu, why

def x86(imgs, extra=()):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(imgs, f); name = f.name
    try:
        r = subprocess.run(["node", "tests/x86run.js", name, "lockstep", str(LOCK), *extra], capture_output=True, text=True, timeout=1800)
    finally: os.unlink(name)
    if r.returncode: raise SystemExit("x86run failed:\n" + r.stderr[-3000:])
    return json.loads(r.stdout)

# --- every template and the runtime decode ---
r = subprocess.run(["node", "-e", """
const X = require('./playground/x86.js'); const t = JSON.parse(process.argv[1]); let bad = [];
for (const [name, hex] of Object.entries(t)) {
  const b = Buffer.from(hex, 'hex'); const m = { fetch8: a => b[a] };
  for (let p = 0; p < b.length;) { try { const d = X.decode(m, p); X.text(d); p += d.len; } catch (e) { bad.push(name + '@' + p + ' ' + (e.bytes ?? e)); break; } }
}
console.log(JSON.stringify(bad));""", json.dumps({n: C.TEMPLATES[n].hex() for n in C.OP_NAMES})], capture_output=True, text=True)
check("all 64 opcode templates decode", r.stdout.strip() == "[]", r.stdout + r.stderr)

CASES = [(f, "aa", "") for f in sorted(glob.glob("playground/examples/*.aa"))]
CASES[[c[0] for c in CASES].index("playground/examples/6-input.aa")] = ("playground/examples/6-input.aa", "aa", "Ada\n7\n")
CASES += [("tests/hwtest.aa", "aa", ""), ("playground/examples/7-ebola-np.fa", "dna", ""),
          ("examples/dna/small/chicken-lysozyme.fa", "dna", ""), ("<hello as DNA>", "dna", ""),
          ("<INT 6>", "aa", ""), ("<page fault, no handler>", "aa", ""), ("<deep recursion>", "aa", "")]
SRC = {"<hello as DNA>": ">hello\n" + C.items_to_dna(pg._load(open("playground/examples/1-hello.aa").read(), "aa")[0]) + "\n",
       "<INT 6>": "  K 1 K 2 A INT 6\n",
       "<page fault, no handler>": "  K 0x123456789000 F H\n",
       "<deep recursion>": "  K 2000 DOWN C H\n:DOWN D N END * K 1 S DOWN C :END R\n"}
srcs = [SRC.get(f) or open(f).read() for f, _, _ in CASES]
imgs = [pg.x86_image(s, m, i) for s, (f, m, i) in zip(srcs, CASES)]
res = x86(imgs)
for (f, mode, stdin), src, x in zip(CASES, srcs, res):
    emu, why = model(src, mode, stdin)
    out = emu.out.getvalue().decode("latin-1")
    lock = [(pc, f"0x{rbx:X}", f"0x{rsp:X}") for pc, rbx, rsp in emu.lock]
    xl = [tuple(v) for v in x["lock"]]
    first = next((k for k, (a, b) in enumerate(zip(lock, xl)) if a != b), None)
    name = os.path.basename(f)
    check(f"{name}: same opcodes, RIP/RBX/RSP at all {min(len(lock), LOCK):,} boundaries",
          first is None and len(lock) == len(xl) and emu.steps == x["ops"],
          f"model {emu.steps} ops, x86 {x['ops']}; first difference at opcode {first}: model {lock[first] if first is not None else ''} x86 {xl[first] if first is not None and first < len(xl) else ''}")
    check(f"{name}: same output, same end ({why[:40]})", x["out"].startswith(out) and (x["why"] == why or why.startswith("CATG64 EXCEPTION") == x["why"].startswith("CATG64 EXCEPTION")),
          f"model {why!r} / x86 {x['why']!r}; outputs {out[-200:]!r} vs {x['out'][-200:]!r}")
    print(f"     {x['icount']:,} x86 instructions ({x['startup']:,} runtime startup) for {x['ops']:,} opcodes, {x['ms']} ms")

# --- the runtime's own report of an unhandled exception ---
x = res[[c[0] for c in CASES].index("<page fault, no handler>")]
check("an unhandled page fault: the runtime itself prints the report", "CATG64 EXCEPTION 0E" in x["out"] and "CR2 0000123456789000" in x["out"], x["out"])

# --- safety off: real genes run to their end, stops logged ---
for f in ["playground/examples/7-ebola-np.fa", "examples/dna/small/chicken-lysozyme.fa"]:
    src = open(f).read()
    x = x86([pg.x86_image(src, "dna-raw")])[0]
    emu, why = model(src, "dna-raw")
    print(f"     safety off: {x['icount']:,} instructions, {x['ops']:,} opcodes, {x['stopCount']} stops ({sum(1 for s in x['stops'] if s['why'].startswith('triple'))} triple faults in the first 40); the model stopped {sum(emu.crashes.values())} times, {x['ms']} ms")
    check(f"safety off, {os.path.basename(f)}: runs to the end of the gene with stops logged",
          not x["why"].startswith("step limit") and x["stopCount"] > 0 and x["ops"] > 0, x["why"])

print("failures:", fails)
sys.exit(1 if fails else 0)
