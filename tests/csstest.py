#!/usr/bin/env python3
"""Checks the browser's style sheets (lib/css.aa):

    python3 tests/csstest.py            against what is written here
    python3 tests/csstest.py --chromium ... and that against Chromium

Each case is a page.  It is parsed into its tree (lib/dom.aa) and
__CS_PREPARE gives every element its style, in the emulator but without
the OS; then the styles of the elements with an id are read out of memory
and compared, property by property.  The answers wanted were written by
hand from the CSS rules; with --chromium a real browser is asked the same
questions about the same pages (its window made 1024 x 720 as here), so
the answers themselves are checked too.
"""
import html as H, io, json, multiprocessing, os, re, struct, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

BR_SRC = 0x7A00000
bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


SRC = open(os.path.join(ROOT, "lib/css.aa"), encoding="utf-8").read()
SO = {m[1]: int(m[2]) for m in re.finditer(r"^\.const (SO_\w+)\s+(\d+)", SRC, re.M)}
DI = {int(m[2]): m[1] for m in re.finditer(r"^\.const DI_(\w+)\s+(\d+)", SRC, re.M)}
prog = C.assemble("MAIN B\n:MAIN\n K 0 __BR_PLAIN T __CS_NEWPAGE C __BR_PARSE C __CS_PREPARE C\nH\n", "<csstest>")
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
AUTO = 0x7FFFFFFF00000000


def lab(n): return addrs[prog.labels[n]]


class Page:
    def __init__(self, page):
        em = self.em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
        src = page.encode("utf-8")
        em.mem[BR_SRC:BR_SRC + len(src) + 1] = src + b"\0"
        why = em.run(3_000_000_000)
        assert why == "halted", why
        self.els = {}
        self.walk(self.q(lab("__DM_ROOT")))

    def q(self, a): return struct.unpack_from("<q", self.em.mem, a)[0]
    def cstr(self, a): return bytes(self.em.mem[a:self.em.mem.index(0, a)]).decode("utf-8", "replace")

    def walk(self, n):
        if self.q(n) & 255 == 1:
            a = self.q(n + 40)
            while a:
                if self.cstr(self.q(a + 8)) == "id" and self.q(a + 16): self.els[self.cstr(self.q(a + 16))] = self.q(n + 56)
                a = self.q(a)
        k = self.q(n + 16)
        while k:
            self.walk(k); k = self.q(k + 24)

    def get(self, el, prop):
        s = self.els[el]
        v = lambda n: self.q(s + SO["SO_" + n])
        L = lambda x: "auto" if x == AUTO else self.length(x)
        side = {"top": "T", "right": "R", "bottom": "B", "left": "L"}
        rgb = lambda c: "none" if c < 0 else f"#{c:06x}"
        if prop == "color": return rgb(v("COL"))
        if prop == "background-color": return rgb(v("BG"))
        if prop == "behind": return rgb(v("EBG"))
        if prop == "font-size": return f"{v('FS') // 100}px"
        if prop == "font-weight": return "bold" if v("BOLD") else "normal"
        if prop == "font-style": return "italic" if v("ITAL") else "normal"
        if prop == "text-align": return ["left", "center", "right", "center"][v("ALIGN")]
        if prop == "white-space": return ["normal", "nowrap", "pre", "pre-wrap"][v("WS")]
        if prop == "visibility": return "hidden" if v("VIS") else "visible"
        if prop == "text-decoration": return {0: "none", 2: "underline", 0x40: "line-through"}[v("DECO")]
        if prop == "text-transform": return ["none", "uppercase", "lowercase", "capitalize"][v("CASE")]
        if prop == "line-height": x = v("LH"); return "normal" if not x else f"{x / 100:g}px" if x > 0 else f"{-x / 1000:g}"
        if prop == "display": return DI[v("DISP")].lower()
        if prop == "box-sizing": return "border-box" if v("BOX") else "content-box"
        m = re.fullmatch(r"(margin|padding)-(\w+)", prop)
        if m: return L(v(m[1][0].upper() + side[m[2]]))
        m = re.fullmatch(r"border-(\w+)-(width|color)", prop)
        if m: return f"{v('B' + side[m[1]])}px" if m[2] == "width" else rgb(v("BC" + side[m[1]]))
        return L(v({"width": "W", "max-width": "MAXW", "min-width": "MINW", "height": "H", "flex-basis": "BASIS", "column-gap": "GAPC", "row-gap": "GAPR"}[prop])) \
            if prop not in ("flex-grow", "flex-shrink") else f"{v('GROW' if prop == 'flex-grow' else 'SHRINK') / 1000:g}"

    def length(self, x):
        px = (x & 0xFFFFFFFF) - ((x & 0x80000000) << 1); pc = (x - px) >> 32
        return f"{px}px" if not pc else f"{pc / 1000:g}%" + (f"{px:+d}px" if px else "")


P = lambda css, body: f"<html><head><style>{css}</style></head><body>{body}</body></html>"
# (what, page, {element: {property: value}})
CASES = [
    ("oklch(), oklab(), color(), color-mix(), light-dark() with brackets in it",
     P("#a{background-color:oklch(25% 0.005 252deg)}#b{background-color:oklch(0.7 0.15 30)}#c{background-color:oklab(60% -0.1 0.1)}#d{background-color:color(srgb 1 0.5 0)}#e{background-color:color-mix(in srgb, red 25%, blue)}#f{background-color:light-dark(rgb(1,2,3),rgb(4,5,6))}#g{background-color:color-mix(in oklab, #fff, #000 20%)}",
       "".join(f"<p id={k}>x</p>" for k in "abcdefg")),
     {"a": {"background-color": "#202224"}, "b": {"background-color": "#ed7665"}, "c": {"background-color": "#599233"}, "d": {"background-color": "#ff8000"}, "e": {"background-color": "#4000bf"}, "f": {"background-color": "#010203"}, "g": {"background-color": "#cccccc"}}),
    ("what must be around the element, in every way of writing it (__CS_AROUND)",
     "<style>#o .m > ul li a{color:#010101}div.x + p b{color:#020202}h1 ~ div .q i{color:#030303}.no li a{color:#ff0000}"
     "[data-a=\"b c\"] u{color:#040404}.z:not(.y) > s{color:#050505}.a\\:b em{color:#060606}:is(.k, .no) tt{color:#070707}"
     ".far .e q{color:#f8f8f8}.o li .g + a{color:#090909}h1 b{color:#ff0000}.far q{background-color:#0a0a0a}</style>"
     "<body><div id=o><div class='l m'><ul><li><a id=a>x</a></ul></div></div><h1>h</h1><div class=x>x</div><p><b id=b>x</b></p>"
     "<div><span class=q><i id=c>x</i></span></div><div data-a='b c'><u id=d>x</u></div><div class=z><s id=e>x</s></div>"
     "<div class='a:b'><em id=f>x</em></div><div class=k><tt id=g>x</tt></div>"
     "<div class=far>" + "<div>" * 140 + "<div class=e><q id=h>x</q></div>" + "</div>" * 140 + "</div>"
     "<div class=no><p>x</p></div><ul class=o><li><i class=g>x</i><a id=i>x</a></ul></body>",
     {"a": {"color": "#010101"}, "b": {"color": "#020202"}, "c": {"color": "#030303"}, "d": {"color": "#040404"}, "e": {"color": "#050505"},
      "f": {"color": "#060606"}, "g": {"color": "#070707"}, "h": {"color": "#f8f8f8", "background-color": "#0a0a0a"}, "i": {"color": "#090909"}}),
    ("the cascade: specificity before order, order when it is equal, !important over both, style= over rules",
     P("p.x{color:#0000ff} p{color:#ff0000} #a{color:green} .y{color:teal} .z{color:olive} #d{color:red} div p{color:#123456 !important}",
       "<p id=a class=x>1</p><p id=b class=x>2</p><p id=c class='y z'>3</p><p id=e style='color:#abcdef'>4</p><div><p id=d style='color:red'>5</p></div>"),
     {"a": {"color": "#008000"}, "b": {"color": "#0000ff"}, "c": {"color": "#808000"}, "e": {"color": "#abcdef"}, "d": {"color": "#123456"}}),
    ("inherited, and not",
     P("#a{color:#333;font-size:20px;border:2px solid red;text-align:center;white-space:pre;width:300px} #c{color:inherit;border:inherit} #d{color:initial}",
       "<div id=a>x<span id=b>y</span><a href=x id=c>z</a><p id=d>w</p></div>"),
     {"a": {"border-top-width": "2px", "border-left-color": "#ff0000", "width": "300px"},
      "b": {"color": "#333333", "font-size": "20px", "text-align": "center", "white-space": "pre", "border-top-width": "0px", "width": "auto"},
      "c": {"color": "#333333", "text-decoration": "underline"}, "d": {"text-align": "center"}}),
    ("selectors: groups, > + ~, attributes, :nth-child, :not, :is, :where",
     P("ul>li,ol>li{color:#010101} li+li{color:#020202} li:nth-child(2n+3){color:#030303} [data-k='v']{color:#040404} li:not(.n):last-child{color:#050505}"
       " :where(#w){color:#060606} span{color:#070707} :is(em,i) b{color:#080808} h2 ~ p{color:#090909} p:hover,p::before{color:#0a0a0a}",
       "<ul><li id=a>1<li id=b>2<li id=c>3<li id=d>4</ul><i data-k=v id=e>x<b id=f>y</b></i><span id=w>s</span><h2>h</h2><i>i</i><p id=g>p</p>"),
     {"a": {"color": "#010101"}, "b": {"color": "#020202"}, "c": {"color": "#030303"}, "d": {"color": "#050505"}, "e": {"color": "#040404"},
      "f": {"color": "#080808", "font-weight": "bold"}, "w": {"color": "#070707"}, "g": {"color": "#090909"}}),
    ("names with backslashes in them (md:w-1/2, 2xl)",
     P(r".md\:w-1\/2{width:50%} .\32xl{color:#123123} .w-\[3px\]{width:3px}", "<p id=a class='md:w-1/2 2xl'>x</p><p id=b class='w-[3px]'>y</p>"),
     {"a": {"width": "50%", "color": "#123123"}, "b": {"width": "3px"}}),
    ("lengths: em of the element, rem, pt, %, vw; font sizes of the parent",
     P("html{font-size:20px} #a{font-size:1.5em;margin:1em 2rem;padding:12pt 5% 0 auto} #b{font-size:50%;width:10em;height:10vh} #c{font-size:larger;width:25vw} #e{font:bold 14px/1.5 Arial, sans-serif}",
       "<div id=a><p id=b>x</p><p id=c>y</p></div><p id=e>z</p>"),
     {"a": {"font-size": "30px", "margin-top": "30px", "margin-right": "40px", "margin-bottom": "30px", "margin-left": "40px"},
      "b": {"font-size": "15px", "width": "150px", "height": "72px"}, "c": {"font-size": "36px", "width": "256px"},
      "e": {"font-size": "14px", "font-weight": "bold", "line-height": "1.5"}}),
    ("calc, min, max, clamp",
     P("#a{width:calc(100% - 2 * 20px);margin-left:calc((10px + 1em) / 2);height:calc(3 * (2px + 1px))} #b{width:min(100%, 600px);height:max(10px, 1em, 3px)}"
       " #c{width:clamp(100px, 50vw, 300px);max-width:min(300px, 100%)} #e{width:calc(50% + 25% - 1rem);height:calc(10px * )}", "<p id=a>x</p><p id=b>x</p><p id=c>x</p><p id=e>x</p>"),
     {"a": {"width": "100%-40px", "margin-left": "13px", "height": "9px"}, "b": {"width": "600px", "height": "16px"}, "c": {"width": "300px", "max-width": "300px"},
      "e": {"width": "75%-16px", "height": "auto"}}),
    ("custom properties: inherited, nearest first, fallbacks, one in another, one that is missing",
     P(":root{--c:#112233;--pad:4px 8px;--d:var(--c)} .in{--c:#445566} #a{color:var(--c);padding:var(--pad)} #b{color:var(--c)} #c{color:var(--no, #778899)}"
       " #e{color:var(--d);width:calc(var(--n) * 10px);--n:7} #f{color:#010203;color:var(--no)} #g{color:var(--no, var(--c))}",
       "<p id=a>x</p><div class=in><p id=b>x</p><p id=g>x</p></div><p id=c>x</p><p id=e>x</p>"),
     {"a": {"color": "#112233", "padding-top": "4px", "padding-left": "8px"}, "b": {"color": "#445566"}, "c": {"color": "#778899"}, "e": {"color": "#112233", "width": "70px"},
      "g": {"color": "#445566"}}),
    ("@media, @supports, @layer, @font-face, comments, rules it cannot read",
     P("/* a{ */ #a{color:#111111} @media (max-width:800px){#a{color:#222222}} @media screen and (min-width:60em){#b{color:#333333}} @media print{#b{color:red}}"
       " @media (min-width:400px) and (max-width:1200px), print{#c{color:#444444;}} @media (400px <= width <= 900px){#c{color:red}} @media not all and (width < 500px){#e{color:#555555}}"
       " @supports (display:grid){#f{color:#666666}} @supports not (display:grid){#f{color:red}} @font-face{font-family:x;src:url(a;b)} @layer base{#g{color:#777777}}"
       " @keyframes k{from{color:red}to{color:blue}} #h{color:#888888;;width:;zoom:1;*height:1px;margin-top:5px} ] #x{color:red} #i{color:#999999}"
       " @media (prefers-color-scheme:dark){#i{color:red}} #j{color:#aaaaaa;&:hover{color:red}height:7px}",
       "".join(f"<p id={c}>x</p>" for c in "abcefghij")),
     {"a": {"color": "#111111"}, "b": {"color": "#333333"}, "c": {"color": "#444444"}, "e": {"color": "#555555"}, "f": {"color": "#666666"}, "g": {"color": "#777777"},
      "h": {"color": "#888888", "margin-top": "5px", "height": "auto"}, "i": {"color": "#999999"}, "j": {"color": "#aaaaaa", "height": "7px"}}),
    ("colours: names, #rgb, #rrggbbaa over what is behind, rgb(), hsl()",
     P("body{background:#ffffff} #a{color:rebeccapurple} #b{color:#f0a} #c{background:#00000080} #e{color:rgb(10, 20, 30)} #f{color:rgb(10% 20% 30% / 1)} #g{color:hsl(210, 50%, 40%)}"
       " #h{color:hsla(120deg 100% 25% / 100%)} #i{background:url(x.png) no-repeat #abc} #j{background:linear-gradient(90deg, #102030, #fff)} #k{color:rgba(0,0,0,.5)}",
       "".join(f"<span id={c}>x</span>" for c in "abcefghijk")),
     {"a": {"color": "#663399"}, "b": {"color": "#ff00aa"}, "c": {"behind": "#7f7f7f"}, "e": {"color": "#0a141e"}, "f": {"color": "#1a334d"}, "g": {"color": "#336699"},
      "h": {"color": "#008000"}, "i": {"background-color": "#aabbcc"}, "j": {"background-color": "#102030"}, "k": {"color": "#7f7f7f"}}),
    ("boxes: shorthands and their parts",
     P("#a{margin:1px 2px 3px;padding:4px;border:solid #00ff00;border-left:0;border-bottom:3px dashed #0000ff} #b{margin:0 auto;border-width:1px 2px;border-style:solid none;border-color:red}"
       " #c{padding-inline:6px 7px;margin-block:8px;box-sizing:border-box;max-width:none;min-width:10%} #e{border:thin solid;color:#123456}", "<p id=a>x<p id=b>x<p id=c>x<p id=e>x"),
     {"a": {"margin-top": "1px", "margin-right": "2px", "margin-bottom": "3px", "margin-left": "2px", "padding-left": "4px", "border-top-width": "3px", "border-top-color": "#00ff00",
            "border-left-width": "0px", "border-bottom-width": "3px", "border-bottom-color": "#0000ff"},
      "b": {"margin-left": "auto", "margin-top": "0px", "border-top-width": "1px", "border-right-width": "0px"},
      "c": {"padding-left": "6px", "padding-right": "7px", "margin-top": "8px", "margin-bottom": "8px", "box-sizing": "border-box", "min-width": "10%", "max-width": "auto"},
      "e": {"border-top-width": "1px", "border-top-color": "#123456"}}),
    ("flex: its shorthand, gaps",
     P("div{display:flex} #a{flex:1} #b{flex:none} #c{flex:2 0 30%} #e{flex:1 1 200px} #f{flex:auto} #g{gap:5px 10px}", "<div id=g><p id=a>x<p id=b>x<p id=c>x<p id=e>x<p id=f>x</div>"),
     {"a": {"flex-grow": "1", "flex-shrink": "1", "flex-basis": "0px"}, "b": {"flex-grow": "0", "flex-shrink": "0", "flex-basis": "auto"},
      "c": {"flex-grow": "2", "flex-shrink": "0", "flex-basis": "30%"}, "e": {"flex-basis": "200px"}, "f": {"flex-grow": "1", "flex-basis": "auto"},
      "g": {"display": "flex", "row-gap": "5px", "column-gap": "10px"}}),
    ("the browser's own sheet; attributes that are style, weaker than any rule",
     "<html><style>#r{text-align:right} #s{color:#010101}</style><body bgcolor=#ffffe0 text=navy><h1 id=a>x</h1><b id=b>x</b><p align=center id=c>x</p><p align=center id=r>x</p>"
     "<font color='#ff0000' size=5 id=f>x</font><font color=red id=s>x</font><div hidden id=h>x</div><table><tr><td bgcolor=yellow width=100 id=t>x</td></table><script id=k>1</script>",
     {"a": {"font-size": "32px", "font-weight": "bold", "display": "block", "color": "#000080"}, "b": {"font-weight": "bold", "display": "inline"}, "c": {"text-align": "center"},
      "r": {"text-align": "right"}, "f": {"color": "#ff0000", "font-size": "24px"}, "s": {"color": "#010101"}, "h": {"display": "none"},
      "t": {"display": "tcell"}, "k": {"display": "none"}}),
    ("text that would not be seen on what is behind it", P("#a{color:#fff;background:url(photo.jpg)} #b{color:#fff;background:#000}", "<span id=a>x</span><span id=b>x</span>"),
     {"a": {"color": "#111111"}, "b": {"color": "#ffffff"}}),
    ("taken out of the page and hidden: not there", P(".sr{position:absolute;clip:rect(0,0,0,0)} .off{position:absolute;left:-9999px} .menu{position:absolute;opacity:0} .rel{position:relative;opacity:0}",
       "<p id=a class=sr>x<p id=b class=off>x<p id=c class=menu>x<p id=e class=rel>x"),
     {"a": {"display": "none"}, "b": {"display": "none"}, "c": {"display": "none"}, "e": {"display": "block"}}),
]
PAPERS = [("<p>x</p>", 0x0A0814), (P("p{margin:0}", "x"), 0x0A0814), (P("p{color:#333}", "<p id=a>x"), 0xFFFFFF), (P("body{background:#eef}", "x"), 0xEEEEFF),
          (P("html{background:#123} body{background:#456}", "x"), 0x112233), ("<body bgcolor=silver>x", 0xC0C0C0)]
MANY = P("".join(f".c{i}{{margin-left:{i}px}}\n" for i in range(150)) + "p{color:#333}", "".join(f"<p id=p{i} class='c{i * 7} q'>x</p>" for i in range(20)) + "<p id=x>1</p><p id=y>2</p>")


def case(i):
    """one page, in a process of its own: [(right, what)]"""
    try:
        if i < len(CASES):
            _, page, want = CASES[i]; p = Page(page); out = []
            for el, props in want.items():
                for prop, w in props.items():
                    got = p.get(el, prop); out.append((got == w, f"#{el} {prop}: {got}" + ("" if got == w else f", wanted {w}")))
            return out
        i -= len(CASES)
        if i < len(PAPERS):
            page, want = PAPERS[i]; got = Page(page).q(lab("__CS_PAPER"))
            return [(got == want, f"paper {got:06x} for {page[:60]!r}")]
        p = Page(MANY)
        return [(p.q(lab("__CS_NRULE")) > 150 and p.get("p19", "margin-left") == "133px", f"{p.q(lab('__CS_NRULE'))} rules; the last paragraph's margin {p.get('p19', 'margin-left')}"),
                (p.els["x"] == p.els["y"], "two paragraphs alike: one style")]
    except Exception as e:
        return [(False, f"{type(e).__name__}: {e}")]


if __name__ == "__main__":
    t0 = time.time()
    names = [c[0] for c in CASES] + ["paper: a page with colours of its own is white, one without keeps the browser's"] + [""] * (len(PAPERS) - 1) + ["a longer sheet; equal styles are kept once"]
    with multiprocessing.Pool(max(1, min(len(names), (os.cpu_count() or 2) - 2))) as pool:
        for what, res in zip(names, pool.imap(case, range(len(names)))):
            if what: print(what)
            for good, text in res: ok(good, text)
    print(f"({time.time() - t0:.0f} s)")

    if "--chromium" in sys.argv:
        print("the same questions put to Chromium")
        ask = [[page, {e: list(ps) for e, ps in want.items()}] for _, page, want in CASES[:12]]
        js = """const A=%s;(async()=>{const out=[];for(const [page,want] of A){const f=document.createElement('iframe');f.style='width:1024px;height:720px;border:0';document.body.append(f);
f.contentDocument.open();f.contentDocument.write('<!DOCTYPE html>'+page);f.contentDocument.close();const r={};for(const e in want){r[e]={};const el=f.contentDocument.getElementById(e);
if(el)for(const p of want[e])r[e][p]=f.contentWindow.getComputedStyle(el).getPropertyValue(p==='behind'?'background-color':p==='text-decoration'?'text-decoration-line':p)}out.push(r);f.remove()}
document.body.innerHTML='';const pre=document.createElement('pre');pre.id='out';pre.textContent=JSON.stringify(out);document.body.append(pre)})()""" % json.dumps(ask).replace("</", "<\\/")
        with tempfile.TemporaryDirectory() as d:
            open(d + "/a.html", "w").write(f"<!DOCTYPE html><body><script>{js}</script>")
            out = subprocess.run(["chromium", "--headless", "--no-sandbox", "--disable-gpu", "--dump-dom", "--window-size=1100,900", "file://" + d + "/a.html"], capture_output=True, text=True).stdout
        got = json.loads(H.unescape(re.search(r'<pre id="out">(.*?)</pre>', out, re.S)[1]))

        def norm(v, prop):
            m = re.fullmatch(r"rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)", v)
            if m: return "#%02x%02x%02x" % tuple(map(int, m.groups()[:3])) if m[4] is None else "alpha"
            return {"600": "bold", "700": "bold", "400": "normal"}.get(v, v)
        for (what, _, want), g in zip(CASES, got):
            for el, props in want.items():
                for prop, w in props.items():
                    c = norm(g[el].get(prop, "?"), prop)
                    num = lambda t: float(re.match(r"-?[\d.]+", t)[0]) if re.match(r"-?[\d.]+px$", t) else None
                    same = c == w or (num(c) is not None and num(w) is not None and abs(num(c) - num(w)) < 0.51)
                    if not same: print(f"        differs: {what[:30]!r} #{el} {prop}: Chromium {c}, here {w}")
    print(f"\n{'all passed' if not bad else f'{bad} FAILED'}")
    sys.exit(1 if bad else 0)
