#!/usr/bin/env python3
"""Differential fuzzing: emulator vs real x86-64 code (and the playground's x86.js).

Generates random CATG64 programs (stack, arithmetic, compare, memory,
MOVE/FILL, branches, loops, calls, >R R>, PICK, GETREG 17, CTXSW), runs
each in the Python emulator and natively through tests/harness, and
demands identical final data stacks and buffer contents.

    python3 tests/fuzz.py [count] [seed]
Needs gcc + nasm (builds the harness into a temp dir).  When node is there,
every program also runs on playground/x86.js (the playground's "real x86"
interpreter), which must give the same stacks and memory.
"""
import io, os, random, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "playground"))

BASE = 0x1000000
BUFSZ = 256
M64 = C.M64

INTERESTING = [0, 1, 2, 3, 7, 8, 63, 64, 65, 255, 256, -1, -2, -3, -7, -64, -65,
               0x7FFFFFFFFFFFFFFF, -0x8000000000000000, 0xFFFFFFFF, 0x80000000, 0x100000000,
               0x123456789ABCDEF0, -0x123456789]

class Gen:
    def __init__(self, rnd):
        self.r = rnd; self.out = []; self.d = 0; self.rd = 0; self.lab = 0; self.subs = []

    def lit(self, v=None):
        r = self.r
        if v is None:
            v = r.choice(INTERESTING) if r.random() < 0.6 else r.randrange(-(1 << 63), 1 << 63)
        self.out.append(f"K {v}"); self.d += 1

    def need(self, n):
        while self.d < n: self.lit()

    def label(self):
        self.lab += 1; return f"L{self.lab}"

    def addr(self, width):
        off = self.r.randrange(0, BUFSZ - width + 1)
        self.out.append(f"BUF K {off} A"); self.d += 1

    def neutral(self, depth=0):
        """a block with no net stack / return stack effect (d >= 3 assumed)"""
        r = self.r
        k = r.randrange(5)
        if k == 0: self.out.append(f"K {r.choice(INTERESTING)} A")
        elif k == 1: self.out.append(r.choice(["NEG", "INV", "NOT", "SWAP", "DUP DROP", "ROT ROT ROT"]))
        elif k == 2: self.out.append(f"K {r.randrange(64)} {r.choice(['SHL','SHR','SAR'])}")
        elif k == 3:
            w = r.choice([1, 2, 4, 8]); nm = {1: "8", 2: "16", 4: "32", 8: ""}[w]
            off = r.randrange(0, BUFSZ - w + 1)
            self.out.append(f"DUP BUF K {off} A STORE{nm}")
        else: self.out.append(f"OVER {r.choice(['ADD','SUB','MUL','XOR','DIV','MOD'])}")

    def step(self, depth=0):
        r = self.r
        k = r.randrange(100)
        if k < 14: self.lit()
        elif k < 20:
            self.need(1); self.out.append(r.choice(["NEG", "INV", "NOT", "DUP", "DROP"]))
            self.d += {"DUP": 1, "DROP": -1}.get(self.out[-1], 0)
        elif k < 42:
            self.need(2)
            o = r.choice(["ADD", "SUB", "MUL", "DIV", "MOD", "AND", "OR", "XOR", "SHL", "SHR", "SAR",
                          "EQ", "LT", "GT", "ULT", "A", "S", "M", "V", "%", "P", "O", "X", "<", ">", "E", "L", "G"])
            self.out.append(o); self.d -= 1
        elif k < 46: self.need(2); self.out.append("UDIVMOD")
        elif k < 52:
            self.need(3); o = r.choice(["SWAP", "OVER", "ROT", "Z", "U", "@"]); self.out.append(o)
            if o in ("OVER", "U"): self.d += 1
        elif k < 55:
            self.need(1); n = r.randrange(self.d); self.out.append(f"K {n} PICK")
            self.d += 1
        elif k < 63:   # store
            self.need(1); w = r.choice([1, 2, 4, 8]); nm = {1: "8", 2: "16", 4: "32", 8: ""}[w]
            self.addr(w); self.out.append(f"STORE{nm}"); self.d -= 2
        elif k < 70:   # fetch
            w = r.choice([1, 2, 4, 8]); nm = {1: "8", 2: "16", 4: "32", 8: ""}[w]
            self.addr(w); self.out.append(f"FETCH{nm}")
        elif k < 73:   # move (overlapping in both directions)
            n = r.randrange(0, 64); s = r.randrange(0, BUFSZ - n + 1); t = r.randrange(0, BUFSZ - n + 1)
            self.out.append(f"BUF K {s} A BUF K {t} A K {n} MOVE")
        elif k < 75:
            n = r.randrange(0, 64); t = r.randrange(0, BUFSZ - n + 1)
            self.out.append(f"BUF K {t} A K {n} K {r.choice(INTERESTING)} FILL")
        elif k < 79 and depth < 2:   # conditional skip
            self.need(4); L = self.label()
            self.out.append(f"{L} {r.choice(['JZ', 'JNZ', 'J', '*'])}"); self.d -= 1
            for _ in range(r.randrange(1, 4)): self.neutral()
            self.out.append(f":{L}")
        elif k < 82 and depth < 2:   # loop with counter on the return stack
            self.need(3); L = self.label()
            self.out.append(f"K {r.randrange(1, 5)} :{L} TOR")
            for _ in range(r.randrange(1, 4)): self.neutral()
            self.out.append(f"RFROM K 1 SUB DUP {L} JNZ DROP")
        elif k < 86:
            self.need(1); self.out.append("TOR"); self.d -= 1; self.rd += 1
        elif k < 89 and self.rd:
            self.out.append("RFROM"); self.d += 1; self.rd -= 1
        elif k < 92 and depth < 1 and self.subs:
            need, delta, name = r.choice(self.subs)
            self.need(need); self.out.append(f"{name} CALL"); self.d += delta
        elif k < 94:
            self.out.append("K 17 GETREG DSTACK_TOP SWAP SUB"); self.d += 1   # depth*8, address free
        elif k < 96:
            self.need(2); self.out.append(r.choice(["NE", "GE", "LE", "INC", "DEC", "NIP", "TUCK", "UGT"]))
            self.d += {"NE": -1, "GE": -1, "LE": -1, "NIP": -1, "TUCK": 1, "UGT": -1}.get(self.out[-1], 0)
        else:
            self.lit(r.randrange(-5, 300))

    def sub(self, idx):
        main_out, main_d, main_rd = self.out, self.d, self.rd
        self.out, self.d, self.rd = [f":SUB{idx}"], 4, 0
        for _ in range(self.r.randrange(2, 12)): self.step(depth=1)
        while self.rd: self.out.append("RFROM"); self.d += 1; self.rd -= 1
        while self.d < 1: self.lit()
        self.out.append("RET")
        body, delta = self.out, self.d - 4
        self.out, self.d, self.rd = main_out, main_d, main_rd
        self.subs.append((4, delta, f"SUB{idx}"))
        return body

    def program(self, nsteps):
        subs = []
        for i in range(self.r.randrange(0, 3)): subs += self.sub(i)
        for _ in range(nsteps): self.step()
        while self.rd: self.out.append("RFROM"); self.d += 1; self.rd -= 1
        self.out.append("RET")
        return "\n".join(self.out + subs + [".align 16", ":BUF", f".zero {BUFSZ}", ":END"])

CTX_TEST = """
# two contexts ping-pong with CTXSW; each keeps its own data stack
K 100
TASK_ENTRY TRS_TOP K 8 SUB STORE
TRS_TOP K 8 SUB CTX_T STORE
TDS_TOP CTX_T K 8 ADD STORE
K 0 :ML TOR
  TO_TASK CALL
  K 1 ADD
RFROM K 1 ADD DUP K 4 LT ML JNZ DROP
DSTACK_TOP K 17 GETREG SUB
RET
:TO_TASK CTX_M CTX_T CTXSW RET
:TO_MAIN CTX_T CTX_M CTXSW RET
:TASK_ENTRY K 7 :TL K 3 MUL DUP BUF STORE TO_MAIN CALL TL JMP
.align 16
:CTX_M .zero 16
:CTX_T .zero 16
:TRS .zero 512
:TRS_TOP
:TDS .zero 512
:TDS_TOP
.align 16
:BUF .zero 256
"""

def run_native(harness, items, labels, tmp):
    code, addrs = C.codegen(items, BASE)
    path = os.path.join(tmp, "p.bin"); open(path, "wb").write(code)
    buf = addrs[labels["BUF"]]
    r = subprocess.run([harness, path, hex(BASE), hex(C.DSTACK_BASE), hex(C.DSTACK_TOP), hex(buf), str(BUFSZ)],
                       capture_output=True, text=True, timeout=10)
    if r.returncode: return f"CRASH rc={r.returncode} {r.stderr.strip()}"
    return r.stdout

def run_emu(items, labels):
    emu = C.Emulator(items, out=io.BytesIO(), inp=io.BytesIO(), base=BASE)
    why = emu.run(2_000_000)
    if why != "program returned": return f"EMU STOP {why}"
    lines = [f"DSP {emu.rbx:016x}"]
    p = C.DSTACK_TOP - 8
    while p >= emu.rbx:
        lines.append(f"{emu.rd(p, 8):016x}"); p -= 8
    buf = emu.addrs[labels["BUF"]]
    lines.append("MEM " + emu.mem[buf:buf + BUFSZ].hex())
    return "\n".join(lines) + "\n"

def x86_images(progs):
    """each (items, labels) as an image for x86.js, with its BUF to dump"""
    import pg
    out = []
    for items, labels in progs:
        img = pg.x86_image_items(items)
        img["dump"] = [C.codegen(items, BASE)[1][labels["BUF"]], BUFSZ]
        out.append(img)
    return out

def run_x86(progs, tmp):
    """x86.js on a batch of programs -> run_emu's text for each"""
    import json, shutil
    if not shutil.which("node"): return None
    path = os.path.join(tmp, "x86.json"); json.dump(x86_images(progs), open(path, "w"))
    r = subprocess.run(["node", os.path.join(ROOT, "tests", "x86run.js"), path], capture_output=True, text=True, timeout=1200)
    if r.returncode: return [f"X86 CRASH {r.stderr[-500:]}"] * len(progs)
    res = []
    for x in json.loads(r.stdout):
        if x["why"] != "program returned": res.append(f"X86 STOP {x['why']}"); continue
        res.append("\n".join([f"DSP {int(x['regs'][3], 16):016x}"] + x["dstack"] + ["MEM " + x["dump"]]) + "\n")
    return res

def build_harness(tmp):
    t = os.path.join(ROOT, "tests")
    subprocess.run(["nasm", "-f", "elf64", os.path.join(t, "harness_tramp.asm"), "-o", os.path.join(tmp, "t.o")], check=True)
    h = os.path.join(tmp, "harness")
    subprocess.run(["gcc", "-O1", "-o", h, os.path.join(t, "harness.c"), os.path.join(tmp, "t.o")], check=True)
    return h

def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with tempfile.TemporaryDirectory() as tmp:
        h = build_harness(tmp)
        # fixed CTXSW test
        prog = C.assemble(CTX_TEST, "<ctx>")
        a, b = run_native(h, prog.items, prog.labels, tmp), run_emu(prog.items, prog.labels)
        if a != b:
            print("CTXSW test MISMATCH\nnative:\n" + a + "\nemu:\n" + b); return 1
        print("CTXSW test ok:", " ".join(a.split()[1:4]))
        x = run_x86([(prog.items, prog.labels)], tmp)
        if x is not None and x[0] != a:
            print("CTXSW test MISMATCH on x86.js\nnative:\n" + a + "\nx86.js:\n" + x[0]); return 1
        fails = 0
        progs, srcs = [], []
        for i in range(count):
            rnd = random.Random(seed * 100003 + i)
            src = Gen(rnd).program(rnd.randrange(10, 120))
            prog = C.assemble(src, f"<fuzz {i}>")
            a, b = run_native(h, prog.items, prog.labels, tmp), run_emu(prog.items, prog.labels)
            progs.append((prog.items, prog.labels)); srcs.append((src, a))
            if a != b:
                fails += 1
                p = os.path.join(ROOT, "tests", f"fuzz_fail_{seed}_{i}.aa"); open(p, "w").write(src)
                al, bl = a.splitlines(), b.splitlines()
                diff = next((k for k in range(max(len(al), len(bl))) if (al[k:k+1] != bl[k:k+1])), None)
                print(f"MISMATCH program {i} (saved {p}) first differing line {diff}:\n"
                      f"  native: {al[diff] if diff is not None and diff < len(al) else '-'}\n"
                      f"  emu:    {bl[diff] if diff is not None and diff < len(bl) else '-'}")
                if fails >= 5: break
        xs = run_x86(progs, tmp) if not fails else None
        if xs is not None:
            xbad = 0
            for i, ((src, a), x) in enumerate(zip(srcs, xs)):
                if x != a:
                    xbad += 1; fails += 1
                    p = os.path.join(ROOT, "tests", f"fuzz_x86_fail_{seed}_{i}.aa"); open(p, "w").write(src)
                    al, xl = a.splitlines(), x.splitlines()
                    diff = next((k for k in range(max(len(al), len(xl))) if al[k:k+1] != xl[k:k+1]), None)
                    print(f"x86.js MISMATCH program {i} (saved {p}) line {diff}:\n  native: {al[diff] if diff is not None and diff < len(al) else '-'}\n  x86.js: {xl[diff] if diff is not None and diff < len(xl) else '-'}")
                    if xbad >= 5: break
            print(f"x86.js: {len(xs) - xbad} of {len(xs)} programs match the real CPU")
        print(f"{count} random programs, {fails} mismatches")
        return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
