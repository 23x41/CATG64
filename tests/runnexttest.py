#!/usr/bin/env python3
"""Tests RUNNEXT: a program that ends and has another run in its place, at the
shell and in a window of the desktop, whose title changes with it.

    python3 tests/runnexttest.py
"""
import io, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from rig import Listener, Wire  # noqa: E402

C.EMU_MEM = 512 << 20                                   # room for the tasks' memory
HELLO = "Hello from a program loaded off the disk"
items, _, _ = C.load_program(E.KERNEL)
lab = C.load_program.meta.labels
em = Listener(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=E.disk_of("tests/tasks/follow.aa", "examples/apps/hello.aa"),
             bundle=C.build_bundle(C.load_program.meta.builtins), video=(640, 480))
# (the wallpaper and the tiles are most of the work of a desktop, and nothing here looks at them)
em.blind = {em.addrs[lab[n]]: 0 for n in ("__GU_COMPOSE", "__GU_WALL", "__GM_DRAWALL")}
em.until(lambda: "catg> " in em.said())
bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


def press(keys, marker):
    n = len(em.said()); em.type(keys)
    em.until(lambda: marker in em.said()[n:], 800_000_000, 500_000)
    return em.said()[n:]


def text(a): return bytes(em.mem[a:em.mem.index(0, a)]).decode("latin-1")


print("at the shell")
said = press(b"follow\n", "catg> ")
ok(said.index("follow was here") < said.index("and still is") < said.index(HELLO), "the first one goes on to its end, then the second runs")
said = press(b"hello\n", "catg> ")
ok(said.count(HELLO) == 1, "a program that asks for nothing is followed by nothing")
said = press(b"fault\n", "catg> ")
ok(HELLO not in said, "and neither is a name that is not there")

print("in a window")
em.timer = 100_000                                      # (longer ticks: more of them are spent on the program)
press(b"gui\n", "items\n")
press(b"\x1b[C", "gui: sel 1 hello"); press(b"\x1b[D", "gui: sel 0 follow")      # the first two tiles
said = press(b"\n", "gui: done 1")
ok("follow was here" in said and HELLO in said, "both run in the one window")
rec = em.addrs[lab["GUI_WINS"]] + 240
ok(text(rec + 128) == "hello" and text(rec + 176) == "some words", f"whose title is now {text(rec + 128)!r} {text(rec + 176)!r}")
press(b"\x1b", "gui: shut 1"); press(b"\x1b", "gui: bye")
ok(True, "and it closes as any other")
print("all passed" if not bad else "FAILED")
sys.exit(bool(bad))
