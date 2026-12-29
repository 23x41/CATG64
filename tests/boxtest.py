#!/usr/bin/env python3
"""Checks where the browser puts things (lib/brbox.aa):

    python3 tests/boxtest.py            against what is written here
    python3 tests/boxtest.py --chromium ... and that against Chromium

Each case is a page whose boxes have backgrounds, so that each is a run
(BR_RUNS, style 0x20) with its place and size.  The page is parsed and laid
out in the emulator, 1024 x 768, without the OS, and the boxes of the
elements with an id are compared with x, y, width, height as a browser
gives them (getBoundingClientRect; the numbers here came from Chromium, and
--chromium asks it again).  Heights come from line-height, so the font does
not matter.  Each page runs in a process of its own.
"""
import html as H, io, json, multiprocessing, os, re, struct, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import CATG64 as C  # noqa: E402

BR_SRC, BR_RUNS, W, HH = 0x7A00000, 0x7D80000, 1024, 768
BASE = "html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}"
P = lambda css, body: f"<html><head><style>{BASE}{css}</style></head><body>{body}</body></html>"
prog = C.assemble(f"""MAIN B
:MAIN
  VIDEO_INFO K 16 A F __T_FB T __T_FB F __T_ORG T K {W} __T_W T K {HH} __T_H T K {W * 4} __T_PITCH T
  K 0 __BR_PLAIN T __CS_NEWPAGE C __BR_PARSE C __BR_LAYOUT C
  CLICKX F D __BR_MX T N CLICKEND *
  CLICKY F __BR_MY T K 1 __BR_RUNAT C ATLINK T __BR_SUMM C DIDSUMM T
:CLICKEND
  H
.align 8
:CLICKX .quad 0
:CLICKY .quad 0
:ATLINK .quad 0
:DIDSUMM .quad 0
""", "<boxtest>")
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)


def lab(n): return addrs[prog.labels[n]]


class Page:
    def __init__(self, page, click=(0, 0)):
        em = self.em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), video=(W, HH))
        src = page.encode("utf-8") + b"\0"
        struct.pack_into("<qq", em.mem, lab("CLICKX"), *click)
        em.mem[BR_SRC:BR_SRC + len(src)] = src
        why = em.run(40_000_000)
        assert why == "halted", why
        self.box, self.text = {}, []
        for i in range(self.q(lab("__BR_NRUN"))):
            x, y, t, st, col, ln, el, _ = struct.unpack_from("<8q", em.mem, BR_RUNS + 64 * i)
            if st & 0x20: self.box[self.id(el)] = [x, y, t, col]
            elif not st & 0x1C: self.text.append((x, y, self.cstr(t)))

    def q(self, a): return struct.unpack_from("<q", self.em.mem, a)[0]
    def cstr(self, a): return bytes(self.em.mem[a:self.em.mem.index(0, a)]).decode("utf-8", "replace")

    def id(self, n):
        a = self.q(n + 40)
        while a:
            if self.cstr(self.q(a + 8)) == "id": return self.cstr(self.q(a + 16))
            a = self.q(a)

    def find(self, s): return next(((x, y) for x, y, t in self.text if t == s), None)


# (what, page, {id: [x, y, width, height]}).  The page is 1010 wide: the scroll bar has the rest
CASES = [
    ("margins that touch are one; the first child's goes above its parent; padding and borders keep them apart",
     P("p{margin:10px 0}", "<div id=a><p id=b>x</p><p id=c style='margin:30px 0 5px'>x</p></div><div id=d style='padding:4px 0'><p id=e>x</p></div><div id=f style='border-top:2px solid red'><p id=g>x</p></div>"
       "<div style='margin:50px 0'></div><p id=h>x</p>"),
     {"a": [0, 10, 1010, 70], "b": [0, 10, 1010, 20], "c": [0, 60, 1010, 20], "d": [0, 85, 1010, 48], "e": [0, 99, 1010, 20], "f": [0, 133, 1010, 32], "g": [0, 145, 1010, 20], "h": [0, 215, 1010, 20]}),
    ("widths: px, %, max-width, min-width, content-box and border-box, auto margins",
     P("div{margin-bottom:5px}", "<div id=a style='width:300px;padding:10px;border:1px solid red'>x</div><div id=b style='width:300px;padding:10px;border:1px solid red;box-sizing:border-box'>x</div>"
       "<div id=c style='width:50%;margin-left:auto'>x</div><div id=d style='max-width:400px;margin:0 auto 5px'>x</div><div id=e style='width:100px;min-width:200px;margin-left:10%'>x</div>"
       "<div id=f style='margin:0 40px'><div id=g style='width:25%;margin:0 auto'>x</div></div><div id=h style='width:calc(100% - 60px)'>x</div>"),
     {"a": [0, 0, 322, 42], "b": [0, 47, 300, 42], "c": [505, 94, 505, 20], "d": [305, 119, 400, 20], "e": [101, 144, 200, 20], "f": [40, 169, 930, 20], "g": [389, 169, 232, 20], "h": [0, 189, 950, 20]}),
    ("heights: height, min-height, a box with nothing in it",
     P("", "<div id=a style='height:50px'>x</div><div id=b style='min-height:70px;padding:5px'>x</div><div id=c style='min-height:10px'>x</div><div id=d style='padding:3px'></div><div id=e style='height:10px;margin:7px 0'></div><p id=f>x</p>"),
     {"a": [0, 0, 1010, 50], "b": [0, 50, 1010, 80], "c": [0, 130, 1010, 20], "d": [0, 150, 1010, 6], "e": [0, 163, 1010, 10], "f": [0, 180, 1010, 20]}),
    ("lists, quotes and definitions in the browser's own sheet; lines between blocks",
     P("", "<div>words<p id=a>x</p>more</div><ul id=b><li id=c>x</li><li><ul id=d><li>y</li></ul></li></ul><blockquote id=e>x</blockquote><dl id=f><dt>t<dd id=g>d</dl><a href=x style='display:block' id=h>x</a><span id=i style='display:block;width:50px'>x</span>"),
     {"a": [0, 20, 1010, 20], "b": [0, 76, 1010, 40], "c": [40, 76, 970, 20], "d": [40, 96, 970, 20], "e": [40, 132, 930, 20], "f": [0, 168, 1010, 40], "g": [40, 188, 970, 20], "h": [0, 224, 1010, 20], "i": [0, 244, 50, 20]}),
    ("tables: columns as wide as asked, spacing and padding, a row as high as its highest cell",
     P(".s{border-spacing:2px}.s td{padding:1px}", "<table id=a class=s><tr><td id=b width=100>x</td><td id=c style='width:50px;height:60px'>x</td></tr><tr><td id=d>x</td><td id=e>x</td></tr></table>"
       "<table id=f width=500 cellspacing=0 cellpadding=5><tr><td id=g width=200>x</td><td id=h>x</td></tr></table>"),
     {"a": [0, 0, 160, 90], "b": [2, 2, 102, 62], "c": [106, 2, 52, 62], "d": [2, 66, 102, 22], "e": [106, 66, 52, 22], "f": [0, 90, 500, 30], "g": [0, 90, 210, 30], "h": [210, 90, 290, 30]}),
    ("colspan, rowspan, percentages, a caption, vertical-align",
     P("table{border-spacing:0;width:1000px}td,th{padding:0}", "<table id=a><caption id=k>cap</caption><tr><td id=b width='20%'>x</td><td id=c width='30%'>x</td><td id=d width='50%'>x</td></tr>"
       "<tr><td id=e colspan=2>x</td><td id=f rowspan=2><div id=m style='height:40px;width:10px'></div></td></tr><tr><td id=g>x</td><td id=h><div id=n style='height:10px;width:10px'></div></td></tr></table>"),
     {"k": [0, 0, 1000, 20], "b": [0, 20, 200, 20], "c": [200, 20, 300, 20], "d": [500, 20, 500, 20], "e": [0, 40, 500, 20], "f": [500, 40, 500, 40], "g": [0, 60, 200, 20], "h": [200, 60, 300, 20],
      "m": [500, 40, 10, 40], "n": [200, 65, 10, 10]}),
    ("a table in the middle, one in another, rows with a background, contents at the top, middle and bottom",
     P("table{border-spacing:0}td{padding:0}", "<table id=a align=center width=400><tr id=r><td id=b width=300><table id=c width='100%'><tr><td id=d width=40>x</td><td id=e>x</td></tr></table></td><td id=f>x</td></tr></table>"
       "<center><table id=g><tr><td id=h width=70>x</td></tr></table></center>"
       "<table><tr><td width=60 style='height:100px;vertical-align:top'><div id=o style='width:50px'>x</div></td><td width=60><div id=p style='width:50px'>x</div></td><td style='vertical-align:bottom'><div id=q style='width:50px'>x</div></td></tr></table>"),
     {"a": [305, 0, 400, 20], "r": [305, 0, 400, 20], "b": [305, 0, 300, 20], "c": [305, 0, 300, 20], "d": [305, 0, 40, 20], "e": [345, 0, 260, 20], "f": [605, 0, 100, 20], "g": [470, 20, 70, 20], "h": [470, 20, 70, 20],
      "o": [0, 40, 50, 20], "p": [60, 80, 50, 20], "q": [120, 120, 50, 20]}),
    ("flex: grow, shrink, basis, gap; every item as high as the line",
     P("div{box-sizing:border-box}.f{display:flex;width:800px;margin-bottom:10px}", "<div class=f id=a><div id=b style='width:100px;height:20px;'></div><div id=c style='flex:1'><p style='height:40px'></p></div><div id=d style='flex:2'></div></div><div class=f id=e style='gap:10px'><div id=g style='width:600px;height:20px;'></div><div id=h style='width:400px;height:20px;'></div><div id=i style='flex:none;width:100px;height:30px'></div></div><div class=f><div id=j style='flex:0 0 25%;height:20px'></div><div id=k style='flex:1 1 200px;max-width:300px;height:20px'></div><div id=l style='flex:1 1 100px;height:20px'></div></div>"),
     {'a': [0, 0, 800, 40], 'b': [0, 0, 100, 20], 'c': [100, 0, 233, 40], 'd': [333, 0, 466, 40], 'e': [0, 50, 800, 30], 'g': [0, 50, 408, 20], 'h': [418, 50, 272, 20], 'i': [700, 50, 100, 30], 'j': [0, 90, 200, 20], 'k': [200, 90, 300, 20], 'l': [500, 90, 300, 20]}),
    ("flex: justify-content, align-items, align-self, auto margins, row-reverse",
     P(".f{display:flex;width:600px;height:50px}", "<div class=f style='justify-content:center;align-items:center'><div id=a style='width:100px;height:20px;'></div><div id=b style='width:50px;height:30px;'></div></div><div class=f style='justify-content:space-between;align-items:flex-end'><div id=c style='width:100px;height:20px;'></div><div id=d style='width:100px;height:20px;'></div><div id=e style='width:100px;height:20px;'></div></div><div class=f style='justify-content:space-evenly;align-items:flex-start'><div id=g style='width:100px;height:20px;'></div><div id=h style='width:100px;height:20px;align-self:flex-end'></div></div><div class=f><div id=i style='width:100px;height:20px;'></div><div id=j style='width:100px;height:20px;margin-left:auto'></div></div><div class=f style='flex-direction:row-reverse'><div id=k style='width:100px;height:20px;'></div><div id=l style='width:50px;height:20px;'></div></div><div class=f style='justify-content:space-around'><div id=m style='width:100px;height:20px;'></div><div id=n style='width:100px;height:20px;'></div></div>"),
     {'a': [225, 15, 100, 20], 'b': [325, 10, 50, 30], 'c': [0, 80, 100, 20], 'd': [250, 80, 100, 20], 'e': [500, 80, 100, 20], 'g': [133, 100, 100, 20], 'h': [366, 130, 100, 20], 'i': [0, 150, 100, 20], 'j': [500, 150, 100, 20], 'k': [500, 200, 100, 20], 'l': [450, 200, 50, 20], 'm': [100, 250, 100, 20], 'n': [400, 250, 100, 20]}),
    ("flex: wrap, columns, one in another, a page centred in the window",
     P("div{box-sizing:border-box}", "<div style='display:flex;flex-wrap:wrap;width:500px;gap:10px 20px'><div id=a style='width:200px;height:20px;'></div><div id=b style='width:200px;height:20px;'></div><div id=c style='width:200px;height:30px;'></div><div id=d style='width:250px;height:20px;'></div></div><div id=e style='display:flex;flex-direction:column;width:400px;gap:5px;align-items:center'><div id=g style='width:100px;height:20px;'></div><div id=h style='width:50px;height:20px;'></div><div id=i style='align-self:stretch'>x</div></div><div style='display:flex;width:900px'><div id=j style='width:200px'><p id=k>x</p></div><div style='flex:1;display:flex;flex-direction:column'><p id=l>x</p><div style='display:flex'><div id=m style='flex:1'>x</div><div id=n style='flex:1'>x</div></div></div></div><div style='display:flex;flex-direction:column;justify-content:center;height:200px'><div id=o style='width:100px;height:40px;'></div></div>"),
     {'a': [0, 0, 200, 20], 'b': [220, 0, 200, 20], 'c': [0, 30, 200, 30], 'd': [220, 30, 250, 20], 'e': [0, 60, 400, 70], 'g': [150, 60, 100, 20], 'h': [175, 85, 50, 20], 'i': [0, 110, 400, 20], 'j': [0, 130, 200, 40], 'k': [0, 130, 200, 20], 'l': [200, 130, 700, 20], 'm': [200, 150, 350, 20], 'n': [550, 150, 350, 20], 'o': [0, 250, 100, 40]}),
    ("grid: fr, repeat, minmax, auto-fill, spans, gaps",
     P(".g{display:grid;width:700px;margin-bottom:10px}", "<div class=g style='grid-template-columns:200px 1fr 2fr;gap:10px'><div id=a>x</div><div id=b style='height:30px'></div><div id=c>x</div><div id=d style='grid-column:span 2'>x</div><div id=e>x</div></div><div class=g style='grid-template-columns:repeat(3,1fr);column-gap:20px;row-gap:5px'><div id=h>x</div><div id=i>x</div><div id=j>x</div><div id=k style='grid-column:1 / -1'>x</div></div><div class=g style='grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:20px'><div id=l>x</div><div id=m>x</div><div id=n>x</div><div id=o>x</div><div id=p>x</div></div><div class=g style='grid-template-columns:[a] 100px minmax(50px,200px) [b] 25%'><div id=q>x</div><div id=r>x</div><div id=s>x</div></div>"),
     {'a': [0, 0, 200, 30], 'b': [210, 0, 160, 30], 'c': [380, 0, 320, 30], 'd': [0, 40, 370, 20], 'e': [380, 40, 320, 20], 'h': [0, 70, 220, 20], 'i': [240, 70, 220, 20], 'j': [480, 70, 220, 20], 'k': [0, 95, 700, 20], 'l': [0, 125, 160, 20], 'm': [180, 125, 160, 20], 'n': [360, 125, 160, 20], 'o': [540, 125, 160, 20], 'p': [0, 165, 160, 20], 'q': [0, 195, 100, 20], 'r': [100, 195, 200, 20], 's': [300, 195, 175, 20]}),
    ("floats: at the left, at the right, words beside them, clear, a box that holds them",
     P("", "<div id=a style='width:100px;height:60px;float:left'></div><div id=b style='width:200px;height:40px;float:right'></div><p>words</p><div id=c style='clear:both'>x</div><div id=d><div id=e style='width:300px;height:20px;float:left;margin-right:10px'></div><div id=g style='width:300px;height:30px;float:left'></div><div id=h style='width:500px;height:20px;float:left'></div><div style='clear:both'></div></div><ul style='margin:0;padding:0;list-style:none'><li id=i style='float:left;width:80px'>x</li><li id=j style='float:left;width:90px'>x</li><li id=k style='float:left;width:70px'>x</li></ul><p id=l style='clear:left'>x</p>"),
     {'a': [0, 0, 100, 60], 'b': [810, 0, 200, 40], 'c': [0, 60, 1010, 20], 'd': [0, 80, 1010, 50], 'e': [0, 80, 300, 20], 'g': [310, 80, 300, 30], 'h': [0, 110, 500, 20], 'i': [0, 130, 80, 20], 'j': [80, 130, 90, 20], 'k': [170, 130, 70, 20], 'l': [0, 150, 1010, 20]}),
    ("inline-block: on the line like words, padding and margins and all",
     P("body{font-size:0}.b{display:inline-block;vertical-align:top}", "<div id=a><span class=b id=b style='width:100px;height:40px;margin:0 5px'></span><span class=b id=c style='width:200px;height:20px;padding:5px'></span><span class=b id=d style='width:750px;height:30px'></span></div><div style='text-align:center'><span class=b id=e style='width:100px;height:20px'></span></div><div style='text-align:right'><span class=b id=g style='width:50%;height:20px'></span></div>"),
     {'a': [0, 0, 1010, 70], 'b': [5, 0, 100, 40], 'c': [110, 0, 210, 30], 'd': [0, 40, 750, 30], 'e': [455, 70, 100, 20], 'g': [505, 90, 505, 20]}),
    ("a row with a height and no cells; a word in pieces is not broken in a table",
     P("table{border-spacing:0}td{padding:0}", "<table><tr><td id=a>xx</td></tr><tr style='height:5px'></tr><tr><td id=b>xx</td></tr></table>"
       "<table style='width:100px'><tr><td id=c>[<a>tarball</a>]</td><td>many words that wrap here</td></tr></table>"),
     {'a': [0, 0, 16, 20], 'b': [0, 25, 16, 20], 'c': [0, 45, 72, 100]}),
    ("an inline-block that begins a float: put in its place once, not again with the line after it",
     P("i{display:inline-block;width:40px;height:60px}", "<p id=p>x</p><div style='float:left'><i id=a></i></div><div>words</div>"),
     {'p': [0, 0, 1010, 20], 'a': [0, 20, 40, 60]}),
    ("grid: areas by name, one over two rows; a dot is a gap",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}#g{display:grid;width:900px;grid-template-areas:'side . head' 'side . body';grid-template-columns:200px 20px minmax(0,1fr);grid-template-rows:min-content 1fr}</style></head><body><div id=g><div id=a style='grid-area:side;height:100px'></div><div id=b style='grid-area:body'><p style='height:300px'></p></div><div id=c style='grid-area:head;height:40px'></div></div><div id=d style='display:grid;width:600px;grid-template-areas:\"one two\" \"all all\"'><div id=e style='grid-area:all'>x</div><div id=f style='grid-area:two'>x</div><div id=h style='grid-area:one'>x</div></div></body></html>",
     {'g': [0, 0, 900, 340], 'a': [0, 0, 200, 100], 'b': [220, 40, 680, 300], 'c': [220, 0, 680, 40], 'd': [0, 340, 600, 40], 'e': [0, 360, 600, 20], 'f': [300, 340, 300, 20], 'h': [0, 340, 300, 20]}),
    ("grid: lines, spans of rows, the others in the cells left free",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}.g{display:grid;width:600px;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:10px}</style></head><body><div class=g><div id=a style='grid-column:2/4;grid-row:1'>x</div><div id=b style='grid-row:span 2;height:70px'></div><div id=c>x</div><div id=d>x</div><div id=e style='grid-column:-2'>x</div><div id=f style='grid-column:1/-1'>x</div></div><div class=g><div id=h style='grid-area:2/1/3/3'>x</div><div id=i style='grid-column-start:3'>x</div><div id=j style='grid-column-end:span 2'>x</div><div id=k>x</div></div></body></html>",
     {'a': [203, 0, 396, 30], 'b': [0, 0, 193, 70], 'c': [203, 40, 193, 30], 'd': [406, 40, 193, 30], 'e': [406, 80, 193, 20], 'f': [0, 110, 599, 20], 'h': [0, 170, 396, 20], 'i': [406, 140, 193, 20], 'j': [0, 200, 396, 20], 'k': [406, 200, 193, 20]}),
    ("grid: columns as their contents, auto margins, justify-items",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}.g{display:grid;width:600px;margin-bottom:10px}i{display:block}</style></head><body><div class=g style='grid-template-columns:1fr min-content auto'><div id=a>x</div><div id=b><i style='width:80px;height:10px'></i></div><div id=c><i style='width:120px;height:10px'></i></div></div><div class=g style='grid-template-columns:auto auto'><div id=d><i style='width:100px;height:10px'></i></div><div id=e><i style='width:200px;height:10px'></i></div></div><div class=g style='grid-template-columns:1fr 1fr'><div id=f><i style='width:400px;height:10px'></i></div><div id=h>x</div></div><div class=g style='grid-template-columns:300px 300px;justify-items:center'><div id=j style='width:100px;height:10px'></div><div id=k style='width:50px;height:10px;justify-self:end'></div><div id=l style='width:60px;height:10px;margin-left:auto;margin-right:0'></div><div id=m style='width:60px;margin:0 auto;height:10px'></div></div></body></html>",
     {'a': [0, 0, 400, 20], 'b': [400, 0, 80, 20], 'c': [480, 0, 120, 20], 'd': [0, 30, 250, 10], 'e': [250, 30, 350, 10], 'f': [0, 50, 400, 20], 'h': [400, 50, 200, 20], 'j': [100, 80, 100, 10], 'k': [550, 80, 50, 10], 'l': [240, 90, 60, 10], 'm': [420, 90, 60, 10]}),
    ("position: absolute: by the edges of the nearest box with a position, or of the page; it takes no room",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}</style></head><body><p>x</p><div id=a style='position:relative;width:400px;height:200px;margin:10px 50px;border:5px solid red;padding:10px'><div id=b style='position:absolute;top:0;left:0;width:50px;height:20px'></div><div id=c style='position:absolute;right:10px;bottom:20px;width:50px;height:30px'></div><div id=d style='position:absolute;left:20px;right:30px;top:50%;height:10px'></div><div><div id=e style='position:absolute;left:10%;top:40px;width:50%;height:10px;margin:3px'></div></div><p id=f>x</p></div><p id=g>x</p><div id=h style='position:absolute;top:7px;right:0;width:90px;height:11px'></div></body></html>",
     {'a': [50, 30, 430, 230], 'b': [55, 35, 50, 20], 'c': [415, 205, 50, 30], 'd': [75, 145, 370, 10], 'e': [100, 78, 210, 10], 'f': [65, 45, 400, 20], 'g': [0, 270, 1010, 20], 'h': [920, 7, 90, 11]}),
    ("position: absolute with no edges: where it would have stood; in a flex row it is no item; in a box with nothing else",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}</style></head><body><p>x</p><div id=a style='position:absolute;width:80px;height:30px'></div><p id=b>x</p><div style='display:flex;width:500px;position:relative'><div id=c style='position:absolute;right:0;top:0;width:40px;height:9px'></div><div id=d style='flex:1'>x</div><div id=e style='flex:1'>x</div></div><div id=f style='position:relative;margin:15px 0'><div id=h style='position:absolute;top:2px;left:3px;width:20px;height:20px'></div></div><p id=g>x</p><div style='display:flex;align-items:center;height:100px;width:500px'><div id=i style='width:100px;height:20px;position:relative'><div id=j style='position:absolute;top:100%;left:0;min-width:150px;height:25px'></div></div></div></body></html>",
     {'a': [0, 20, 80, 30], 'b': [0, 20, 1010, 20], 'c': [460, 40, 40, 9], 'd': [0, 40, 250, 20], 'e': [250, 40, 250, 20], 'f': [0, 75, 1010, 0], 'h': [3, 77, 20, 20], 'g': [0, 75, 1010, 20], 'i': [0, 135, 100, 20], 'j': [0, 155, 150, 25]}),
    ("position: relative: moved, and what is in it, its room kept",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}</style></head><body><div id=a style='position:relative;top:12px;left:30px;width:200px'><p id=b>x</p></div><div id=c style='position:relative;bottom:5px;right:-7px;width:100px'>x</div><p id=d>x</p><div id=e style='position:sticky;top:40px'>x</div></body></html>",
     {'a': [30, 12, 200, 20], 'b': [30, 12, 200, 20], 'c': [7, 15, 100, 20], 'd': [0, 40, 1010, 20], 'e': [0, 60, 1010, 20]}),
    ("grid: rows of a set height, by shares, in a box with a height; a page with its foot at the bottom",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}.g{display:grid;width:600px;margin-bottom:10px}</style></head><body><div class=g style='height:200px;grid-template-rows:30px 1fr 3fr'><div id=a>x</div><div id=b>x</div><div id=c>x</div></div><div class=g style='min-height:150px;grid-template-rows:auto 1fr auto'><div id=d>x</div><div id=e>x</div><div id=f>x</div></div><div class=g style='grid-template-rows:minmax(40px,auto) 25px'><div id=h>x</div><div id=i>x</div><div id=j>x</div></div><div class=g style='height:100px;place-items:center'><div id=k style='width:50px;height:20px'></div></div></body></html>",
     {'a': [0, 0, 600, 30], 'b': [0, 30, 600, 42], 'c': [0, 72, 600, 128], 'd': [0, 210, 600, 20], 'e': [0, 230, 600, 110], 'f': [0, 340, 600, 20], 'h': [0, 370, 600, 40], 'i': [0, 410, 600, 25], 'j': [0, 435, 600, 20], 'k': [275, 505, 50, 20]}),
    ("<details>: shut, only its summary; open, all of it",
     "<html><head><style>html{background:#fff}body{margin:0;font-size:16px;line-height:20px}[id]{background:#ccd}p{margin:0}</style></head><body><details id=a><summary id=b>x</summary><p id=no>y</p></details><details id=c open><summary id=d>x</summary><p id=e>y</p></details><p id=f>x</p></body></html>",
     {'a': [0, 0, 1010, 20], 'b': [0, 0, 1010, 20], 'c': [0, 20, 1010, 40], 'd': [0, 20, 1010, 20], 'e': [0, 40, 1010, 20], 'f': [0, 60, 1010, 20]}),
]


def case(i):
    try:
        _, page, want = CASES[i][:3]; p = Page(page)
        return [(p.box.get(k) == w, f"#{k}: {p.box.get(k)}" + ("" if p.box.get(k) == w else f", wanted {w}")) for k, w in want.items()]
    except Exception as e:
        return [(False, f"{type(e).__name__}: {e}")]


def clicks():
    """a click on a <summary>, on what lies on top; names for characters in the words and in alt="" """
    page = P("", "<details><summary id=a>x</summary><p id=b>y</p></details><p id=c>x</p>")
    p = Page(page); yield "b" not in p.box and p.box["c"] == [0, 20, 1010, 20], "<details> is shut"
    p = Page(page, (3, 8)); yield p.q(lab("DIDSUMM")) == 1 and p.box["b"] == [0, 20, 1010, 20] and p.box["c"] == [0, 40, 1010, 20], "a click on its summary: open"
    p = Page(page.replace("<details>", "<details open>"), (3, 8)); yield "b" not in p.box and p.box["c"][1] == 20, "another: shut"
    p = Page(page, (3, 28)); yield p.q(lab("DIDSUMM")) == 0 and "b" not in p.box, "a click elsewhere: nothing"
    page = P("", "<div style='position:absolute;top:0;left:0;width:200px;height:40px;background:#fff'>%s</div><p><a href=u>a link below it</a></p>")
    yield Page(page % "words", (20, 8)).q(lab("ATLINK")) == 0, "a link that something lies on cannot be clicked"
    p = Page(page % "<a href=v>top</a>", (10, 8)); r = p.q(lab("ATLINK")); yield r and p.cstr(p.q(r + 16)) == "top", "one in what lies on top can"
    t = " ".join(x[2] for x in Page(P("", "<p>a &equiv; b &Omega;&#x3b1; &nosuch; &</p><img alt='x &amp; y &rarr; &quot;z&quot;'>")).text)
    yield "a \u2261 b \u03a9\u03b1 &nosuch; &" in t and '[x & y \u2192 "z"]' in t, f"&names;: {t}"


def chromium():
    ask = [[page, list(want)] for _, page, want in (c[:3] for c in CASES)]
    js = """const A=%s;const out=[];for(const [page,ids] of A){const f=document.createElement('iframe');f.style='width:1010px;height:768px;border:0';document.body.append(f);
const d=f.contentDocument;d.open();d.write('<!DOCTYPE html>'+page.replace('<style>','<style>::-webkit-scrollbar{display:none}'));d.close();const r={};
for(const e of ids){const b=d.getElementById(e).getBoundingClientRect();r[e]=[b.x,b.y,b.width,b.height]}out.push(r);f.remove()}
const pre=document.createElement('pre');pre.id='out';pre.textContent=JSON.stringify(out);document.body.append(pre)""" % json.dumps(ask).replace("</", "<\\/")
    with tempfile.TemporaryDirectory() as d:
        open(d + "/a.html", "w").write(f"<!DOCTYPE html><body><script>{js}</script>")
        out = subprocess.run(["chromium", "--headless", "--no-sandbox", "--disable-gpu", "--dump-dom", "--window-size=1100,900", "file://" + d + "/a.html"], capture_output=True, text=True).stdout
    return json.loads(H.unescape(re.search(r'<pre id="out">(.*?)</pre>', out, re.S)[1]))


if __name__ == "__main__":
    t0, bad = time.time(), 0
    if "--chromium" in sys.argv:
        for c, got in zip(CASES, chromium()):
            for k, w in c[2].items():
                if any(abs(a - b) > 1 for a, b in zip(got[k], w)): print(f"  Chromium has {c[0][:40]!r} #{k} at {[round(v, 1) for v in got[k]]}, here {w}")
    with multiprocessing.Pool(max(1, min(len(CASES), (os.cpu_count() or 2) - 2))) as pool:
        for c, res in zip(CASES, pool.imap(case, range(len(CASES)))):
            print(c[0])
            for good, text in res:
                print(("  ok    " if good else "  FAIL  ") + text); bad += not good
    print("clicks and characters")
    for good, text in clicks():
        print(("  ok    " if good else "  FAIL  ") + text); bad += not good
    print(f"({time.time() - t0:.0f} s)\n{'all passed' if not bad else f'{bad} FAILED'}")
    sys.exit(1 if bad else 0)
