#!/usr/bin/env python3
"""Tests RUNNEXT: a program that ends and has another run in its place, at the
shell and in a window of the desktop, whose title changes with it.  And
RUNBACK: the first one runs again after that, unless its window was closed.

    python3 tests/runnexttest.py
"""
import re, io, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from rig import Listener, Wire  # noqa: E402

C.EMU_MEM = 512 << 20                                   # room for the tasks' memory
HELLO = "Hello from a program loaded off the disk"
items, _, _ = C.load_program(E.KERNEL)
lab = C.load_program.meta.labels
em = Listener(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=E.disk_of("tests/tasks/follow.aa", "examples/apps/hello.aa", "tests/tasks/round.aa"),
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
    em.until(lambda: not re.search(r"\x1b[^A-Za-z]*$", em.said()), 10_000_000, 1_000)      # not in the middle of a colour: that is taken out later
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

PAUSE = "[press a key to go back]"
said = press(b"round\n", PAUSE)
ok(HELLO in said and "round is back" not in said, "RUNBACK: the other one runs, and its text waits for a key")
said = press(b" ", "catg> ")
ok("round is back" in said, "then the first one runs again, told so in its arguments")
said = press(b"round edit\n", "/new.txt")
said = press(b"\x11", "catg> ")
ok("round is back" in said and PAUSE not in said, "the editor may be the other one; it leaves no text, so there is no waiting")

print("in a window")
em.timer = 100_000                                      # (longer ticks: more of them are spent on the program)
press(b"gui\n", "items\n")
press(b"\x1b[C", "gui: sel 1 hello"); press(b"\x1b[D", "gui: sel 0 follow")      # the first two tiles
said = press(b"\n", "gui: done 1")
ok("follow was here" in said and HELLO in said, "both run in the one window")
rec = em.addrs[lab["GUI_WINS"]] + 240
ok(text(rec + 128) == "hello" and text(rec + 176) == "some words", f"whose title is now {text(rec + 128)!r} {text(rec + 176)!r}")
press(b"\x1b", "gui: shut 1")
n = len(em.said()); at = press(b"\x1b[C\x1b[C", "gui: sel 2 ")
ok("gui: sel 2 round" in at, "(the third tile)")
press(b"\n", PAUSE); press(b" ", "gui: done 1"); ok("round is back" in em.said()[n:], "there and back in one window")
ok(text(rec + 128) == "round" and text(rec + 176) == "back", f"whose title is {text(rec + 128)!r} again")
press(b"\x1b", "gui: shut 1")
n = len(em.said()); press(b"\n", PAUSE)
var = lambda v, x=None: em.rd(em.addrs[lab[v]], 8) if x is None else em.wr(em.addrs[lab[v]], 8, x)
n = len(em.said())
var("__T_MX", var("__GU_WX") + var("__GU_WW") - 23); var("__T_MY", var("__GU_WY") + 14); var("__T_MOLD", 1)
em.until(lambda: "gui: stop" in em.said()[n:], 800_000_000, 500_000); var("__T_MOLD", 0)
em.until(lambda: "gui: shut 1" in em.said()[n:], 800_000_000, 500_000)
ok("round is back" not in em.said()[n:], "the window's X, while the other one waits: all of it ends, and nothing comes back")
press(b"\x1b", "gui: bye")
ok(True, "and it closes as any other")
print("all passed" if not bad else "FAILED")
sys.exit(bool(bad))
