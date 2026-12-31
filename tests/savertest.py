#!/usr/bin/env python3
"""Tests the desktop's screensavers (lib/saver.aa) and the screenshots
(lib/shot.aa).

    python3 tests/savertest.py              (all of it, side by side)
    python3 tests/savertest.py png wake     (only those)

A screenshot is read back from the disk with another PNG decoder (Pillow)
and must be the framebuffer, dot for dot: the shell's text, noise, and rows
made of runs of every length the compressor treats differently.

The savers are run with three small programs that go by the names of the
real ones (garden, landscape, strand): each fills the screen with a colour
of its own, over and over, and prints what it was given.  Minutes are
skipped by moving the clock (__TICKS).
"""
import atexit, io, os, random, shutil, tempfile
import rig
from rig import C, E, Run

C.EMU_MEM = 512 << 20                                   # room for the tasks' memory
W, H = 320, 240
MIN, SHOW, DARK = 6000, 18000, 90000                    # ticks: a minute, and lib/saver.aa's SV_SHOW and SV_DARK
COLOURS = {"garden": 0x103050, "landscape": 0x503010, "strand": 0x305010}
STAND_IN = """  MAIN B
:MAIN
  GBEGIN
:LOOP
  EVENT K 0xFFFF P K 'q' E BYE *
  K 0 K 0 GWIDTH GHEIGHT K %d FILLRECT
  FRAMES F K 1 A FRAMES T  WAIT LOOP B
:BYE
  GEND R
:FRAMES .quad 0
"""
TMP = tempfile.mkdtemp(); PID = os.getpid()
atexit.register(lambda: os.getpid() == PID and shutil.rmtree(TMP))
PROGS = {}
for name, colour in COLOURS.items():
    PROGS[name] = os.path.join(TMP, name + ".aa")
    with open(PROGS[name], "w") as f: f.write(STAND_IN % colour)
KEYS = os.path.join(TMP, "keys.aa")                     # a window that counts the keys it gets
with open(KEYS, "w") as f: f.write("  MAIN B\n:MAIN\n  GETC ! N0 F K 1 A N0 T \"key\" N0 F PUTN CR MAIN B\n:N0 .quad 0\n")
FILES = {"dna/small/one.fa": b">one\nATGAAATAG\n", "dna/small/notes.txt": b"not DNA", "dna/large/two.fa": b">two\nATGCCCTAG\n",
         "dna/large/huge.fa": b">huge\n" + b"ACGT" * 60000}


def shown(p):
    """the framebuffer as Pillow has it"""
    from PIL import Image
    w, h, b = p.em.framebuffer(); return Image.frombytes("RGB", (w, h), bytes(b), "raw", "BGRX")


def saved(p, n=1):
    from PIL import Image
    im = Image.open(io.BytesIO(p.file(f"shots/shot-{n:03}.png"))); im.load(); return im


def paint(p, rows):
    b = bytearray()
    for r in rows: b += b"".join(c.to_bytes(4, "little") for c in r)
    a = p.kernel("__T_FB"); assert p.kernel("__T_PITCH") == W * 4
    p.em.mem[a:a + len(b)] = b


def settle(p, n=8):
    """n ticks more: the cursor and the rest of a picture are on the screen"""
    t = p.kernel("__TICKS") + n; p.wait(lambda: p.kernel("__TICKS") >= t)


def shell(line=""):
    p = Run(rig.READY, PROGS["garden"], line); p.ended(); settle(p); return p


def f12(p, n):
    """F12, and the picture it makes, which must be the screen as it was"""
    p.em.type(b"\x1b[24~"); p.wait(lambda: p.kernel("__SHOT_N") >= n)


def gui(line="gui"):
    p = Run(rig.READY, PROGS["garden"], line); p.wait(lambda: "gui: / " in p.em.said()); p.wait(lambda: p.kernel("__T_PUP") == 1); return p


def count(p, what): return p.em.said().count(what)


def later(p, ticks): p.kernel("__TICKS", p.kernel("__TICKS") + ticks)


def asleep(p, colour=None):
    p.wait(lambda: p.kernel("__SV_ON") == 1)
    p.wait(lambda: px(p) == px(p, W - 1, H - 1) and px(p) in ((colour,) if colour is not None else COLOURS.values())); return px(p)


def px(p, x=W // 2, y=H // 2):
    w, _, b = p.em.framebuffer(); i = (y * w + x) * 4; return int.from_bytes(bytes(b[i:i + 4]), "little") & 0xFFFFFF


def awake(p): p.wait(lambda: p.kernel("__SV_ON") == 0); p.wait(lambda: p.kernel("__T_PUP") == 1)


# ---------------------------------------------------------------------
def t_png():
    p = shell("hosts-nothing"); before = shown(p)
    p.em.type(b"\x1b[24~"); p.wait(lambda: p.kernel("__SHOT_N") == 1)
    r = [(saved(p).tobytes() == before.tobytes() and saved(p).size == (W, H), "F12 at the shell: /shots/shot-001.png is the screen, dot for dot")]
    p.wait(lambda: shown(p).tobytes() == before.tobytes())
    r.append((True, "the edge blinked, and is as it was"))
    q = Run(rig.READY, PROGS["garden"], "shot"); q.ended(); size = len(q.file("shots/shot-002.png"))
    r.append((f"saved /shots/shot-002.png  ({W} x {H}, {size} bytes)" in q.said(), f"shot says what it did, and takes the next free name: {q.said().strip()[:80]!r}"))
    return r


def dots(kind):
    """noise, and every length of run"""
    p, rnd = shell("nothing"), random.Random(39)
    noise = [[rnd.getrandbits(24) for _ in range(W)] for _ in range(H)]
    runs = []
    for y in range(H):                      # row y: a run of y+1 dots, one other dot, then what is left
        a, b, c = (rnd.getrandbits(24) for _ in range(3)); runs.append(([a] * (y + 1) + [b] + [c] * W)[:W])
    junk = [[c | 0x7F000000 for c in row] for row in runs]      # (the byte nobody sees)
    what, rows = (("noise", noise), ("runs of 1 to 240 dots", runs), ("the unused fourth byte set", junk))[kind]
    paint(p, rows); want = shown(p).tobytes(); f12(p, 1)
    return [(saved(p).tobytes() == want, f"{what}: every dot, in {len(p.file('shots/shot-001.png'))} bytes")]


def t_noise(): return dots(0)
def t_runs(): return dots(1)
def t_junk(): return dots(2)


def t_text():
    raw, text = E.boot(E.disk_of(KEYS), [(0, b"shot\n")])
    return [("needs a graphics screen" in E.typed(text, "shot"), "without pixels, shot says so")]


def t_wake():
    """it comes by itself, and what wakes the machine does nothing else"""
    p = gui(); before = shown(p).crop((0, 0, W, H - 40)).tobytes(); r = []
    later(p, 9 * MIN); p.wait(lambda: p.kernel("__TICKS") % 1000 > 990 or p.kernel("__SV_ON"))
    r.append((p.kernel("__SV_ON") == 0, "nine minutes: not yet"))
    later(p, MIN); c = asleep(p)
    r.append((c == COLOURS["garden"] and "gui: saver /garden /dna/small/one.fa saver" in p.em.said(), "ten minutes: garden, with a .fa file of /dna/small"))
    r.append((px(p, 0, 0) == px(p, W - 1, H - 1) == c, "on all of the screen"))
    f12(p, 1); r.append((p.kernel("__SV_ON") == 1 and saved(p).getpixel((W // 2, H // 2)) == (c >> 16, c >> 8 & 255, c & 255), "F12 takes a picture of it and it goes on"))
    later(p, 60); n = count(p, "gui: sel"); p.em.type(b"\x1b"); awake(p)
    r.append((shown(p).crop((0, 0, W, H - 40)).tobytes() == before or "shots" in p.em.said(), "Esc: the desktop again"))
    p.wait(lambda: p.kernel("__TICKS") % 100 > 50)
    r.append((count(p, "gui: bye") == 0 and count(p, "gui: sel") == n, "and the Esc did not leave the desktop"))
    r.append((p.kernel("__TK_CUR") == 0 and all(C.s64(p.em.rd(p.em.lab["TK_TAB"] + 64 * i + 16, 8)) == 0 for i in range(1, 8)), "its task is gone"))
    p.em.type(b"s"); asleep(p); later(p, 60); p.kernel("__T_MX", p.kernel("__T_MX") + 9); awake(p)
    r.append((True, "s starts it by hand, and the mouse ends it"))
    r.append(p.sane()); return r


def t_turns():
    """three minutes each, black after fifteen"""
    p = gui(); p.em.type(b"s"); got = [asleep(p)]
    for _ in range(3):
        later(p, SHOW); p.wait(lambda: px(p) in COLOURS.values() and px(p) != got[-1]); got.append(px(p))
    r = [(got == [COLOURS[n] for n in ("garden", "landscape", "strand", "garden")], "garden, landscape, strand, and garden again")]
    r.append(("huge.fa" not in p.em.said() and "/dna/large/two.fa" in p.em.said(), "a file that is too long is left out"))
    later(p, DARK); p.wait(lambda: p.kernel("__SV_SLOT") == 0 and px(p) == 0)
    n = count(p, "gui: saver /"); later(p, SHOW); p.wait(lambda: p.kernel("__TICKS") % 100 > 60)
    r.append((px(p) == 0 and count(p, "gui: saver /") == n and p.kernel("__SV_ON") == 1, "after fifteen minutes the screen is black, and stays it"))
    later(p, 60); p.em.type(b"x"); awake(p); r.append((px(p, W // 2, H - 40) != 0, "a key brings the desktop back"))
    r.append(p.sane()); return r


def t_window():
    """a program waiting for a key in a window gets none of it, and its text is drawn again"""
    p = gui(); r = []
    for _ in range(12):                      # the selection to `keys`, then Enter
        if p.em.said().rstrip().endswith("keys"): break
        n = count(p, "gui: sel"); p.em.type(rig.RIGHT.encode()); p.wait(lambda: count(p, "gui: sel") > n)
    p.em.type(b"\n"); p.wait(lambda: "gui: run keys" in p.em.said())
    p.em.type(b"a"); p.wait(lambda: "key1" in p.em.said())
    waits = lambda: C.s64(p.em.rd(p.em.lab["TK_TAB"] + 64 + 56, 8)) == 1       # (COM1 has the text before the screen does)
    p.wait(waits); settle(p)
    x, y, w, h = (p.kernel(n) for n in ("__GU_CX", "__GU_CY", "__GU_CC", "__GU_CR"))
    box = (x, y + 0, x + w * 8, y + h * 16 - 16); before = shown(p).crop(box).tobytes()
    later(p, 10 * MIN); asleep(p); later(p, 60); p.em.type(b"b"); awake(p); p.wait(waits); settle(p)
    r = [("key2" not in p.em.said(), "the key that woke the machine did not reach the window"),
         (shown(p).crop(box).tobytes() == before, "the window's text is there again")]
    p.em.type(b"c"); p.wait(lambda: "key2" in p.em.said()); r.append((True, "and the next key does reach it"))
    return r


def t_none():
    """nothing happens when it is off, or the DNA is not there"""
    p = gui(); tab = p.em.lab["__CF_TAB"]
    p.em.wr(tab + 32 * 8 + 16, 8, 0); later(p, 30 * MIN); s = p.kernel("__GU_SEC"); p.wait(lambda: p.kernel("__GU_SEC") > s + 1)
    r = [(p.kernel("__SV_ON") == 0 and "gui: no saver" not in p.em.said(), "saver=0: never")]
    p.em.wr(tab + 32 * 8 + 16, 8, 5); p.em.type(b"s"); p.wait(lambda: p.kernel("__SV_ON") == 1); p.wait(lambda: px(p) == 0)
    r.append((p.kernel("__SV_SLOT") == 0, "saver=5: a black screen and no program")); later(p, 60); p.em.type(b"x"); awake(p)
    p.em.wr(tab + 32 * 8 + 16, 8, 1)
    for n in ("__SV_F0", "__SV_F1"): p.em.wr(p.em.lab[n], 1, ord("x"))
    p.em.type(b"s"); p.wait(lambda: "gui: no saver" in p.em.said())
    r.append((p.kernel("__SV_ON") == 0, "no DNA on the disk: the desktop stays")); return r


def boot():
    rig.READY = rig.ready([*PROGS.values(), KEYS], FILES, video=(W, H))


if __name__ == "__main__":
    rig.main({"png": t_png, "noise": t_noise, "runs": t_runs, "junk": t_junk, "text": t_text, "wake": t_wake, "turns": t_turns, "window": t_window, "none": t_none}, boot)
