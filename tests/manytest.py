#!/usr/bin/env python3
"""Several connections at once (lib/netmany.aa).

    python3 tests/manytest.py

A program on the emulator gives the workers a list of addresses.  All of
lib/net.aa, lib/http.aa and lib/webcache.aa is the real thing; only the
network card is a stand-in, which hands Ethernet frames to the other end of
the wire and back.  That end is written here: it answers ARP, speaks TCP and
HTTP, takes its time over some answers, sends the segments of all
connections mixed up, refuses a port, and counts what goes on at once.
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


US, THEM, OTHER = bytes([10, 0, 2, 15]), bytes([10, 0, 2, 2]), bytes([10, 0, 2, 9])
NAMES = {b"one.test": THEM, b"two.test": OTHER}
MAC, OURMAC = b"\x52\x55\x0a\x00\x02\x02", b"\x52\x54\x00\x12\x34\x56"


def csum(b):
    if len(b) & 1: b += b"\0"
    s = sum(struct.unpack(f">{len(b) // 2}H", b))
    while s >> 16: s = (s & 0xFFFF) + (s >> 16)
    return s ^ 0xFFFF


def body(name): return bytes((ord(name[-1]) * 7 + i * i // 5) & 255 for i in range(200 + 9000 * (ord(name[-1]) % 5)))


class Peer:
    """the other end of the wire; time is in turns"""
    def __init__(s): s.con, s.out, s.now, s.reqs, s.most, s.bad, s.dns, s.lost = {}, [], 0, [], 0, 0, [], []

    def eth(s, typ, b): s.out.append(OURMAC + MAC + struct.pack(">H", typ) + b)

    def tcp(s, c, fl, data=b"", seq=None):
        h = struct.pack(">HHIIBBHHH", 80, c["port"], (c["nxt"] if seq is None else seq) & 0xFFFFFFFF, c["rcv"], 0x50, fl, 64000, 0, 0) + data
        ck = csum(c["ip"] + US + struct.pack(">HH", 6, len(h)) + h)
        h = h[:16] + struct.pack(">H", ck) + h[18:]
        ip = struct.pack(">BBHHHBBH", 0x45, 0, 20 + len(h), 1, 0, 64, 6, 0) + c["ip"] + US
        s.eth(0x0800, ip[:10] + struct.pack(">H", csum(ip)) + ip[12:] + h)

    def frame(s, f):
        typ, b = f[12:14], f[14:]
        if typ == b"\x08\x06":
            if b[7] == 1 and b[24:28] in (THEM, OTHER): s.eth(0x0806, b[:7] + b"\x02" + MAC + b[24:28] + OURMAC + US)
            return
        n = struct.unpack(">H", b[2:4])[0]; p = b[20:n]
        if b[9] == 17: s.ask(p); return
        s.peer = b[16:20]
        if csum(b[:20]) or csum(b[12:20] + struct.pack(">HH", 6, len(p)) + p): s.bad += 1
        sp, dp, seq, ack, off, fl, win = struct.unpack(">HHIIBBH", p[:16]); data = p[(off >> 4) * 4:]
        if fl & 2:
            c = s.con[sp] = dict(ip=s.peer, port=sp, nxt=1000 + sp, rcv=seq + 1, una=1001 + sp, buf=b"", send=b"", due=None, open=True, win=win)
            if dp != 80:
                h = struct.pack(">HHIIBBHHH", dp, sp, 0, seq + 1, 0x50, 0x14, 0, 0, 0); ck = csum(THEM + US + struct.pack(">HH", 6, 20) + h)
                ip = struct.pack(">BBHHHBBH", 0x45, 0, 40, 1, 0, 64, 6, 0) + THEM + US
                del s.con[sp]; s.eth(0x0800, ip[:10] + struct.pack(">H", csum(ip)) + ip[12:] + h[:16] + struct.pack(">H", ck) + h[18:]); return
            s.tcp(c, 0x12); c["nxt"] += 1; return
        c = s.con.get(sp)
        if not c or fl & 4: return
        if fl & 16: c["una"], c["win"] = ack, win
        if data and seq == c["rcv"]: c["rcv"] += len(data); c["buf"] += data
        elif data: s.bad += 1
        if fl & 1: c["rcv"] += 1; c["open"] = False; s.tcp(c, 0x11); return
        if data: s.tcp(c, 0x10)
        head, sep, rest = c["buf"].partition(b"\r\n\r\n")
        if sep:
            n = int((re.search(rb"Content-Length: (\d+)", head) or [0, 0])[1])
            if len(rest) >= n:
                m, path = head.decode().split()[:2]; c["buf"] = rest[n:]; s.reqs.append((sp, m, path, rest[:n], c["ip"], (re.search(rb"Host: (\S+)", head) or [0, b""])[1]))
                b = body(path) if m == "GET" and "gone" not in path else b"got " + rest[:n]
                st = b"404 Not Found" if "gone" in path else b"200 OK"
                c["due"] = s.now + (10 ** 9 if "never" in path else 12); c["ans"] = b"HTTP/1.1 " + st + b"\r\nContent-Length: %d\r\n\r\n" % len(b) + b
                s.most = max(s.most, sum(x["due"] is not None or bool(x["send"]) for x in s.con.values()))

    def ask(s, p):
        """a name is asked for: the answer comes a while later"""
        q = p[8:]; name, i = [], 12
        while q[i]: name.append(q[i + 1:i + 1 + q[i]]); i += q[i] + 1
        s.dns.append((b".".join(name), s.now))
        a = q[:2] + b"\x81\x80\0\1\0\1\0\0\0\0" + q[12:i + 5] + b"\xc0\x0c\0\1\0\1\0\0\0\x3c\0\4" + NAMES[b".".join(name)]
        u = b"\0\x35" + p[:2] + struct.pack(">HH", 8 + len(a), 0) + a
        ip = struct.pack(">BBHHHBBH", 0x45, 0, 20 + len(u), 1, 0, 64, 17, 0) + THEM + US
        s.lost.append((s.now + 6, ip[:10] + struct.pack(">H", csum(ip)) + ip[12:] + u))

    def turn(s):
        s.now += 1
        for x in [x for x in s.lost if x[0] <= s.now]: s.lost.remove(x); s.eth(0x0800, x[1])
        for c in s.con.values():
            if c["due"] is not None and s.now >= c["due"]: c["send"] += c["ans"]; c["due"] = None
        for _ in range(6):                                      # a segment of each in turn: mixed up
            for c in s.con.values():
                flight = (c["nxt"] - c["una"]) & 0xFFFFFFFF
                if c["send"] and c["open"] and flight + 1400 < min(c["win"], 20000):
                    d, c["send"] = c["send"][:1400], c["send"][1400:]; s.tcp(c, 0x18, d); c["nxt"] += len(d)


FRAMES = 64
STUB = f"""
.align 8
:INN     .quad 0
:OUTN    .quad 0
:SPN     .quad 0
:KEYS    .quad 0
:SPARE   SPN F K 1 A D SPN T K 26 < K 0x10000000 A R      # 64 MB twice
:__POLLC KEYS F D N NOKEY *
  K 0 KEYS T R
:NOKEY   ! K -1 R
:__NET_US K 0 R
:__N_SEND                      # (buf len --)
  OUTN F K 11 < K 0xD000000 A  U U T  K 8 A Z m  OUTN F K 1 A OUTN T R
:__NET_FRAMES
  K 0
:NFL
  D INN F L N NFE *
  D K 11 < K 0xC000000 A D K 8 A Z F __N_GOT C
  K 1 A NFL B
:NFE
  ! K 0 INN T R
"""
G = "http://10.0.2.2/"
ALONE = [G + "file" + c for c in "abcdefghijklmnopqrst"]
LATER = [G + "one", G + "gone", "http://10.0.2.2:81/refused", G + "two", G + "form"]
NAMED = ["http://" + h + ".test/n" + c for c in "abcdef" for h in ("one", "two")]
NEVER = [G + "never" + c for c in "abcdefghi"]
strings = "".join(f':{n}{i} .string "{u}"\n' for n, l in (("A", ALONE), ("L", LATER), ("N", NAMED), ("V", NEVER)) for i, u in enumerate(l))
add = lambda n, l: "".join(f"  {n}{i} K 1 __NM_ADD C !\n" for i in range(len(l)))
OUT = 0xE000000
src = "MAIN B\n" + STUB + strings + f""":FORM .string "name=Rosalind&n=51"
.align 8
:JB .quad 0
:MAIN
  SPARE __SPAREHOOK T  K 1 __N_CARD T K 1 __N_STATE T K 0x0A00020F __N_IP T K 0xFFFFFF00 __N_MASK T
  K 0x563412005452 __N_MAC T  K 0x0A000202 __N_DNS T
  __WC_START C {OUT} T
  __NM_ON C {OUT + 8} T
  K 1 __WC_AHEAD T
{add("N", NAMED)}  __NM_RUN C  __WC_NEWPAGE C
  K 1 {OUT + 88} T
{add("A", ALONE)}  __NM_RUN C  K 0 __WC_AHEAD T
  K 17 GETREG __DSTOP F Z S {OUT + 16} T
{"".join(f"  A{i} K {0x4000000 + i * 0x10000} K 0x10000 __WC_GET C {OUT + 0x100 + i * 8} T" + chr(10) for i in range(len(ALONE)))}
  K 1 {OUT + 24} T
{"".join(f"  L{i} K 2 __NM_ADD C JB T K {i} JB F K 40 A T" + chr(10) for i in range(len(LATER) - 1))}
  L{len(LATER) - 1} K 2 __NM_ADD C JB T K {len(LATER) - 1} JB F K 40 A T  FORM K 18 JB F __NM_POST C
  __NM_START C
  K {len(LATER)}
:LTL
  __NET_POLL C
  __NM_DONE C D N LTN *
  D K 40 A F K 5 < {OUT + 0x400} A                # ( left job rec )
  U K 16 A F U T  U K 24 A F U K 8 A T
  U __NM_BUF C  K 2 ' K 40 A F K 16 < {0x5000000} A  K 3 ' K 16 A F K 0 __MAX C K 0x10000 __MIN C m
  ! __NM_FREE C K 1 S D LTL * K 0
:LTN
  ! D LTL *
  !
  __NM_IDLE C  __NM_ACT F {OUT + 32} T  __NM_CUR F {OUT + 40} T
  K 1 __WC_AHEAD T
{add("V", NEVER)}  K 1 {OUT + 48} T
  __NM_RUN C  K 0 __WC_AHEAD T
  __NM_ACT F __NM_LEFT F O {OUT + 56} T
  V0 K 0x4800000 K 0x10000 __WC_GET C {OUT + 64} T
  A3 K 0x4800000 K 0x10000 __HTTP_GET C {OUT + 72} T
  K 17 GETREG __DSTOP F Z S {OUT + 80} T
H
"""
src = re.sub(rf"(?<![\w.]){OUT // 10 ** 6}\d{{6}}(?!\w)", lambda m: "K " + m[0], src)
STUBBED = re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M)
TMP = tempfile.mkdtemp(prefix="many-")
LIBS = shutil.copytree(C.LIB_DIR, os.path.join(TMP, "lib"))
for lib in ("net.aa", "std.aa"):
    text = open(os.path.join(LIBS, lib), encoding="utf-8").read()
    for n in STUBBED: text = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, text)
    open(os.path.join(LIBS, lib), "w", encoding="utf-8").write(text)
C.LIB_DIR = LIBS
C.EMU_MEM = 512 << 20
try: prog = C.assemble(src, "<manytest>")
finally: shutil.rmtree(TMP)
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
def rd(a): return struct.unpack_from("<q", em.mem, a)[0]
def q(n): return rd(at[n])
def put(n, v): struct.pack_into("<q", em.mem, at[n], v)


peer, steps, esc, marks, ticks = Peer(), 0, None, {}, 0
while True:
    steps += 8_000
    why = em.run(steps)
    n = q("OUTN")
    for i in range(n):
        a = 0xD000000 + i * 2048; peer.frame(bytes(em.mem[a + 8:a + 8 + rd(a)]))
    put("OUTN", 0); peer.turn()
    ticks += 1
    if ticks % 4 == 0: put("__TICKS", q("__TICKS") + 1)
    if q("INN") == 0 and peer.out:
        for i, f in enumerate(peer.out[:FRAMES]):
            a = 0xC000000 + i * 2048; struct.pack_into("<q", em.mem, a, len(f)); em.mem[a + 8:a + 8 + len(f)] = f
        put("INN", min(len(peer.out), FRAMES)); peer.out = peer.out[FRAMES:]
    if rd(OUT + 88) and "names" not in marks: marks["names"] = len(peer.reqs); named, peer.reqs, peer.most = peer.reqs, [], 0
    if rd(OUT + 24) and "ahead" not in marks: marks["ahead"] = (len(peer.reqs), len({r[0] for r in peer.reqs}), peer.most)
    if rd(OUT + 48) and esc is None and sum("never" in r[2] for r in peer.reqs) >= 7: esc = steps; put("KEYS", 27)
    if why == "halted": break
    if not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
    if steps > 40_000_000: raise SystemExit("no end in sight: " + em.out.getvalue().decode("latin-1")[-800:])

ok(rd(OUT) == 1 and rd(OUT + 8) == 1, "the memory is there, and the workers")
ok(len(named) == len(NAMED) and all(r[4] == NAMES[r[5]] for r in named), "two servers by name: every request went to the right one")
ok(sorted(n for n, _ in peer.dns) == [b"one.test", b"two.test"], f"and each name was looked up once ({len(peer.dns)})")
n, c, most = marks["ahead"]
ok(n == len(ALONE) and c == 7 and most == 7, f"{len(ALONE)} files: {n} requests on {c} connections, {most} at once")
got = [bytes(em.mem[0x4000000 + i * 0x10000:][:rd(OUT + 0x100 + i * 8)]) if rd(OUT + 0x100 + i * 8) >= 0 else None for i in range(len(ALONE))]
ok(all(g == body(u) for g, u in zip(got, ALONE)), f"every one as it was sent, {sum(map(len, filter(None, got)))} bytes, though their segments came mixed up")
ok(sum(r[2].startswith("/file") for r in peer.reqs) == len(ALONE) + 1, "and not asked for again, when they are wanted")
ok(rd(OUT + 16) == 0 and rd(OUT + 80) == 0, f"the program's own data stack is as it was ({rd(OUT + 16)}, {rd(OUT + 80)})")
res = [(rd(OUT + 0x400 + i * 32), rd(OUT + 0x408 + i * 32)) for i in range(len(LATER))]
txt = [bytes(em.mem[0x5000000 + i * 0x10000:][:max(0, r[0])]) for i, r in enumerate(res)]
ok(res[0][1] == 200 and txt[0] == body("/one") and res[3][1] == 200 and txt[3] == body("/two"), "asked for, and handed over while the program goes on")
ok(res[1][1] == 404 and txt[1] == b"got ", "a 404 comes with its status")
ok(res[2][0] == -1, "a port that is refused: -1")
ok(res[4][1] == 200 and txt[4] == b"got name=Rosalind&n=51", f"a form's data goes with it ({txt[4]!r})")
ok(rd(OUT + 32) == 0 and rd(OUT + 40) == 0, "then the workers rest")
ok(esc is not None and rd(OUT + 56) == 0, "a server that never answers: Esc stops them all")
ok(rd(OUT + 64) == -1, "and the page does without those files")
ok(rd(OUT + 72) == len(body(ALONE[3])), "the program's own connection still works")
ok(peer.bad == 0, "every checksum and sequence number was right")
print("failures:", bad)
sys.exit(1 if bad else 0)
