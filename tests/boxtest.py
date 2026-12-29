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
  K 0 __BR_PLAIN T __CS_NEWPAGE C __BR_PARSE C __BR_LAYOUT C H
""", "<boxtest>")
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)


def lab(n): return addrs[prog.labels[n]]


class Page:
    def __init__(self, page):
        em = self.em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), video=(W, HH))
        src = page.encode("utf-8") + b"\0"
        em.mem[BR_SRC:BR_SRC + len(src)] = src
        why = em.run(1_000_000_000)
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
]


def case(i):
    try:
        _, page, want = CASES[i][:3]; p = Page(page)
        return [(p.box.get(k) == w, f"#{k}: {p.box.get(k)}" + ("" if p.box.get(k) == w else f", wanted {w}")) for k, w in want.items()]
    except Exception as e:
        return [(False, f"{type(e).__name__}: {e}")]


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
    print(f"({time.time() - t0:.0f} s)\n{'all passed' if not bad else f'{bad} FAILED'}")
    sys.exit(1 if bad else 0)
