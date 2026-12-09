#!/usr/bin/env python3
"""Checks the page tree (lib/dom.aa) that the browser's tokeniser builds:

    python3 tests/domtest.py

Each case puts a page into BR_SRC, runs __BR_PARSE in the emulator, then
reads the nodes back out of memory and writes them as a line:

    p(...)      an element and its children; * after the name: the page
                had an end tag for it; [a=v b] its attributes (b: no value)
    "text"      text, entities already decoded
    </x>        an end tag that had nothing open to close

The browser lays the page out by walking this tree (tests/browsetest.py
checks the result), so the order of the nodes is the order of the page.
"""
import io, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import CATG64 as C  # noqa: E402

BR_SRC = 0x7A00000
bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


prog = C.assemble("MAIN B\n:MAIN\n K 0 __BR_PLAIN T __BR_PARSE C\nH\n", "<domtest>")
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)


def lab(n): return addrs[prog.labels[n]]


def parse(html):
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    src = html.encode("utf-8")
    em.mem[BR_SRC:BR_SRC + len(src) + 1] = src + b"\0"
    why = em.run(2_000_000_000)
    assert why == "halted", why
    return em


def q(em, a): return struct.unpack_from("<q", em.mem, a)[0]


def cstr(em, a): return bytes(em.mem[a:em.mem.index(0, a)]).decode("utf-8", "replace")


def show(em, n):
    kind, flags = q(em, n) & 255, q(em, n) >> 8
    if kind == 2:
        return '"' + bytes(em.mem[q(em, n + 32):q(em, n + 32) + q(em, n + 40)]).decode("utf-8", "replace") + '"'
    if kind == 3:
        return "</" + cstr(em, q(em, n + 32)) + ">"
    s = cstr(em, q(em, n + 32)) + ("*" if flags & 1 else "")
    attrs, a = [], q(em, n + 40)
    while a:
        attrs.append(cstr(em, q(em, a + 8)) + ("" if not q(em, a + 16) else "=" + cstr(em, q(em, a + 16))))
        a = q(em, a)
    if attrs: s += "[" + " ".join(attrs) + "]"
    kids = children(em, n)
    return s + ("(" + " ".join(show(em, k) for k in kids) + ")" if kids else "")


def children(em, n):
    out, k = [], q(em, n + 16)
    while k:
        ok_parent = q(em, k + 8) == n
        if not ok_parent: raise SystemExit(f"node {k:#x}: parent {q(em, k + 8):#x}, not {n:#x}")
        out.append(k)
        k = q(em, k + 24)
    return out


def tree(html):
    em = parse(html)
    root = q(em, lab("__DM_ROOT"))
    return " ".join(show(em, k) for k in children(em, root)), em


CASES = [
    ("<p>a <b>bold</b> c", 'p("a " b*("bold") " c")'),
    ("<ul><li>one<li>two</ul>", 'ul*(li("one") li("two"))'),
    ("<ol><li>a<ol><li>b</ol><li>c</ol>", 'ol*(li("a" ol*(li("b"))) li("c"))'),
    ("text</x>more", '"text" </x> "more"'),
    ("<p>x<div>y</div>", 'p("x") div*("y")'),
    ("<p>one<p>two</p>", 'p("one") p*("two")'),
    ("<dl><dt>t<dd>d<dt>u</dl>", 'dl*(dt("t") dd("d") dt("u"))'),
    ("<table><tr><td>1<td>2<tr><th>3</table>", 'table*(tr(td("1") td("2")) tr(th("3")))'),
    ("<b>bold <i>both</b> italic</i>", 'b*("bold " i("both")) " italic" </i>'),
    ("a<br>b<br/>c<img alt=x>d", '"a" br "b" br "c" img[alt=x] "d"'),
    ("<div/>after", 'div "after"'),
    ('<script>if (a<b) x = "</div>";</script>after', 'script*("if (a<b) x = "</div>";") "after"'),
    ("<style>p > a { }</style >x", 'style*("p > a { }") "x"'),
    ("<svg/>shown", 'svg "shown"'),
    ("<svg><g><path/></g></svg>x", 'svg*("<g><path/></g>") "x"'),
    ('<a href="x&amp;y" checked id=top>link</a>', 'a*[href=x&amp;y checked id=top]("link")'),
    ("<A HREF='Up'>Case</A>", 'a*[href=Up]("Case")'),
    ("&lt;b&gt; &#65;&#x42; caf&eacute; AT&T &bogus;", '"<b> AB café AT&T &bogus;"'),
    ("a <!-- <b>no</b> --> b", '"a  b"'),
    ("a < b <?pi?> c", '"a < b  c"'),
    ("<my-elem x>t</my-elem>", 'my*[-elem x]("t")'),
    ("<averyveryverylongtagname>x</averyveryverylongtagname>", 'averyveryverylo*("x")'),
    ("</>empty", '</> "empty"'),
    ("<select><option value=1>A<option>B</select>", 'select*(option[value=1]("A") option("B"))'),
    ("<p>end <script>never closed <b>x", 'p("end " script("never closed <b>x"))'),
]

print("the tree the tokeniser builds")
for html, want in CASES:
    got, _ = tree(html)
    ok(got == want, f"{html!r}\n          -> {got}" + ("" if got == want else f"\n          wanted {want}"))

print("names are kept once")
_, em = tree("<p>a</p><p>b</p><P>c")
root = q(em, lab("__DM_ROOT"))
ps = children(em, root)
ok(len(ps) == 3 and len({q(em, k + 32) for k in ps}) == 1, "three <p>: one name pointer")
ok(q(em, lab("__DM_NN")) == 6, f"six nodes ({q(em, lab('__DM_NN'))})")

print("rewritten in place: the page buffer is not outrun")
html = "".join(f'<a x{i}="{"v" * (i % 7)}" b>&amp;{i}</a>' for i in range(300))
got, em = tree(html)
ok(got.count("a*[") == 300 and '"&299"' in got, "300 links with attributes and entities come out whole")
ok(q(em, lab("__DM_W")) <= BR_SRC + len(html), "what is written stays behind what is read")

print("a page too big for the tree is cut, not overrun")
big = "<p>x</p>" * 50000
got, em = tree(big)
n = q(em, lab("__DM_NN"))
ok(q(em, lab("__DM_FULL")) == 1 and 60000 < n < 70000, f"full after {n} nodes")
ok(q(em, lab("__DM_HP")) <= 0x4000000, "the nodes stay below 64 MB")

print(f"\n{'all passed' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)
