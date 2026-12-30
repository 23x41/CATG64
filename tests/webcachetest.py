#!/usr/bin/env python3
"""Connections that stay open (lib/http.aa, lib/net.aa) and what is kept
between pages (lib/webcache.aa).

    python3 tests/webcachetest.py

A program on the emulator fetches a list of addresses, one after another,
from a small web server written here, which counts connections and notes
each request.  lib/net.aa's TCP is a stand-in whose bytes this test carries
to and from real sockets, as in imgnettest.py; the server can hang up when
it likes, answer in chunks, or say 304.
"""
import io, os, re, shutil, socket, struct, sys, tempfile, threading, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


BIG = bytes((i * 7 + (i >> 8)) & 255 for i in range(700_000))
log, conns = [], []


def chunked(b, sizes=(1, 5, 300, 4096)):
    out, i, k = b"", 0, 0
    while i < len(b):
        n = sizes[k % len(sizes)]; k += 1
        part = b[i:i + n]; i += n
        out += b"%x;x=1\r\n" % len(part) + part + b"\r\n"
    return out + b"0\r\nTrailer: yes\r\n\r\n"


def answer(path, head):
    """(status line and headers, body, hang up after it?)"""
    n = lambda b, more=b"", st=b"200 OK": (b"HTTP/1.1 " + st + b"\r\nContent-Length: %d\r\nContent-Type: text/plain\r\n" % len(b) + more + b"\r\n", b, False)
    if path == "/big": return n(BIG)
    if path == "/chunks": return b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: text/plain\r\n\r\n", chunked(BIG[:9000]), False
    if path == "/empty": return b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n", b"0\r\n\r\n", False
    if path == "/204": return b"HTTP/1.1 204 No Content\r\n\r\n", b"", False
    if path == "/close": return n(b"closing", b"Connection: close\r\n")[:2] + (True,)
    if path == "/old": return b"HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n", b"until the end", True
    if path == "/slam": return n(b"then gone")[:2] + (True,)              # says nothing, and hangs up
    if path == "/away": return n(b"", b"Location: /there\r\n", b"302 Found")
    if path == "/there": return n(b"moved here")
    if path == "/nostore": return n(b"every time", b"Cache-Control: no-store\r\n")
    if path == "/short": return n(b"one second", b"Cache-Control: max-age=1\r\nETag: \"Ab-1\"\r\n") if b"If-None-Match: \"Ab-1\"\r\n" not in head else (b"HTTP/1.1 304 Not Modified\r\nCache-Control: max-age=1\r\n\r\n", b"", False)
    if path == "/dated":
        d = b"Tue, 01 Dec 2026 10:00:00 GMT"
        if b"If-Modified-Since: " + d + b"\r\n" in head: return b"HTTP/1.1 304 Not Modified\r\n\r\n", b"", False
        return n(b"dated", b"Cache-Control: no-cache\r\nLast-Modified: " + d + b"\r\n")
    if path == "/cut": return b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n", b"not all of it", True
    if path == "/404": return n(b"no such thing", b"", b"404 Not Found")
    return n(b"plain " + path.encode())


def serve(c, k):
    buf = b""
    while True:
        while b"\r\n\r\n" not in buf:
            try: d = c.recv(65536)
            except OSError: return
            if not d: c.close(); return
            buf += d
        head, buf = buf.split(b"\r\n\r\n", 1)
        path = head.split(b" ")[1].decode(); log.append((k, path, head + b"\r\n"))
        h, b, end = answer(path, head + b"\r\n")
        c.sendall(h + b)
        if end: c.shutdown(socket.SHUT_RDWR); c.close(); return


srv = socket.create_server(("127.0.0.1", 0)); PORT = srv.getsockname()[1]


def accept():
    while True:
        try: c, _ = srv.accept()
        except OSError: return
        conns.append(c); threading.Thread(target=serve, args=(c, len(conns) - 1), daemon=True).start()


threading.Thread(target=accept, daemon=True).start()

# ---- the program ---------------------------------------------------
STUB = """
:__TXB     .zero 65536
:__TXN     .quad 0
:__RXIN    .zero 262144
:__RXINN   .quad 0
:__CONNS   .quad 0
:__OPENED  .quad 0
:__N_CANCEL  K 0 R
:__NET_US    K 0 R
:__N_PIP     ! R
:__N_RESOLVE  ! K 0x0100007F K 1 R
:SPARE       K 0x9000000 R
:__TCP_CONNECT
  ! ! ! __TCP_UNKEEP C
  K 0 __TQ_FIN T K 0 __TQ_RST T K 0 __TQ_RXN T K 0 __RXINN T K 0 __TXN T K 2 __TQ_ST T
  __CONNS F K 1 A __CONNS T K 1 __OPENED T K 1 R
:__TCP_SEND
  D { __TXB __TXN F A Z m } __TXN F A __TXN T K 1 R
:__TCP_CLOSE0
  K 0 __TCP_KEPT T K 0 __TQ_ST T K 0 __OPENED T R
:__NET_POLL
  __RXINN F N __NP_R *
  __RXIN __TQ_RX __TQ_RXN F A __RXINN F MOVE
  __TQ_RXN F __RXINN F A __TQ_RXN T K 0 __RXINN T
:__NP_R
  R
"""
H, K = "http_get", "kept"
O = f"http://127.0.0.1:{PORT}"
# what is called, the path, ticks that pass before it, r pressed?, what must come, and whether the server is asked: how
JOBS = [
    (H, "/one", 0, 0, b"plain /one", "new"), (H, "/two", 0, 0, b"plain /two", "same"),
    (H, "/big", 0, 0, BIG, "same"), (H, "/chunks", 0, 0, BIG[:9000], "same"), (H, "/empty", 0, 0, b"", "same"),
    (H, "/three", 0, 0, b"plain /three", "same"), (H, "/204", 0, 0, b"", "same"), (H, "/away", 0, 0, b"moved here", "same same"),
    (H, "/404", 0, 0, b"no such thing", "same"), (H, "/four", 7000, 0, b"plain /four", "new"),
    (H, "/close", 0, 0, b"closing", "same"), (H, "/five", 0, 0, b"plain /five", "new"),
    (H, "/old", 0, 0, b"until the end", "same"), (H, "/six", 0, 0, b"plain /six", "new"),
    (H, "/slam", 0, 0, b"then gone", "same"), (H, "/seven", 0, 0, b"plain /seven", "new"),
    (K, "/pic", 0, 0, b"plain /pic", "same"), (K, "/pic", 0, 0, b"plain /pic", ""), (K, "/pic", 50000, 0, b"plain /pic", ""),
    (K, "/pic", 20000, 0, b"plain /pic", "new"), (K, "/pic", 0, 1, b"plain /pic", "same"), (K, "/pic", 0, 0, b"plain /pic", ""),
    (K, "/nostore", 0, 0, b"every time", "same"), (K, "/nostore", 0, 0, b"every time", "same"),
    (K, "/short", 0, 0, b"one second", "same"), (K, "/short", 0, 0, b"one second", ""), (K, "/short", 200, 0, b"one second", "same 304"), (K, "/short", 0, 0, b"one second", ""),
    (K, "/dated", 0, 0, b"dated", "same"), (K, "/dated", 0, 0, b"dated", "same 304"), (K, "/dated", 0, 1, b"dated", "same 304"),
    (K, "/away", 0, 0, b"moved here", "same same"), (K, "/away", 0, 0, b"moved here", ""),
    (K, "/404", 0, 0, b"no such thing", "same"), (K, "/404", 0, 0, b"no such thing", "same"),
    (K, "/big", 0, 0, BIG, "same"), (K, "/big", 0, 0, BIG, ""), (K, "/chunks", 0, 0, BIG[:9000], "same"), (K, "/chunks", 0, 0, BIG[:9000], ""),
    (K, "/cut", 0, 0, b"not all of it", "same"), (K, "/cut", 0, 0, b"not all of it", "new"),
]
BUF, MAX, OUT = 0x7000000, 0x100000, 0x7200000
src = "MAIN B\n" + STUB
src += ":JOBS " + "\n".join(".quad %d %d %d\n .byte %s" % (o == K, t, r, " ".join(str(b) for b in (O + p).encode().ljust(104, b"\0"))) for o, p, t, r, _, _ in JOBS)
src += f"""
.align 8
:IX .quad 0
:JP .quad 0
:MAIN
  SPARE __SPAREHOOK T
  IX F K {len(JOBS)} E DONE *
  JOBS IX F K 128 M A JP T
  __TICKS F JP F K 8 A F A __TICKS T   JP F K 16 A F __WC_SKIP T
  JP F K 24 A K {BUF} K {MAX}  JP F F CACHED *
  __HTTP_GET C GOT B
:CACHED
  __WC_GET C
:GOT
  K {OUT} IX F K 32 M A T
  __HG_STATUS F K {OUT} IX F K 32 M A K 8 A T
:HOLD                          # the test takes the bytes, and says so
  __NET_POLL C K {OUT + 0x10000} F IX F K 1 A E N HOLD *
  IX F K 1 A IX T MAIN B
:DONE
H
"""
STUBBED = re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M)
TMP = tempfile.mkdtemp(prefix="webcache-")
LIBS = shutil.copytree(C.LIB_DIR, os.path.join(TMP, "lib"))
for lib in ("net.aa",):
    text = open(os.path.join(LIBS, lib), encoding="utf-8").read()
    for n in STUBBED: text = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, text)
    open(os.path.join(LIBS, lib), "w", encoding="utf-8").write(text)
C.LIB_DIR = LIBS
C.EMU_MEM = 256 << 20
try: prog = C.assemble(src, "<webcachetest>")
finally: shutil.rmtree(TMP)
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
def rd(a): return struct.unpack_from("<q", em.mem, a)[0]
def q(n): return rd(at[n])
def put(n, v): struct.pack_into("<q", em.mem, at[n], v)


sock, seen, sent, pending, eof, steps, done, got = None, 0, 0, b"", False, 0, 0, []
marks = [(0, 0)]
while True:
    steps += 300_000
    why = em.run(steps)
    if q("__CONNS") != seen:
        if sock: sock.close()
        seen = q("__CONNS"); sock = socket.create_connection(("127.0.0.1", PORT), timeout=10); sock.settimeout(0.005)
        sent, pending, eof = 0, b"", False
    if sock:
        txn = q("__TXN")
        if txn > sent:
            data = bytes(em.mem[at["__TXB"] + sent:at["__TXB"] + txn]); sent = txn
            try: sock.sendall(data)
            except OSError: eof = True
        try:
            while not eof:
                d = sock.recv(65536)
                if not d: eof = True
                pending += d
        except TimeoutError: pass
        except OSError: eof = True
        if pending and q("__RXINN") == 0:
            n = min(len(pending), 100_000)
            em.mem[at["__RXIN"]:at["__RXIN"] + n] = pending[:n]; put("__RXINN", n); pending = pending[n:]
        if eof and not pending and q("__RXINN") == 0 and q("__OPENED"): put("__TQ_FIN", 1)
    ix = q("IX")
    if ix < len(JOBS) and rd(OUT + 32 * ix + 8) and done == ix and why != "halted":
        n = rd(OUT + 32 * ix)
        got.append((n, rd(OUT + 32 * ix + 8), bytes(em.mem[BUF:BUF + max(n, 0)]))); done += 1
        marks.append((len(log), 0)); struct.pack_into("<q", em.mem, OUT + 0x10000, done)
    if why == "halted": break
    if not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
    if steps > 1_500_000_000: raise SystemExit(f"no end in sight, at {JOBS[done][:4]}: " + em.out.getvalue().decode("latin-1")[-600:])
srv.close()

last = -1
for i, (op, path, ticks, r, want, how) in enumerate(JOBS):
    n, status, body = got[i]
    reqs = log[marks[i][0]:marks[i + 1][0]]; ways = []
    for k, p, head in reqs:
        ways.append("same" if k == last else "new"); last = k
    if any(b"If-None-Match" in h or b"If-Modified-Since" in h for _, _, h in reqs): ways.append("304")
    ways = " ".join(ways)
    say = {"": "not asked for", "new": "a new connection", "same": "on the open connection"}.get(how, how)
    ok(body == want and ways == how, f"{op} {path}{', %d s later' % (ticks // 100) if ticks else ''}{', after r' if r else ''}: {len(body)} bytes, status {status}, {say}" + ("" if ways == how else f" (it was: {ways!r})") + ("" if body == want else f" (wrong bytes: {body[:40]!r})"))
ok(all(b" HTTP/1.1\r\n" in h and b"Connection: keep-alive\r\n" in h and f"Host: 127.0.0.1:{PORT}\r\n".encode() in h for _, _, h in log), "every request is HTTP/1.1, with its Host, and asks to stay connected")
print("failures:", bad)
sys.exit(1 if bad else 0)
