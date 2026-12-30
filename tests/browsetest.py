#!/usr/bin/env python3
"""Checks the web browser (lib/browse.aa) and what it added to lib/http.aa:

    python3 tests/browsetest.py            all of it, its parts side by side
    python3 tests/browsetest.py styles     one part (PARTS)

First, on their own: links resolved against a page's address (relative,
/absolute, //host, ?query, ../, file: pages) and Transfer-Encoding:
chunked taken apart however the bytes are cut.  Then the whole thing:
examples/kernel.aa boots in the emulator with a 1024x768 screen and a disk
of pages from tests/browse/, `browse page.html` lays one out, and the
runs it made (BR_RUNS: text, place, style, colour, link) are checked
against what the page says, with some pixels; then the keys: Tab, Enter
to follow a link, Backspace to go back, PgDn/End on a long page, a plain
text file, and q.  The network part (wget's code fetching into memory,
TLS) is checked by tests/tlstest.py and by hand in VirtualBox.
"""
import concurrent.futures
import subprocess
import io, os, random, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


def program(body, data=""):
    """assemble body against the libraries; gives (emulator, label address)"""
    prog = C.assemble("MAIN B\n" + data + "\n:MAIN\n" + body + "\nH\n", "<browsetest>")
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
    return em, (lambda n: addrs[prog.labels[n]])


def cstr(mem, a): return bytes(mem[a:mem.index(0, a)]).decode("utf-8", "replace")


def sdata(name, s): return f":{name} .byte " + " ".join(str(b) for b in s.encode()) + " 0\n"


PARTS = ["links", "chunked", "page", "styles", "keys", "tools", "long", "pictures", "picture", "kinds"]
if len(sys.argv) < 2:                          # each part in a process of its own, a few at a time
    with concurrent.futures.ThreadPoolExecutor(max(1, min(len(PARTS), (os.cpu_count() or 2) - 1))) as pool:
        for r in pool.map(lambda p: subprocess.run([sys.executable, os.path.abspath(__file__), p], capture_output=True, text=True), PARTS):
            print(r.stdout + r.stderr, end="", flush=True)
            bad += r.returncode != 0
    print(f"parts with failures: {bad}")
    sys.exit(1 if bad else 0)
PART = sys.argv[1]

# ---------------------------------------------------------------------
if PART == "links":
    print("links, resolved against the page's address")
    CASES = [
        ("https://example.com/a/b.html", "c.html", "https://example.com/a/c.html"),
        ("https://example.com/a/b.html", "/x/y", "https://example.com/x/y"),
        ("https://example.com/a/b.html", "//other.org/p", "https://other.org/p"),
        ("http://example.com/a/b.html?q=1", "?q=2", "http://example.com/a/b.html?q=2"),
        ("https://example.com/a/b/c.html", "../d.html", "https://example.com/a/d.html"),
        ("https://example.com/a/b/c.html", "./e/../f.html", "https://example.com/a/b/f.html"),
        ("https://example.com", "page", "https://example.com/page"),
        ("https://example.com/a/", "HTTP://Elsewhere.net/", "HTTP://Elsewhere.net/"),
        ("https://example.com/a/", "mailto:someone@example.com", None),
        ("page.html", "page2.html", "file:page2.html"),
        ("file:docs/a.html", "b.html", "file:docs/b.html"),
        ("file:docs/a.html", "/top.html", "file:/top.html"),
    ]
    data = "".join(sdata(f"BU{i}", b) + sdata(f"HR{i}", h) for i, (b, h, _) in enumerate(CASES))
    data += "".join(f":OUT{i} .zero 600\n:OK{i} .quad 0\n" for i in range(len(CASES)))
    body = "".join(f"BU{i} __BR_URL __FX_SCPY C HR{i} __BR_RESOLVE C OK{i} T __BR_TGT OUT{i} __FX_SCPY C\n"
                   for i in range(len(CASES)))
    em, at = program(body, data)
    why = em.run(400_000_000)
    ok(why == "halted", f"the program ran ({why})")
    for i, (b, h, want) in enumerate(CASES):
        got_ok = struct.unpack_from("<q", em.mem, at(f"OK{i}"))[0]
        got = cstr(em.mem, at(f"OUT{i}")) if got_ok else None
        ok(got == want, f"{h!r} on {b!r} -> {got!r}")

# ---------------------------------------------------------------------
if PART == "chunked":
    print("Transfer-Encoding: chunked, cut anywhere")
    rnd = random.Random(7230)
    payload = bytes(rnd.randrange(256) for _ in range(3000))
    chunks, at_ = [], 0
    for size in (1, 15, 16, 255, 700, 2013):
        piece = payload[at_:at_ + size]; at_ += size
        ext = b";name=value" if size == 255 else b""
        chunks.append(b"%x" % size + ext + b"\r\n" + piece + b"\r\n")
    wire = b"".join(chunks) + b"0\r\nX-Trailer: yes\r\n\r\n"
    for cuts in ([len(wire)], [1] * len(wire), [3, 7, 100, 5, 2000, 999999]):
        pieces, p = [], 0
        for c in cuts:
            if p >= len(wire): break
            pieces.append(wire[p:p + c]); p += c
        if p < len(wire): pieces.append(wire[p:])
        data = ":WIRE .byte " + " ".join(str(b) for b in wire) + "\n:MB .zero 4000\n"
        body = "K 1 __HG_TOMEM T MB __HG_MBUF T K 4000 __HG_MMAX T K 0 __HG_MN T K 0 __HG_GOT T\n"
        body += "K 0 __HG_CST T K 0 __HG_CSZ T K 1 __HG_CHUNK T\n"
        off = 0
        for pc in pieces:
            body += f"WIRE K {off} A K {len(pc)} __HG_PUT C\n"; off += len(pc)
        em, at = program(body, data)
        why = em.run(2_000_000_000)
        mn = struct.unpack_from("<q", em.mem, at("__HG_MN"))[0]
        cst = struct.unpack_from("<q", em.mem, at("__HG_CST"))[0]
        got = bytes(em.mem[at("MB"):at("MB") + mn])
        ok(why == "halted" and got == payload and cst == 5,      # 5: the trailer after the last chunk has come too
           f"{len(pieces)} piece(s): {mn} bytes back, {'the same' if got == payload else 'DIFFERENT'}, at the end: {cst == 5}")

if PART in ("links", "chunked"):
    print(f"failures: {bad}")
    sys.exit(1 if bad else 0)

# ---------------------------------------------------------------------
print(f"{PART}: the browser in the OS (1024x768, pages on a disk)")
W, H = 1024, 768
DISK = E.disk_of("tests/browse/page.html", "tests/browse/page2.html", "tests/browse/long.html",
                 "tests/browse/notes.txt")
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
BG, LINK = 0x0A0814, 0x00F0FF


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


def press2(keys, m1, m2):
    """keys, then m1 and after it m2 (however quickly they come)"""
    mark = len(text())
    feed.buf += keys.encode("latin-1")
    if not until(m1, after=mark): return False
    return until(m2, after=text().index(m1, mark))


def typed(keys):
    """feed keys, run until all are read, then until the screen is drawn after that"""
    global steps
    feed.buf += keys.encode("latin-1")
    while feed.buf:
        steps += 1_000_000
        em.run(steps)
    return until("browse: drawn", after=len(text()))


def lab(n): return em.addrs[meta.labels[n]]
def q(a): return struct.unpack_from("<q", em.mem, a)[0]


def runs():
    out = []
    for i in range(q(lab("__BR_NRUN"))):
        x, y, t, st, col, ln = struct.unpack_from("<6q", em.mem, 0x7D80000 + 64 * i)
        out.append(dict(at=0x7D80000 + 64 * i, x=x, y=y, st=st & 0xFFFF, n=st >> 16, col=col, link=ln, t=t,
                        text=None if st & 0x34 else cstr(em.mem, t), w=t if st & 4 else None))
    return out


def px(x, y):
    return struct.unpack_from("<I", em.framebuffer()[2], (y * W + x) * 4)[0] & 0xFFFFFF


def find(rs, s): return next((r for r in rs if r["text"] == s), None)


def line_has(rs, s):
    """s on one line, even cut into runs (a page with scripts has a run per element)"""
    ys = sorted({r["y"] for r in rs if r["text"]})
    s = s.replace(" ", "")                    # the space between two runs is a gap, not text
    return any(s in "".join(r["text"] for r in rs if r["text"] and r["y"] == y).replace(" ", "") for y in ys)


def pics():
    return [r for r in runs() if r["st"] & 0x10]


def rec(r): return struct.unpack_from("<3q", em.mem, r["t"])


def on_screen(r): return r["x"], r["y"] - q(lab("__BR_TOP")) + 24


if PART == "page":
    until("catg> ")
    ok(press("browse page.html\n", "browse: drawn"), "browse page.html draws a page")
    rs = runs()
    ok(cstr(em.mem, lab("__BR_TITLE")) == "The Test & Page", "the title: spaces folded, &amp; decoded")
    h1 = find(rs, "Big Title")
    ok(h1 and h1["st"] == 0x201 and h1["col"] == 0xFF2BD6, "<h1>: twice the size, bold, pink")
    ok(next((r["text"] for r in rs if r["text"]), "") == "Big Title", "<script>, <style> and the comment show nothing")
    b = find(rs, "bold")
    ok(b and b["st"] & 1 and b["y"] == find(rs, "Plain words,")["y"], "<b> is bold, on the same line")
    ok(find(rs, "slanted") and find(rs, "slanted")["col"] == 0xC8A2FF, "<i> has its own colour")
    ok(find(rs, "x = 1") and find(rs, "x = 1")["col"] == 0x9CFFB0, "<code> too, spaces kept inside")
    ok(find(rs, ". Entities: <tag> & — A — © &bogus; AT&T."),
       "entities: &lt; &gt; &amp; &#8212; &#x41; &mdash; &copy; (and &bogus; and a bare & left alone)")
    l1, l2 = find(rs, "first link"), find(rs, "a second link")
    ok(l1 and l1["link"] == 1 and l1["st"] & 2 and l1["col"] == 0x00F0FF, "a link: cyan, underlined, link 1")
    ok(l2 and l2["link"] == 2, "a link across a line break of the source is one run, link 2")
    ok(line_has(rs, ", and no link.") and all(r["link"] == 0 for r in rs if r["text"] and "no link" in r["text"]),
       "<a name> is no link")
    links = [cstr(em.mem, q(0x7E80000 + 8 * i)) for i in range(q(lab("__BR_NLK")))]
    ok(links == ["page2.html", "sub/../page2.html?a=1&b=2"], f"the links' addresses, &amp; decoded: {links}")
    one, inner = find(rs, "one"), find(rs, "inner")
    ok(one and inner and inner["x"] == one["x"] + 32 and line_has(rs, "• one") and find(rs, "•")["x"] == one["x"] - 16, "lists: bullets, the inner list further in")
    ok(line_has(rs, "1. first") and line_has(rs, "2. second"), "<ol> numbers its items (an </li> left out too)")
    ok(find(rs, "  two  spaces") and find(rs, "    tab"), "<pre> keeps spaces, a tab is four")
    ok(find(rs, "[a picture]") and find(rs, "[a picture]")["col"] == 0x7A84A8, "<img>: its alt text, dim; none without one")
    rule = next((r for r in rs if r["st"] & 4), None)
    ok(rule and rule["w"] == W - 32 - 14, f"<hr>: a rule across, the scroll bar left out ({rule and rule['w']})")
    ok(find(rs, "Quoted text") and find(rs, "Quoted text")["x"] == 48, "<blockquote> is indented")
    ok(find(rs, "Emoji ? here, café and café."), "UTF-8 kept, &eacute; decoded, past U+FFFF a ?")
    ok(not any(r["text"] and "hidden" in r["text"] for r in rs), "<svg> shows nothing")
    ok(px(4, 4) == 0x1C1036 and px(4, H - 4) == 0x1C1036, "the bars at the top and the bottom")
    ok(px(l1["x"] + 3, 24 + l1["y"] + 15) == 0x00F0FF, "the link's underline is drawn")

if PART == "styles":
    DISK = E.disk_of("tests/browse/styled.html", "tests/browse/styled.css", "tests/browse/page2.html")
    em = C.Emulator(items, out=out, inp=feed, timer=5000, disk=DISK, bundle=bundle, video=(W, H))
    until("catg> ")
    ok(press("browse styled.html\n", "browse: drawn"), "browse styled.html: a page with <style> and a linked sheet")
    rs = runs()
    bg = lambda r: struct.unpack_from("<i", em.mem, r["at"] + 56)[0]
    t = find(rs, "A styled page")
    ok(t and t["col"] == 0x8A1C1C and abs((t["x"] + 13 * 8) - W // 2) < 16, f"<h1>: the page's colour, in the middle ({t and t['x']})")
    r = find(rs, "on the right")
    ok(r and r["x"] + 12 * 8 == W - 22 and r["col"] == 0x222233, f"text-align: right; a colour out of a custom property ({r and r['x'] + 96})")
    ok(px(500, 700) == 0xF4F1EA, f"the page's own background, from the linked sheet ({px(500, 700):06x})")
    m = find(rs, "marked words")
    ok(m and bg(m) == 0xFFE08A and px(m["x"] + 1, 24 + m["y"] + 1) == 0xFFE08A, "a background behind words, drawn")
    ok(find(rs, "struck") and find(rs, "struck")["st"] & 0x40 and line_has(rs, "and CAPITALS"), "line-through; text-transform")
    big, after = find(rs, "Big"), find(rs, "after.")
    ok(big and after and big["st"] >> 8 == 3 and big["y"] + 3 * 18 == after["y"] + 18, "font-size 40px: three times the font, on the same foot")
    ok(big and after and after["x"] - (big["x"] + 3 * 24) == 8, "the space after it as wide as the small letters")
    ok(not line_has(rs, "not to be seen"), "display: none")
    v = find(rs, "unseen")
    ok(v and v["st"] & 0x80 and find(rs, "gap")["x"] == v["x"] + 7 * 8, "visibility: hidden keeps its place, undrawn")
    xs = [r for r in rs if r["text"] and set(r["text"]) == {"x"}]
    ok(len(xs) == 3 and sum(r["n"] for r in xs) == 300 and all(r["x"] + 8 * r["n"] <= W - 22 for r in xs), f"a word of 300 letters is broken over {len(xs)} lines")
    ok(find(rs, "no bullet"), "list-style: none")
    ln = find(rs, "a link")
    ok(ln and ln["col"] == 0x00AA66 and ln["link"] == 1, "a link in the page's colour is still a link")
    ok(press("c", "browse: drawn") and px(500, 700) == BG and find(runs(), "not to be seen") and find(runs(), "A styled page")["col"] == 0xFF2BD6,
       "c: without the page's sheets, in the browser's own colours")
    ok(press("c", "browse: drawn") and px(500, 700) == 0xF4F1EA and not find(runs(), "not to be seen"), "c again: with them")
    press("q", "browse: bye")

if PART == "keys":
    until("catg> ")
    ok(press("browse page.html\n", "browse: drawn"), "browse page.html")
    l1 = find(runs(), "first link")
    ok(press("\t", "browse: drawn") and q(lab("__BR_FOC")) == 1, "Tab: the first link has the focus")
    ok(px(l1["x"] - 1, 24 + l1["y"] + 2) == 0x3A2A80, "it is lit up")
    ok(press2("\n", "browse: page file:page2.html", "browse: drawn"), "Enter follows it: file:page2.html")
    ok(find(runs(), "Page two") and q(lab("__BR_NH")) == 1, "the second page is shown, one page on the history")
    ok(press2("\x7f", "browse: page page.html", "browse: drawn"), "Backspace: back to page.html")
    ok(q(lab("__BR_NH")) == 0 and find(runs(), "Big Title"), "the history is empty again")
    press("\x7f", "browse: drawn")
    ok("this is the first page" in cstr(em.mem, q(lab("__BR_MSG"))), "Backspace on the first page: says so")
    url = cstr(em.mem, lab("__BR_URL"))
    ok(press2("g", "browse: address", "browse: drawn") and q(lab("__BR_UE")) == 1
       and cstr(em.mem, lab("__BR_IN")) == url, f"g: the address bar holds this page's address ({url})")
    ok(px(3, 12) == 0x00F0FF and px(W // 2, 12) == 0x06040E, "the address box is drawn across the top bar")
    ok(press("\x1b", "browse: address closed") and q(lab("__BR_UE")) == 0 and find(runs(), "Big Title"),
       "Esc: the bar goes back, the page stays")
    ok(press2("\x0c", "browse: address", "browse: drawn"), "Ctrl+L: the address bar too")
    ok(typed("pagex2.html") and cstr(em.mem, lab("__BR_IN")) == "pagex2.html", "the first key typed replaces it all")
    ok(typed("\x1b[H\x1b[C\x1b[C\x1b[C\x1b[C\x1b[3~") and cstr(em.mem, lab("__BR_IN")) == "page2.html" and q(lab("__BR_UC")) == 4,
       f"Home, Right x4, Delete: {cstr(em.mem, lab('__BR_IN'))!r}")
    ok(press2("\n", "browse: page", "browse: drawn") and find(runs(), "Page two")
       and q(lab("__BR_NH")) == 1 and q(lab("__BR_UE")) == 0, "Enter opens the typed address, the last page on the history")
    press("\x7f", "browse: drawn")
    ok(press("q", "browse: bye") and until("catg> ", after=len(text()) - 200), "q: back to the shell")

if PART == "tools":                             # lib/brmore.aa
    until("catg> ")
    ok(press("browse page.html\n", "browse: drawn"), "browse page.html")
    press("\t", "browse: drawn"); press2("\n", "browse: page file:page2.html", "browse: drawn")
    press2("\x7f", "browse: page page.html", "browse: drawn")
    ok(q(lab("__BR_NF")) == 1, "back on page.html, there is a page to go forward to")
    ok(press2("f", "browse: page file:page2.html", "browse: drawn") and q(lab("__BR_NF")) == 0 and q(lab("__BR_NH")) == 1, "f: forward again")
    ok(press2("b", "browse: bookmarked", "browse: drawn") and cstr(em.mem, 0x7EE8000).startswith("file:page2.html\t"), "b: bookmarked")
    ok(px(48, 10) != 0x1C1036 or any(px(44 + i, 4 + j) == 0xFFE45E for i in range(8) for j in range(16)), "the star is lit")
    ok(press2("B", "browse: page about:bookmarks", "browse: drawn") and find(runs(), "Bookmarks") and any("take it out" in (r["text"] or "") for r in runs()),
       "B: the list of them")
    ok(press("\t", "browse: drawn") and press2("\n", "browse: page file:page2.html", "browse: drawn"), "Enter on one opens it")
    press2("\x7f", "browse: page about:bookmarks", "browse: drawn"); press("\t", "browse: drawn"); press("\t", "browse: drawn")
    ok(press2("\n", "browse: page about:bookmarks", "browse: drawn") and cstr(em.mem, 0x7EE8000) == "", "(take it out): gone")
    press2("\x7f", "browse: page", "browse: drawn"); press2("gpage.html\n", "browse: page page.html", "browse: drawn")
    press("/", "browse: drawn")
    ok(press2("LINK", "browse: found 1 of", "browse: drawn"), "/ and LINK: found, in letters of either case")
    n = q(lab("__BF_N")); c1 = q(lab("__BF_CUR")); words = sum(r["text"].lower().count("link") for r in runs() if not r["st"] & 0xBC)
    until("found 1 of %d: LINK" % n)
    ok(n == q(lab("__BF_N")) and q(lab("__BF_N")) == words, f"all {words} of them counted")
    r = runs()[q(lab("__BF_CUR")) >> 24]; o = q(lab("__BF_CUR")) & 0xFFFFFF
    press("\n", "browse: drawn"); x, y = on_screen(r); sc = r["st"] >> 8 & 255
    ok(any(px(x + 8 * sc * o + i, y + j) in (0x7A5A00, 0xFFD84A) for i in range(8) for j in range(16)), "it is lit up")
    if words > 1:
        ok(press2("n", "browse: found 2 of", "browse: drawn") and q(lab("__BF_CUR")) != c1, "n: the next one")
        ok(press2("N", "browse: found 1 of", "browse: drawn") and q(lab("__BF_CUR")) == c1, "N: the one before")
        ok(press2("N", f"browse: found {words} of", "browse: drawn"), "N again: round to the last")
    press("\x1b", "browse: drawn"); ok(q(lab("__BF_CUR")) == -1 and not q(lab("__BR_QUIT")), "Esc: nothing is lit, the browser stays")
    press("/", "browse: drawn"); ok(press2("zebra crossing", "not on this page: zebra crossing", "browse: drawn"), "what is not there is not found")
    press("\x1b", "browse: drawn")
    ok(press2("u", "browse: page view-source:page.html", "browse: drawn") and any("<title>" in (r["text"] or "") for r in runs()), "u: the page's source")
    ok(press2("u", "browse: page page.html", "browse: drawn") and find(runs(), "Big Title"), "u again: the page")
    press("s", "browse: drawn"); ok("on the disk" in cstr(em.mem, q(lab("__BR_MSG"))), "s on a page from the disk: says it is there already")
    ok(press("q", "browse: bye"), "q")

if PART == "long":
    until("catg> ")
    ok(press("browse long.html\n", "browse: drawn"), "a long page")
    top0 = q(lab("__BR_TOP"))
    press("\x1b[6~", "browse: drawn")
    top1 = q(lab("__BR_TOP"))
    ok(top0 == 0 and top1 == H - 48 - 36, f"PgDn scrolls one screen less two lines ({top1})")
    press("\x1b[F", "browse: drawn")
    top2, doch = q(lab("__BR_TOP")), q(lab("__BR_DOCH"))
    ok(top2 == doch - (H - 48) + 18, f"End: to the bottom ({top2} of {doch})")
    ok(press("\t", "browse: drawn") and q(lab("__BR_FOC")) == 1, "Tab at the bottom: the link in view")
    press("q", "browse: bye")

    ok(press("browse notes.txt\n", "browse: drawn"), "a text file")
    ok(find(runs(), "plain <b>text</b> &amp;") and find(runs(), "  indented line"), "shown as it is, no tags")
    press("q", "browse: bye")
    ok(press("browse\n", "usage: browse"), "no address: how to use it")

# ---------------------------------------------------------------------
if PART in ("pictures", "picture", "kinds"):
    print("pictures (lib/brimg.aa: 256 MB of RAM, PNG, GIF and JPEG from the disk)")
    C.EMU_MEM = 256 << 20
    DISK2 = E.disk_of("tests/browse/pics.html", "tests/browse/page2.html", "tests/browse/red.png",
                      "tests/browse/dots.gif", "tests/browse/wide.png", "tests/browse/photo.jpg", "tests/browse/sky.jpg",
                      "tests/browse/kinds.html", "tests/browse/star.svg", "tests/browse/kinds.css")
    feed, out = Feed(), io.BytesIO()
    em = C.Emulator(items, out=out, inp=feed, timer=5000, disk=DISK2, bundle=bundle, video=(W, H))
    steps = 0
    until("catg> ")

if PART == "pictures":
    ok(press("browse pics.html\n", "browse: drawn"), "browse pics.html draws a page with pictures")
    ok(text().count("browse: picture ") == 6, f"six pictures fetched ({text().count('browse: picture ')}): red.png twice, at two sizes")
    ps = pics()
    ok(len(ps) == 4, f"four of them shown ({len(ps)})")
    if len(ps) == 4:
        (w0, h0, _), (w1, h1, _), (w2, h2, _), (w3, h3, _) = [rec(r) for r in ps]
        ok((w0, h0, w1, h1) == (40, 30, 20, 10) and ps[0]["y"] + h0 == ps[1]["y"] + h1 and ps[1]["x"] > ps[0]["x"] + 40,
           f"a PNG and a GIF on one line, on the same foot, their own size ({w0}x{h0}, {w1}x{h1})")
        ok((w2, h2) == (80, 60) and ps[2]["link"] > 0, f"width=80: the shape kept ({w2}x{h2}), in a link")
        ok((w3, h3) == (W - 46, 20 * (W - 46) // 2000), f"2000 pixels wide: scaled to the page ({w3}x{h3})")
        x, y = on_screen(ps[0])
        ok(px(x + 20, y + 20) == 0xFF0000 and px(x + 20, y + 12) == 0x0000FF and px(x + 3, y + 3) == BG,
           f"the PNG's pixels: red, the blue band, see-through on the page ({px(x + 20, y + 20):06x} {px(x + 20, y + 12):06x} {px(x + 3, y + 3):06x})")
        x, y = on_screen(ps[1])
        ok(px(x + 1, y + 1) == 0xFFFF00 and px(x + 3, y + 1) == 0x00FFFF and px(x + 1, y + 9) == BG,
           "the GIF's pixels: its palette, its transparent colour")
        x, y = on_screen(ps[3])
        ok(px(x + 500, y + 4) == 0x00C800, "the wide one drawn")
        rs = runs()
        ok(line_has(rs, "[a photo]") and line_has(rs, "[gone]") and line_has(rs, "[no src]"),
           "a broken JPEG, missing, or no src: the alt text")
        ok(press("\t", "browse: drawn") and q(lab("__BR_FOC")) == ps[2]["link"], "Tab: the picture's link has the focus")
        x, y = on_screen(ps[2])
        ok(px(x - 1, y + 10) == LINK and px(x + 81, y + 10) == LINK, "a frame round the focused picture")
        ok(press2("\n", "browse: page", "browse: drawn") and find(runs(), "Page two"), "Enter follows it")
        ok(press("\x7f", "browse: drawn") and len(pics()) == 4, "Backspace: the pictures again")
    press("q", "browse: bye")

if PART == "picture":
    ok(press("browse red.png\n", "browse: drawn"), "browse red.png: a picture on its own")
    ps = pics()
    ok(cstr(em.mem, lab("__BR_TITLE")) == "red.png (40\u00d730)" and len(ps) == 1
       and rec(ps[0])[:2] == (40, 30), f"shown as a page: its name and size as the title ({cstr(em.mem, lab('__BR_TITLE'))!r})")
    press("q", "browse: bye")
    ok(press("browse sky.jpg\n", "browse: drawn"), "browse sky.jpg: a JPEG on its own")
    ps = pics()
    ok(cstr(em.mem, lab("__BR_TITLE")) == "sky.jpg (24\u00d716)" and len(ps) == 1, f"its name and size ({cstr(em.mem, lab('__BR_TITLE'))!r})")
    if len(ps) == 1:
        x, y = on_screen(ps[0])
        def near(a, b): return all(abs((a >> k & 255) - (b >> k & 255)) <= 8 for k in (0, 8, 16))
        ok(near(px(x + 12, y + 3), 0x3060C0) and near(px(x + 12, y + 13), 0x30A040),
           f"its pixels: blue above, green below ({px(x + 12, y + 3):06x} {px(x + 12, y + 13):06x})")
    press("q", "browse: bye")

if PART == "kinds":                             # lib/brpic.aa, lib/svg.aa, lib/webp.aa
    ok(press("browse kinds.html\n", "browse: drawn"), "browse kinds.html: SVG, data: pictures, WebP, backgrounds, a GIF that moves")
    ps = pics(); sizes = [rec(p)[:2] for p in ps]
    ok(sizes == [(40, 40), (8, 8), (30, 30), (16, 16), (24, 24)], f"the five pictures, their sizes ({sizes})")
    if len(ps) == 5:
        at = lambda i, dx, dy: px(on_screen(ps[i])[0] + dx, on_screen(ps[i])[1] + dy)
        ok(at(0, 20, 20) == 0x008000 and at(0, 1, 1) == 0xFFFFFF, f"star.svg from the disk, on the page's white ({at(0, 20, 20):06x} {at(0, 1, 1):06x})")
        ok(at(1, 4, 4) == 0x112233, f"a data: WebP ({at(1, 4, 4):06x})")
        ok(at(2, 15, 15) == 0xCC0033, f"an <svg> in the page, currentColor from the style sheet ({at(2, 15, 15):06x})")
        ok(at(4, 12, 12) == 0x0066CC, f"<use> of a symbol in another <svg>, fill from the style sheet ({at(4, 12, 12):06x})")
        seen = set()
        for _ in range(60):
            seen.add(at(3, 8, 8)); steps += 5_000_000; em.run(steps)
            if len(seen) == 2: break
        ok(seen == {0xFF0000, 0x0000FF}, f"the GIF moves: red, blue ({sorted(map(hex, seen))})")
    box = next((r for r in runs() if r["st"] & 0x20 and r["t"] == 104), None)
    ok(box is not None, "the box with a background")
    if box:
        x, y = box["x"] + 2, on_screen(box)[1] + 2     # inside its border
        ok(px(x + 99 - 20, y + 59 - 10) == 0xFF0000 and px(x + 99 - 20, y + 59 - 18) == 0x0000FF and px(x + 5, y + 5) == 0xFFFF88,
           f"red.png at its right foot, named in kinds.css, on the box's yellow ({px(x + 79, y + 49):06x} {px(x + 79, y + 41):06x} {px(x + 5, y + 5):06x})")
    ok(cstr(em.mem, lab("__BR_TITLE")) == "Kinds", "an <svg>'s <title> is not the page's")
    press("q", "browse: bye")

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
