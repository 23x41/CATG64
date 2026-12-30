#!/usr/bin/env python3
"""Checks JavaScript in the browser (lib/jsdom.aa):

    python3 tests/jsdomtest.py             all of it, its parts side by side
    python3 tests/jsdomtest.py os          one part (PARTS)

First, without the OS: a page is parsed into its tree (lib/dom.aa), its
scripts run, then each case runs more JavaScript against it -- finding
elements, attributes, classList, style, textContent and innerHTML, making
and moving nodes, form values, events that bubble and stop, timers -- and
what it prints is compared with what a browser prints.  Then the whole
thing: examples/kernel.aa boots in the emulator, `browse js.html` runs the
page's scripts before laying it out, a link's onclick (Tab, Enter) and a
mouse click on an element change the page and it is laid out again, and a
setTimeout fires while the browser waits for keys; a text box's input and
submit listeners run.  Last (lib/jsnet.aa), `browse net.html` loads a
<script src>, fetches JSON from the disk, and fetches again on a click.
"""
import concurrent.futures, io, os, struct, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


PAGE = '''<html><head><title>Test page</title></head><body>
<div id="main" class="box big"><h1 id="h">Hello <b>world</b></h1>
<ul class="list"><li class="a x">one</li><li class="b">two</li><li class="a">three</li></ul>
<p id="p" style="color: red; display:none">hidden</p>
<a id="lnk" href="/next.html" onclick="window.clicks = (window.clicks||0) + 1; return false">go</a>
<form id="f" action="/s"><input id="t" name="q" value="abc"><input type="checkbox" id="c" checked>
<select id="s"><option value="1">One</option><option value="2" selected>Two</option></select>
<textarea id="ta">some text</textarea></form>
</div>
<script>document.write("<i id=w1>w", "1</i>"); document.write("<script>window.w2 = document.currentScript.tagName<\\/script><u id=w3></u>")</script><script>var log = []; document.addEventListener("DOMContentLoaded", function(){ log.push("dcl") });
window.addEventListener("load", function(){ log.push("load") });</script>
</body></html>'''
CASES = [
    ('var t = s => { try { return document.querySelectorAll(s).length } catch (e) { return e.name } }; console.log(["li:first", "li:eq(1)", "li[", "!x", "a,", "> li", "li:not(:odd)", "[a!=b]", "li:hover", "li::before", "ul > li:not(.a, .b)", "[href=\'a]b\']", "li:nth-child( 2n + 1 )", "#a\\\\:b"].map(t).join(), document.querySelector("ul").querySelectorAll(":scope > li").length)',
     'SyntaxError,SyntaxError,SyntaxError,SyntaxError,SyntaxError,SyntaxError,SyntaxError,SyntaxError,0,0,0,0,2,0 3'),
    ('var s = document.querySelector("#s"), f = document.forms[0]; console.log(s.options.length, s.selectedIndex, s.type, s.options[1].selected, s.selectedOptions[0].value, f.elements.length, f.elements.q.value, document.querySelector("#t").type, document.querySelector("#ta").type); s.selectedIndex = 0; console.log(s.value, s.options[0].selected, s.options[1].index); s.options[1].selected = true; console.log(s.value, {}.toString.call(s), {}.toString.call(document.querySelectorAll("li")))',
     '2 1 select-one true 2 4 abc text textarea\n1 true 1\n2 [object HTMLElement] [object Array]'),
 ('console.log(log.join(","), document.readyState)', 'dcl,load loading'),
 ('var h=document.getElementById("h"); console.log(h.tagName, h.nodeName, h.nodeType, h.id, h.children.length, h.childNodes.length, h.firstChild.nodeType, h.firstChild.data)', 'H1 H1 1 h 1 2 3 Hello '),
 ('console.log(document.getElementById("nope"), document.querySelector("#main .list li:hover"), document.querySelectorAll("li").length)', 'null null 3'),
 ('console.log(document.querySelector("div.box.big > h1 b").textContent, document.querySelectorAll("ul li.a, #h").length, document.querySelector("[href]").id, document.querySelector("a[href=\'/next.html\']").id, document.querySelector("*").tagName)', 'world 3 lnk lnk HTML'),
 ('console.log(document.getElementsByTagName("LI").length, document.getElementsByClassName("a").length, document.getElementById("main").getElementsByTagName("*").length > 5)', '3 2 true'),
 ('var m=document.getElementById("main"); m.className="box"; console.log(m.className, m.getAttribute("class"), m.hasAttribute("id"), m.getAttribute("nope")); m.setAttribute("data-x","7"); console.log(m.getAttribute("data-x")); m.removeAttribute("data-x"); console.log(m.hasAttribute("data-x"))', 'box box true null\n7\nfalse'),
 ('var li=document.querySelector("li"); li.classList.add("y"); li.classList.remove("x"); console.log(li.className, li.classList.contains("a"), li.classList.toggle("a"), li.className, li.classList.length)', 'a y true false y 1'),
 ('var p=document.getElementById("p"); console.log(p.style.color, p.style.display); p.style.display="block"; p.style.backgroundColor="blue"; console.log(p.getAttribute("style")); p.style.color=""; console.log(p.style.cssText)', 'red none\ncolor: red; display: block; background-color: blue;\ndisplay: block; background-color: blue;'),
 ('var h=document.getElementById("h"); h.textContent="New <title>"; console.log(h.textContent, h.innerHTML, h.childNodes.length)', 'New <title> New &lt;title&gt; 1'),
 ('var h=document.getElementById("h"); h.innerHTML="A <i class=\\"q\\">b</i> &amp; c"; console.log(h.innerHTML, "|", h.textContent, h.children[0].tagName, h.querySelector(".q").textContent)', 'A <i class="q">b</i> &amp; c | A b & c I b'),
 ('var ul=document.querySelector("ul"); var li=document.createElement("LI"); li.textContent="four"; ul.appendChild(li); var t=document.createTextNode("zero"); var l0=document.createElement("li"); l0.appendChild(t); ul.insertBefore(l0, ul.firstElementChild); console.log(ul.children.length, ul.firstElementChild.textContent, ul.lastElementChild.textContent, li.parentNode === ul, li.previousElementSibling.textContent)', '5 zero four true three'),
 ('var ul=document.querySelector("ul"); var b=document.querySelector(".b"); ul.removeChild(b); console.log(ul.children.length, b.parentNode); document.querySelector("li").remove(); console.log(ul.textContent)', '2 null\nthree'),
 ('console.log(document.getElementById("t").value, document.getElementById("c").checked, document.getElementById("s").value, document.getElementById("ta").value)', 'abc true 2 some text'),
 ('var t=document.getElementById("t"); t.value="xyz"; document.getElementById("c").checked=false; document.getElementById("s").value="1"; console.log(t.value, t.getAttribute("value"), document.getElementById("c").checked, document.getElementById("s").value)', 'xyz xyz false 1'),
 ('var a=document.getElementById("lnk"); a.click(); a.click(); console.log(window.clicks, typeof a.onclick)', '2 function'),
 ('var n=0; var d=document.getElementById("main"); d.addEventListener("click", function(e){ n++; console.log("bubbled", e.type, e.target.id, this.id, e.currentTarget.id) }); document.getElementById("h").click(); console.log(n)', 'bubbled click h main main\n1'),
 ('var d=document.getElementById("main"); d.onclick=function(e){ console.log("set by property", e.target.tagName) }; document.querySelector("b").click(); d.onclick=null; document.querySelector("b").click(); console.log("done")', 'set by property B\ndone'),
 ('function f(e){ console.log("no") } var h=document.getElementById("h"); h.addEventListener("click", f); h.removeEventListener("click", f); h.addEventListener("click", function(e){ e.stopPropagation(); console.log("stopped") }); document.getElementById("main").addEventListener("click", function(){ console.log("should not") }); h.click()', 'stopped'),
 ('console.log(document.body.tagName, document.documentElement.tagName, document.head.firstElementChild.tagName, document.title); document.title="New"; console.log(document.title)', 'BODY HTML TITLE Test page\nNew'),
 ('console.log(window.log === log, window.document === document, typeof window.setTimeout, navigator.userAgent); window.zz = 5; console.log(zz)', 'true true function CATG64 browse\n5'),
 ('var id=setTimeout(function(){}, 100); var id2=setInterval(function(){}, 50); clearTimeout(id); clearInterval(id2); console.log(id, id2, typeof requestAnimationFrame)', '1 2 function'),
 ('var m=document.getElementById("main"); console.log(m.contains(document.querySelector("b")), document.querySelector("b").closest(".box").id, document.querySelector("li").matches("ul > .a"), m.matches("p"))', 'true main true false'),
 ('document.getElementById("h").append("x", document.createElement("hr")); console.log(document.getElementById("h").innerHTML)', 'Hello <b>world</b>x<hr>'),
 ('console.log(w2, document.currentScript, document.getElementById("w1").textContent, document.getElementById("w1").nextSibling.tagName, document.getElementById("w3").nextSibling.tagName); document.write("no")', 'SCRIPT null w1 SCRIPT SCRIPT'),
 ('window.onerror = (m, s, l, c, e) => console.log("told", m, s, l, c, e.message); window.addEventListener("error", e => console.log("event", e.lineno, e.error.name));\nsetTimeout(() => { null.x }, 10)', 'Uncaught TypeError: cannot read a property of undefined or null: x (line 2, column 25)\nevent 2 TypeError\ntold Uncaught TypeError: cannot read a property of undefined or null: x  2 25 cannot read a property of undefined or null: x'),
 ('window.addEventListener("unhandledrejection", e => console.log("reason", e.reason)); Promise.reject(7); Promise.reject(8).catch(() => 0); (async () => { throw 9 })()', 'Uncaught (in promise) 7\nreason 7\nUncaught (in promise) 9\nreason 9'),
 ('try { document.getElementById("h").appendChild({}) } catch(e) { console.log(e.name) }', 'TypeError'),
 ('(async () => { await new Promise(r => setTimeout(r, 5000)); document.title = "waited"; console.log("after", document.title) })()', 'after waited'),
 ('document.getElementById("h").addEventListener("click", function(){ throw new Error("boom") }); document.getElementById("h").addEventListener("click", function(){ console.log("second still runs") }); document.getElementById("h").click()', 'Uncaught Error: boom (line 1, column 78)\nsecond still runs'),
 ('var m=document.getElementById("main"); m.dataset.fooBar="7"; console.log(m.getAttribute("data-foo-bar"), m.dataset.fooBar, m.dataset.nope)', '7 7 undefined'),
 ('var h=document.getElementById("h"), got=[]; h.addEventListener("hey", e => got.push("h:"+e.detail+":"+(e.target===h))); document.body.addEventListener("hey", e => got.push("body")); h.dispatchEvent(new CustomEvent("hey",{detail:1})); h.dispatchEvent(new CustomEvent("hey",{detail:2,bubbles:true})); console.log(got.join(","))', 'h:1:true,h:2:true,body'),
 ('var h=document.getElementById("h"); h.addEventListener("x", e => e.preventDefault()); var e=new Event("x",{cancelable:true}); console.log(h.dispatchEvent(e), e.defaultPrevented, e instanceof Event, h instanceof HTMLElement)', 'false true true true'),
 ('var s=[]; window.addEventListener("popstate", e => s.push(e.state)); history.pushState({a:1},"","/x"); history.pushState({a:2},"","/y"); history.back(); console.log(history.length, JSON.stringify(history.state), JSON.stringify(s))', '3 {"a":1} [{"a":1}]'),
 ('var x=new XMLHttpRequest(), seen=[]; x.onreadystatechange=()=>seen.push(x.readyState); x.onloadend=()=>console.log("end", seen.join(","), typeof x.status); x.open("GET","nope.txt"); x.send()', 'end 1,4 number'),
 ('localStorage.setItem("v","1"); console.log(localStorage.getItem("v"), typeof Date.now(), new Date(0).toISOString())', '1 number 1970-01-01T00:00:00.000Z'),
 ('var q=s=>document.querySelector(s).textContent, n=s=>document.querySelectorAll(s).length; console.log(q("li:first-child"), q("li:last-child"), q("li:nth-child(2)"), n("li:nth-child(odd)"), n("li:nth-child(2n+1)"), n("li:nth-child(-n+2)"), q("li:nth-last-child(1)"), q("li:not(.a)"), n("li:not(.a, .b)"), n("ul > li + li"), n("h1 ~ ul"), n("h1 ~ li"), q("#h + ul li"))', 'one three two 2 2 2 three two 0 2 1 0 one'),
 ('console.log(matchMedia("(min-width: 600px)").matches, matchMedia("(max-width:600px)").matches, matchMedia("print").matches, new Intl.NumberFormat().format(1234567.5))', 'true false false 1,234,567.5'),
 ('var i=s=>(document.querySelector(s)||{id:"none"}).id; console.log(i("[class^=bo]"), i("[class*=\'ig\']"), i("[href$=\'.html\']"), i("[class~=big]"), i("[class|=box]"), i("[href^=x]"), i("input:checked"), document.querySelectorAll("li:is(.b, .x)").length, document.querySelector(":root").tagName, document.querySelector("ul:empty"), document.querySelector("option:nth-of-type(2)").value, i("form > :first-child"), i("input:not([type])"), document.getElementById("t").matches("form :first-child:not(:checked)"))', 'main main lnk main none none c 2 HTML null 2 t t true'),
 # what lib/jsweb.js adds for libraries such as jQuery: fragments, cloneNode, outerHTML, attributes ...
 ('var f=document.createDocumentFragment(); f.appendChild(document.createElement("i")); f.appendChild(document.createElement("b")); var m=document.getElementById("main"), n=m.children.length; m.appendChild(f); console.log(f.nodeType, m.children.length-n, f.childNodes.length, m.lastElementChild.tagName); var c=document.getElementById("p").cloneNode(true); console.log(c.id, c.textContent, c.parentNode, c.outerHTML); var h=document.getElementById("h"), p=document.getElementById("p"); console.log(h.compareDocumentPosition(p), p.compareDocumentPosition(h), m.compareDocumentPosition(h), h.ownerDocument===document, document.ownerDocument, window.getComputedStyle===getComputedStyle, document.getElementById("c").attributes.map(function(a){return a.name}).join(), document.getElementById("t").defaultValue)',
  '11 2 0 B\np hidden null <p id="p" style="color: red; display:none">hidden</p>\n4 2 20 true null true type,id,checked abc'),
 # a script's top-level this is the window (Underscore and Backbone: (function(){ var root = this ... }).call(this))
 ('console.log(this === window, (function(){ return this }).call(this) === window, (() => this)() === window)', 'true true true'),
 # navigator: what SWFObject and whatsmybrowser.org read
 ('console.log(navigator.platform.toLowerCase(), navigator.languages[0], navigator.cookieEnabled, navigator.plugins.length, typeof navigator.mimeTypes["application/x-shockwave-flash"])', 'catg64 en true 0 undefined'),
]


# ---------------------------------------------------------------------
ONLY = os.environ.get("JSDT_ONLY")              # JSDT_ONLY=text: only the cases with it, and not the OS part
PARTS = ["dom0", "dom1", "dom2", "dom3", "arena", "arena256", "os", "net", "mod"]
if len(sys.argv) < 2:                           # each part in a process of its own, a few at a time
    with concurrent.futures.ThreadPoolExecutor(max(1, min(len(PARTS), (os.cpu_count() or 2) - 1))) as pool:
        for r in pool.map(lambda p: subprocess.run([sys.executable, os.path.abspath(__file__), p], capture_output=True, text=True), PARTS[:4] if ONLY else PARTS):
            print(r.stdout + r.stderr, end="", flush=True)
            bad += r.returncode != 0
    print(f"parts with failures: {bad}")
    sys.exit(1 if bad else 0)
PART = sys.argv[1]


def done():
    print(f"{PART}: failures: {bad}", flush=True)
    sys.exit(1 if bad else 0)


print(f"{PART}: " + ("scripts in the browser, in the OS (1024x768)" if PART in ("os", "net", "mod") else "the DOM from JavaScript, without the OS"))
BR_SRC, JS_SRC = 0x7A00000, 0x7000000
prog = C.assemble("""MAIN B
:MAIN
  K 0 __BR_PLAIN T __BR_PARSE C __JSD_PAGE C
  __JSD_ON F N DONE *
  K 1 __JSD_LOADING T
  K 0x7000000 __JS_SRCCOPY C __JSD_IN C __JS_RUNSRC __JS_PROTECT C N OKAY * __JS_UNCAUGHT C
:OKAY
  __JSD_OUT C
  __TICKS F K 600 A __TICKS T __JSD_TICK C       # six seconds later: timers
:DONE
  H
""", "<jsdomtest>")
for js, want in CASES[int(PART[3])::4] if PART.startswith("dom") else []:
    if ONLY and ONLY not in js: continue
    out = io.BytesIO()
    em = C.Emulator(prog.items, out=out, inp=io.BytesIO())
    b = PAGE.encode() + b"\0"; em.mem[BR_SRC:BR_SRC + len(b)] = b
    j = js.encode() + b"\0"; em.mem[JS_SRC:JS_SRC + len(j)] = j
    why = em.run(1_500_000_000)
    got = out.getvalue().decode("utf-8", "replace").strip("\n")
    ok(why == "halted" and got == want, f"{js[:90]}" + ("" if got == want else f"\n          want {want!r}\n          got  {got!r} ({why})"))

# ---------------------------------------------------------------------
if PART.startswith("dom"): done()

# A page whose scripts fill the arena: each one that does not fit is a
# RangeError like any script's, and the page still loads (the machine
# used to halt: "js: uncaught exception").
BIG = "var a=[" + "0," * 50000 + "0]"
page = ("<html><body><script>console.log('s0')</script><script>" + BIG + "</script><script>" + BIG +
        "</script><script>/*" + "x" * 2000 + "*/ console.log('s3')</script></body></html>")
bigprog = C.assemble("""MAIN B
:MAIN
  K 0 __BR_PLAIN T __BR_PARSE C __JSD_PAGE C
  "PAGE DONE" CR H
""", "<jsdomtest-big>")
if PART == "arena":
    out = io.BytesIO()
    em = C.Emulator(bigprog.items, out=out, inp=io.BytesIO())
    b = page.encode() + b"\0"; em.mem[BR_SRC:BR_SRC + len(b)] = b
    why = em.run(3_000_000_000)
    got = out.getvalue().decode("utf-8", "replace")
    ok(why == "halted" and "PAGE DONE" in got and "uncaught exception" not in got and "script too big" in got,
       "scripts too big for the arena are RangeErrors, and the page still loads")
if PART == "arena256":
    # With 256 MB of RAM the tokens and the arena are above 128 MB, and big: the same scripts run.
    mem0 = C.EMU_MEM
    C.EMU_MEM = 256 << 20
    page = page.replace("<script>" + BIG + "</script>", "<script>" + BIG + "; console.log('big ran')</script>")
    out = io.BytesIO()
    em = C.Emulator(bigprog.items, out=out, inp=io.BytesIO())
    b = page.encode() + b"\0"; em.mem[BR_SRC:BR_SRC + len(b)] = b
    why = em.run(6_000_000_000)
    C.EMU_MEM = mem0
    got = out.getvalue().decode("utf-8", "replace")
    ok(why == "halted" and got.count("big ran") == 2 and "s3" in got and "script too big" not in got,
       "with 256 MB of RAM the big arena takes them all")
    done()

if PART == "arena":
    # An exception that gets out of the scripts' own __JS_PROTECT (a fault in
    # lib/jsdom.aa or lib/js.aa) is caught by __JSD_GUARD: it is shown, the
    # page's scripts stop, and the machine goes on instead of halting.
    guardprog = C.assemble("""MAIN B
:MAIN
      K 0 __BR_PLAIN T __BR_PARSE C __JSD_PAGE C
      "ON " __JSD_ON F __PUTU C CR
      K 0 THROWER __JSD_GUARD C
      "GOT PAST, ON " __JSD_ON F __PUTU C CR H
    :THROWER
      ! &"forced from outside" &"TypeError" __JS_ERRTHROW B
    """, "<jsdomtest-guard>")
    out = io.BytesIO()
    em = C.Emulator(guardprog.items, out=out, inp=io.BytesIO())
    b = PAGE.encode() + b"\0"; em.mem[BR_SRC:BR_SRC + len(b)] = b
    why = em.run(1_500_000_000)
    got = E.ANSI.sub("", out.getvalue().decode("utf-8", "replace"))
    ok(why == "halted" and "ON 1" in got and "TypeError: forced from outside" in got and "GOT PAST, ON 0" in got
       and "uncaught exception" not in got,
       "an exception that escapes the scripts is shown, scripts stop, the machine goes on" + ("" if "GOT PAST" in got else f"\n          got {got!r} ({why})"))
    done()

W, H = 1024, 768
DISK = E.disk_of("tests/browse/js.html", "tests/browse/page2.html", "tests/browse/net.html",
                 "tests/browse/lib.js", "tests/browse/data.json", "tests/browse/mod.html", "tests/browse/mod")
items, _, _ = C.load_program(E.KERNEL)
meta = C.load_program.meta
bundle = C.build_bundle(meta.builtins)


class Feed:
    def __init__(self): self.buf = b""
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


feed, out = Feed(), io.BytesIO()
em = C.Emulator(items, out=out, inp=feed, timer=5000, disk=DISK, bundle=bundle, video=(W, H))
steps = 0


def text(): return E.ANSI.sub("", out.getvalue().decode("latin-1").replace("\r", ""))


def until(marker, budget=4_000_000_000, after=0):
    global steps
    end = steps + budget
    while marker not in text()[after:] and steps < end:
        steps += 5_000_000
        why = em.run(steps)
        if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}\n{text()[-2000:]}")
    return marker in text()[after:]


def press(keys, marker, budget=4_000_000_000):
    mark = len(text())
    feed.buf += keys.encode("latin-1")
    return until(marker, budget, mark)


def lab(n): return em.addrs[meta.labels[n]]
def q(a): return struct.unpack_from("<q", em.mem, a)[0]
def poke(n, v): struct.pack_into("<q", em.mem, lab(n), v)
def cstr(a): return bytes(em.mem[a:em.mem.index(0, a)]).decode("utf-8", "replace")


def runs():
    rs = []
    for i in range(q(lab("__BR_NRUN"))):
        x, y, t, st, col, ln, el = struct.unpack_from("<7q", em.mem, 0x7D80000 + 64 * i)
        rs.append(dict(x=x, y=y, st=st, link=ln, el=el, text=None if st & 0x34 else cstr(t)))
    return rs


def find(s): return next((r for r in runs() if r["text"] == s), None)


until("catg> ")
if PART == "os":
    ok(press("browse js.html\n", "browse: drawn"), "browse js.html draws the page")
    steps += 60_000_000; em.run(steps)          # its timer lays it out again: not in the middle of that
    hid = 0x7EF0000 + 2 * 104                   # FOM_FLD: the form's third field
    ok((cstr(q(hid + 16)), cstr(q(hid + 24))) == ("a&b", "&lt;b&gt; <i>"), f"a field's name and value: entities decoded once ({cstr(q(hid + 16))!r}, {cstr(q(hid + 24))!r})")
    ok(find("After script") and not find("Before"), "a script changed the heading before the layout")
    ok(not find("Secret line"), "style display:none is not laid out")
    ok(not any("enable" in (r["text"] or "") for r in runs()), "<noscript> shows nothing: scripts run here")
    ok(find("Clicked 0") and find("click me")["el"] != 0, "the runs know their elements")
    ok(press("\t", "browse: drawn") and q(lab("__BR_FOC")) == 1, "Tab: the link has the focus")
    ok(press("\n", "browse: drawn") and find("Clicked 1"), "Enter: its onclick ran, the page was laid out again")
    ok(q(lab("__BR_NH")) == 0 and find("click me"), "onclick returned false: the link was not followed")
    box = find("Press the box")
    poke("__T_MX", box["x"] + 5); poke("__T_MY", box["y"] + 24 + 6); poke("__T_MSEEN", 1)
    ok(press("\x1b[<0;1;1M\x1b[<0;1;1m", "browse: drawn") and find("Secret line"),
       "a mouse click on the box: its listener showed the hidden line")
    ok("shown it" in cstr(q(lab("__BR_MSG"))) if q(lab("__BR_MSG")) else False, "a handler's console.log is the message")
    for _ in range(40):
        if find("interval 3"): break
        steps += 50_000_000; em.run(steps)
    ok(find("timer fired") and not find("waiting"), "while the browser waits for keys, the setTimeout fired and the page was laid out again")
    ok(find("interval 3"), "setInterval goes on until clearInterval")
    ok(press("\t", "browse: drawn") and q(lab("__BR_FOC")) == 2, "Tab: into the text box")
    press("h", "browse: drawn"); ok(press("i", "browse: drawn") and find("typed hi"), "typing: an input listener sees the box's value")
    ok(press("\n", "browse: drawn") and find("kept hi") and q(lab("__BR_NH")) == 0,
       "Enter: the submit listener ran and preventDefault kept the page")
    ok(press("\x1b", "browse: drawn") and press("q", "browse: bye"), "Escape, q: back to the shell")
    done()

if PART == "mod":                               # lib/jsmod.js: import and export
    ok(press("js mod/main.mjs\n", "module says 3 [ 'x', 'y' ] 3 main,count"), "js main.mjs: import, import(), a JSON module, await outside a function")
    until("catg> ", after=len(text()) - 20)
    ok(press("browse mod.html\n", "browse: drawn"), "browse mod.html: a page with modules")
    ok(find("count 4 of x+y"), "<script type=module>: names from other files, through the import map")
    ok(find("order classic body names count"), "modules run after the page's other scripts, each file once, nomodule never")
    ok(find("late from late.mjs"), "import() and import.meta.url")
    ok(find("after a missing one"), "a module that is not there stops only itself")
    ok(press("q", "browse: bye"), "q: back to the shell")
    done()

ok(press("browse net.html\n", "browse: drawn"), "browse net.html: a page that fetches")
ok(find("Hello, page, the library ran"), "<script src=lib.js> was loaded from the disk and ran first")
ok(find("Fetched title") and find('items 3 {"ok":true}'), "fetch(data.json).then(r => r.json()): the page was laid out with it")
ok(find("status 404 ok false"), "fetch of a file that is not there: status 404, ok false")
box = find("Fetch again")
poke("__T_MX", box["x"] + 5); poke("__T_MY", box["y"] + 24 + 6); poke("__T_MSEEN", 1)
n = len(open("tests/browse/data.json", "rb").read())
ok(press("\x1b[<0;1;1M\x1b[<0;1;1m", "browse: drawn") and find(f"got {n} bytes"),
   "fetch in a click handler: its promise ran before the page was laid out again")
ok(press("q", "browse: bye"), "q: back to the shell")
done()
