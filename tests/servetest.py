#!/usr/bin/env python3
"""The web server (lib/webserve.aa): the disk as web pages.

    python3 tests/servetest.py

`serve` runs on the emulator with a disk in memory; lib/net.aa's TCP is the
real thing, only the network card is a stand-in.  The browser at the other
end of the wire is tests/wire.py: it opens connections, several at once, asks,
and checks what comes.
"""
import os, shutil, struct, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wire import C, Machine  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


SEQ = "ACGT" * 40 + "\n" + "GATTACA" * 10 + "\n"
FILES = {"hello.txt": b"hello from DNA\n", "a b&c.txt": b"spaces\n", "cookies.txt": b"secret\n", "bookmarks.txt": b"mine\n", "big.bin": bytes((i * i >> 3) & 255 for i in range(70000)),
         "gene.fa": (">a gene CCCC\n" + SEQ).encode(), "deep/page.html": b"<h1>deep</h1>", "deep/deeper/x.txt": b"x"}
TMP = tempfile.mkdtemp(prefix="serve-")
try:
    for n, b in FILES.items():
        os.makedirs(os.path.dirname(os.path.join(TMP, n)), exist_ok=True); open(os.path.join(TMP, n), "wb").write(b)
    DISK, _ = C.make_disk([os.path.join(TMP, n) for n in sorted(os.listdir(TMP))], keep_src=True)
finally: shutil.rmtree(TMP)
m = Machine("K 0 __WS_SERVE C", disk=DISK)


def split(c):
    head, _, body = c["got"].partition(b"\r\n\r\n"); lines = head.decode("latin-1").split("\r\n")
    h = dict(x.split(": ", 1) for x in lines[1:]); return int((lines[0].split() + ["0", "0"])[1]), h, body


def get(path, method="GET"):
    c = m.web.ask(f"{method} {path} HTTP/1.1\r\nHost: catg\r\n\r\n".encode()); m.run(lambda: c["state"] in ("done", "reset")); return split(c)


ok(m.run(lambda: b"serving this disk" in m.out() and m.q("__TQ_ST") == 7), "serve: it says where, and listens")
s, h, b = get("/hello.txt")
ok((s, b) == (200, FILES["hello.txt"]) and h["Content-Type"].startswith("text/plain") and h["Content-Length"] == str(len(b)), f"a file ({s}, {h.get('Content-Type')})")
s, h, b = get("/")
ok(s == 200 and h["Content-Type"].startswith("text/html") and b"href='/hello.txt'" in b.replace(b"href='hello.txt'", b"href='/hello.txt'") and b"href='deep/'" in b, "the disk's folder, as a page")
ok(b"href='a%20b%26c.txt'>a b&amp;c.txt<" in b, "a name with a blank and an & is written as an address and as text")
ok(b"cookies" not in b and b"bookmarks" not in b, "the browser's own files are not in it")
ok(get("/a%20b%26c.txt")[2] == FILES["a b&c.txt"], "and that address leads to it")
s, h, b = get("/big.bin"); ok((s, b) == (200, FILES["big.bin"]), f"70000 bytes, in many segments ({len(b)})")
s, h, b = get("/deep/"); ok(s == 200 and b"href='../'" in b and b"page.html" in b, "a folder in it, with the way back")
s, h, b = get("/deep/page.html"); ok(b == FILES["deep/page.html"] and h["Content-Type"].startswith("text/html"), "a page")
s, h, b = get("/hello.txt", "HEAD"); ok(s == 200 and b == b"" and h["Content-Length"] == "15", "HEAD: the lines without the file")
ok(get("/nothing.txt")[0] == 404, "what is not there: 404")
ok([get(p)[0] for p in ("/cookies.txt", "/%63ookies.txt", "/deep/%2E./cookies.txt", "/~dna/cookies.txt", "/bookmarks.txt", "//cookies.txt")] == [403, 403, 400, 403, 403, 403], "the cookies are refused, however they are asked for")
ok([get(p)[0] for p in ("/../hello.txt", "/deep/..", "/a%0Ab", "/a%zz", "hello", "/" + "x" * 900)] == [400] * 6, "and addresses that are no good")
ok([get("/hello.txt", m)[0] for m in ("POST", "PUT", "DELETE")] == [405] * 3, "it only reads: POST, PUT and DELETE are refused")
s, h, b = get("/~dna/gene.fa")
w, hh = struct.unpack_from("<ii", b, 18) if len(b) > 118 else (0, 0)
def base(i):
    x, y = i % 128 * 4 + 1, i // 128 * 4 + 1; v = b[118 + y * 256 + x // 2]; return ".ACGT"[(v >> 4 if x % 2 == 0 else v) & 15]
seq = SEQ.replace("\n", "")
ok(b[:2] == b"BM" and (w, hh) == (512, -8) and len(b) == 118 + 8 * 256 and struct.unpack_from("<I", b, 2)[0] == len(b), f"the picture of a gene: a BMP of {w} x {-hh}")
ok("".join(base(i) for i in range(len(seq))) == seq and base(len(seq)) == ".", f"every one of its {len(seq)} bases is a square of its colour; its name is not in it")
s, h, b = get("/~dna/hello.txt"); want = "".join("ACGT"[c >> k & 3] for c in FILES["hello.txt"] for k in (6, 4, 2, 0))
ok("".join(base(i) for i in range(len(want))) == want, "a file that is no gene: four bases a byte")
many = [m.web.ask(f"GET {p} HTTP/1.1\r\n\r\n".encode()) for p in ("/hello.txt", "/big.bin", "/deep/", "/hello.txt") * 5]
quiet = m.web.ask(b""); late = m.web.ask(b"GET /hello.txt HTTP/1.1\r\n\r\n")
m.run(lambda: all(c["state"] == "done" for c in many) and late["state"] == "done")
ok(all(split(c)[0] == 200 for c in many) and split(many[1])[2] == split(many[17])[2] == FILES["big.bin"], "twenty at once: each gets its answer")
ok(split(late)[0] == 200, "one that connects and says nothing does not hold up the next")
c = many[0]; c["state"] = "again"; m.web.seg(c, 0x11); m.run(lambda: c["state"] == "reset")
ok(c["state"] == "reset", "whoever goes on with a connection that is over is told so")
long = m.web.ask(b"GET / HTTP/1.1\r\nX: " + b"y" * 17000); m.run(lambda: long["state"] in ("done", "reset")); ok(split(long)[0] == 431, "a request without end: 431")
c = m.web.ask(b"GET / HTTP/1.1\r\n\r\n", 81); m.run(lambda: False, 3_000_000); ok(c["state"] == "syn", "nothing answers on another port")
m.put("KEYS", ord("q")); ok(m.run(lambda: m.halted), "q ends it")
c = m.web.ask(b"GET / HTTP/1.1\r\n\r\n"); ok(m.q("__TQ_SRV") == 0 and m.q("__TQ_ST") == 0, "and then nobody listens")
ok(m.left() == 0, f"the data stack is as it was ({m.left()})")
ok(m.web.bad == 0, f"every checksum and sequence number was right ({m.web.bad})")
print("failures:", bad)
sys.exit(1 if bad else 0)
