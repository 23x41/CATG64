"""The other end of the wire, for tests of what the OS serves or joins (servetest, duotest).

lib/net.aa's TCP is the real thing; only the network card is a stand-in, which
hands Ethernet frames to the Python here and back.  `Machine(source, ...)` is a
program on the emulator with that card, `Client` the computer it talks to.
"""
import io, os, re, shutil, struct, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

US, THEM = bytes([10, 0, 3, 15]), bytes([10, 0, 3, 2])
MAC, OURMAC = b"\x52\x55\x0a\x00\x02\x02", b"\x52\x54\x00\x12\x34\x56"


def csum(b):
    if len(b) & 1: b += b"\0"
    s = sum(struct.unpack(f">{len(b) // 2}H", b))
    while s >> 16: s = (s & 0xFFFF) + (s >> 16)
    return s ^ 0xFFFF


class Client:
    """the other end of the wire: a client with many connections"""
    def __init__(s): s.con, s.out, s.bad, s.port, s.listens = {}, [], 0, 40000, ()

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
        if fl & 0x12 == 2 and dp in s.listens:                  # it calls us
            c = s.con[dp] = dict(port=dp, to=sp, nxt=9 * dp, rcv=seq + 1, req=b"", got=b"", state="open", age=0)
            s.seg(c, 0x12); c["nxt"] += 1; return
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

    def say(s, c, data): s.seg(c, 0x18, data); c["nxt"] += len(data)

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


class Machine:
    """a program on the emulator: MAIN is `body`; keys are typed into it"""
    def __init__(m, body, disk=None, data=""):
        src = "MAIN B\n" + STUB + f""":MAIN
  K 1 __N_CARD T K 1 __N_STATE T K 0x0A00030F __N_IP T K 0xFFFFFF00 __N_MASK T K 0x563412005452 __N_MAC T
  {body}
  K 17 GETREG __DSTOP F Z S K 0x5800000 T
H
""" + data
        tmp, libs = tempfile.mkdtemp(prefix="wire-"), C.LIB_DIR
        try:
            C.LIB_DIR = shutil.copytree(libs, os.path.join(tmp, "lib"))
            for lib in ("net.aa", "std.aa"):
                text = open(os.path.join(C.LIB_DIR, lib), encoding="utf-8").read()
                for n in re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M): text = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, text)
                open(os.path.join(C.LIB_DIR, lib), "w", encoding="utf-8").write(text)
            prog = C.assemble(src, "<wire>")
        finally: C.LIB_DIR = libs; shutil.rmtree(tmp)
        m.em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), disk=disk)
        _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
        m.at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
        m.web, m.steps, m.halted, m.ticks, m.seen, m.keys = Client(), 0, False, 0, 0, b""

    def q(m, n): return struct.unpack_from("<q", m.em.mem, m.at[n] if isinstance(n, str) else n)[0]
    def put(m, n, v): struct.pack_into("<q", m.em.mem, m.at[n], v)
    def text(m, n): a = m.at[n]; return bytes(m.em.mem[a:m.em.mem.index(0, a)]).decode("latin-1")
    def left(m): return m.q(0x5800000)                          # what the program left on the data stack
    def out(m): return m.em.out.getvalue()

    def run(m, until, most=60_000_000):
        """the two machines go on until that is so"""
        end = m.steps + most
        while not until() and not m.halted and m.steps < end:
            m.steps += 8_000; why = m.em.run(m.steps); m.halted = why == "halted"
            if not m.halted and not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
            n = m.q("OUTN")
            for i in range(m.seen, n):
                a = 0x5000000 + (i & 255) * 2048; m.web.frame(bytes(m.em.mem[a + 8:a + 8 + m.q(a)]))
            m.seen = n; m.web.turn(); m.ticks += 1
            if m.ticks % 4 == 0: m.put("__TICKS", m.q("__TICKS") + 1)
            if m.keys and m.q("KEYS") == 0: m.put("KEYS", m.keys[0]); m.keys = m.keys[1:]
            if m.q("INN") == 0 and m.web.out:
                for i, f in enumerate(m.web.out[:32]):
                    a = 0x4800000 + i * 2048; struct.pack_into("<q", m.em.mem, a, len(f)); m.em.mem[a + 8:a + 8 + len(f)] = f
                m.put("INN", len(m.web.out[:32])); m.web.out = m.web.out[32:]
        return until()
