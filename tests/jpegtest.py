#!/usr/bin/env python3
"""Checks lib/img.aa's JPEG decoder on the emulator:

    python3 tests/jpegtest.py

The JPEG files are made by Pillow (libjpeg) here: 4:4:4, 4:2:2, 4:2:0 and
grey, odd sizes, high and low quality, optimized Huffman tables, restart
markers, 16-bit quantization tables, Adobe's RGB marker, APP segments,
progressive files;
and tests/data/jpeg-3scans.jpg, one scan per component, and
jpeg-prog-al2.jpg, progressive with odd bands and two steps of
successive approximation (both made once with jpegtran -scans).  Each is decoded on the emulator and compared with
libjpeg's own reading of it: every channel of every pixel within 3 (the
inverse DCTs round differently).  Then what must give 0 (CMYK, not a
JPEG), a file cut short, and damaged files, which must not
hang or crash.
"""
import io, os, random, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

try:
    from PIL import Image
except ImportError:
    print("jpegtest needs Pillow (pip install pillow): skipped"); sys.exit(0)

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


C.EMU_MEM = 256 << 20
SRC, NADDR, OUT = 0x5000000, 0x4FFFF00, 0x5800000
prog = C.assemble(f"""MAIN B
:MAIN
  K {SRC} K {NADDR} F __IMG_INFO C K {NADDR + 48} T __IMG_NEED C K {NADDR + 40} T
  K {NADDR + 8} F GO *
  K {NADDR + 40} F K {NADDR + 8} T
:GO
  K {SRC} K {NADDR} F K {OUT} K {NADDR + 8} F __IMG_DECODE C K {NADDR + 16} T
  __IMG_W F K {NADDR + 24} T __IMG_H F K {NADDR + 32} T H
""", "<jpegtest>")


def decode(data, mx=0, budget=2_000_000_000):
    """(ok, w, h, pixels, info_ok, need, why); mx 0: what __IMG_NEED asks"""
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    em.mem[SRC:SRC + len(data)] = data
    struct.pack_into("<qq", em.mem, NADDR, len(data), mx)
    why = em.run(budget)
    okv, w, h, need, info = struct.unpack_from("<qqqqq", em.mem, NADDR + 16)
    px = list(struct.unpack_from(f"<{w * h}I", em.mem, OUT)) if okv and why == "halted" else []
    return okv, w, h, px, info, need, why


def pixels(im):
    im = im.convert("RGB")
    return list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())


def compare(name, data, tol=3):
    ref = Image.open(io.BytesIO(data))
    want = pixels(ref)
    okv, w, h, px, info, need, why = decode(data)
    if not okv or why != "halted":
        ok(False, f"{name}: not decoded ({why}, ok {okv})"); return
    if (w, h) != ref.size:
        ok(False, f"{name}: size {w}x{h}, not {ref.size}"); return
    errs = [max(abs((p >> 16 & 255) - r), abs((p >> 8 & 255) - g), abs((p & 255) - b))
            for p, (r, g, b) in zip(px, want)]
    worst = max(errs)
    opaque = all(p >> 24 == 0xFF for p in px)
    ok(worst <= tol and opaque, f"{name}: {w}x{h}, within {worst} of libjpeg" +
       ("" if opaque else ", but not all opaque") +
       ("" if worst <= tol else f" (pixel {errs.index(worst)})"))


def jpeg(im, **kw):
    b = io.BytesIO(); im.save(b, "JPEG", **kw); return b.getvalue()


def scene(w, h, seed=0):
    """edges, gradients and noise: something like a photo, hard on the chroma"""
    rnd = random.Random(seed)
    px = []
    for y in range(h):
        for x in range(w):
            r = (x * 255 // max(w - 1, 1) + rnd.randrange(-20, 21)) % 256
            g = (y * 255 // max(h - 1, 1)) if (x // 6 + y // 5) % 2 else 255 - (y * 7) % 256
            b = 230 if (x - w / 2) ** 2 + (y - h / 2) ** 2 < (min(w, h) / 3) ** 2 else (x * y) % 256
            px.append((r, g, b))
    im = Image.new("RGB", (w, h)); im.putdata(px); return im


print("4:4:4, 4:2:2, 4:2:0 and grey, at odd sizes")
for (w, h) in [(1, 1), (8, 8), (37, 21), (13, 70)]:
    im = scene(w, h, w * h)
    for sub, sname in [(0, "4:4:4"), (1, "4:2:2"), (2, "4:2:0")]:
        compare(f"{sname} {w}x{h}", jpeg(im, quality=90, subsampling=sub))
    compare(f"grey {w}x{h}", jpeg(im.convert("L"), quality=90))

print("tables, markers and segments")
im = scene(48, 32, 7)
compare("quality 100 (quantizers of 1)", jpeg(im, quality=100, subsampling=0))
compare("quality 3 (blocks of flat colour)", jpeg(im, quality=3))
compare("optimized Huffman tables", jpeg(im, quality=80, optimize=True))
compare("a restart marker every MCU", jpeg(im, quality=80, restart_marker_blocks=1))
compare("a restart marker every MCU row, 4:4:4", jpeg(im, quality=80, subsampling=0, restart_marker_rows=1))
q16 = [[900] + [40] * 63, [700] + [60] * 63]
d16 = jpeg(im, qtables=q16)
ok(b"\xff\xdb" in d16 and d16[d16.index(b"\xff\xdb") + 4] >> 4 == 1, "Pillow wrote 16-bit quantization tables")
compare("16-bit quantization tables", d16)
drgb = jpeg(im, quality=90, keep_rgb=True)
ok(b"Adobe" in drgb, "Pillow wrote Adobe's APP14 (RGB, no transform)")
compare("RGB, not YCbCr (Adobe APP14)", drgb)
compare("EXIF and a 3000-byte ICC profile before the frame",
        jpeg(im, quality=85, exif=b"Exif\0\0" + bytes(200), icc_profile=bytes(3000)))
compare("one scan per component (tests/data/jpeg-3scans.jpg)",
        open(os.path.join(ROOT, "tests", "data", "jpeg-3scans.jpg"), "rb").read())
big = scene(160, 96, 3)
compare("160x96, 4:2:0", jpeg(big, quality=75))

print("progressive (SOF2)")
pim = scene(37, 21, 5)
for sub, sname in [(0, "4:4:4"), (1, "4:2:2"), (2, "4:2:0")]:
    compare(f"progressive {sname}", jpeg(pim, quality=85, progressive=True, subsampling=sub))
compare("progressive grey", jpeg(pim.convert("L"), quality=85, progressive=True))
compare("progressive, optimized tables", jpeg(im, quality=80, progressive=True, optimize=True))
compare("progressive, a restart marker every MCU", jpeg(im, quality=80, progressive=True, restart_marker_blocks=1))
compare("progressive quality 100", jpeg(im, quality=100, progressive=True))
compare("odd bands, two steps of refinement (tests/data/jpeg-prog-al2.jpg)",
        open(os.path.join(ROOT, "tests", "data", "jpeg-prog-al2.jpg"), "rb").read())
compare("progressive 160x96, 4:2:0", jpeg(big, quality=75, progressive=True))

print("what gives 0")
okv, w, h, px, info, need, why = decode(jpeg(Image.new("CMYK", (16, 16), (10, 20, 30, 40))))
ok(not info and not okv, "CMYK: 0")
okv, *_ = decode(b"\xff\xd8\xff\xd9" + bytes(20))
ok(not okv, "FF D8 and no frame: 0")
ok(not decode(b"\xff\xd8" + b"\xff\xe0\x00\x10JFIF" + bytes(60))[0], "a frame header cut off: 0")

print("cut short, damaged")
full = jpeg(big, quality=75)
cut = full[:len(full) * 6 // 10]
okv, w, h, px, info, need, why = decode(cut)
want = pixels(Image.open(io.BytesIO(full)))
top = all(max(abs((p >> 16 & 255) - r), abs((p >> 8 & 255) - g), abs((p & 255) - b)) <= 3
          for p, (r, g, b) in zip(px[:160 * 16], want[:160 * 16]))
ok(okv and (w, h) == (160, 96) and top, "60% of the file: the rows that came, as libjpeg has them")
ok(okv and px[-1] & 0xFFFFFF == 0x808080, f"... and the rest grey ({px[-1] & 0xFFFFFF:06x})" if px else "... and the rest grey")
em = None
okv, w, h, px, info, need, why = decode(full, mx=160 * 96 * 4)
ok(not okv and why == "halted", "max only enough for the pixels (not the planes): 0")
pfull = jpeg(big, quality=75, progressive=True)
okv, w, h, px, info, need, why = decode(pfull[:len(pfull) // 2])
ok(okv and (w, h) == (160, 96) and why == "halted", "half a progressive file: the whole picture, less sharp")
rnd = random.Random(64)
small = jpeg(scene(24, 16, 1), quality=70, restart_marker_blocks=2)
fine = 0
for i in range(40):
    d = bytearray(small)
    for _ in range(rnd.randint(1, 8)):
        d[rnd.randrange(2, len(d))] = rnd.randrange(256)
    if rnd.random() < 0.3: d = d[:rnd.randrange(4, len(d))]
    if decode(bytes(d), budget=400_000_000)[6] == "halted": fine += 1
ok(fine == 40, f"40 damaged files: each one ends ({fine})")

print("failures:", bad)
sys.exit(1 if bad else 0)
