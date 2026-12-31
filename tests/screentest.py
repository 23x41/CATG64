#!/usr/bin/env python3
"""The playground's Screen tab (playground/pg.py's screen session): a program
given a framebuffer, run a slice at a time, its picture handed to the page as
RGBA bytes, with keys and the pointer going back the other way.

What is checked: the frame the page would paint is the emulator's own
framebuffer, pixel for pixel, as `run --png` writes it; a program that asks
for no screen still gets one; the size the program asks for, and the size the
page asks for instead; keys arrive as the bytes COM1 carries, escape
sequences and all; the pointer lands in the mouse driver's own variables; a
halt is reported once and the run stops there; and playground/examples has a
program that draws and takes keys, which is run here for real.

    python3 tests/screentest.py
"""
import io, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pg, CATG64 as C  # noqa: E402

fails = 0


def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""))
    if not ok: fails += 1


def v(r):
    assert r["ok"], r
    return r["v"]


def start(src, **k):
    import json
    return v(json.loads(pg.api("screen_start", src, k.pop("mode", "aa"), k.pop("w", 0), k.pop("h", 0), k.pop("stdin", ""))))


def step(n=2_000_000):
    import json
    return v(json.loads(pg.api("screen_step", n)))


def key(s):
    import json
    return v(json.loads(pg.api("screen_key", s)))


def until(f, n=24, each=500_000):
    """run slices until it is so, or the patience runs out"""
    for _ in range(n):
        if f(): return True
        step(each)
    return f()


def px(frame, w, x, y):
    """the pixel the page would paint, as RGB"""
    i = (y * w + x) * 4
    return frame[i], frame[i + 1], frame[i + 2], frame[i + 3]


# --- a drawn frame is the emulator's own framebuffer, pixel for pixel ---
DRAW = """.video 160 120
  __TERM_INIT C
  GBEGIN
  K 0 K 0 GWIDTH GHEIGHT K 0x102030 FILLRECT
  K 20 K 30 K 40 K 20 K 0xFF8000 FILLRECT
  K 100 K 60 K 10 K 10 K 0x00FF40 FILLRECT
  H
"""
st = start(DRAW)
check("the size comes from the program's .video", (st["w"], st["h"]) == (160, 120), st)
st = step(6_000_000)
frame = pg.screen_frame()
check("the frame is w x h RGBA bytes", len(frame) == 160 * 120 * 4, len(frame))
check("the background is the colour it painted", px(frame, 160, 5, 5) == (0x10, 0x20, 0x30, 255), px(frame, 160, 5, 5))
check("and so is the rectangle in the middle", px(frame, 160, 30, 35) == (0xFF, 0x80, 0x00, 255), px(frame, 160, 30, 35))
check("and the small one at the bottom", px(frame, 160, 105, 65) == (0x00, 0xFF, 0x40, 255), px(frame, 160, 105, 65))
check("the program halted, and the page is told so once", not st["running"] and st["why"] == "halted", st)
before = st["steps"]
check("a halted program takes no more steps", step()["steps"] == before)

# the same program, run the way `python3 CATG64.py run --png` runs it
prog = C.assemble("  __TERM_INIT C\n" + DRAW, "same.aa")
emu = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), timer=pg.TIMER_STEPS, video=(160, 120))
emu.run(6_000_000)
w, h, own = emu.framebuffer()
same = all(struct.unpack_from("<I", own, i * 4)[0] & 0xFFFFFF
           == (frame[i * 4] << 16 | frame[i * 4 + 1] << 8 | frame[i * 4 + 2]) for i in range(w * h))
check("every pixel is the one the emulator has in its framebuffer", same)

# --- the page can ask for a size of its own, and a program that asks for none gets one ---
st = start(DRAW, w=320, h=200)
check("the page's own size is used instead", (st["w"], st["h"]) == (320, 200), st)
st = start('  "no screen asked for" CR H')
check("a program with no .video gets 640 x 480 anyway", (st["w"], st["h"]) == (640, 480), st)
st = step(3_000_000)
check("its printing comes back as text", "no screen asked for" in st["out"], st["out"])

# --- keys: the bytes COM1 carries, escape sequences and all ---
KEYS = """.video 160 120
  __TERM_INIT C
  POLLC !
  GBEGIN
:WAITK
  POLLC D K 0 L N GOT *
  ! WAITK B
:GOT
  D K 'q' E DONE *
  LAST T  WAITK B
:DONE
  ! H
:LAST .quad 0
"""
start(KEYS)
step(3_000_000)
key("A")
step(1_500_000)
at = pg._screen["labels"]["LAST"]
check("a letter reaches the program", pg._screen["emu"].rd(at, 8) == ord("A"), pg._screen["emu"].rd(at, 8))
# an arrow is ESC [ C, three bytes.  POLLC asks the console first, which takes it for one key and drops it, and then
# the line itself, which gives the bytes: which of the two comes to it first is a matter of the moment
got = set()
for i in range(12):
    key("A"); step(60_000); step(37 * i + 1); key("\x1b[C"); step(60_000); got.add((chr(pg._screen["emu"].rd(at, 8)), pg._screen["keys"].buf))
check("an arrow key arrives as ESC [ C or as one key, and nothing of it stays behind", got == {("A", b""), ("C", b"")}, got)
st = key("qqq")
check("the page is told how many keys are still waiting", st["keys"] == 3, st)
st = step(400_000)
check("and q stops this one", not st["running"] and st["why"] == "halted", st)

# --- the pointer, where tests/guitest.py puts it too ---
start(DRAW)
step(2_000_000)
import json
v(json.loads(pg.api("screen_mouse", 77, 44, True)))
emu, lab = pg._screen["emu"], pg._screen["labels"]
check("the pointer is where the page has it",
      (emu.rd(lab["__T_MX"], 8), emu.rd(lab["__T_MY"], 8)) == (77, 44),
      (emu.rd(lab["__T_MX"], 8), emu.rd(lab["__T_MY"], 8)))
check("a press is seen as the mouse driver's own button", emu.rd(lab["__T_MOLD"], 8) == 1)
v(json.loads(pg.api("screen_mouse", 1000, 1000, False)))
check("the pointer is kept on the screen", emu.rd(lab["__T_MX"], 8) == 159 and emu.rd(lab["__T_MY"], 8) == 119,
      (emu.rd(lab["__T_MX"], 8), emu.rd(lab["__T_MY"], 8)))
check("and letting go is seen too", emu.rd(lab["__T_MOLD"], 8) == 0)

# --- stopping gives the megabytes back, and then there is nothing to run ---
check("stopping says it stopped something", json.loads(pg.api("screen_stop"))["v"]["stopped"])
r = json.loads(pg.api("screen_step"))
check("and running then says there is no program", not r["ok"] and "start one first" in r["error"], r)
check("and the frame of no program is no bytes", pg.screen_frame() == b"")

# --- the example on the page draws, and its keys move what it drew ---
EX = os.path.join(ROOT, "playground", "examples", "9-pixels.aa")
start(open(EX).read())
step(8_000_000)
emu, lab = pg._screen["emu"], pg._screen["labels"]
frame = pg.screen_frame()
check("the Pixels example draws its codon", px(frame, 320, 150, 110)[:3] == (0xFF, 0x2B, 0xD6), px(frame, 320, 150, 110))
x0 = emu.rd(lab["PX"], 8)
key("d")
check("and a key moves it", until(lambda: emu.rd(lab["PX"], 8) == x0 + 8),
      (x0, emu.rd(lab["PX"], 8), "EV", emu.rd(lab["EV"], 8)))
key("w")
check("W moves it up", until(lambda: emu.rd(lab["PY"], 8) == 94), emu.rd(lab["PY"], 8))
key("q")                                           # GEND gives the console its screen back first,
check("and Q ends it", until(lambda: pg._screen["why"] is not None, 40),   # which is a thousand glyphs
      pg._screen["why"])

print(("FAILED" if fails else "all passed") + f" ({fails} failures)" if fails else "all passed")
sys.exit(1 if fails else 0)
