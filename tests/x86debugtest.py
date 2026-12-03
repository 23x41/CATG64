#!/usr/bin/env python3
"""The debugger with "real x86" on: the x86 machine (playground/x86.js) paired
with the opcode-level emulator (pg.py's debug session).

At every opcode-level pause the x86 machine catches up and must be at the
same opcode with the same RIP, RBX and RSP.  Stepping single instructions,
the emulator follows (debug_goto) and the two agree at every opcode
boundary, through calls, interrupts and IRETQ.  x86 breakpoints (an address,
an instruction kind, conditions on real registers) stop the x86 machine
first; the emulator is then replayed to the same opcode.  Also: the runtime
symbol table matches nasm, and the instruction history adds up.

    python3 tests/x86debugtest.py
Needs node (and nasm for the symbol check).
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import pg, machine as M  # noqa: E402

fails = 0
def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""))
    if not ok: fails += 1


class Pair:
    """an emulator debug session and an x86 machine, started together"""
    def __init__(self, src, spec=None, mode="aa", stdin=""):
        self.src, self.mode, self.stdin, self.spec = src, mode, stdin, spec or {}
        img = pg.x86_image(src, mode, stdin)
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(img, self.tmp); self.tmp.close()
        self.p = subprocess.Popen(["node", "tests/x86dbg.js", self.tmp.name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.py = None
    def x(self, **q):
        self.p.stdin.write(json.dumps(q) + "\n"); self.p.stdin.flush()
        r = json.loads(self.p.stdout.readline())
        if "error" in r: raise SystemExit("x86dbg: " + r["error"])
        return r
    def start(self, how="run"):
        self.py = json.loads(pg.api("debug_start", self.src, self.mode, self.stdin, self.spec, False, how))["v"]["debug"]
        return self.py
    def cmd(self, c, line=0):
        self.py = json.loads(pg.api("debug_cmd", c, self.spec, line))["v"]["debug"]; return self.py
    def goto(self, k):
        r = json.loads(pg.api("debug_goto", k, self.spec)); assert r["ok"], r
        self.py = r["v"]["debug"]; return self.py
    def sync_x86(self, bps=False):
        """the x86 machine to the emulator's pause (or, with bps, to an earlier x86 breakpoint)"""
        g = self.py["g"] if self.py["paused"] else 10 ** 12
        return self.x(kind="to", g=g, bps=bps)
    def agree(self, s):
        """emulator and x86 at the same place?  (None: x86 is in runtime code, nothing to compare)"""
        if s["where"] == "outside": return None
        d = self.py
        return (d["g"] == s["pos"] and d["pc"] == s["opAddr"] and s["opStart"] == [d["rbx"], d["rsp"]],
                (d["g"], hex(d["pc"]), d["rbx"], d["rsp"]), (s["pos"], s["where"], hex(s["opAddr"]) if s["opAddr"] else None, s["opStart"]))
    def close(self):
        self.p.stdin.close(); self.p.wait(); os.unlink(self.tmp.name)


# --- the runtime's symbol table is nasm's ---
if shutil.which("nasm"):
    import runtime_syms
    check("machine.RUNTIME_SYMS matches nasm's listing of runtime.asm", runtime_syms.syms() == M.RUNTIME_SYMS, runtime_syms.syms())

FACT = open("playground/examples/5-factorial.aa").read()
PRIMES = open("playground/examples/4-primes.aa").read()
HW = open("tests/hwtest.aa").read()

# --- opcode-level pauses: the x86 machine catches up to each ---
for name, src, spec in [("factorial", FACT, {"bps": [{"type": "line", "line": 10}]}),
                        ("primes", PRIMES, {"bps": [{"type": "label", "name": "INNER", "after": 50}]}),
                        ("hwtest", HW, {"irq": True})]:
    P = Pair(src, spec)
    P.start()
    bad, n = [], 0
    while P.py["paused"] and n < 25:
        s = P.sync_x86()
        a = P.agree(s)
        if s["result"]["why"] != "caught up" or (a is not None and not a[0]): bad.append((s["result"], a)); break
        n += 1
        P.cmd("continue")
    check(f"{name}: at {n} pauses the x86 machine is at the same opcode, RIP, RBX and RSP", not bad and n > 3, bad[:1])
    P.spec = {}
    P.cmd("continue")                               # no breakpoints left: to the end
    s = P.sync_x86()
    check(f"{name}: run on to the end, both end the same way", s["done"] and (s["why"] == P.py["reason"] or s["why"].startswith("CATG64 EXCEPTION")), (s["why"], P.py["reason"]))
    P.close()

# --- single instructions: the emulator follows at every opcode boundary ---
def walk(P, n, over=False):
    """n instructions; after each, the emulator to the x86 machine's opcode; returns (boundaries agreed, disagreements, kinds of places seen)"""
    good, bad, seen = 0, [], set()
    for _ in range(n):
        s = P.x(kind="si", over=over)
        if s["done"]: break
        seen.add(s["where"]); seen.add(s["ripName"].split("+")[0])
        if s["hist"] and "irq" in s["hist"][-1]: seen.add(f"irq{s['hist'][-1]['irq']}")
        if s["hist"]: seen.add(s["hist"][-1]["nm"].split("+")[0])
        if s["pos"] != P.py["g"]: P.goto(s["pos"])
        a = P.agree(s)
        if a is None: continue
        if a[0]: good += 1
        else: bad.append(a[1:]); break
    return good, bad, seen, s

P = Pair(FACT, {"bps": [{"type": "line", "line": 10}]})
P.start(); P.sync_x86()
good, bad, seen, s = walk(P, 400)
check(f"factorial: 400 single instructions, the emulator in step ({good} checks: opcode, RIP, RBX, RSP)", not bad and good > 300 and "FACT" in seen, bad[:1])
# step over a call
P.cmd("continue"); s = P.sync_x86()
for _ in range(60):
    if s["next"] and s["next"][0]["t"].startswith("call") and s["where"] != "boundary": break
    s = P.x(kind="si")
    if s["pos"] != P.py["g"]: P.goto(s["pos"])
ins0, call = s["icount"], s["next"][0]
s = P.x(kind="si", over=True)
check(f"step over '{call['t']}': back after it in one step, {s['icount'] - ins0} instructions run",
      s["result"]["why"] == "stepped over" and int(s["rip"], 16) == call["a"] + call["n"] and s["icount"] - ins0 > 5, (s["result"], s["rip"], call))
if s["pos"] != P.py["g"]: P.goto(s["pos"])
a = P.agree(s)
check("... and the emulator followed it", a is None or a[0], a)
# the history adds up: replaying its register changes gives the registers now
h = P.x(hist=2000)["hist"]
regs = list(h[0]["r"])
for e in h[1:]:
    for i, v in e.get("c", []): regs[i] = v
    if "f" in e: regs[16] = e["f"]
s = P.x()
check(f"the instruction history ({len(h)} kept) replays to the registers now", regs == s["regs"] and len(h) == 2000, (regs[:5], s["regs"][:5]))
P.close()

# --- hwtest: through the timer, INT 0x80, a page fault and IRETQ, one instruction at a time ---
P = Pair(HW, {"bps": [{"type": "op", "op": "INT"}]})     # from just before INT 0x80
P.start(); P.sync_x86()
good, bad, seen, s = walk(P, 3000)
check(f"hwtest: 3,000 instructions through interrupts, in step at {good} boundaries", not bad and good > 500, bad[:1])
check("... into the IDT's stub, isr_common, the handler and back through isr_return",
      {"isr_stub_128", "isr_common", "INT80", "isr_return", "outside"} <= seen, seen)
P.close()

# --- x86 breakpoints: the x86 machine stops first; the emulator is replayed to it ---
P = Pair(HW, {"bps": [{"type": "line", "line": 200}]})
P.start()                                          # no line 200 code: runs to the end
P.x(setBps=[{"type": "x86ins", "ins": "iretq"}])
P.goto(0); P.sync_x86()
end = P.py
s = P.x(kind="to", g=10 ** 12, bps=True)
check("x86 breakpoint on iretq: stops in the runtime's isr_return", s["result"]["why"] == "x86 breakpoint on iretq" and s["ripName"].startswith("isr_return"), (s["result"], s["ripName"]))
P.goto(s["pos"])
check(f"... the emulator replayed to opcode {s['pos']:,}", P.py["paused"] and P.py["g"] == s["pos"], P.py)
s = P.x(kind="si")
if s["pos"] != P.py["g"]: P.goto(s["pos"])
a = P.agree(s)
check("... one more instruction: IRETQ returns and the two agree", a is None or a[0], a)
s2 = P.x(kind="to", g=10 ** 12, bps=True)
check("continue: the next iretq", s2["result"]["why"] == "x86 breakpoint on iretq" and s2["icount"] > s["icount"] and s2["hits"]["x86ins:iretq"] == 2, (s2["result"], s2["hits"]))
P.x(setBps=[{"type": "x86addr", "addr": "isr_common", "after": 3}])
s3 = P.x(kind="to", g=10 ** 12, bps=True)
check("address breakpoint by name (isr_common), from hit 3", s3["result"]["why"] == "x86 breakpoint at isr_common" and s3["hits"]["x86addr:isr_common"] == 3, s3["result"])
P.close()
P = Pair(HW)
P.start(how="step")
P.x(setBps=[{"type": "x86addr", "addr": "isr_stub_14"}])
s4 = P.x(kind="to", g=10 ** 12, bps=True)
check("address breakpoint on a stub: the page fault's (isr_stub_14)", s4["result"]["why"] == "x86 breakpoint at isr_stub_14" and s4["cr"]["2"] == "0x123456789000", (s4["result"], s4["cr"]))
P.close()

P = Pair(FACT)
P.start(how="step")
P.x(setBps=[{"type": "x86ins", "ins": "imul", "cond": "RAX == 720 && !ZF"}, {"type": "x86ins", "ins": "nope", "cond": "RAX =="}])
s = P.x(kind="to", g=10 ** 12, bps=True)
check("a condition on real registers: imul with RAX == 720", s["result"]["why"] == "x86 breakpoint on imul" and int(s["regs"][0], 16) == 720, (s["result"], s["regs"][:3]))
check("... a bad condition is reported", any("x86ins:nope" == e["key"] for e in s["errors"]), s["errors"])
P.goto(s["pos"])
check("... the emulator replays to the MUL opcode it is in", P.py["op"] == "MUL" and P.agree(s)[0], (P.py["op"], P.agree(s)))
P.close()

# --- the expression language ---
r = subprocess.run(["node", "-e", """
const X = require('./playground/x86.js');
const m = { r: [5n, -1n & ((1n<<64n)-1n), 0n, 0x180000n].concat(Array(12).fill(0n)), rflags: 0x46, rip: 0x1000, cr: {2: 0x55n}, icount: 9, opCount: 3, rd: (a, n) => 0x1122334455667788n & ((1n << BigInt(8*n)) - 1n) };
const ev = s => { try { return String(X.compileX(s, new Map([['FACT', 0x1000123]]))(m)); } catch (e) { return 'E:' + e.message; } };
console.log(JSON.stringify(['RAX * 2 + 1', 'RCX', 'ECX', 'ZF && PF', 'CF', 'byte [RBX]', '[RBX]', 'FACT', 'CR2', '-7 / 2', '1/0', 'R16', "'A' | 0x20"].map(ev)));"""], capture_output=True, text=True)
vals = json.loads(r.stdout)
check("x86 expressions: registers, 32-bit names, flags, memory, labels, CR2, errors",
      vals == ["11", "-1", "4294967295", "1", "0", "136", "1234605616436508552", str(0x1000123), "85", "-3", "E:division by zero", vals[11], "97"] and vals[11].startswith("E:unknown name"), vals)

print("failures:", fails)
sys.exit(1 if fails else 0)
