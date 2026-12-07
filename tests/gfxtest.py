#!/usr/bin/env python3
"""Tests the graphics calls (lib/gfx.aa): boots examples/kernel.aa in the
emulator with a 1024x768 framebuffer, runs tests/gfxprog.aa from a disk,
and checks the pixels it drew against what is worked out here: clipping at
all four edges, lines by a Bresenham written here, a BLIT cut at both sides,
text against the font file's own bitmaps, then that the shell gives the
screen back to the console when the program ends.  Also: with no
framebuffer the size is 0 x 0, and examples/apps/neon.aa says so.

    python3 tests/gfxtest.py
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
DISK = E.disk_of("tests/gfxprog.aa", "examples/apps/neon.aa")
items, _, _ = C.load_program(E.KERNEL)
bundle = C.build_bundle(C.load_program.meta.builtins)


def machine(keys, video):
    out = io.BytesIO()
    em = C.Emulator(items, out=out, inp=keys, timer=5000, disk=DISK, bundle=bundle, video=video)
    return em, out


def said(out):
    return E.ANSI.sub("", out.getvalue().decode("latin-1").replace("\r", ""))


# ---------------------------------------------------------------------
print("drawing")
keys = E.Keys([(0, b"gfxprog\n"), (10 ** 15, b"x")])      # the key waits until it is let go
em, out = machine(keys, (W, H))
limit = 0
while "drawn" not in said(out) and limit < 3_000_000_000:
    limit += 50_000_000
    why = em.run(limit)
    if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}\n{said(out)[-2000:]}")
text = said(out)
check("drawn" in text, "gfxprog ran to its last drawing")
fb = bytes(em.framebuffer()[2])


def px(x, y):
    return struct.unpack_from("<I", fb, (y * W + x) * 4)[0] & 0xFFFFFF


def all_are(points, rgb):
    return all(px(x, y) == rgb for x, y in points)


check("size 1024 768" in text, "GWIDTH GHEIGHT: 1024 768")
check(all_are([(x, y) for x in range(20) for y in range(10)], 0xFF0000)
      and px(20, 0) != 0xFF0000 and px(0, 10) != 0xFF0000, "FILLRECT clipped at the top left: 20 x 10 and no more")
check(all_are([(x, y) for x in range(1020, 1024) for y in range(760, 768)], 0x00FF00)
      and px(1019, 765) != 0x00FF00, "FILLRECT clipped at the bottom right: 4 x 8")
check(px(50, 50) != 0xFFFFFF, "FILLRECT with no width draws nothing")
check(px(5, 600) == 0x123456, "PSET")
check("pget 1193046 0 0" in text, "PGET reads it back (0x123456), and 0 off the screen")
check(px(0, 5) != 0xFFFFFF and px(5, 767) != 0xFFFFFF, "PSET off the screen draws nothing (and nothing wraps)")


def bresenham(x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err, pts = dx + dy, []
    while True:
        pts.append((x0, y0))
        if (x0, y0) == (x1, y1): return pts
        e2 = 2 * err
        if e2 >= dy: err += dy; x0 += sx
        if e2 <= dx: err += dx; y0 += sy


def line_ok(x0, y0, x1, y1, rgb):
    pts = [(x, y) for x, y in bresenham(x0, y0, x1, y1) if 0 <= x < W and 0 <= y < H]
    box = [(x, y) for x in range(max(min(x0, x1), 0), max(x0, x1) + 1) for y in range(min(y0, y1), max(y0, y1) + 1)]
    return all_are(pts, rgb) and sum(px(x, y) == rgb for x, y in box) == len(pts), len(pts)


for args, what in [((100, 200, 117, 207, 0xFFFF00), "a shallow line"),
                   ((300, 230, 290, 200, 0x00FFFF), "a steep line drawn backwards"),
                   ((400, 200, 400, 200, 0xFF00FF), "a line of one point"),
                   ((-5, 250, 5, 260, 0xABCDEF), "a line that starts off the screen")]:
    good, n = line_ok(*args)
    check(good, f"DRAWLINE, {what}: the {n} pixels Bresenham gives, and no others")

sprite = [i * 0x111111 for i in range(12)]
check(all(px(600 + i % 4, 300 + i // 4) == sprite[i] for i in range(12)), "BLIT a 4x3 sprite")
check(all(px(1022 + i % 4, 300 + i // 4) == sprite[i] for i in range(12) if i % 4 < 2),
      "BLIT cut off on the right: the two columns that fit")
check(all(px(i % 4 - 1, 400 + i // 4) == sprite[i] for i in range(12) if i % 4 > 0),
      "BLIT cut off on the left: the three columns that fit, from the sprite's second")

font = open(os.path.join(E.ROOT, "lib", "font.bin"), "rb").read()


def glyph(cp):
    g = struct.unpack_from("<H", font, 12 + 2 * cp)[0]
    return font[29196 + 16 * g: 29196 + 16 * g + 16]


def text_ok(s, x, y, fg, bg):
    for k, ch in enumerate(s):
        rows = glyph(ord(ch))
        for r in range(16):
            for c in range(8):
                want = fg if rows[r] >> (7 - c) & 1 else bg
                if px(x + 8 * k + c, y + r) != want: return False
    return True


check(text_ok("Ag", 700, 500, 0xFFFFFF, 0x0000FF), "GTEXT see-through: the font's own A and g, over the blue")
check(text_ok("█x", 800, 500, 0xFF00FF, 0x101010), "GTEXT with a background, UTF-8 block then x")
check("mouse 0 512 384" in text, "GMOUSE: no buttons, the pointer in the middle of the screen")

# ---------------------------------------------------------------------
print("back to the console")
keys.due = em.steps                                      # now press the key
why = em.run(em.steps + 2_000_000_000)
check(why == "input exhausted", f"it ran until the shell wanted more keys ({why})")
fb = bytes(em.framebuffer()[2])
after = said(out)
check(after.count("catg> ") >= 2, "the program ended and the shell came back")
check(px(10, 5) != 0xFF0000 and px(601, 300) != sprite[1] and px(5, 600) != 0x123456,
      "the console's text was drawn again over the pixels")
check(not all_are([(x, y) for x in range(1020, 1024) for y in range(760, 768)], 0x00FF00),
      "even in the corner")

# ---------------------------------------------------------------------
print("a text screen")
em, out = machine(E.Keys([(0, b"gfxprog\nneon\n")]), None)
em.run(2_000_000_000)
text = said(out)
check("size 0 0" in text and "no framebuffer" in text, "no framebuffer: the screen is 0 x 0")
check("this screen is text only" in text, "neon says it needs a graphics screen")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
