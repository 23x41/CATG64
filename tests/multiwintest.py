#!/usr/bin/env python3
"""Tests the desktop with several windows (lib/gui.aa over lib/task.aa):
with the RAM for tasks, every program runs in a window and a task of its
own, so two run at once.  Boots
examples/kernel.aa in the emulator with a 1024x768 framebuffer and a disk
of programs and a folder, then drives it the way a person would -- keys
over COM1, and the mouse by setting the PS/2 driver's own position and
buttons -- and checks what it says on COM1 ("gui: ..." lines), what it
draws, and that what it runs really ran.

    python3 tests/guitest.py
"""
import contextlib, io, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

C.EMU_MEM = 512 << 20                                   # room for the tasks' memory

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
    settle()
    return marker in text()[after:]


def settle():
    """step on a little while the pointer is off the screen: once a tick the
    taskbar's clock is redrawn with it taken off, and a check that reads the
    screen then would find the pointer missing"""
    global steps
    a = em.addrs[meta.labels["__T_PUP"]]
    for _ in range(50):
        if em.mem[a] or not em.mem[em.addrs[meta.labels["__G_FULL"]]]: return
        steps += 2_000
        em.run(steps)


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


TILEH = 0x2A0F45


def win(maxed=False):
    """the window's frame and the console inside it, as lib/gui.aa lays them out"""
    c1, r1 = (W - 16) // 8, (H - 40 - 30 - 2 - 12) // 16
    cc, cr = (c1, r1) if maxed else (min(max(min(c1 - 8, 100), 20), c1), min(max(min(r1 - 6, 30), 6), r1))
    ww, wh = cc * 8 + 16, cr * 16 + 30 + 2 + 12
    wx, wy = (W - ww) // 2, 0 if maxed else (H - 40 - wh) // 2
    return wx, wy, ww, wh, wx + 8, wy + 36


def move(x, y):
    poke("__T_MX", x); poke("__T_MY", y)


def click(button=1):
    """press and let go, the desktop (or the window's buttons) seeing both"""
    global steps
    poke("__T_MOLD", button)
    steps += 60_000_000
    em.run(steps)
    poke("__T_MOLD", 0)
    steps += 20_000_000
    em.run(steps)


def tile_xy(slot, cols=6):
    return 32 + (slot % cols) * 144, 96 + (slot // cols) * 128



def win(n=0):
    """the n-th window opened (each a little further on)"""
    c1, r1 = (W - 16) // 8, (H - 40 - 30 - 2 - 12) // 16
    cc, cr = min(max(min(c1 - 8, 100), 20), c1), min(max(min(r1 - 6, 30), 6), r1)
    ww, wh = cc * 8 + 16, cr * 16 + 30 + 2 + 12
    wx, wy = (W - ww) // 2, (H - 40 - wh) // 2
    wx, wy = min(wx + 32 * n, W - ww), min(wy + 32 * n, H - 40 - wh)
    return wx, wy, ww, wh, wx + 8, wy + 36


def since(mark): return text()[mark:]


until("catg> ", 3_000_000_000)
def several():
    global steps
    print("several windows")
    check(press("gui\n", "items\n"), "gui starts")
    mark = len(text())
    check(press("\x1b[C", "gui: sel 1 hello") and press("\n", "gui: done 1"), "hello opens in a window of its own (task 1) and ends")
    check("gui: open hello in 1" in since(mark) and "Hello from a program loaded off the disk" in since(mark), "it really ran")
    h = win(0)
    check(px(h[0] + 20, h[1] + 10) == TILEH, "its window is there")
    mark = len(text())
    check(press("\x1b[C", "gui: sel 2 neon") and press("\n", "gui: open neon in 2"),
          "with hello's window finished, the keys work the desktop: neon opens in a second window")
    steps += 600_000_000; em.run(steps)
    n = win(1)
    check(px(n[0] + 20, n[1] + 10) == TILEH and px(h[0] + 20, h[1] + 10) == TILEH, "both windows show, neon's in front, a little apart")
    check("gui: done 2" not in since(mark), "neon is waiting for its key")

    print("two programs at once")
    move(W - 20, 60); click()                                  # the desktop: it gets the keys back
    mark = len(text())
    check(press("\x1b[D", "gui: sel 1 hello") and press("\n", "gui: done", 3_000_000_000),
          "a click on the desktop gives it the keys; hello runs again while neon still runs")
    check("gui: open hello in 3" in since(mark) and "gui: done 3" in since(mark) and "gui: done 2" not in since(mark),
          "hello (task 3) ran and ended while neon (task 2) went on waiting")

    print("focus and keys")
    mark = len(text())
    move(n[0] + 300, n[1] + 12); click()
    check(until("gui: focus 2", 600_000_000, mark), "a click on neon's title bar brings it in front")
    check(press("x", "gui: done 2", 2_000_000_000), "the key goes to neon, which ends")
    mark = len(text())
    check(press("\x1b", "gui: shut 2"), "Esc closes the window in front")
    check(press("\x1b", "gui: shut", 1_000_000_000), "Esc again closes the next one")
    check(press("\x1b", "gui: shut", 1_000_000_000), "and the last")
    mark = len(text())
    check(press("\x1b", "gui: bye", 1_000_000_000), "with no windows left, Esc leaves the desktop")


def stopping():
    global steps
    print("closing a program that runs")
    check(press("gui\n", "items\n"), "gui again")
    mark = len(text())
    check(press("\x1b[C\x1b[C", "gui: sel 2 neon") and press("\n", "gui: open neon in 1"), "neon in a window")
    steps += 600_000_000; em.run(steps)
    w = win(0)
    mark = len(text())
    move(w[0] + w[2] - 40 + 17, w[1] + 14); click()
    check(until("gui: shut 1", 1_000_000_000, mark), "its close button stops it and the window goes")
    check("gui: stop" in since(mark), "(it was stopped)")


def editor():
    global steps
    check(press("gui\n", "items\n"), "gui starts")
    w = win(0)
    print("closing the editor")
    mark = len(text())
    check(press("\x1b[C" * 9, "gui: sel 9 edit") and press("\n", "gui: ask"), "the editor asks for a file")
    check(press("t.txt\n", "gui: run edit"), "and starts on it")
    steps += 600_000_000; em.run(steps)
    feed.buf += b"hello there"
    steps += 400_000_000; em.run(steps)
    mark = len(text())
    move(w[0] + w[2] - 40 + 17, w[1] + 14); click()
    check(until("gui: shut 1", 1_000_000_000, mark), "its close button closes the editor, unsaved text and all")
    size = len(out.getvalue())
    steps += 600_000_000; em.run(steps)
    check(len(out.getvalue()) - size < 2000, "and nothing keeps typing into it afterwards")
    check(press("\x1b[D", "gui: sel 8") and press("\x1b[C", "gui: sel 9 edit"), "the desktop has the keys")
    check(press("\x1b", "gui: bye", 1_000_000_000), "and the desktop can be left")


PARTS = {f.__name__: f for f in (several, stopping, editor)}


def part(name):
    """one part on its own copy of the machine -> (what it printed, did all of it pass)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try: PARTS[name]()
        except SystemExit as e: check(False, str(e))
    return said.getvalue(), ok


# each part starts at the shell, and they run side by side
for name, (said, good) in E.side_by_side(part, PARTS):
    print(said, end="", flush=True)
    ok = ok and good

print("all passed" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
