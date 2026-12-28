#!/usr/bin/env python3
"""Tests the picture viewer: examples/apps/view.aa.

    python3 tests/viewtest.py                 (all of it, side by side)
    python3 tests/viewtest.py fit zoom         (only those)

The pictures the viewer draws are worked out again here, dot for dot, from
the same screen-to-picture sum the program uses, and compared with the
framebuffer -- fitted, one to one, zoomed in and moved about. The folder it
lists is compared with the same sort, and a JPEG out of tests/data checks
that the three kinds lib/img.aa reads all arrive.
"""
import os, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig  # noqa: E402
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

VIEW = os.path.join(APPS, "view.aa")
W, H = 320, 240
TS = max(1, W // 960)
AH = H - 40 * TS
BG = 0x07050E
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def png(w, h, pixels):
    """a PNG of w x h, pixels(x, y) = (r, g, b) -- written here so the test needs no library"""
    raw = b"".join(b"\0" + b"".join(bytes(pixels(x, y)) for x in range(w)) for y in range(h))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def dot(x, y): return (x * 31 % 256, y * 51 % 256, (x + y) * 17 % 256)
def dot2(x, y): return (255 - x * 9 % 256, x * y % 256, 60)


AW, AH_ = 37, 23
BW, BH_ = 5, 4
PIC_A = png(AW, AH_, dot)
PIC_B = png(BW, BH_, dot2)
JPEG = open(os.path.join(DATA, "jpeg-3scans.jpg"), "rb").read()


def jpeg_size(b):
    """the width and height out of a JPEG's frame header"""
    i = 2
    while i < len(b) - 9:
        if b[i] != 0xFF: i += 1; continue
        m = b[i + 1]
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7: i += 2; continue
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


JW, JH = jpeg_size(JPEG)
PIC_C = png(11, 29, dot2)
DISK = {"pics/apple.png": PIC_A, "pics/zebra.png": PIC_B, "pics/Mango.PNG": PIC_C,
        "pics/notes.txt": b"not a picture\n", "pics/scan.jpg": JPEG,
        "one.png": PIC_B}
PICS = ["apple.png", "Mango.PNG", "scan.jpg", "zebra.png"]      # by name, capitals and small alike


def rgb(x, y, pix, w, h):
    r, g, b = pix(x, y)
    return r << 16 | g << 8 | b


def drawn(p, pix, pw, ph):
    """the screen the viewer should be showing now"""
    zoom, ox, oy = p.var("ZOOM"), p.var("OX"), p.var("OY")
    out = []
    for y in range(AH):
        dy = y - oy
        sy = (dy << 8) // zoom if dy >= 0 else -1
        row = []
        for x in range(W):
            dx = x - ox
            sx = (dx << 8) // zoom if dx >= 0 else -1
            row.append(BG if not (0 <= sx < pw and 0 <= sy < ph) else rgb(sx, sy, pix, pw, ph))
        out.append(row)
    return out


def same(p, pix, pw, ph, skip_top=0):
    want, got, bad = drawn(p, pix, pw, ph), p.picture(), 0
    for y in range(skip_top, AH):
        for x in range(W):
            if got[y][x] != want[y][x]: bad += 1
    return bad


# ---------------------------------------------------------------------
def run(line="view /pics", blind=True):
    p = Run(rig.READY, VIEW, line)
    if blind: p.blind()
    p.frames(2)
    return p


def quit(p):
    p.em.type(b"\x1b\x1b")
    p.ended()


def names(p):
    return [bytes(p.em.mem[0x49A000 + i * 64:0x49A000 + i * 64 + 64]).split(b"\0")[0].decode("latin-1")
            for i in range(p.var("NPIC"))]


def note(p): return p.bytes("NOTE", 255).split(b"\0")[0].decode("latin-1")


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_list():
    """which files in the folder are pictures, and in what order"""
    p = run()
    r = [(names(p) == PICS, f"the four pictures, by name: {names(p)}"),
         (p.var("CUR") == 0 and p.var("GOOD") == 1, "the first one is open"),
         (p.kernel("__IMG_W") == AW and p.kernel("__IMG_H") == AH_,
          f"and it is {p.kernel('__IMG_W')} x {p.kernel('__IMG_H')} (want {AW} x {AH_})")]
    quit(p)
    q = run("view /pics/zebra.png")
    r.append((q.var("CUR") == PICS.index("zebra.png") and q.kernel("__IMG_W") == BW,
              f"a picture named on the command line is the one shown ({q.var('CUR')})"))
    r.append((names(q) == PICS, "and the others beside it are still listed"))
    quit(q)
    s = run("view /nosuch")
    r.append(("no such folder" in note(s), f"a folder that is not there: {note(s)}"))
    quit(s)
    u = run("view /pics/notes.txt")
    r.append(("not a picture this reads" in note(u),
              f"a file that is no picture at all: {note(u)}"))
    return r + [p.sane(), q.sane(), s.sane(), u.sane()]


def t_fit():
    """the whole picture on the screen, dot for dot"""
    p = run(blind=False)
    want = min((W << 8) // AW, (AH << 8) // AH_)
    r = [(p.var("ZOOM") == want, f"fitted at {p.var('ZOOM')}/256 (want {want})")]
    pw = AW * p.var("ZOOM") >> 8
    r.append((p.var("OX") == (W - pw) >> 1, f"and centred ({p.var('OX')}, {p.var('OY')})"))
    p.key("I")                       # the box over the top of it, out of the way
    p.frames(2)
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"{W}x{AH} dots against the same sum in Python ({bad} wrong)"))
    p.key("N")
    p.frames(2)
    bad = same(p, dot, AW, AH_)
    r.append((bad > 0, "the next picture is a different one"))
    return r + [p.sane()]


def t_zoom():
    """one to one, in, out, and fit again"""
    p = run(blind=False)
    p.key("I")
    p.key("1")
    p.frames(2)
    r = [(p.var("ZOOM") == 256, "1 is one dot to one dot")]
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"and the picture is drawn plainly ({bad} dots wrong)"))
    p.key("+")
    r.append((p.var("ZOOM") == 320, f"+ is a quarter nearer ({p.var('ZOOM')})"))
    p.frames(2)
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"zoomed in, dot for dot ({bad} wrong)"))
    for _ in range(6): p.key("-", 0)
    p.frames(2)
    r.append((p.var("ZOOM") >= 16, f"- stops before nothing is left ({p.var('ZOOM')})"))
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"shrunk, dot for dot ({bad} wrong)"))
    for _ in range(40): p.key("+", 0)
    p.frames(2)
    r.append((p.var("ZOOM") <= 65536, f"and + stops before it overflows ({p.var('ZOOM')})"))
    p.key("F")
    p.frames(2)
    r.append((p.var("ZOOM") == min((W << 8) // AW, (AH << 8) // AH_), "F fits it again"))
    return r + [p.sane()]


def t_pan():
    """the arrows move about in a picture bigger than the screen"""
    p = run(blind=False)
    p.key("I")
    for _ in range(10): p.key("+", 0)
    p.frames(2)
    ox, oy = p.var("OX"), p.var("OY")
    step = max(8, W // 8)
    p.key(LEFT)
    r = [(p.var("OX") == ox + step, f"a left moves the picture right by {step} ({p.var('OX') - ox})")]
    p.key(UP)
    r.append((p.var("OY") == oy + step, "and an up moves it down"))
    p.frames(2)
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"the moved picture, dot for dot ({bad} wrong)"))
    p.key(RIGHT); p.key(RIGHT); p.key(DOWN); p.key(DOWN)
    p.frames(2)
    r.append((p.var("OX") == ox - step and p.var("OY") == oy - step, "and back the other way"))
    bad = same(p, dot, AW, AH_)
    r.append((bad == 0, f"still dot for dot ({bad} wrong)"))
    p.key("F")
    r.append((p.var("OX") == (W - (AW * p.var("ZOOM") >> 8)) >> 1, "F centres it again"))
    return r + [p.sane()]


def t_next():
    """N, P, space and the mouse walk the folder, round and round"""
    p = run()
    r = []
    for i in range(1, 6):
        p.key("N")
        r.append((p.var("CUR") == i % len(PICS), f"N {i} times: {PICS[p.var('CUR')]}"))
    p.key("P"); p.key("P")
    r.append((p.var("CUR") == (1 - 2) % len(PICS), f"and two Ps go back round the other way ({p.var('CUR')})"))
    was = p.var("CUR")
    p.key(" ")
    r.append((p.var("CUR") == (was + 1) % len(PICS), "space is the next one too"))
    was = p.var("CUR")
    p.click(W - 10, AH // 2)
    r.append((p.var("CUR") == (was + 1) % len(PICS), "a click on the right half: the next one"))
    was = p.var("CUR")
    p.click(10, AH // 2)
    r.append((p.var("CUR") == (was - 1) % len(PICS), "a click on the left half: the one before"))
    r.append((p.var("GOOD") == 1, "and whichever it lands on is readable"))
    return r + [p.sane()]


def t_kinds():
    """PNG and JPEG both arrive through lib/img.aa"""
    p = run("view /pics/scan.jpg")
    r = [(p.var("GOOD") == 1, f"the JPEG was read: {note(p)}"),
         (p.kernel("__IMG_W") == JW and p.kernel("__IMG_H") == JH,
          f"{p.kernel('__IMG_W')} x {p.kernel('__IMG_H')} (want {JW} x {JH})"),
         (p.kernel("__IMG_KIND") == 3, f"and it says JPEG (kind {p.kernel('__IMG_KIND')})")]
    p.key("N")
    r.append((p.kernel("__IMG_KIND") == 1 and p.var("GOOD") == 1,
              f"the PNG after it says PNG (kind {p.kernel('__IMG_KIND')})"))
    quit(p)
    q = run("view /one.png")
    r.append((q.var("NPIC") == 1 and q.var("GOOD") == 1,
              "a picture in the root folder, with nothing beside it"))
    return r + [p.sane(), q.sane()]


def t_show():
    """the slide show, and anything stopping it"""
    p = run()
    p.key("S")
    r = [(p.var("SHOW") == 1, "S starts it"), (p.var("NEXTAT") > 0, "with three seconds on its clock")]
    was = p.var("CUR")
    p.kernel("__TICKS", p.var("NEXTAT") + 1)
    p.frames(1)
    r.append((p.var("CUR") != was, f"and it moves on by itself ({was} -> {p.var('CUR')})"))
    was = p.var("CUR")
    p.kernel("__TICKS", p.var("NEXTAT") + 1)
    p.frames(1)
    r.append((p.var("CUR") != was, "and again"))
    p.key("x")
    r.append((p.var("SHOW") == 0 and "stopped" in note(p), f"any key stops it: {note(p)}"))
    at = p.var("CUR")
    p.kernel("__TICKS", p.kernel("__TICKS") + 1000)
    p.frames(3)
    r.append((p.var("CUR") == at, "and then the clock moves nothing"))
    return r + [p.sane()]


def t_info():
    """the box that says what the picture is"""
    p = run(blind=False)
    r = [(p.var("INFO") == 1, "it is on to begin with")]
    pic = p.picture()
    ink = sum(1 for y in range(0, 44 * TS) for x in range(W) if pic[y][x] == 0x0C0820)
    r.append((ink > 100, f"a dark strip across the top ({ink} dots)"))
    p.key("I")
    p.frames(2)
    pic = p.picture()
    ink = sum(1 for y in range(0, 44 * TS) for x in range(W) if pic[y][x] == 0x0C0820)
    r.append((p.var("INFO") == 0 and ink == 0, f"I takes it away ({ink} dots left)"))
    p.key("I")
    p.frames(2)
    r.append((p.var("INFO") == 1, "and I brings it back"))
    return r + [p.sane()]


def t_steady():
    """drawing frame after frame leaves nothing behind on the data stack"""
    p = run(blind=False)
    p.frames(2); before = p.em.rbx
    p.frames(20); after = p.em.rbx
    r = [(abs(after - before) <= 64, f"the stack is where it was after 20 pictures ({before - after} bytes)")]
    p.key("1")
    for _ in range(4): p.key("+", 0)
    p.frames(2); before = p.em.rbx
    p.frames(10); after = p.em.rbx
    r.append((abs(after - before) <= 64, f"and zoomed in ({before - after} bytes)"))
    return r + [p.sane()]


def t_asm(): return rig.builds(rig.READY, "view")


def boot():
    rig.READY = rig.ready([VIEW], DISK, video=(W, H), sources=("view.aa", "ui.inc"))


if __name__ == "__main__":
    rig.main({"list": t_list, "fit": t_fit, "zoom": t_zoom, "pan": t_pan, "next": t_next,
              "kinds": t_kinds, "show": t_show, "info": t_info, "steady": t_steady,
              "asm": t_asm}, boot)
