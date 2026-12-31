#!/usr/bin/env python3
"""Tests lib/task.aa on the emulator: two programs run at once, each in its
own task.  Both are linked at APP_BASE and keep a marker at the same
address, so they only work if every task really has its own memory there
(the page directory is switched; the emulator moves the 2 MB pages).
Each waits for keys, which come through its own inbox, and gives the CPU
back while it waits.

Then two programs that only compute, stopped by the timer (__TK_PREEMPT),
beside one that waits for keys.

    python3 tests/tasktest.py
"""
import re, io, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

C.EMU_MEM = 512 << 20
ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


T = os.path.join(ROOT, "tests", "tasks")
bundle = C.build_bundle([("pa", os.path.join(T, "proga.aa"), "pa"), ("pb", os.path.join(T, "progb.aa"), "pb")])
prog = C.assemble("""MAIN B
:MAIN
  __TERM_GETCH __KBHOOK T
  __TK_INIT C N NOTASKS *
  "vsize " __TK_VSIZE C PUTN CR
  RUNA K 0 __TK_NEW C "slot " PUTN CR
  RUNB K 0 __TK_NEW C "slot " PUTN CR
  K 0 ROUND T
:LOOP                          # a key for each, then let both run
  ROUND F K 4 L N KEYSDONE *
  ROUND F K 'w' A K 1 __TK_PUSH C
  ROUND F K 'p' A K 2 __TK_PUSH C
:KEYSDONE
  __TK_RUNALL C
  ROUND F K 1 A ROUND T
  ROUND F K 40 G TOOLONG *
  K 1 __TK_STATE C K 2 E  K 2 __TK_STATE C K 2 E  P N LOOP *
  "both ended after " ROUND F PUTN " rounds" CR
  "apps running " __APP_N F PUTN CR
  "slot now " __TK_CUR F PUTN CR
  "own marker " APP_BASE F PUTN CR
  H
:TOOLONG
  "TOO LONG" CR H
:NOTASKS
  "NO TASKS" CR H
:RUNA
  ! &"pa" __EXEC C "A status " PUTN CR R
:RUNB
  ! &"pb" __EXEC C "B status " PUTN CR R
:ROUND .quad 0
.include "svm.aa"
.include "hvmem.aa"
""", "<tasktest>")
out = io.BytesIO()
em = C.Emulator(prog.items, out=out, inp=io.BytesIO(), bundle=bundle)
APP = C.APP_BASE
em.mem[APP:APP + 8] = (12345).to_bytes(8, "little")     # slot 0's own memory there
why = em.run(400_000_000)
txt = out.getvalue().decode("utf-8", "replace")
print(txt)
print("stopped:", why)

check("NO TASKS" not in txt and "TOO LONG" not in txt, "the tasks ran and both ended")
size = int(txt.split("vsize ")[1].split()[0]) if "vsize " in txt else 99999
room = int(re.search(r"^\.const TK_SAVE +(\d+)", open(os.path.join(ROOT, "lib", "task.aa"), encoding="utf-8").read(), re.M)[1])
check(size <= room, f"a task's variables fit its save area ({size} bytes)")
check("slot 1" in txt and "slot 2" in txt, "two slots")
check("CORRUPT" not in txt, "neither program saw the other's memory")
check("A-done" in txt and "B-done" in txt and "A status 0" in txt and "B status 0" in txt, "both programs ended well")
check(all(k in txt for k in ("aw", "ax", "ay", "az")), "A got its own keys (w x y z)")
check(all(k in txt for k in ("bp", "bq", "br", "bs")), "B got its own keys (p q r s)")
order = [txt.find(k) for k in ("aw", "bp", "ax", "bq", "ay", "br", "az", "bs")]
check(-1 not in order and order == sorted(order), "they ran by turns, not one after the other")
check("apps running 0" in txt, "the loader's count is back to 0")
check("slot now 0" in txt and "own marker 12345" in txt, "back in slot 0, with its own memory at APP_BASE")

# programs that neither wait nor print: the timer makes them give way
from g3dtest import labels  # noqa: E402
at = labels(os.path.join(T, "busy.aa"))[0]
bundle = C.build_bundle([("pa", os.path.join(T, "proga.aa"), "pa"), ("busy", os.path.join(T, "busy.aa"), "busy")])
prog = C.assemble("""MAIN B
:MAIN
  __TERM_GETCH __KBHOOK T
  TICK K 32 SETVEC  K 0 IRQON
  __TK_INIT C N NOTASKS *
  RUNB K 0 __TK_NEW C !  RUNB K 0 __TK_NEW C !  RUNA K 0 __TK_NEW C !
  STI
:LOOP
  ROUND F K 4 L N KEYSDONE *
  ROUND F K 'w' A K 3 __TK_PUSH C
:KEYSDONE
  __TK_RUNALL C
  __TK_BUSY F BUSY F A BUSY T  __TK_REST C
  ROUND F K 1 A ROUND T
  ROUND F K 60 G TOOLONG *
  ROUND F K 20 E N NOTYET *                 # they have worked for a while: enough
  "before " K 1 HOWFAR C PUTN " " K 2 HOWFAR C PUTN " states " K 1 __TK_STATE C PUTN K 2 __TK_STATE C PUTN K 3 __TK_STATE C PUTN CR
  K 1 HALT1 C  K 2 HALT1 C
:NOTYET
  K 1 __TK_STATE C K 2 E  K 2 __TK_STATE C K 2 E  P  K 3 __TK_STATE C K 2 E  P N LOOP *
  "all ended, stopped " BUSY F PUTN " times, " DEPTH PUTN " left" CR
  H
:TOOLONG
  "TOO LONG" CR H
:NOTASKS
  "NO TASKS" CR H
:HOWFAR                                     # (slot -- n)
  __TK_VIEW C  %d F  __TK_UNVIEW C R
:HALT1                                      # (slot --)
  __TK_VIEW C  K 1 %d T  __TK_UNVIEW C R
:TICK
  !  __TICKS F K 1 A __TICKS T  K 0 EOI  __TK_PREEMPT B
:RUNA
  ! &"pa" __EXEC C "A status " PUTN CR R
:RUNB
  ! &"busy" __EXEC C "busy status " PUTN CR R
:ROUND .quad 0
:BUSY  .quad 0
.include "svm.aa"
.include "hvmem.aa"
""" % (at["N1"], at["STOP"]), "<tasktest 2>")
out = io.BytesIO()
em = C.Emulator(prog.items, out=out, inp=io.BytesIO(), bundle=bundle, timer=5000)
why = em.run(400_000_000)
txt = out.getvalue().decode("utf-8", "replace")
print(txt)
print("stopped:", why)
check("all ended" in txt, "programs that only compute do not hold up the others, and all ended")
n = [int(x) for x in txt.split("before ")[1].split(" states")[0].split()] if "before " in txt else [0, 0]
check(min(n) > 100, f"both computed meanwhile ({n[0]} and {n[1]} rounds)")
check("states 112" in txt and all(k in txt for k in ("aw", "ax", "ay", "az")), "the one that waits for keys had them all and ended first")
check(txt.count("busy ok") == 2 and "BAD" not in txt, "nothing on their stacks or in their memory was disturbed")
check(txt.count("busy status 0") == 2 and " 0 left" in txt, "they ended well")
print("ALL OK" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
