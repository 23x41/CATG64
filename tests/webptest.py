#!/usr/bin/env python3
"""Checks lib/webp.aa and lib/svg.aa through lib/img.aa:

    python3 tests/webptest.py

The WebP files are stored below, with the checksum of the pixels libwebp
makes of them (written by Pillow; pixels wholly see-through count as 0):
lossy ones from quality 5 to 100, with and without a see-through layer,
lossless ones with every transform.  Each is decoded on the emulator.
The SVG pictures are drawn at a size of the test's choosing and looked at
in places where the colour is certain.  Then broken files of both kinds.
"""
import base64, io, os, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

# what, width, height, crc32 of the pixels (0xAARRGGBB, little end first), the file
CASES = [
    ('lossy, quality 5', 50, 37, 0xbe125f73,
     'UklGRoYAAABXRUJQVlA4IHoAAACQBACdASoyACUAP42wzl2/rjStMqmb8DGJaAC2+xyNiD2WiiI/L10UQRYwu6AA/tucWl/4rDqc2rT8fbvEXkNknk30/RdJnE18sUMG/PrISeAVwr74VlUyjze0Zy61rUvmNQqCJPGMvmIyYmdER6YsOAsKQmH98gAAAA=='),
    ('lossy, quality 60', 50, 37, 0x71253a84,
     'UklGRgQBAABXRUJQVlA4IPgAAABwCQCdASoyACUAPqlEnEmmJCMhMqmYwBUJaAC1Gy+E/8vyrT8gLgb23A98ovrkD7lLkZObRuLcnlpBVkXtzB2zcuMcLmqjVOflj/MrclSk+eOef8AA/q8NbyFnoxYY//mn3UE3XbDRpT76mmRKRUXSzi7iW5rbgCU8zYTBuo2/+Ws8kp/E/v3olaAi3Sd/PQld66apL0A/IRtY+C0U2E+jKVxk5PZz36uZjfRDhqElSbh83y6ILmmd/xK1AV9vjVqVPYgmo1+Y4mNi/JXh3k0K/rJLMW8b2JvWbVo2fQGKW+4P1tqCiHk0DtcIoYgNLb1vKNyMwGXIAA=='),
    ('lossy, quality 100, 17 x 1', 17, 1, 0xeab845e0,
     'UklGRn4AAABXRUJQVlA4IHIAAACQBACdASoRAAEAAAAAJZACdMoRwN4B+AH4AcgF2A/ADFAvgH5AfwACpISF4MAA/v/w8WXA+3LJvW3+Yr9leQrF5WHvt//2fuN0NJO/6//k39n7jfoaSd/1//Jv/+5KIJe3NqK/JSUC8fC5qlTbVMRemAA='),
    ('lossy, flat colours', 60, 44, 0xfa56a697,
     'UklGRooBAABXRUJQVlA4IH4BAACwCgCdASo8ACwAPmEojkWkIqEdWmwAQAYEtABccNd/gNPiQx9zcnL5m2aboO+KN6MH6q75X7M3oAfsB1trKAGM1wpavNhyBiqQ7Z7QCLhxFXYjZWgcY8tLpPY19MkAAP7+7KWvTH86HNsRfof83fx/t24YxcYyjd3TIehUcnXTQV9x3bxc2bvRCjsTLz62ADvWKzGs18GZ0F7bnkHCjiqB8emM8U+aXqkt0z83tVGxRVRJlo1E0e6caBEIfz+coi3v48QbfuWKEZGoJeEm2zmX0kdodgCD7dxCIbWpK0goHlXRrvgn+ZZ+UGbbH2Lm//CoxAi+szsKeotbMiHRiWnW7sYcVoRe+LZnWS21jlxixz43mddDDLWaC16Oc/wKnHtTKXpqZen+I/Lx7/triUdFd0vp/YV772cmUBWVZb2NOstrE0jwLqH/fxMJWPH+13oIAakgZ1Nxk+ZxkJpAJHghbYTidrSct/YOcvDjBOfjQQ8URZxAal0+Yp1VZQAA'),
    ('lossy with a see-through layer', 50, 37, 0x4b082306,
     'UklGRnIBAABXRUJQVlA4WAoAAAAQAAAAMQAAJAAAQUxQSGUAAAABFyAQSPLcn2ONiAgHBm0jOZpvEJbP6RG0nQd5NPdu9huAiP5PQK21rqQhhoukaRw0JgbNNCYGbdHsASYGp5qhvPyNS8MTm4SiWAbKArgwAJsAoPQMALwzhK2DpjeGVgmGbiENEQBWUDgg5gAAAFAHAJ0BKjIAJQA+zVihS6eloyGyttmY8BmJaACsM2iCwMwBz5VOV4ufqw++WdIqCDE/3lP38lcqmgsZjqug1banH2AA/ouKsi7kWaf/ylfmc3WhkRJChgI16fs3QMGZieu/loDTunAekVpLo2GSVqA5StoZK852ZRhIyGQ2zLi8HWoApZLRHG0u5B7OAwkj+kxfkK+bEBgQO8S6qzKcNET9XgPSP2XNfVSlWLLUyWZ3JIoIEvAEH2mhTqOvPXAbL3Z/xfU9RuKpUwJ/nQP7f/CTcA6+QtK3PTZGTGC6peF7DeQEAAAA'),
    ('... a coarser layer', 60, 44, 0xec5122a3,
     'UklGRhYCAABXRUJQVlA4WAoAAAAQAAAAOwAAKwAAQUxQSGsAAAARFyAQSPLcn2ONiAgHR40kOVKuaQjNZyCsqwW5NMfU2X9E/yfgqWdJNBu3JE2OrHBkhZOOrMkJJx1ZkxPWpfF8l/72ZeS7NiOsYkwYcA0lbEMBZWgChgCugay2gagYoLl1okWHbmlMPZBEEwBWUDgghAEAAJAKAJ0BKjwALAA+wU6fS6ekIqG6tNgA8BgJagC0MfJc3oFOcwHi4wkNsBzt/4zayerTNa/Xt1ZI2Bbj9BHZzRjBVvfqwGNCj3cc6z2h5hdutjsyZ8PtiRj0A4uKQAD++qhLHTgX6DcRzyOnX/0HP8tDEb/FIjbWWjSclpTAXvJG2ybmrKD78ilODTb7Y+/p4BDFX/UG1cRIAAs9YD0mExR+5jRmshJLkChHa3Le5d6+hEw7ck4H0CikdKukNf5NPQKIWvn5+zwEDWBEBbqJtHo1py5b1oh2iFc+Q3BB5E39gYJqvom0/uLllqKafgdHuFfMZPlFGp3/JJah/F4EWsgMNULExN5Sr8dHrZ/1hR2VHteF8q/JphJjKeYfkTdzoJV/nIVceS9wEd1QiLXgy62etXygDnt6QeDa2mlm5I9fYAREjrdwNKXHePo7dz9fgNOHl1B2g1i4PAd3pfLR9YjP1Yy15VvPEvRySj341WzleZAj1RvX2Alq9+apDm1Z5DY8LAA='),
    ('lossless, a photo', 24, 18, 0x494c638c,
     'UklGRpwDAABXRUJQVlA4TI8DAAAvF0AEAAk1bRswV7r4Qy6IiP4H82VBpG1TOHj/Wi+ETNomCsb8K901Rr//gQhjfhBrSAwANm0kS7YMKT/sv9QvwR8wg7SGJAFA20ZCIJCQpvdympfuj6uLmiUgCQDattECgQBZXo1v/f/30umpiB+/6i28W83ph7czLcgzU+bDuen/Y2x5mX/+xgdlqzsbYZ/LH17E3/8d/U9NG+5YESpl13zfvps0aBw0A0LpbO41Ovf43Esxn4mF/BYhxcqNFUm1RRl+GDVu3P6NZ22nH9P8398tt3snnozbwVKDOK6GMSjcWC5jMHkoCiYdsOicDT1fDXSZegw8DaQIOc3Wpb6hETwSSRcK+s80dKKpyunZVw08GsUyPkZpDq8UJZQbHkq7LZT4xZgyku4WHPh4HUlygyhwZ15Ko3BHvU9y+z9GnAXv1me6j0Iqzr3nDrUf41rXz9vtZdyX1HD7+/YhZEHkZ/ZhiAWITe4Z2hlM35rCOKXlVGU1lt2gOHxApUrG/j8WLGUBP0bsxh6SCVFFxbBXrm/u0Ax8/057sT3etOdvzI9gDJYJrBC7PCRtYRrLOxQ90nRAD9QovYdwv5zGgALMbkHLCji/YOBxmJu4n1n44mrHk+ijWIkLf+gZ2p0+xROTOi+H1G42DGSwLtSsoijzoOFvIYDJVbkpEYrSVs8gDHHy4HlzyW9KnmqYQDthwuZA+k/Ldylz3nDNwCN047ASerxcOypmNv/u/aXRf3C+LytLsADb4N57NDHLrifAdxBtU3A9eF9d/qygnoBF11USYwmnc5aE3ycL5TkFYqqT6iMBy6+bK/SS9Qh3tVDt0mdGrQJTbCJ58DrHP0BGwm2+jpHE22A5yUcjH7qLrXUd4MYq9k6N+ylNHXblucWNrI2rCGvaMsyJB4maNFzN0dV3VzQWGoL06kbjAmN21xiReYC/I4Egkizp7Jaywui4qC65q068YVhROcE+uPJEMH/W0yfC2+Cb49uXn2EjBRhvBMJxEHn3vSWy9VfzJHhoI4upANgJOp69sEQ3O6rnGdZiq4/tCvpMJBCsgZ6FKg1mqXPOn2lDuV3AtzROKYQAEBbzsJ3d6n+a1vmPTAjZyJt0/9kRXrXrR/7UFF2i6NdNkoBDIHvzeaOVQRYMYQgVWdFxEBy4wZd+OHrpZ8h4Beqax29czMI9GhPWYjdQyNDm1RfHjSUhIWJbOmJGhH3rAAA='),
    ('lossless, few colours', 60, 44, 0xa96cee8b,
     'UklGRm4AAABXRUJQVlA4TGIAAAAvO8AKAC9AJm2jpF4qc0bHztlQyDYCdI/C+TuO4BQEIICcELs9s8ER8x//Z9DHGClqUBRJUrMkAVc4wAKFAjTgX0zO4RfR/wnAgLa9+AQeMCbSRESh0t1c8mWJUyuuUahtAA=='),
    ('lossless, two colours', 33, 20, 0xd884d15e,
     'UklGRjAAAABXRUJQVlA4TCQAAAAvIMAEAA/w3v8n/z/tf/7jAQrZRoDO7PwtzuYViOj/BCAr3rk='),
    ('lossless, many colours', 90, 60, 0x8ab31a4f,
     'UklGRrYBAABXRUJQVlA4TKoBAAAvWcAOAJ/AJgCANAloQgBeO/XTJJSQID7faqycgjaS1ODdPTOzlWcSAECbEtwA+Ouo8GOAJRdlbg3YZifmP/hfv8Wl10BTLAPs9YPnQuVh9A+1LciESaNyS6sso1awi4I6jffHCiADWLLttm3wDMOIAMMvzNv/Zt3S+09E/9W4beNwypTr9QmSJEmSJEmSJEmS1N3d3d3d3d3d3d3d3d3dLUmSJEmSJEmS9LqWkCRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiT54QEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAPrSqqqqqqqqqqqqqqqqqqqqqqiozMzMzMzMzMzMzMzMze7aGX7Nt27Zte3wTERERrxIREXFdvZ8Sd3d3d3d3d3d3d3d3d/+ftdv9qD18KKfT6XTP0000MzMzMzMzMzMzMzMzMzOfVGZmZmbmT9vNfnVJ9Atz/8RZa62fBn1M6+v2Rqfkz83hsNZaX621vnhv9HZ+S/v9/ng8Xn1WfWJ373SZmZmZmZmZmZmZmd+3iIiIiIiIiIiIiIh79/Zb5+/Gj04='),
    ('lossless, see-through', 60, 44, 0xf0840d2c,
     'UklGRsgAAABXRUJQVlA4TLsAAAAvO8AKEEdAqIFxRXQRU1HzVEMh2wjQPQrn7ziCU8hGEjQQ+3Cf2TGcyBFk29RzfOd8IPx/RJnWj3EQmZ1acFzbVqtcA/CH0IItsJzHAuJ1WYEd2IN9k941jSP6PwGrzjlSFd3Fo3pj24lIFVVUUeVEVDkRVU5ElRNRFtPhQJLrnHN+Dd7pPitpnv9O9e2ixn0WNJBFhQOgAICN3VTADtWN1VSDFZpHm6kFG/RaoH8MoyMYjymlxgTbGroBAA=='),
    ('one pixel', 1, 1, 0x8eb13d83,
     'UklGRhwAAABXRUJQVlA4TBAAAAAvAAAAAAfQ6gpG/wMR0f8A'),
]

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


SRC, ARGS, OUT, MAX = 0x5000000, 0x4FFFF00, 0x5800000, 0x2000000
prog = C.assemble(f"""MAIN B
:MAIN
  K {ARGS + 40} F __SVG_WW T K {ARGS + 48} F __SVG_WH T
  K {SRC} K {ARGS} F K {OUT} K {ARGS + 8} F __IMG_DECODE C K {ARGS + 16} T
  __IMG_W F K {ARGS + 24} T __IMG_H F K {ARGS + 32} T H
""", "<webptest>")


def decode(data, w=0, h=0, mx=MAX):
    """(width, height, pixels), or None and why not"""
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    em.mem[SRC:SRC + len(data)] = data
    struct.pack_into("<qqqqqqq", em.mem, ARGS, len(data), mx, 0, 0, 0, w, h)
    why = em.run(4_000_000_000)
    if why != "halted": return None, why
    good, w, h = struct.unpack_from("<qqq", em.mem, ARGS + 16)
    return ((w, h, struct.unpack_from(f"<{w * h}I", em.mem, OUT)), "1") if good else (None, "0")


print("WebP")
for what, w, h, crc, b in CASES:
    got, why = decode(base64.b64decode(b))
    if got is None: ok(False, f"{what}: {why}"); continue
    px = struct.pack(f"<{len(got[2])}I", *(p if p >> 24 else 0 for p in got[2]))
    ok(got[:2] == (w, h) and zlib.crc32(px) == crc, f"{what}: {w}x{h}, every pixel")
data = base64.b64decode(CASES[1][4])
ok(decode(data[:29])[1] == "0", "cut off in its header: 0")
ok(decode(data[:80])[1] in "01", "cut off in its pixels: it ends")
ok(decode(data, mx=50 * 37 * 4)[1] == "0", "no room to work in: 0")

print("SVG")
SVG = b"""<?xml version="1.0"?><!-- a picture --><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 5">
<defs><linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient>
<g id="u"><rect width="1" height="1"/></g></defs><style>.c{fill:#0a0b0c}</style>
<rect width="4" height="5" fill="#00ff00"/><path d="M5 1h2v2h-2z" fill="url(#g)"/>
<circle class="c" cx="8.5" cy="1.5" r="1"/><use href="#u" x="8" y="3" fill="orange"/>
<g transform="translate(4.5 4) scale(.5)" opacity=".5"><rect width="2" height="2" fill="white"/></g></svg>"""
got, why = decode(SVG)
ok(got is not None and got[:2] == (10, 5), f"its own size is the viewBox's ({got and got[:2]} {why})")
got, why = decode(SVG, 100, 50)
if got is None: ok(False, "drawn at 100x50: " + why)
else:
    at = lambda x, y: got[2][y * 100 + x]
    ok(got[:2] == (100, 50) and at(20, 25) == 0xFF00FF00, f"drawn at 100x50: the green side ({at(20, 25):08x})")
    ok(at(45, 5) == 0, "see-through where nothing is")
    r, b = at(51, 20), at(68, 20)
    ok(r >> 16 & 255 > 200 and r & 255 < 60 and b & 255 > 200 and b >> 16 & 255 < 60, f"a gradient, red to blue ({r:08x} {b:08x})")
    ok(at(85, 15) == 0xFF0A0B0C and at(77, 7) == 0, f"a circle, its colour from a rule in <style> ({at(85, 15):08x})")
    ok(at(85, 35) == 0xFFFFA500, f"<use> with its own fill ({at(85, 35):08x})")
    ok(abs((at(50, 45) >> 24) - 128) <= 2, f"half see-through, moved and scaled by its group ({at(50, 45):08x})")
ok(decode(b"<svg><path d='M0 0L", 40, 40)[1] in "01", "cut off: it ends")
ok(decode(b"<!DOCTYPE html><html><body><svg width='9' height='9'><rect width='9' height='9'/></svg></body></html>")[1] == "0", "a page with an <svg> in it is not a picture: 0")
got, why = decode(b"\xef\xbb\xbf<?xml version='1.0'?>\n<!DOCTYPE svg PUBLIC '-//W3C//DTD SVG 1.1//EN' 'x' [ <!ENTITY a 'b'> ]>\n<!-- <svg> --><svg width='7' height='5'><rect width='9' height='9'/></svg>")
ok(got is not None and got[0] == 7 and got[1] == 5 and got[2][0] == 0xFF000000, f"an XML header, a doctype and a comment before it ({why})")
ok(decode(b"<p>not a picture at all</p>")[1] == "0", "another kind of file: 0")

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
