#!/usr/bin/env python3
"""Checks lib/x509.aa (and the root store in lib/roots.aa):

    python3 tests/x509test.py

The certificates are in tests/x509/: test-*.der is a chain made with
openssl for these checks (root, an intermediate signed with SHA-384,
leaves signed with SHA-256 and SHA-512, a certificate that is not a CA
pretending to issue one, an ECDSA intermediate), and example-*.der,
github-*.der and wikipedia-*.der are the chains those servers sent on
2026-12-09 (wikipedia's is ECDSA all the way: a P-256 leaf under P-384
intermediates and ISRG Root X2).

The OS's parser is compared field by field with the reader in
tools/mkroots.py; host names, dates and whole chains are checked for the
answers they should give.  Each RSA signature takes 20 to 80 seconds on
the emulator and each ECDSA one longer, so the whole file is several minutes.
"""
import datetime, io, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C  # noqa: E402
import mkroots      # noqa: E402

DIR = os.path.join(ROOT, "tests", "x509")
bad = 0
X5_RECS = 0x2909000


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


def der(name): return open(os.path.join(DIR, name + ".der"), "rb").read()


def run(body, bufs=(), blobs=(), extra=""):
    """assemble `body` (the libraries come in by themselves), run it, and
    hand back a reader for labels and one for raw addresses"""
    src = "MAIN B\n"
    for n, sz in bufs: src += f":{n} .zero {sz}\n"
    for n, b in blobs:
        src += f":{n} .byte " + (" ".join(str(x) for x in b) if b else "0") + "\n"
    src += extra + ":MAIN\n" + body + "\nH\n"
    prog = C.assemble(src, "<x509test>")
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    why = em.run(20_000_000_000)
    if why != "halted": raise SystemExit(f"the program stopped: {why}")
    _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
    at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
    return (lambda n, sz: bytes(em.mem[at[n]:at[n] + sz])), (lambda a, sz: bytes(em.mem[a:a + sz])), at


def q(b, off): return struct.unpack("<q", b[off:off + 8])[0]


# ---- parsing -------------------------------------------------------
print("parsing, field by field against tools/mkroots.py")
names = ["test-root", "test-inter", "test-leaf", "test-leaf512", "test-notca", "test-leaf3",
         "test-ecinter", "test-ecleaf", "example-1", "example-2", "example-3", "example-4",
         "github-1", "github-2", "github-3"]
SIGS = {"0b": 1, "0c": 2, "0d": 3}
body = "".join(f"C{i} K {len(der(n))} RC{i} __X5_PARSE C OK{i} T\n" for i, n in enumerate(names))
get, mem, at = run(body, [(f"RC{i}", 256) for i in range(len(names))] + [(f"OK{i}", 8) for i in range(len(names))],
                   [(f"C{i}", der(n)) for i, n in enumerate(names)])
for i, n in enumerate(names):
    d, rec, f = der(n), get(f"RC{i}", 256), mkroots.parse(der(n))
    base = at[f"C{i}"]
    def span(off): return mem(q(rec, off), q(rec, off + 8)) if q(rec, off) else b""
    alg = f["sigalg"]
    want_alg = SIGS.get(alg.hex()[-2:], 0) if alg.startswith(bytes.fromhex("2a864886f70d0101")) else \
        {"02": 5, "03": 6}.get(alg.hex()[-2:], 0)
    key = span(96)
    checks = [
        q(get(f"OK{i}", 8), 0) == 1,
        mem(q(rec, 0), q(rec, 8)) == f["tbs"],
        q(rec, 16) == want_alg,
        span(24) == f["sig"],
        span(40) == f["issuer"] and span(56) == f["subject"],
        q(rec, 72) == f["not_before"] and q(rec, 80) == f["not_after"],
        q(rec, 88) == f["type"],
        (key.lstrip(b"\0") == f["n"] and span(112) == f["e"]) if f["type"] == 1 else key == f["n"],
        q(rec, 144) == int(f["ca"]),
    ]
    sans = []
    if q(rec, 128):
        p, e = q(rec, 128) - base, q(rec, 128) - base + q(rec, 136)
        sans = [d[a:b].decode() for t, i_, a, b in mkroots.children(d, p, e) if t == 0x82]
    checks.append(sans == f["san"])
    ok(all(checks), f"{n}: " + ("every field" if all(checks) else
                                 "fields wrong: " + str([k for k, c in enumerate(checks) if not c])))
ok(q(get("RC0", 256), 0) == at["C0"] + 4, "a record points into the certificate itself (nothing is copied)")
broken = der("test-leaf")[:300]
get, mem, at = run(f"BR K {len(broken)} RB __X5_PARSE C OKB T", [("RB", 256), ("OKB", 8)], [("BR", broken)])
ok(q(get("OKB", 8), 0) == 0, "a certificate cut short is refused")

# ---- dates ---------------------------------------------------------
print("dates")
stamps = [0, 951782400, 1709210096, 1798761599, 1798761600, 2147483647, 4102444800, 1765242023]
def civil(t):
    d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    return int(d.strftime("%Y%m%d%H%M%S"))
get, _, _ = run("".join(f"K {t} __X5_CIVIL C TS{i} T\n" for i, t in enumerate(stamps)),
                [(f"TS{i}", 8) for i in range(len(stamps))])
for i, t in enumerate(stamps):
    ok(q(get(f"TS{i}", 8), 0) == civil(t), f"__X5_CIVIL {t} = {civil(t)}")

# ---- host names ----------------------------------------------------
print("host names (test-leaf: test.catg64.example, *.wild.catg64.example)")
hosts = [("test.catg64.example", 1), ("TEST.Catg64.Example", 1), ("a.wild.catg64.example", 1),
         ("xn--bcher-kva.wild.catg64.example", 1), ("wild.catg64.example", 0),
         ("a.b.wild.catg64.example", 0), ("other.catg64.example", 0), ("test.catg64.example.evil", 0),
         ("test.catg64.exampl", 0), ("", 0)]
body = "LF K 860 RL __X5_PARSE C !\n" + "".join(
    f"RL HN{i} K {len(h)} __X5_HOST C HR{i} T\n" for i, (h, _) in enumerate(hosts))
get, _, _ = run(body, [("RL", 256)] + [(f"HR{i}", 8) for i in range(len(hosts))],
                [("LF", der("test-leaf"))] + [(f"HN{i}", h.encode()) for i, (h, _) in enumerate(hosts)])
for i, (h, want) in enumerate(hosts):
    ok(q(get(f"HR{i}", 8), 0) == want, f"{h or '(empty)'!r} {'fits' if want else 'does not fit'}")

# ---- chains --------------------------------------------------------
print("chains (1 good, 2 bad signature, 3 no root, 4 dates, 5 host, 6 unsupported, 7 not a CA)")
def root_entry(name):
    f = mkroots.parse(der(name))
    return (bytes([f["type"]]) + len(f["subject"]).to_bytes(2, "big") + f["subject"] +
            len(f["n"]).to_bytes(2, "big") + f["n"] + bytes([len(f["e"])]) + f["e"])
TESTROOTS = root_entry("test-root") + b"\0"
tampered = bytearray(der("test-leaf")); tampered[400] ^= 1          # inside the public key
ectampered = bytearray(der("test-ecleaf")); ectampered[-1] ^= 1     # the last byte of s
certs = {n: der(n) for n in ["test-leaf", "test-inter", "test-root", "test-leaf512", "test-leaf3",
                              "test-notca", "test-ecinter", "test-ecleaf",
                              "example-1", "example-2", "example-3", "example-4",
                              "github-1", "github-2", "github-3",
                              "wikipedia-1", "wikipedia-2", "wikipedia-3", "wikipedia-4"]}
certs["tampered"] = bytes(tampered)
certs["ectampered"] = bytes(ectampered)
label = {n: "CE" + str(i) for i, n in enumerate(certs)}
NOW, LATE, EARLY = 20261209010000, 20280101000000, 20260501000000
cases = [  # (what, chain, host, now, own roots?, answer)
    ("leaf + intermediate (SHA-384) to the test root", ["test-leaf", "test-inter"], "test.catg64.example", NOW, 1, 1),
    ("a leaf signed with SHA-512", ["test-leaf512", "test-inter"], "a.wild.catg64.example", NOW, 1, 1),
    ("the root sent along too", ["test-leaf", "test-inter", "test-root"], "test.catg64.example", NOW, 1, 1),
    ("intermediates in the wrong order still chain", ["test-leaf", "test-root", "test-inter"],
     "test.catg64.example", NOW, 1, 1),
    ("a changed byte in the leaf", ["tampered", "test-inter"], "test.catg64.example", NOW, 1, 2),
    ("no intermediate", ["test-leaf"], "test.catg64.example", NOW, 1, 3),
    ("the test root is not trusted by default", ["test-leaf", "test-inter"], "test.catg64.example", NOW, 0, 3),
    ("after the leaf expired", ["test-leaf", "test-inter"], "test.catg64.example", LATE, 1, 4),
    ("before the leaf was valid", ["test-leaf", "test-inter"], "test.catg64.example", EARLY, 1, 4),
    ("the wrong host", ["test-leaf", "test-inter"], "www.catg64.example", NOW, 1, 5),
    ("an ECDSA intermediate (P-256, SHA-256)", ["test-ecleaf", "test-ecinter"], "test.catg64.example", NOW, 1, 1),
    ("   its leaf's signature changed", ["ectampered", "test-ecinter"], "test.catg64.example", NOW, 1, 2),
    ("issued by a certificate that is not a CA", ["test-leaf3", "test-notca", "test-inter"],
     "other.catg64.example", NOW, 1, 7),
    ("example.com as its server sent it, Mozilla's roots", ["example-1", "example-2", "example-3", "example-4"],
     "example.com", NOW, 0, 1),
    ("github.com (SHA-384 up the chain), Mozilla's roots", ["github-1", "github-2", "github-3"],
     "github.com", NOW, 0, 1),
    ("en.wikipedia.org (ECDSA P-256 and P-384, SHA-384), Mozilla's roots",
     ["wikipedia-1", "wikipedia-2", "wikipedia-3", "wikipedia-4"], "en.wikipedia.org", NOW, 0, 1),
]
extra = "".join(f":{label[n]} .byte " + " ".join(str(x) for x in d) + "\n" for n, d in certs.items())
extra += ":TROOTS .byte " + " ".join(str(x) for x in TESTROOTS) + "\n"
body, blobs, bufs = "", [], []
for i, (what, chain, host, now, own, _) in enumerate(cases):
    extra += f":LS{i}\n" + "".join(f"  .quad {label[n]} {len(certs[n])}\n" for n in chain)
    blobs.append((f"HS{i}", host.encode()))
    bufs.append((f"RS{i}", 8))
    body += ("TROOTS" if own else "K 0") + " __X5_RTS T\n"
    body += f"LS{i} K {len(chain)} HS{i} K {len(host)} K {now} __X509_CHECK C RS{i} T\n"
get, _, _ = run(body, bufs, blobs, extra)
for i, (what, chain, host, now, own, want) in enumerate(cases):
    got = q(get(f"RS{i}", 8), 0)
    ok(got == want, f"{what}: {got}" + ("" if got == want else f" (wanted {want})"))

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
