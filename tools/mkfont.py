#!/usr/bin/env python3
"""Make lib/font.bin (the kernel console font) from a Linux console font.

    python3 tools/mkfont.py [/usr/share/consolefonts/CyrKoi-VGA16.psf.gz]

font.bin:  "CF16"  u32 glyph count  u32 MAP_N
           u16 glyph[MAP_N]   glyph for code points 0..MAP_N-1 (0xFFFF = none)
           u8  cp437[MAP_N]   the same characters in VGA text mode (0 = none)
           glyph bitmaps, 16 bytes each (8x16, MSB = left pixel)
Only needed to change the font; the result is kept in lib/.
"""
import gzip, os, struct, sys
MAP_N = 0x2600                      # Latin ... box drawing (U+2500) and blocks (U+2580)
src = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/consolefonts/CyrKoi-VGA16.psf.gz"
raw = gzip.open(src).read() if src.endswith(".gz") else open(src, "rb").read()
if raw[:2] == b"\x36\x04":                          # PSF1
    mode, h = raw[2], raw[3]
    n = 512 if mode & 1 else 256
    glyphs = [raw[4 + i * h:4 + (i + 1) * h] for i in range(n)]
    table, uni = raw[4 + n * h:], {}
    if mode & 2:
        i, g = 0, 0
        while i + 1 < len(table) and g < n:
            v = struct.unpack_from("<H", table, i)[0]; i += 2
            if v == 0xFFFF: g += 1
            elif v != 0xFFFE: uni.setdefault(v, g)
else:
    sys.exit("only PSF1 fonts")
if h != 16: sys.exit("need an 8x16 font")
# exact half blocks: life.aa draws two cells per character with them
for cp, bits in ((0x2580, b"\xff" * 8 + b"\x00" * 8), (0x2584, b"\x00" * 8 + b"\xff" * 8), (0x2588, b"\xff" * 16)):
    if cp in uni: glyphs[uni[cp]] = bits
glyph = [0xFFFF] * MAP_N
for cp, g in uni.items():
    if cp < MAP_N: glyph[cp] = g
cp437 = bytearray(MAP_N)
for b in range(256):
    c = bytes([b]).decode("cp437")
    if ord(c) < MAP_N and (b >= 32 or b == 0): cp437[ord(c)] = b
for b, c in enumerate("\0☺☻♥♦♣♠•◘○◙♂♀♪♫☼►◄↕‼¶§▬↨↑↓→←∟↔▲▼"):     # CP437 graphics in 1..31
    if b and ord(c) < MAP_N and not cp437[ord(c)]: cp437[ord(c)] = b
for c in range(32, 127): cp437[c] = c
out = b"CF16" + struct.pack("<II", len(glyphs), MAP_N) + struct.pack(f"<{MAP_N}H", *glyph) + bytes(cp437) + b"".join(glyphs)
dst = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib", "font.bin")
open(dst, "wb").write(out)
have = sum(1 for g in glyph if g != 0xFFFF)
print(f"{src}: {len(glyphs)} glyphs, {have} code points mapped -> {dst} ({len(out)} bytes)")
for ch in "▀▄█─│┌┐└┘├┤┬┴┼░▒▓■●é€":
    print(ch, "glyph" if ord(ch) < MAP_N and glyph[ord(ch)] != 0xFFFF else "NO GLYPH", "cp437" if ord(ch) < MAP_N and cp437[ord(ch)] else "-")
