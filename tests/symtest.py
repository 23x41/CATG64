#!/usr/bin/env python3
"""One-character opcode symbols: all 64 opcodes have one (26 + 26 letters and
12 punctuation marks), and single letters are case-sensitive (D is DUP, d is
LIDT) while longer names are not.  Checks the host assembler, then that the
kernel's own assembler (lib/asm.aa, `asm X.aa NAME` in the shell) makes the
same machine code from source written with the new lowercase symbols.

    python3 tests/symtest.py
"""
import io, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


def code(src):
    prog = C.assemble(src, "<t>")
    return C.codegen(prog.items, C.APP_BASE)[0]


print("the table")
check(len(C.SYM_TO_OP) == 64 and len(set(C.SYM_TO_OP.values())) == 64, "64 symbols, one per opcode")
letters = [s for s in C.SYM_TO_OP if s.isalpha()]
check(len(letters) == 52 and len(C.SYM_TO_OP) - len(letters) == 12, "52 letters and 12 punctuation marks")
check(not set(C.MACRO_SYMS) & set(C.SYM_TO_OP), "no macro symbol is also an opcode symbol")

print("the host assembler")
bad = [s for s, n in C.SYM_TO_OP.items()
       if code(f"{s} 7 H" if C.HAS_IMM[n] else f"{s} H") != code(f"{n} 7 H" if C.HAS_IMM[n] else f"{n} H")]
check(not bad, f"each symbol makes the same code as its opcode's name {bad}")
check(code("D H") != code("d H") and code("d H") == code("LIDT H"), "d is LIDT, not DUP")
check(code("K 1 K 2 putn H") == code("K 1 K 2 PUTN H"), "longer names still ignore case")
check(code("K 1 W H") == code("K 1 WRMSR H") and code("Q H") == code("CPUID H"),
      "W and Q are opcodes now (WRMSR, CPUID), no longer PUTC and QUIT")

print("the kernel's assembler")
SRC = ("K 5 D ! Z U @ ' { } A S M V % v ~ P O X \\ < > a E L G u N B J * C R H F T "
       "f t h j k l m z i o I p y Y _ w c e n 3 d b r g s q W Q x\nK 9 PUTN putn ? H\n")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "syms.aa")
    open(p, "w").write(SRC)
    img, _ = C.make_disk([p], keep_src=True)
items, _, _ = C.load_program(E.KERNEL)
bundle = C.build_bundle(C.load_program.meta.builtins)
out = io.BytesIO()
em = C.Emulator(items, out=out, inp=E.Keys(E.lines("asm syms.aa built\n")), timer=5000, disk=img, bundle=bundle)
why = em.run(2_000_000_000)
text = E.PROMPT.sub("catg> ", E.ANSI.sub("", out.getvalue().decode("latin-1").replace("\r", "")))
check(why in ("halted", "input exhausted"), f"the kernel ran ({why})")
check("error" not in E.typed(text, "asm syms.aa built").lower(), f"asm syms.aa: {E.typed(text, 'asm syms.aa built')[:80]!r}")
fs = C.FS2(bytes(em.ata.d))
try:
    host, kern = fs.read("/syms"), fs.read("/built")
except Exception as e:
    host = kern = None
    print("  ", e)
check(host is not None and host == kern,
      "the kernel's machine code is byte for byte the host's, lowercase symbols and all")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
