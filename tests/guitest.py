#!/usr/bin/env python3
"""Tests the desktop (lib/gui.aa, `gui` at the shell): boots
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


# ---------------------------------------------------------------------
print("the desktop")
until("catg> ", 3_000_000_000)
# at /: the games folder first, then hello and neon, then the 6 programs inside the kernel, then edit and web
check(press("gui\n", "items\n"), "gui starts and lists the folder")
check("gui: / 11 items" in text(), "11 tiles at /: a folder, two programs, six built in, the editor, the browser")
check(px(500, H - 40) == PINK, "the taskbar's pink edge")
x, y = tile_xy(0)
check(px(x, y) == PINK, "the first tile is selected (pink border)")
check(all(px(*tile_xy(i)) == EDGE for i in range(1, 11)) and px(*tile_xy(11)) != EDGE,
      "a tile for each of the other ten, and no twelfth")
x, y = tile_xy(0)
check(px(x + 40, y + 50) == 0xFFE45E, "the folder tile draws a folder")

def keys():
    global steps
    print("keys")
    check(press("\x1b[C", "gui: sel 1"), "Right selects the next tile")
    check("gui: sel 1 hello" in text(), "and it is hello")
    check(px(*tile_xy(1)) == PINK and px(*tile_xy(0)) == EDGE, "the pink border moved with it")
    mark = len(text())
    check(press("\n", "gui: done"), "Enter runs it, in a window")
    check("gui: run hello" in text()[mark:] and "Hello from a program loaded off the disk" in text()[mark:],
          "hello really ran, on the window's console")
    wx, wy, ww, wh, cx, cy = win()
    check(px(wx + 20, wy + 10) == TILEH and px(wx + ww // 2, wy + wh - 1) == EDGE,
          "the window: a title bar, a border (grey now that hello has finished)")
    check(px(10, H - 60) != px(wx + 40, wy + wh - 30), "the desktop still shows around it")
    check(any(px(cx + i, cy + j) != NIGHT for i in range(0, 64) for j in range(0, 16)), "hello's text is in the window")

    print("dragging the window by its title bar")
    mark = len(text())
    move(wx + 200, wy + 12); poke("__T_MOLD", 1); steps += 60_000_000; em.run(steps)
    move(wx + 100, wy + 62); steps += 300_000_000; em.run(steps)
    poke("__T_MOLD", 0); steps += 60_000_000; em.run(steps)
    check("gui: drag" in text()[mark:] and f"gui: moved {wx - 100} {wy + 50}" in text()[mark:],
          "pressing on the title bar and moving drags the window")
    check(px(wx - 100 + 20, wy + 50 + 10) == TILEH, "its title bar is drawn where it went")
    check(any(px(cx - 100 + i, cy + 50 + j) != NIGHT for i in range(0, 64) for j in range(0, 16)), "hello's text went with it")
    check(px(wx + ww - 50, wy + 10) != TILEH, "and the desktop shows where its corner was")
    mark = len(text())
    move(wx + 300, wy + 300); steps += 200_000_000; em.run(steps)
    check("gui: moved" not in text()[mark:], "with the button up, moving the pointer leaves it")
    wx, wy, cx, cy = wx - 100, wy + 50, cx - 100, cy + 50
    check(press("\x1b", "gui: shut"), "Esc closes the window")
    check(px(wx + 20, wy + 10) != TILEH, "and it is gone")
    check(px(*tile_xy(1)) == PINK, "hello's tile still selected")
    check(press("\x1b[D", "gui: sel 0") and press("\n", "items\n"), "Left, Enter: into the folder")
    games = len(os.listdir(os.path.join(E.ROOT, "examples/apps/games")))
    check(f"gui: /games {games + 1} items" in text(), f"/games: its {games} files and a tile to go up")
    check(press("\b", "gui: / 11 items"), "Backspace goes up again")


def mouse():
    global steps
    print("the mouse")
    desk_px = px(10, H - 100)
    nx, ny = tile_xy(2)
    mark = len(text())
    poke("__T_MX", nx + 60); poke("__T_MY", ny + 50)
    check(until("gui: sel 2 neon", 400_000_000, mark), "moving the pointer onto neon selects it")
    check(px(nx + 60, ny + 50) == NIGHT and px(nx + 61, ny + 52) == WHITE,
          f"the arrow is drawn at the pointer ({px(nx + 60, ny + 50):06x} {px(nx + 61, ny + 52):06x})")
    mark = len(text())
    click()
    check(until("gui: run neon", 600_000_000, mark), "a click runs it")
    steps += 600_000_000                                     # neon draws, then waits for its own key
    em.run(steps)
    wx, wy, ww, wh, cx, cy = win()
    check(px(cx + (ww - 16) // 2, cy + 300) != NIGHT, "neon drew its picture inside the window")
    check(px(10, H - 100) == desk_px, "and not on the desktop around it")

    print("the window's buttons")
    mark = len(text())
    bmx = wx + ww - 40 - 38
    move(bmx + 17, wy + 14); click()
    check(until("gui: max", 600_000_000, mark), "maximize, while neon runs")
    wx, wy, ww, wh, cx, cy = win(True)
    check(wx == 0 and px(20, 10) == TILEH and px(W // 2, wh - 1) == PINK, "the window fills the desktop")
    mark = len(text())
    move(ww - 40 - 38 + 17, 14); click()
    check(until("gui: small", 600_000_000, mark), "and smaller again")
    wx, wy, ww, wh, cx, cy = win()
    check(px(20, 10) != TILEH and px(wx + 20, wy + 10) == TILEH, "back in the middle")
    check(press("x", "gui: done", 2_000_000_000), "neon's key ends it; its window stays")
    check("gui: stop" not in text()[mark:], "(it ended by itself)")
    mark = len(text())
    move(wx + ww - 40 + 17, wy + 14); click()
    check(until("gui: shut", 600_000_000, mark), "the close button closes the finished window")


def arguments():
    global steps
    print("arguments, and stopping a program")
    hx, hy = tile_xy(1)
    mark = len(text())
    move(hx + 60, hy + 50); click(2)
    check(until("gui: ask", 600_000_000, mark), "a right click on hello asks for its arguments")
    check(press("one two three\n", "gui: done"), "typed in the window")
    check("gui: run hello one two three" in text()[mark:] and "arguments: [one two three]" in text()[mark:],
          "hello got them")
    wx, wy, ww, wh, cx, cy = win()
    mark = len(text())
    move(*tile_xy(2)); click()                                # neon again, from the desktop beside the window
    check(until("gui: run neon", 600_000_000, mark), "a click on another tile runs that one in the window")
    steps += 400_000_000
    em.run(steps)
    mark = len(text())
    move(wx + ww - 40 + 17, wy + 14); click()
    check(until("gui: shut", 600_000_000, mark), "the close button stops a running program")
    check("gui: stop" in text()[mark:] and "gui: done" not in text()[mark:], "(stopped, not ended)")
    check(px(wx + 20, wy + 10) != TILEH, "and its window is gone")


def menu():
    global steps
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


def textscreen():
    global steps
    print("a text screen")
    o2 = io.BytesIO()
    e2 = C.Emulator(items, out=o2, inp=E.Keys([(0, b"gui\n")]), timer=5000, disk=DISK, bundle=bundle)
    e2.run(2_000_000_000)
    check("gui needs a graphics screen" in E.ANSI.sub("", o2.getvalue().decode("latin-1")),
          "no framebuffer: gui says what it needs and the shell goes on")


PARTS = {f.__name__: f for f in (keys, mouse, arguments, menu, textscreen)}


def part(name):
    """one part on its own copy of the machine -> (what it printed, did all of it pass)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try: PARTS[name]()
        except SystemExit as e: check(False, str(e))
    return said.getvalue(), ok


# each part starts from the desktop as it is now, and they run side by side
for name, (said, good) in E.side_by_side(part, PARTS):
    print(said, end="", flush=True)
    ok = ok and good

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
