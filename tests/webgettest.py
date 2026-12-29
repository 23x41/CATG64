#!/usr/bin/env python3
"""Tests __WEB_GET (lib/http.aa), the download a program with a screen of its
own asks for (WEBGET): what it gives back, what it says, and that it prints
nothing on that screen.

    python3 tests/webgettest.py

The real lib/http.aa runs on the emulator; lib/net.aa's TCP is a stand-in
whose bytes this test provides, and the clock is moved by hand, so thirty
silent seconds take no time.
"""
import io, os, re, shutil, struct, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


STUB = """
:__RXIN    .zero 262144
:__RXINN   .quad 0
:__TXN     .quad 0
:__TXB     .zero 4096
:__REFUSE  .quad 0
:__NONET   .quad 0
:__ESC     .quad 0
:__N_CANCEL  __ESC F R
:__NET_UP    "network: a stand-in" CR __NONET F N R
:__NET_US    K 0 R
:__N_PIP     ! "1.2.3.4" R
:__N_RESOLVE ! K 0x04030201 K 1 R
:__TCP_CONNECT
  ! ! ! __REFUSE F __TC_NO *
  K 0 __TQ_FIN T K 0 __TQ_RST T K 0 __TQ_RXN T K 0 __TXN T K 4 __TQ_ST T K 1 R
:__TC_NO     K -1 R
:__TCP_SEND  D { __TXB __TXN F A Z m } __TXN F A __TXN T K 1 R
:__TCP_CLOSE K 0 __TQ_ST T R
:__NET_POLL
  __RXINN F N __NP_R *
  __RXIN __TQ_RX __TQ_RXN F A __RXINN F MOVE
  __TQ_RXN F __RXINN F A __TQ_RXN T K 0 __RXINN T
:__NP_R
  R
"""
SRC = "MAIN B\n" + STUB + """
:URL .string "http://test.example/genes?id=NM_1&rettype=fasta"
:GO .quad 0
:RES .quad 0
:DONE .quad 0
:HOOKS .quad 0
:HOOKN .quad 0
:SHOWN .quad 0
:PLAIN .quad 0
:SCREEN  ! SHOWN F K 1 A SHOWN T R
:HOOK    HOOKN T HOOKS F K 1 A HOOKS T R
:MAIN
  SCREEN __OUTHOOK T
:WAITING
  GO F N WAITING *
  K 0 GO T
  PLAIN F ISPLAIN *
  URL K 0x7000000 K 100000 HOOK __WEB_GET C RES T
:AFTER
  __OUTHOOK F SCREEN E __WEB_HOOK F N P DONE T
  WAITING B
:ISPLAIN
  URL K 0x7000000 K 100000 __HTTP_GET C RES T AFTER B
"""
tmp = tempfile.mkdtemp(prefix="webget-")
libs = shutil.copytree(C.LIB_DIR, os.path.join(tmp, "lib"))
net = open(os.path.join(libs, "net.aa"), encoding="utf-8").read()
for n in re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M):
    net = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, net)
open(os.path.join(libs, "net.aa"), "w", encoding="utf-8").write(net)
C.LIB_DIR, C.EMU_MEM = libs, 256 << 20
try: prog = C.assemble(SRC, "<webgettest>")
finally: shutil.rmtree(tmp)
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
def q(n): return struct.unpack_from("<q", em.mem, at[n])[0]
def put(n, v): struct.pack_into("<q", em.mem, at[n], v)
steps = 0


def get(*parts, close=True, **vars):
    """one download: each part arrives a second after the last.  -> (result, status, why, bytes)"""
    global steps
    for n in ("DONE", "HOOKS", "HOOKN", "SHOWN", "__REFUSE", "__NONET", "__ESC", "__RXINN"): put(n, 0)
    for n, v in vars.items(): put("__" + n, v)
    parts = list(parts); put("GO", 1)
    for _ in range(600):
        steps += 60_000
        why = em.run(steps)
        if not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
        if q("DONE"): break
        put("__TICKS", q("__TICKS") + 101)
        if q("__TQ_ST") and not q("__RXINN"):
            if parts and callable(parts[0]): parts.pop(0)()
            elif parts:
                b = parts.pop(0); em.mem[at["__RXIN"]:at["__RXIN"] + len(b)] = b; put("__RXINN", len(b))
            elif close: put("__TQ_FIN", 1)
    else: raise SystemExit("no end in sight")
    n = q("RES")
    text = bytes(em.mem[at["__WEB_WHY"]:at["__WEB_WHY"] + 160]).split(b"\0")[0].decode()
    return n, q("__HG_STATUS"), text, bytes(em.mem[0x7000000:0x7000000 + max(n, 0)])


OKAY = b"HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n"
BODY = b">NM_1 a gene\n" + b"ACGTTGCA" * 600 + b"\n"
n, st, why, got = get(OKAY + BODY[:1000], BODY[1000:2000], BODY[2000:3000], BODY[3000:])
ok((n, st) == (len(BODY), 200) and got == BODY, f"a file in four parts, all {n} bytes of it")
ok(q("DONE") == 1, "the screen's own output routine is back, and the hook is gone")
ok(q("SHOWN") == 0, "nothing was printed on the screen meanwhile")
ok(q("HOOKS") >= 2 and 1000 <= q("HOOKN") <= len(BODY), f"the hook was told how far it was ({q('HOOKS')} times, last {q('HOOKN')} bytes)")
req = bytes(em.mem[at["__TXB"]:at["__TXB"] + q("__TXN")])
ok(req.startswith(b"GET /genes?id=NM_1&rettype=fasta HTTP/1.0\r\n") and b"\r\nHost: test.example\r\n" in req, "the request, with its host")

n, st, why, got = get(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nACGTA\r\n", b"3\r\nCGT\r\n0\r\n\r\n")
ok((n, got) == (8, b"ACGTACGT"), "a chunked one is put together")
n, st, why, got = get(b"HTTP/1.0 429 Too Many Requests\r\n\r\nslow down")
ok((n, st, got) == (9, 429, b"slow down"), "an error's page comes with its status")
n, st, why, got = get(OKAY + BODY[:500], lambda: put("__ESC", 1), close=False)
ok(n == -2 and "interrupted" in why, f"Esc in the middle: {n}, {why!r}")
n, st, why, got = get(ESC=1, close=False)
ok(n == -2, f"Esc before the first byte: {n}, {why!r}")
n, st, why, got = get(OKAY + BODY[:500], close=False)
ok(n == -1 and "quiet" in why, f"thirty silent seconds are not a whole file: {n}, {why!r}")
n, st, why, got = get(REFUSE=1)
ok(n == -1 and "failed" in why, f"nobody there: {n}, {why!r}")
n, st, why, got = get(NONET=1)
ok(n == -1 and why == "network: a stand-in", f"no network: {n}, {why!r}")
n, st, why, got = get(OKAY + b"x" * 60000, b"y" * 60000)
ok(n == 100000 and got == b"x" * 60000 + b"y" * 40000, "a longer file than the buffer is cut at the buffer's end")
ok(q("DONE") == 1 and q("SHOWN") == 0, "and still nothing on the screen")
put("PLAIN", 1); put("__WEB_HOOK", at["HOOK"])          # as when a window is closed in the middle of a download
n, st, why, got = get(OKAY + BODY[:1000], BODY[1000:2000], BODY[2000:3000], BODY[3000:])
ok(got == BODY and q("HOOKS") == 0, "the browser's __HTTP_GET never calls a hook somebody left behind")
print("all passed" if not bad else "FAILED")
sys.exit(bool(bad))
