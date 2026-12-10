#!/usr/bin/env python3
"""Checks lib/img.aa, the PNG and GIF decoders:

    python3 tests/imgtest.py

The pictures are made here, by an encoder written in this file, from
pixels picked at random: PNG in every colour type and bit depth, with
each of the five row filters, Adam7 interlacing, tRNS transparency, the
zlib data split across many IDAT chunks, and stored, fixed and dynamic
deflate blocks; GIF with global and local palettes, a transparent colour,
interlacing, a picture smaller than its canvas, and LZW streams long
enough to fill the code table and clear it.  Each one is decoded on the
emulator and every pixel compared with the colours it was made from.
Then broken files: cut short, not pictures, too big.  (If Pillow is
installed, it decodes the same files too, to check the encoder here.)
"""
import io, os, random, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


SRC, NADDR, OUT, MAX = 0x5000000, 0x4FFFF00, 0x5800000, 0x2000000
prog = C.assemble(f"""MAIN B
:MAIN
  K {SRC} K {NADDR} F K {OUT} K {NADDR + 8} F __IMG_DECODE C K {NADDR + 16} T
  __IMG_W F K {NADDR + 24} T __IMG_H F K {NADDR + 32} T
  K {SRC} K {NADDR} F __IMG_INFO C ! __IMG_NEED C K {NADDR + 40} T H
""", "<imgtest>")


def decode(data, mx=MAX):
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    em.mem[SRC:SRC + len(data)] = data
    struct.pack_into("<qq", em.mem, NADDR, len(data), mx)
    why = em.run(4_000_000_000)
    if why != "halted": return None, why
    okv, w, h, need = struct.unpack_from("<qqqq", em.mem, NADDR + 16)
    if not okv: return None, "0"
    px = struct.unpack_from(f"<{w * h}I", em.mem, OUT)
    return (w, h, list(px), need), why


# ---------------------------------------------------------------------
# PNG, written here
# ---------------------------------------------------------------------
A7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
CH = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))


def paeth(a, b, c):
    p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def filt(row, prev, fb, ft):
    out = bytearray()
    for i, x in enumerate(row):
        a = row[i - fb] if i >= fb else 0; b = prev[i] if prev else 0; c = prev[i - fb] if prev and i >= fb else 0
        out.append((x - [0, a, b, (a + b) >> 1, paeth(a, b, c)][ft]) & 255)
    return out


def pack_row(samples, depth):
    if depth == 8: return bytes(samples)
    if depth == 16: return b"".join(struct.pack(">H", s) for s in samples)
    out, acc, n = bytearray(), 0, 0
    for s in samples:
        acc = (acc << depth) | s; n += depth
        if n == 8: out.append(acc); acc = n = 0
    if n: out.append(acc << (8 - n))
    return bytes(out)


def make_png(w, h, ct, depth, px, plte=None, trns=None, interlace=0, level=6, strategy=None, idat=8192, filters=None):
    """px[y][x] = tuple of samples at `depth`"""
    ch = CH[ct]; fb = max(1, ch * depth // 8)
    raw = bytearray()
    passes = A7 if interlace else [(0, 0, 1, 1)]
    k = 0
    for x0, y0, dx, dy in passes:
        prev = None
        for y in range(y0, h, dy):
            xs = list(range(x0, w, dx))
            if not xs: break
            row = pack_row([s for x in xs for s in px[y][x]], depth)
            ft = filters[k % len(filters)] if filters else k % 5; k += 1
            raw.append(ft); raw += filt(row, prev, fb, ft); prev = row
    co = zlib.compressobj(level, zlib.DEFLATED, 15, 9, strategy if strategy is not None else zlib.Z_DEFAULT_STRATEGY)
    z = co.compress(bytes(raw)) + co.flush()
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ct, 0, 0, interlace))
    if plte: out += chunk(b"PLTE", b"".join(bytes(c) for c in plte))
    if trns is not None: out += chunk(b"tRNS", trns)
    out += chunk(b"tEXt", b"Comment\0made by imgtest")
    for i in range(0, len(z), idat): out += chunk(b"IDAT", z[i:i + idat])
    return out + chunk(b"IEND", b"")


def want_png(ct, depth, px, plte=None, trns=None):
    def s8(v): return v >> 8 if depth == 16 else v
    def grey(v): return v >> 8 if depth == 16 else (v if depth == 8 else v * 255 // ((1 << depth) - 1))
    tr = struct.unpack(">HHH", trns) if trns and ct == 2 else (struct.unpack(">H", trns) if trns and ct == 0 else None)
    out = []
    for row in px:
        for p in row:
            if ct == 0:
                g = grey(p[0]); a = 0 if tr and p[0] == tr[0] else 255
                out.append(a << 24 | g << 16 | g << 8 | g)
            elif ct == 2:
                a = 0 if tr and tuple(p) == tr else 255
                out.append(a << 24 | s8(p[0]) << 16 | s8(p[1]) << 8 | s8(p[2]))
            elif ct == 3:
                r, g, b = plte[p[0]] if p[0] < len(plte) else (0, 0, 0)
                a = trns[p[0]] if trns and p[0] < len(trns) else 255
                out.append(a << 24 | r << 16 | g << 8 | b)
            elif ct == 4:
                g = s8(p[0]); out.append(s8(p[1]) << 24 | g << 16 | g << 8 | g)
            else:
                out.append(s8(p[3]) << 24 | s8(p[0]) << 16 | s8(p[1]) << 8 | s8(p[2]))
    return out


def pil_check(data, want, w, h):
    if not Image: return True
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    got = [a << 24 | r << 16 | g << 8 | b for r, g, b, a in (im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())]
    return got == want and im.size == (w, h)


def check(name, data, want, w, h, pil=True):
    if pil and not pil_check(data, want, w, h):
        ok(False, f"{name}: the encoder here disagrees with Pillow"); return
    got, why = decode(data)
    if got is None:
        ok(False, f"{name}: not decoded ({why})"); return
    gw, gh, px, _ = got
    diff = next((i for i in range(len(want)) if i >= len(px) or px[i] != want[i]), None) if (gw, gh) == (w, h) else 0
    ok(diff is None, f"{name}" + ("" if diff is None else
       f": {gw}x{gh}, pixel {diff} is {px[diff]:08x} not {want[diff]:08x}" if (gw, gh) == (w, h) else f": size {gw}x{gh}"))


rnd = random.Random(64)


def rand_px(w, h, ch, depth, smooth=False):
    m = (1 << depth) - 1
    if smooth:   # something that compresses, like a real picture
        return [[tuple(((x * (c + 1) * 7 + y * 5 + (x * y) // 9) * (m // 255 or 1)) % (m + 1) for c in range(ch))
                 for x in range(w)] for y in range(h)]
    return [[tuple(rnd.randint(0, m) for _ in range(ch)) for _ in range(w)] for _ in range(h)]


print("PNG")
for ct, depths in [(0, [1, 2, 4, 8, 16]), (2, [8, 16]), (3, [1, 2, 4, 8]), (4, [8, 16]), (6, [8, 16])]:
    for depth in depths:
        for il in (0, 1):
            w, h = rnd.choice([(1, 1), (3, 5), (17, 9), (33, 21)])
            plte = None
            if ct == 3:
                plte = [(rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)) for _ in range(1 << depth)]
            px = rand_px(w, h, CH[ct], depth)
            data = make_png(w, h, ct, depth, px, plte, interlace=il, idat=rnd.choice([7, 64, 8192]))
            check(f"type {ct}, {depth}-bit, {w}x{h}" + (", Adam7" if il else ""), data,
                  want_png(ct, depth, px, plte), w, h, pil=not (ct == 0 and depth == 16))

w, h = 40, 30
px = rand_px(w, h, 1, 4)
plte = [(i * 17, 255 - i * 17, (i * 91) & 255) for i in range(16)]
trns = bytes([0, 128, 255, 7])
check("palette with tRNS alphas", make_png(w, h, 3, 4, px, plte, trns), want_png(3, 4, px, plte, trns), w, h)
px = rand_px(w, h, 1, 2); px[3][4] = (2,)
trns = struct.pack(">H", 2)
check("grey with a tRNS colour", make_png(w, h, 0, 2, px, trns=trns), want_png(0, 2, px, trns=trns), w, h, pil=False)
px = rand_px(w, h, 3, 8); px[0][0] = (10, 20, 30); px[5][5] = (10, 20, 30)
trns = struct.pack(">HHH", 10, 20, 30)
check("RGB with a tRNS colour", make_png(w, h, 2, 8, px, trns=trns), want_png(2, 8, px, trns=trns), w, h)
px = rand_px(w, h, 3, 8)
for ft in range(5):
    check(f"every row filtered {['None', 'Sub', 'Up', 'Average', 'Paeth'][ft]}",
          make_png(w, h, 2, 8, px, filters=[ft]), want_png(2, 8, px), w, h)
px = rand_px(120, 80, 4, 8, smooth=True)
want = want_png(6, 8, px)
check("stored blocks (level 0)", make_png(120, 80, 6, 8, px, level=0), want, 120, 80)
check("fixed Huffman codes", make_png(120, 80, 6, 8, px, strategy=zlib.Z_FIXED), want, 120, 80)
check("dynamic codes, long matches (level 9)", make_png(120, 80, 6, 8, px, level=9), want, 120, 80)
check("run-length matches", make_png(120, 80, 6, 8, px, strategy=zlib.Z_RLE), want, 120, 80)
px = rand_px(160, 120, 3, 8, smooth=True)
check("160x120 RGB, Adam7", make_png(160, 120, 2, 8, px, interlace=1), want_png(2, 8, px), 160, 120)

# ---------------------------------------------------------------------
# GIF, written here
# ---------------------------------------------------------------------
def lzw(data, mcs):
    clear, eoi = 1 << mcs, (1 << mcs) + 1
    out, acc, n = bytearray(), 0, 0

    def put(code, size):
        nonlocal acc, n
        acc |= code << n; n += size
        while n >= 8: out.append(acc & 255); acc >>= 8; n -= 8

    def reset(): return {bytes([i]): i for i in range(clear)}, clear + 2, mcs + 1
    d, nxt, csz = reset()
    put(clear, csz)
    wd = b""
    for c in data:
        wc = wd + bytes([c])
        if wc in d: wd = wc; continue
        put(d[wd], csz)
        if nxt < 4096:
            d[wc] = nxt; nxt += 1
            if nxt > (1 << csz) and csz < 12: csz += 1
        else:
            put(clear, csz); d, nxt, csz = reset()
        wd = bytes([c])
    if wd: put(d[wd], csz)
    put(eoi, csz)
    if n: out.append(acc & 255)
    return bytes(out)


def subblocks(b): return b"".join(bytes([len(b[i:i + 255])]) + b[i:i + 255] for i in range(0, len(b), 255)) + b"\0"


def palbits(n): return max(1, (n - 1).bit_length())


def make_gif(sw, sh, idx, iw, ih, ix=0, iy=0, gpal=None, lpal=None, trans=None, interlace=False, mcs=None):
    out = b"GIF89a" + struct.pack("<HH", sw, sh)
    if gpal:
        b = palbits(len(gpal)); gp = gpal + [(0, 0, 0)] * ((1 << b) - len(gpal))
        out += bytes([0x80 | 0x70 | (b - 1), 0, 0]) + b"".join(bytes(c) for c in gp)
    else:
        out += bytes([0, 0, 0])
    out += b"\x21\xFE" + subblocks(b"made by imgtest")                 # a comment first
    if trans is not None: out += b"\x21\xF9\x04" + bytes([1, 0, 0, trans, 0])
    flags = 0x40 if interlace else 0
    lp = b""
    if lpal:
        b = palbits(len(lpal)); lp = b"".join(bytes(c) for c in lpal + [(0, 0, 0)] * ((1 << b) - len(lpal)))
        flags |= 0x80 | (b - 1)
    out += b"\x2C" + struct.pack("<HHHH", ix, iy, iw, ih) + bytes([flags]) + lp
    rows = list(range(ih))
    if interlace: rows = list(range(0, ih, 8)) + list(range(4, ih, 8)) + list(range(2, ih, 4)) + list(range(1, ih, 2))
    data = bytes(idx[y][x] for y in rows for x in range(iw))
    mcs = mcs or max(2, palbits(len(lpal or gpal)))
    return out + bytes([mcs]) + subblocks(lzw(data, mcs)) + b"\x3B"


def want_gif(sw, sh, idx, iw, ih, ix, iy, pal, trans):
    out = [0] * (sw * sh)
    for y in range(ih):
        for x in range(iw):
            if ix + x < sw and iy + y < sh:
                i = idx[y][x]; r, g, b = pal[i] if i < len(pal) else (0, 0, 0)
                out[(iy + y) * sw + ix + x] = (0 if i == trans else 0xFF000000) | r << 16 | g << 8 | b
    return out


def rpal(n): return [(rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)) for _ in range(n)]


print("GIF")
for n, (w, h) in [(2, (5, 4)), (4, (16, 16)), (16, (31, 7)), (256, (64, 48)), (256, (1, 1))]:
    pal = rpal(n); idx = [[rnd.randrange(n) for _ in range(w)] for _ in range(h)]
    data = make_gif(w, h, idx, w, h, gpal=pal)
    check(f"{n} colours, {w}x{h}", data, want_gif(w, h, idx, w, h, 0, 0, pal, None), w, h)
w, h = 50, 37; pal = rpal(32); idx = [[(x * y + x) % 32 for x in range(w)] for y in range(h)]
check("interlaced", make_gif(w, h, idx, w, h, gpal=pal, interlace=True), want_gif(w, h, idx, w, h, 0, 0, pal, None), w, h)
check("a transparent colour", make_gif(w, h, idx, w, h, gpal=pal, trans=5), want_gif(w, h, idx, w, h, 0, 0, pal, 5), w, h)
lp = rpal(8); idx8 = [[(x + 3 * y) % 8 for x in range(20)] for y in range(10)]
check("a local palette, at 7,9 on a 40x30 canvas",
      make_gif(40, 30, idx8, 20, 10, ix=7, iy=9, gpal=rpal(4), lpal=lp, trans=3),
      want_gif(40, 30, idx8, 20, 10, 7, 9, lp, 3), 40, 30, pil=False)   # Pillow paints the rest the background colour
check("no global palette", make_gif(20, 10, idx8, 20, 10, lpal=lp), want_gif(20, 10, idx8, 20, 10, 0, 0, lp, None), 20, 10)
w, h = 120, 80; pal = rpal(256); idx = [[rnd.randrange(256) for _ in range(w)] for _ in range(h)]
check("120x80 noise: the code table fills and clears",
      make_gif(w, h, idx, w, h, gpal=pal), want_gif(w, h, idx, w, h, 0, 0, pal, None), w, h)
idx = [[(x // 7 + y // 5) % 256 for x in range(w)] for y in range(h)]
check("120x80 stripes: long codes", make_gif(w, h, idx, w, h, gpal=pal, interlace=True),
      want_gif(w, h, idx, w, h, 0, 0, pal, None), w, h)

# ---------------------------------------------------------------------
print("broken and odd files")
px = rand_px(64, 64, 3, 8)
data = make_png(64, 64, 2, 8, px, level=0)
got, _ = decode(data[:len(data) // 2])
w2 = want_png(2, 8, px)
ok(got is not None and got[2][:64 * 20] == w2[:64 * 20] and got[2][-1] == 0xFF000000,
   "a PNG cut in half: the rows that came, the rest black")
got, _ = decode(b"<html><body>not a picture</body></html>")
ok(got is None, "not a picture: 0")
got, _ = decode(make_png(1, 1, 0, 8, [[(1,)]])[:20])
ok(got is None, "a PNG with no IHDR: 0")
big = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 20000, 10, 8, 2, 0, 0, 0))
got, _ = decode(big + chunk(b"IEND", b""))
ok(got is None, "20000 pixels wide: too big, 0")
data = make_png(100, 100, 6, 8, rand_px(100, 100, 4, 8))
got, _ = decode(data, 100 * 100 * 4)
ok(got is None, "max too small for the pixels and the rows: 0")
got, _ = decode(data)
ok(got is not None and got[3] >= 100 * 100 * 4 + 100 * 401, f"__IMG_NEED covers it ({got and got[3]})")
got, _ = decode(data, got[3]) if got else (None, "")
ok(got is not None, "decoded with exactly __IMG_NEED bytes")
g = make_gif(10, 10, [[1] * 10] * 10, 10, 10, gpal=rpal(4))
at = g.index(b"\x2C", 13 + 12 + 19)                 # past the palette and the comment
got, _ = decode(g[:at + 13])
ok(got is not None and got[0] == 10 and got[2][-1] == 0, "a GIF cut off in its LZW data: the rest see-through")
got, _ = decode(g[:at] + b"\x3B")
ok(got is None, "a GIF with no picture: 0")

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
