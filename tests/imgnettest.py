#!/usr/bin/env python3
"""Pictures over the network: the browser's own fetch (lib/http.aa's
__HTTP_GET, as lib/brimg.aa calls it) and decoder (lib/img.aa).

    python3 tests/imgnettest.py

A real web server (Python's http.server, on 127.0.0.1) serves
tests/browse/.  The program runs on the emulator, and its TCP (lib/net.aa:
connect, send, poll, close) is a stand-in whose bytes this test carries to
and from a real socket on that server.  So everything above TCP is the
real thing: the request, the server's headers, the body as it comes in
pieces, a 404.  Each picture (PNG, GIF, JPEG) is decoded on the emulator and compared,
pixel by pixel, with Pillow's reading of the same file (if Pillow is
installed; else with the sizes only).
"""
import functools, http.server, io, os, re, shutil, socket, struct, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


# ---- the server ----------------------------------------------------
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


SITE = os.path.join(ROOT, "tests", "browse")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

# ---- the program ---------------------------------------------------
STUB = """
:__TXB     .zero 65536
:__TXN     .quad 0
:__RXIN    .zero 262144
:__RXINN   .quad 0
:__CONNS   .quad 0
:__N_CANCEL  K 0 R
:__NET_US    K 0 R
:__N_PIP     ! R
:__N_RESOLVE                   # (name -- ip ok)  everything is the test's server
  ! K 0x0100007F K 1 R
:__TCP_CONNECT                 # (ip port ms -- 1)  the test opens a socket when it sees __CONNS change
  ! ! !
  K 0 __TQ_FIN T K 0 __TQ_RST T K 0 __TQ_RXN T K 0 __RXINN T K 0 __TXN T K 2 __TQ_ST T
  __CONNS F K 1 A __CONNS T K 1 R
:__TCP_SEND                    # (buf n -- ok)  into __TXB for the test to take
  D { __TXB __TXN F A Z m } __TXN F A __TXN T K 1 R
:__TCP_CLOSE0
  K 0 __TCP_KEPT T K 0 __TQ_ST T R
:__NET_POLL                    # what the test put in __RXIN arrives
  __RXINN F N __NP_R *
  __RXIN __TQ_RX __TQ_RXN F A __RXINN F MOVE
  __TQ_RXN F __RXINN F A __TQ_RXN T K 0 __RXINN T
:__NP_R
  R
"""
BUF0, BUFMAX, OUT0, OUTSZ = 0x7000000, 0x100000, 0x8000000, 0x400000
FILES = ["red.png", "dots.gif", "wide.png", "sky.jpg", "missing.png", "notes.txt"]
URLS = [f"http://127.0.0.1:{PORT}/{f}" for f in FILES]

src = "MAIN B\n" + STUB
src += ":URLS .byte " + " ".join(" ".join(str(b) for b in u.encode().ljust(256, b"\0")) for u in URLS) + "\n"
src += f":RES .zero {48 * len(URLS)}\n:IX .quad 0\n:RP .quad 0\n"
src += f"""
:MAIN
  IX F K {len(URLS)} E DONE *
  RES IX F K 48 M A RP T
  URLS IX F K 256 M A K {BUF0} IX F K {BUFMAX} M A K {BUFMAX} __HTTP_GET C RP F T
  __HG_STATUS F RP F K 40 A T
  RP F F K 1 L NEXT *
  K {BUF0} IX F K {BUFMAX} M A RP F F __IMG_INFO C RP F K 8 A T
  RP F K 8 A F N NEXT *
  __IMG_W F RP F K 16 A T  __IMG_H F RP F K 24 A T
  K {BUF0} IX F K {BUFMAX} M A RP F F K {OUT0} IX F K {OUTSZ} M A K {OUTSZ} __IMG_DECODE C RP F K 32 A T
:NEXT
  IX F K 1 A IX T MAIN B
:DONE
H
"""
# lib/net.aa as it is, but with the routines above renamed out of the way
STUBBED = re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M)
TMP = tempfile.mkdtemp(prefix="imgnet-")
LIBS = shutil.copytree(C.LIB_DIR, os.path.join(TMP, "lib"))
net = open(os.path.join(LIBS, "net.aa"), encoding="utf-8").read()
for n in STUBBED:
    net = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, net)
open(os.path.join(LIBS, "net.aa"), "w", encoding="utf-8").write(net)
C.LIB_DIR = LIBS
C.EMU_MEM = 256 << 20
try: prog = C.assemble(src, "<imgnettest>")
finally: shutil.rmtree(TMP)
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
q = lambda n: struct.unpack_from("<q", em.mem, at[n])[0]
def put(n, v): struct.pack_into("<q", em.mem, at[n], v)

# ---- run it, carrying the bytes ------------------------------------
print(f"a web server on 127.0.0.1:{PORT} serving tests/browse/")
sock, conns, sent, pending, eof, steps, requests = None, 0, 0, b"", False, 0, []
while True:
    steps += 2_000_000
    why = em.run(steps)
    if q("__CONNS") != conns:              # a new connection: a fresh socket
        if sock: sock.close()
        conns = q("__CONNS")
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=10)
        sock.settimeout(0.02)
        sent, pending, eof = 0, b"", False
        requests.append(b"")
    if sock:
        txn = q("__TXN")
        if txn > sent:
            data = bytes(em.mem[at["__TXB"] + sent:at["__TXB"] + txn]); sent = txn
            requests[-1] += data
            sock.sendall(data)
        try:
            while not eof:
                chunk = sock.recv(65536)
                if not chunk: eof = True
                pending += chunk
        except (socket.timeout, BlockingIOError): pass
        # hand bytes over only once the stub has taken the last ones
        if pending and q("__RXINN") == 0:
            n = min(len(pending), 262144)
            em.mem[at["__RXIN"]:at["__RXIN"] + n] = pending[:n]
            put("__RXINN", n); pending = pending[n:]
        if eof and not pending and q("__RXINN") == 0: put("__TQ_FIN", 1)
    if why == "halted": break
    if not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
    if steps > 400_000_000: raise SystemExit("no end in sight")
if sock: sock.close()
srv.shutdown()

console = em.out.getvalue().decode("latin-1")
ok(len(requests) == len(URLS), f"one connection per picture ({len(requests)})")
ok(all(r.startswith(b"GET /" + f.encode() + b" HTTP/1.1\r\n") and
       f"Host: 127.0.0.1:{PORT}\r\n".encode() in r for r, f in zip(requests, FILES)),
   "each request: GET /name HTTP/1.1, with the Host and port")


def res(i): return struct.unpack_from("<6q", em.mem, at["RES"] + 48 * i)


for i, f in enumerate(FILES):
    n, info, w, h, dec, status = res(i)
    got = bytes(em.mem[BUF0 + i * BUFMAX:BUF0 + i * BUFMAX + max(n, 0)])
    if f == "missing.png":
        ok(status == 404 and n > 0 and b"404" in got and not info,
           f"{f}: status {status}, the server's error page ({n} bytes) is not taken for a picture (the alt text shows)")
        continue
    data = open(os.path.join(SITE, f), "rb").read()
    if f == "notes.txt":
        ok(status == 200 and got == data and not info, f"{f}: fetched ({n} bytes), and not taken for a picture")
        continue
    ok(status == 200 and got == data, f"{f}: status {status}, all {len(data)} bytes as the server sent them ({n})")
    if not (info and dec):
        ok(False, f"{f}: not decoded (info {info}, decode {dec})"); continue
    px = list(struct.unpack_from(f"<{w * h}I", em.mem, OUT0 + i * OUTSZ))
    if Image:
        im = Image.open(io.BytesIO(data)).convert("RGBA")
        want = [a << 24 | r << 16 | g << 8 | b for r, g, b, a in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())]
        tol = 3 if f.endswith(".jpg") else 0             # JPEG: the inverse DCTs round differently
        diff = next((k for k in range(len(want)) if any(abs((px[k] >> s_ & 255) - (want[k] >> s_ & 255)) > tol
                                                        for s_ in (0, 8, 16, 24))), None) if (w, h) == im.size else 0
        ok((w, h) == im.size and diff is None, f"{f}: {w}x{h}, every pixel as Pillow reads it" + (" (within 3)" if tol else "") +
           ("" if diff is None else f" (pixel {diff}: {px[diff]:08x} not {want[diff]:08x})" if (w, h) == im.size
            else f" (Pillow: {im.size})"))
    else:
        ok(w > 0 and h > 0, f"{f}: {w}x{h} (no Pillow here to compare the pixels)")

# ---- where pictures must stop, on a computer with much memory -------
C.LIB_DIR = os.path.join(ROOT, "lib")
prog = C.assemble("""MAIN B
.align 8
:LIM .quad 0
:STY .quad 0
:MAIN
  K 0x100000 K 0x600 T K 0xBFF00000 K 0x608 T K 1 K 0x610 k K 1 K 0x504 k      # 3 GB, says the BIOS
  __BI_END C LIM T  CSS_HI STY T
H
""", "<imgnettest: limit>")
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
why = em.run(1_000_000)
lim, sty = (struct.unpack_from("<q", em.mem, addrs[prog.labels[n]])[0] for n in ("LIM", "STY"))
ok(why == "halted" and 0xF000000 < lim <= sty, f"with 3 GB of memory, pictures stop at {lim:#x}, below the styles at {sty:#x}")

print("failures:", bad)
sys.exit(1 if bad else 0)
