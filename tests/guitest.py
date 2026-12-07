#!/usr/bin/env python3
"""Tests the desktop (lib/gui.aa, `gui` at the shell): boots
examples/kernel.aa in the emulator with a 1024x768 framebuffer and a disk
of programs and a folder, then drives it the way a person would -- keys
over COM1, and the mouse by setting the PS/2 driver's own position and
buttons -- and checks what it says on COM1 ("gui: ..." lines), what it
draws, and that what it runs really ran.

    python3 tests/guitest.py
"""
import io, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


W, H = 1024, 768
DISK = E.disk_of("examples/apps/hello.aa", "examples/apps/neon.aa", "examples/apps/games")
items, _, _ = C.load_program(E.KERNEL)
meta = C.load_program.meta
bundle = C.build_bundle(meta.builtins)


class Feed:
    """keys given out only when the test says so"""
    def __init__(self): self.buf = b""
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


feed = Feed()
out = io.BytesIO()
em = C.Emulator(items, out=out, inp=feed, timer=5000, disk=DISK, bundle=bundle, video=(W, H))
steps = 0


def text():
    """what it printed, escape sequences taken out (the prompt is coloured between "catg" and "> ")"""
    return E.ANSI.sub("", out.getvalue().decode("latin-1").replace("\r", ""))


def until(marker, budget=3_000_000_000, after=0):
    """run until COM1 has said `marker` (counted from `after`), then a little more"""
    global steps
    end = steps + budget
    while marker not in text()[after:] and steps < end:
        steps += 5_000_000
        why = em.run(steps)
        if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}\n{text()[-2000:]}")
    steps += 5_000_000                                   # let it finish drawing
    em.run(steps)
    return marker in text()[after:]


def press(keys, marker, budget=3_000_000_000):
    mark = len(text())
    feed.buf += keys.encode("latin-1")
    return until(marker, budget, mark)


def label(name):
    return em.addrs[meta.labels[name]]


def poke(name, v):
    struct.pack_into("<Q", em.mem, label(name), v & (2 ** 64 - 1))


def px(x, y):
    fb = em.framebuffer()[2]
    return struct.unpack_from("<I", fb, (y * W + x) * 4)[0] & 0xFFFFFF


PINK, CYAN, EDGE, NIGHT, WHITE = 0xFF2BD6, 0x00F0FF, 0x3A2A5A, 0x0A0814, 0xF0F6FF


def tile_xy(slot, cols=6):
    return 32 + (slot % cols) * 144, 96 + (slot // cols) * 128


# ---------------------------------------------------------------------
print("the desktop")
until("catg> ", 3_000_000_000)
# at /: the games folder first, then hello and neon, then the 6 programs inside the kernel
check(press("gui\n", "items\n"), "gui starts and lists the folder")
check("gui: / 9 items" in text(), "9 tiles at /: a folder, two programs, six built in")
check(px(500, H - 40) == PINK, "the taskbar's pink edge")
x, y = tile_xy(0)
check(px(x, y) == PINK, "the first tile is selected (pink border)")
check(all(px(*tile_xy(i)) == EDGE for i in range(1, 9)) and px(*tile_xy(9)) != EDGE,
      "a tile for each of the other eight, and no tenth")
x, y = tile_xy(0)
check(px(x + 40, y + 50) == 0xFFE45E, "the folder tile draws a folder")

print("keys")
check(press("\x1b[C", "gui: sel 1"), "Right selects the next tile")
check("gui: sel 1 hello" in text(), "and it is hello")
check(px(*tile_xy(1)) == PINK and px(*tile_xy(0)) == EDGE, "the pink border moved with it")
mark = len(text())
check(press("\n", "gui: wait"), "Enter runs it")
check("gui: run hello" in text()[mark:] and "Hello from a program loaded off the disk" in E.ANSI.sub("", text()[mark:]),
      "hello really ran, on the console")
check(press("x", "gui: back"), "a key brings the desktop back")
check(px(*tile_xy(1)) == PINK, "with the same tile selected")
check(press("\x1b[D", "gui: sel 0") and press("\n", "items\n"), "Left, Enter: into the folder")
check("gui: /games 13 items" in text(), "/games: the twelve games and a tile to go up")
check(press("\b", "gui: / 9 items"), "Backspace goes up again")

print("the mouse")
nx, ny = tile_xy(2)
mark = len(text())
poke("__T_MX", nx + 60); poke("__T_MY", ny + 50)
check(until("gui: sel 2 neon", 400_000_000, mark), "moving the pointer onto neon selects it")
check(px(nx + 60, ny + 50) == NIGHT and px(nx + 61, ny + 52) == WHITE,
      f"the arrow is drawn at the pointer ({px(nx + 60, ny + 50):06x} {px(nx + 61, ny + 52):06x})")
mark = len(text())
poke("__T_MOLD", 1)
check(until("gui: run neon", 600_000_000, mark), "a click runs it")
poke("__T_MOLD", 0)
steps += 600_000_000                                     # neon draws, then waits for its own key
em.run(steps)
check(px(W // 2, 10) != px(W // 2, H - 60), "neon drew its picture")
check(press("x", "gui: back", 2_000_000_000), "neon's key ends it and the desktop is back")
check("gui: wait" not in text()[mark:], "a graphics program is not asked for a second key")

print("the start menu")
check(press("\t", "gui: menu"), "Tab opens the start menu")
check(px(0, H - 40 - 4 * 30 - 12) == PINK, "drawn above the start button")
check(press("\n", "gui: about"), "Enter on its first item: About")
check(px((W - 600) // 2, (H - 330) // 2) == CYAN, "the about panel, in its cyan frame")
check(press("x", "gui: closed") and px((W - 600) // 2, (H - 330) // 2) != CYAN, "a key closes it")

print("leaving")
check(press("\x1b", "gui: bye"), "Esc leaves the desktop")
check(until("catg> ", 600_000_000, len(text()) - 200), "and the shell is back")
check("left the desktop" in E.ANSI.sub("", text()), "saying so")

print("a text screen")
o2 = io.BytesIO()
e2 = C.Emulator(items, out=o2, inp=E.Keys([(0, b"gui\n")]), timer=5000, disk=DISK, bundle=bundle)
e2.run(2_000_000_000)
check("gui needs a graphics screen" in E.ANSI.sub("", o2.getvalue().decode("latin-1")),
      "no framebuffer: gui says what it needs and the shell goes on")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
