#!/usr/bin/env python3
"""The web server (lib/webserve.aa): the disk as web pages.

    python3 tests/servetest.py

`serve` runs on the emulator with a disk in memory; lib/net.aa's TCP is the
real thing, only the network card is a stand-in.  The browser at the other
end of the wire is written here: it opens connections, several at once, asks,
and checks what comes.
"""
import io, os, re, shutil, struct, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    if os.environ.get('STEPS'): print(steps, end=' ')
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


US, THEM = bytes([10, 0, 3, 15]), bytes([10, 0, 3, 2])
MAC, OURMAC = b"\x52\x55\x0a\x00\x02\x02", b"\x52\x54\x00\x12\x34\x56"


def csum(b):
    if len(b) & 1: b += b"\0"
    s = sum(struct.unpack(f">{len(b) // 2}H", b))
    while s >> 16: s = (s & 0xFFFF) + (s >> 16)
    return s ^ 0xFFFF


class Browser:
    """the other end of the wire: a client with many connections"""
    def __init__(s): s.con, s.out, s.bad, s.port = {}, [], 0, 40000

    def seg(s, c, fl, data=b""):
        h = struct.pack(">HHIIBBHHH", c["port"], c["to"], c["nxt"] & 0xFFFFFFFF, c["rcv"] & 0xFFFFFFFF, 0x50, fl, 64000, 0, 0) + data
        h = h[:16] + struct.pack(">H", csum(THEM + US + struct.pack(">HH", 6, len(h)) + h)) + h[18:]
        ip = struct.pack(">BBHHHBBH", 0x45, 0, 20 + len(h), 1, 0, 64, 6, 0) + THEM + US
        s.out.append(OURMAC + MAC + b"\x08\x00" + ip[:10] + struct.pack(">H", csum(ip)) + ip[12:] + h)

    def ask(s, req, to=80):
        s.port += 1
        c = s.con[s.port] = dict(port=s.port, to=to, nxt=7 * s.port, rcv=0, req=req, got=b"", state="syn", age=0)
        s.seg(c, 2); return c

    def frame(s, f):
        typ, b = f[12:14], f[14:]
        if typ == b"\x08\x06":
            if b[7] == 1: s.out.append(OURMAC + MAC + b"\x08\x06" + b[:7] + b"\x02" + MAC + THEM + OURMAC + US)
            return
        n = struct.unpack(">H", b[2:4])[0]; p = b[20:n]
        if csum(b[:20]) or csum(b[12:20] + struct.pack(">HH", 6, len(p)) + p): s.bad += 1
        sp, dp, seq, ack, off, fl = struct.unpack(">HHIIBB", p[:14]); data = p[(off >> 4) * 4:]
        c = s.con.get(dp)
        if not c: s.bad += 1; return
        if fl & 4: c["state"] = "reset"; return
        if fl & 2:
            if c["state"] != "syn": return
            c["rcv"], c["nxt"], c["state"] = seq + 1, c["nxt"] + 1, "open"; s.seg(c, 0x10)
            if c["req"]:
                for i in range(0, len(c["req"]), 700): s.seg(c, 0x18, c["req"][i:i + 700]); c["nxt"] += len(c["req"][i:i + 700])
            return
        if data and seq == c["rcv"] & 0xFFFFFFFF: c["rcv"] += len(data); c["got"] += data
        elif data: s.bad += 1
        if fl & 1 and c["state"] == "open": c["rcv"] += 1; s.seg(c, 0x11); c["nxt"] += 1; c["state"] = "done"; return
        if data: s.seg(c, 0x10)

    def turn(s):                                                # what is not answered is said again
        for c in s.con.values():
            c["age"] += 1
            if c["state"] == "syn" and c["age"] % 400 == 0: s.seg(c, 2)


STUB = """
.align 8
:INN     .quad 0
:OUTN    .quad 0
:KEYS    .quad 0
:__POLLC KEYS F D N NOKEY *
  K 0 KEYS T R
:NOKEY   ! K -1 R
:__NET_US K 0 R
:__NET_UP K 1 R
:__N_SEND                      # (buf len --)
  OUTN F K 255 P K 11 < K 0x5000000 A  U U T  K 8 A Z m  OUTN F K 1 A OUTN T R
:__NET_FRAMES
  INN F N NFR *                                  # (nothing may be written then: a frame could come meanwhile)
  K 0
:NFL
  D INN F L N NFE *
  D K 11 < K 0x4800000 A D K 8 A Z F __N_GOT C
  K 1 A NFL B
:NFE
  ! K 0 INN T
:NFR
  R
"""
src = "MAIN B\n" + STUB + """:MAIN
  K 1 __N_CARD T K 1 __N_STATE T K 0x0A00030F __N_IP T K 0xFFFFFF00 __N_MASK T K 0x563412005452 __N_MAC T
  K 0 __WS_SERVE C
  K 17 GETREG __DSTOP F Z S K 0x5800000 T
H
"""
STUBBED = re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M)
TMP = tempfile.mkdtemp(prefix="serve-")
SEQ = "ACGT" * 40 + "\n" + "GATTACA" * 10 + "\n"
FILES = {"hello.txt": b"hello from DNA\n", "a b&c.txt": b"spaces\n", "cookies.txt": b"secret\n", "bookmarks.txt": b"mine\n", "big.bin": bytes((i * i >> 3) & 255 for i in range(70000)),
         "gene.fa": (">a gene CCCC\n" + SEQ).encode(), "deep/page.html": b"<h1>deep</h1>", "deep/deeper/x.txt": b"x"}
try:
    LIBS = shutil.copytree(C.LIB_DIR, os.path.join(TMP, "lib"))
    for lib in ("net.aa", "std.aa"):
        text = open(os.path.join(LIBS, lib), encoding="utf-8").read()
        for n in STUBBED: text = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, text)
        open(os.path.join(LIBS, lib), "w", encoding="utf-8").write(text)
    C.LIB_DIR = LIBS
    root = os.path.join(TMP, "disk")
    for n, b in FILES.items():
        os.makedirs(os.path.dirname(os.path.join(root, n)), exist_ok=True); open(os.path.join(root, n), "wb").write(b)
    DISK, _ = C.make_disk([os.path.join(root, n) for n in sorted(os.listdir(root))], keep_src=True)
    prog = C.assemble(src, "<servetest>")
finally: shutil.rmtree(TMP)
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), disk=DISK)
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
def q(n): return struct.unpack_from("<q", em.mem, at[n])[0]
def put(n, v): struct.pack_into("<q", em.mem, at[n], v)


web, steps, halted, ticks, seen = Browser(), 0, False, 0, 0


def run(until, most=60_000_000):
    """the two machines go on until that is so"""
    global steps, halted, ticks, seen
    end = steps + most
    while not until() and not halted and steps < end:
        steps += 8_000; why = em.run(steps); halted = why == "halted"
        if not halted and not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
        n = q("OUTN")
        for i in range(seen, n):
            a = 0x5000000 + (i & 255) * 2048; web.frame(bytes(em.mem[a + 8:a + 8 + struct.unpack_from("<q", em.mem, a)[0]]))
        seen = n; web.turn(); ticks += 1
        if ticks % 4 == 0: put("__TICKS", q("__TICKS") + 1)
        if q("INN") == 0 and web.out:
            for i, f in enumerate(web.out[:32]):
                a = 0x4800000 + i * 2048; struct.pack_into("<q", em.mem, a, len(f)); em.mem[a + 8:a + 8 + len(f)] = f
            put("INN", len(web.out[:32])); web.out = web.out[32:]
    return until()


def split(c):
    head, _, body = c["got"].partition(b"\r\n\r\n"); lines = head.decode("latin-1").split("\r\n")
    h = dict(x.split(": ", 1) for x in lines[1:]); return int((lines[0].split() + ["0", "0"])[1]), h, body


def get(path, method="GET"):
    c = web.ask(f"{method} {path} HTTP/1.1\r\nHost: catg\r\n\r\n".encode()); run(lambda: c["state"] in ("done", "reset")); return split(c)


ok(run(lambda: b"serving this disk" in em.out.getvalue() and q("__TQ_ST") == 7), "serve: it says where, and listens")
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
many = [web.ask(f"GET {p} HTTP/1.1\r\n\r\n".encode()) for p in ("/hello.txt", "/big.bin", "/deep/", "/hello.txt") * 5]
quiet = web.ask(b""); late = web.ask(b"GET /hello.txt HTTP/1.1\r\n\r\n")
run(lambda: all(c["state"] == "done" for c in many) and late["state"] == "done")
ok(all(split(c)[0] == 200 for c in many) and split(many[1])[2] == split(many[17])[2] == FILES["big.bin"], "twenty at once: each gets its answer")
ok(split(late)[0] == 200, "one that connects and says nothing does not hold up the next")
c = many[0]; c["state"] = "again"; web.seg(c, 0x11); run(lambda: c["state"] == "reset")
ok(c["state"] == "reset", "whoever goes on with a connection that is over is told so")
long = web.ask(b"GET / HTTP/1.1\r\nX: " + b"y" * 17000); run(lambda: long["state"] in ("done", "reset")); ok(split(long)[0] == 431, "a request without end: 431")
c = web.ask(b"GET / HTTP/1.1\r\n\r\n", 81); run(lambda: False, 3_000_000); ok(c["state"] == "syn", "nothing answers on another port")
put("KEYS", ord("q")); ok(run(lambda: halted), "q ends it")
c = web.ask(b"GET / HTTP/1.1\r\n\r\n"); ok(q("__TQ_SRV") == 0 and q("__TQ_ST") == 0, "and then nobody listens")
ok(struct.unpack_from("<q", em.mem, 0x5800000)[0] == 0, f"the data stack is as it was ({struct.unpack_from('<q', em.mem, 0x5800000)[0]})")
ok(web.bad == 0, f"every checksum and sequence number was right ({web.bad})")
print("failures:", bad)
sys.exit(1 if bad else 0)
