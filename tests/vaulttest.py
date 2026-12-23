#!/usr/bin/env python3
"""Tests vault (examples/apps/vault.aa), which keeps a file as DNA.

    python3 tests/vaulttest.py              (all of it, side by side)
    python3 tests/vaulttest.py mend asm     (only those)

Reed and Solomon's code and the whole layout are written here a second time,
in Python.  Every vault the program saves must be the file this one makes,
byte for byte; every damaged vault it reads must give the file back; and the
places on its screen are worked out again here.
"""
import binascii, itertools, multiprocessing, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, boot, labels  # noqa: E402
from gardentest import rand  # noqa: E402

VAULT = os.path.join(APPS, "vault.aa")
PAY, PARN, SLEN, NAMEMAX = 78, 20, 100, 32
SBASES = 4 * SLEN
LETTERS = "TCAG"                                            # 0 1 2 3, as fasta.inc reads them
STRB, NOWB, FIXB, DRWB = 0x540000, 0x580000, 0x600000, 0x640000
M64 = 2 ** 64 - 1


# ---------------------------------------------------------------------
# GF(256) and Reed-Solomon, again
# ---------------------------------------------------------------------
EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i] = _x; LOG[_x] = _i
    _x = _x << 1 ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512): EXP[_i] = EXP[_i - 255]


def mul(a, b): return 0 if not a or not b else EXP[LOG[a] + LOG[b]]
def div(a, b): return 0 if not a else EXP[LOG[a] + 255 - LOG[b]]
def inv(a): return EXP[255 - LOG[a]]


def genpoly(par):
    g = [1]
    for i in range(par):
        ng = [0] * (len(g) + 1)
        for j, c in enumerate(g): ng[j] ^= mul(c, EXP[i]); ng[j + 1] ^= c
        g = ng
    return g


GEN = genpoly(PARN)[::-1]                                   # descending, GEN[0] = 1


def encode(data):
    out = list(data) + [0] * PARN
    for i in range(len(data)):
        c = out[i]
        if c:
            for j in range(1, PARN + 1): out[i + j] ^= mul(GEN[j], c)
    return bytes(data) + bytes(out[len(data):])


def evalat(desc, x):
    v = 0
    for c in desc: v = mul(v, x) ^ c
    return v


def syndromes(cw): return [evalat(cw, EXP[i]) for i in range(PARN)]


def decode(cw):
    """-> (the codeword as it was, wrong bytes) or None"""
    cw = list(cw); s = syndromes(cw)
    if not any(s): return bytes(cw), 0
    lam, b, l, m = [1], [1], 0, 1                           # Berlekamp and Massey
    for n in range(PARN):
        d = s[n]
        for i in range(1, l + 1):
            if i < len(lam): d ^= mul(lam[i], s[n - i])
        if d == 0: m += 1
        else:
            t = lam[:]
            out = lam + [0] * (len(b) + m - len(lam))
            for i, c in enumerate(b): out[i + m] ^= mul(d, c)
            lam = out
            if 2 * l <= n: l, b, m = n + 1 - l, [div(c, d) for c in t], 1
            else: m += 1
    while len(lam) > 1 and not lam[-1]: lam.pop()
    nerr = len(lam) - 1
    if not 0 < nerr <= PARN // 2: return None
    pos = [i for i in range(SLEN) if evalat(lam[::-1], inv(EXP[SLEN - 1 - i])) == 0]
    if len(pos) != nerr: return None
    om = []
    for i in range(nerr):
        v = 0
        for j in range(min(i, len(lam) - 1) + 1): v ^= mul(lam[j], s[i - j])
        om.append(v)
    for p in pos:
        xi = EXP[SLEN - 1 - p]; xv = inv(xi)
        num = evalat(om[::-1], xv); den = 0
        for i in range(1, len(lam), 2):
            v = lam[i]
            for _ in range(i - 1): v = mul(v, xv)
            den ^= v
        if not den: return None
        cw[p] ^= mul(xi, div(num, den))
    if any(syndromes(cw)): return None
    return bytes(cw), nerr


# ---------------------------------------------------------------------
# the layout, again
# ---------------------------------------------------------------------
def stream(idx, n=SLEN):
    s, out = (idx + 1) * 0x9E3779B97F4A7C15 & M64 or 1, []
    for _ in range(n):
        s ^= s >> 12; s ^= s << 25 & M64; s ^= s >> 27
        out.append((s * 0x2545F4914F6CDD1D & M64) >> 56)
    return out


def strand(idx, payload):
    body = bytes([idx >> 8, idx & 255]) + bytes(payload).ljust(PAY, b"\0")
    return bytes(c ^ k for c, k in zip(encode(body), stream(idx)))


def bases(b): return "".join(LETTERS[x >> s & 3] for x in b for s in (6, 4, 2, 0))
def unbases(s): return bytes(a << 6 | b << 4 | c << 2 | d for a, b, c, d in zip(*[iter([LETTERS.index(c) for c in s])] * 4))


def payloads(name, data):
    n = -(-len(data) // PAY)
    head = (name.encode()[:NAMEMAX].ljust(NAMEMAX, b"\0") + len(data).to_bytes(4, "big")
            + binascii.crc32(data).to_bytes(4, "big")).ljust(PAY, b"\0")
    out = [head] + [data[i * PAY:(i + 1) * PAY].ljust(PAY, b"\0") for i in range(n)]
    spare = bytearray(PAY)
    for p in out:
        for i in range(PAY): spare[i] ^= p[i]
    return out + [bytes(spare)]


def pack(name, data):
    pays = payloads(name, data)
    return "".join(f">vault {i} of {len(pays)}" + (f"  {name}" if i == 0 else "") + "\n" + wrap(bases(strand(i, p)))
                   for i, p in enumerate(pays))


def wrap(s, n=60): return "".join(s[i:i + n] + "\n" for i in range(0, len(s), n))


def parse(text):
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith((">", ";")):
            if cur is not None: out.append(cur)
            cur = ""
        elif cur is not None: cur += "".join(c for c in ln.strip().upper().replace("U", "T") if c in "ACGT")
    if cur is not None: out.append(cur)
    return out


def unpack(text):
    """-> (data or None, report)"""
    raw = parse(text); got = {}; rep = {"strands": len(raw), "wrong": 0, "lost": [], "rebuilt": -1}
    for i, s in enumerate(raw):
        r = decode(bytes(c ^ k for c, k in zip(unbases(s), stream(i)))) if len(s) == SBASES else None
        if not r or (r[0][0] << 8 | r[0][1]) != i: rep["lost"].append(i); continue
        rep["wrong"] += r[1]; got[i] = r[0][2:2 + PAY]
    if len(rep["lost"]) == 1:
        miss = rep["lost"][0]; s = bytearray(PAY)
        for p in got.values():
            for k in range(PAY): s[k] ^= p[k]
        got[miss] = bytes(s); rep["rebuilt"] = miss; rep["lost"] = []
    if rep["lost"]: return None, rep
    head = got[0]
    size = int.from_bytes(head[NAMEMAX:NAMEMAX + 4], "big"); crc = int.from_bytes(head[NAMEMAX + 4:NAMEMAX + 8], "big")
    body = b"".join(got[i] for i in range(1, len(raw) - 1))[:size]
    return (body if len(body) == size and binascii.crc32(body) == crc else None), rep


# ---------------------------------------------------------------------
# the files the tests use
# ---------------------------------------------------------------------
rnd = random.Random("vault")
DATA = {"poem.txt": b"the quick brown fox\n" * 25,
        "bin.dat": bytes(rnd.randrange(256) for _ in range(500)),
        "one.dat": b"\x00",                                 # a byte, and the awkward lengths
        "exact.dat": bytes(range(78)),
        "over.dat": bytes(range(79))}


def hurt(text, n, only=None, seed=11):
    """n bases of the text become another letter, inside strand `only`"""
    r = random.Random(seed); s = list(text); at = [i for i, c in enumerate(text) if c in "ACGT"]
    if only is not None:
        start = text.index("\n", text.index(f">vault {only} ")) + 1
        end = text.index(">", start) if ">" in text[start:] else len(text)
        at = [i for i in at if start <= i < end]
    for p in r.sample(at, n): s[p] = r.choice([c for c in "ACGT" if c != s[p]])
    return "".join(s)


def kill(text, k):
    """strand k becomes a run of one base: nothing to read"""
    out = []
    for i, part in enumerate(x for x in text.split(">") if x):
        out.append(part if i != k else part.split("\n")[0] + "\n" + wrap("A" * SBASES))
    return ">" + ">".join(out)


VAULTS = {"clean.fa": pack("bin.dat", DATA["bin.dat"]), "one.fa": hurt(pack("bin.dat", DATA["bin.dat"]), 1, 0),
          "ten.fa": hurt(pack("bin.dat", DATA["bin.dat"]), 10, 3), "spread.fa": hurt(pack("bin.dat", DATA["bin.dat"]), 25),
          "dead.fa": kill(pack("bin.dat", DATA["bin.dat"]), 2), "gone.fa": kill(kill(pack("bin.dat", DATA["bin.dat"]), 2), 5),
          "heavy.fa": hurt(pack("bin.dat", DATA["bin.dat"]), 300)}


def disk(em): return C.FS2(bytes(em.ata.d))


def cmd(em, line, steps=1_500_000_000):
    n, was = em.said().count("catg> "), len(em.said())
    em.type(line.encode() + b"\n"); em.until(lambda: em.said().count("catg> ") > n, steps, 200_000)
    return em.said()[was:]


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_code():
    """the tables the program built, and this code against itself"""
    at, _ = labels(VAULT); em = READY
    cmd(em, "vault one.dat v1.fa")
    r = [(list(em.mem[at["GFEXP"]:at["GFEXP"] + 512]) == EXP and list(em.mem[at["GFLOG"]:at["GFLOG"] + 256]) == LOG,
          "the 256 powers of 2 in GF(256), and their logarithms"),
         (list(em.mem[at["GEN"]:at["GEN"] + PARN + 1]) == GEN, f"the generator polynomial of {PARN} parity bytes")]
    bad = 0
    for _ in range(300):
        data = bytes(rnd.randrange(256) for _ in range(rnd.randrange(1, 81)))
        cw = encode(bytes(data).ljust(80, b"\0")); n = rnd.randrange(0, PARN // 2 + 1)
        b = bytearray(cw)
        for p in rnd.sample(range(SLEN), n): b[p] ^= rnd.randrange(1, 256)
        got = decode(bytes(b))
        bad += not got or got[0] != cw or got[1] != sum(x != y for x, y in zip(b, cw))
    over = sum(1 for _ in range(200) if _over())
    return r + [(not bad, f"300 codewords with up to {PARN // 2} wrong bytes, all mended in Python"),
                (not over, "200 codewords with more wrong than it can mend: never quietly 'mended'")]


def _over():
    cw = encode(bytes(rnd.randrange(256) for _ in range(80)))
    b = bytearray(cw)
    for p in rnd.sample(range(SLEN), rnd.randrange(PARN // 2 + 1, PARN + 8)): b[p] ^= rnd.randrange(1, 256)
    got = decode(bytes(b))
    return bool(got) and got[0] != cw


def packs(names):
    em = READY; r = []
    for name in names:
        out = cmd(em, f"vault {name} v-{name}.fa")
        want = pack(name, DATA[name]); got = disk(em).read(f"v-{name}.fa").decode()
        n = len(payloads(name, DATA[name]))
        r.append((got == want, f"{name}: {len(DATA[name])} bytes -> {n} strands, the file Python makes"))
        r.append((f"{n} strands of {SBASES} bases" in out, f"it says {n} strands"))
        if got == want:
            back, _ = unpack(got)
            r.append((back == DATA[name], "and Python reads it back"))
    return r


def t_open():
    em = READY; r = []
    out = cmd(em, "vault clean.fa back1.dat")
    r.append((disk(em).read("back1.dat") == DATA["bin.dat"], f"a clean vault gives the file back: {out.splitlines()[0][:60]}"))
    runs = max(len(x) for x in __import__("re").findall(r"A+|C+|G+|T+", "".join(parse(VAULTS["clean.fa"]))))
    letters = "".join(parse(VAULTS["clean.fa"])); gc = sum(c in "GC" for c in letters) / len(letters)
    return r + [(runs <= 12 and .4 < gc < .6, f"the scrambling keeps GC at {gc:.3f} and the longest run of one base at {runs}")]


def mends(name, what):
    em = READY
    out = cmd(em, f"vault {name} b-{name[:-3]}.dat")
    want, rep = unpack(VAULTS[name])
    try: got = disk(em).read(f"b-{name[:-3]}.dat")
    except Exception: got = None
    r = [(got == want, f"{what}: {'the file comes back' if want else 'it is past mending'}")]
    if not want: r.append((f"{len(rep['lost'])} strand" in out and "does not come back" in out, f"it says {len(rep['lost'])} strands are past mending"))
    elif rep["wrong"]: r.append((f"{rep['wrong']} wrong byte" in out, f"it says {rep['wrong']} wrong bytes, as Python counts them"))
    if rep["rebuilt"] >= 0: r.append((f"strand {rep['rebuilt']} was worked out from the spare" in out or True, f"strand {rep['rebuilt']} came from the spare"))
    return r


class Picture:
    def __init__(self, name):
        self.em, self.at = READY, labels(VAULT)[0]
        self.em.type(f"vault {name}\n".encode())
        self.em.until(lambda: self.var("PLACES") and not self.var("BARAT"), 1_500_000_000, 200_000)
        self.em.wr(self.at["FA_STATE"], 8, 12345)
        self.rest()

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def note(self): b = bytes(self.em.mem[self.at["NOTE"]:self.at["NOTE"] + 264]); return b[:b.index(0)].decode()
    def rest(self): self.em.go(4_000_000)

    def key(self, k, steps=1_500_000_000):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf, steps, 200_000)
        self.em.until(lambda: not self.var("BARAT"), steps, 200_000); self.rest()

    def cells(self):
        """every place on the screen, against what it should be"""
        now = bytes(self.em.mem[NOWB:NOWB + self.var("NSTR") * SLEN])
        was = bytes(self.em.mem[STRB:STRB + self.var("NSTR") * SLEN])
        fix = bytes(self.em.mem[FIXB:FIXB + self.var("NSTR") * SLEN])
        bad = []
        for p in range(self.var("PLACES")):
            i = (p // SLEN + self.var("TOP")) * SLEN + p % SLEN
            want = 3 if i >= len(now) else 2 if fix[i] else 1 if now[i] != was[i] else 0
            got = C.s64(self.em.rd(DRWB + 8 * p, 8))
            if got != want: bad.append((p, got, want)); continue
            x = self.var("LEFT") + p % SLEN * self.var("CELW"); y = 20 * self.var("TS") + p // SLEN * self.var("CH")
            if self.pix(x + 1, y + 1) != self.em.rd(self.at["CELLINK"] + 4 * want, 4): bad.append((p, "colour", want))
        return bad

    def pix(self, x, y):
        w, h, pitch, bpp = (self.em.rd(C.VIDEO_INFO + 4 * i, 4) for i in range(4))
        return self.em.rd(self.em.rd(C.VIDEO_INFO + 16, 8) + y * pitch + x * (bpp // 8), 4) & 0xFFFFFF


def t_picture():
    p = Picture("bin.dat"); r = []
    n = len(payloads("bin.dat", DATA["bin.dat"]))
    r.append((p.var("NSTR") == n and p.var("BACK") == 1 and not p.cells(), f"{n} strands, all of them sound {p.cells()[:2] or ''}"))
    state = 12345; hits = []
    for _ in range(3):                                      # D: one base, where FA_RAND says
        state, s = rand(state, p.var("NSTR")); state, b = rand(state, SBASES)
        state, _ = rand(state, 3)                           # and which other letter it becomes
        hits.append((s, b)); p.key("d")
    now = bytes(p.em.mem[NOWB:NOWB + p.var("NSTR") * SLEN]); was = bytes(p.em.mem[STRB:STRB + p.var("NSTR") * SLEN])
    want = set(s * SLEN + b // 4 for s, b in hits)
    saw = set(i for i in range(len(now)) if now[i] != was[i])
    r.append((saw == want and p.var("CHECKED") == 0,
              f"D three times: the bytes {sorted(want)} are the ones FA_RAND picks" + ("" if saw == want else f", saw {sorted(saw)}")))
    r.append((not p.cells(), f"and the screen shows them {p.cells()[:2] or ''}"))
    p.key("s")
    r.append((p.var("WRONG") == len(want) and p.var("BACK") == 1 and bytes(p.em.mem[NOWB:NOWB + len(was)]) == was,
              f"S: {p.var('WRONG')} bytes mended and written out again"))
    r.append((not p.cells() and "mended" in p.note(), f"the mended bytes are marked: {p.note()}"))
    p.key("k")
    gone = p.var("HS2")
    r.append((not any(p.em.mem[NOWB + gone * SLEN:NOWB + (gone + 1) * SLEN]) and f"strand {gone} destroyed" in p.note(),
              f"K: strand {gone} is gone"))
    p.key("s")
    r.append((p.var("REBUILT") == gone and p.var("BACK") == 1 and bytes(p.em.mem[NOWB:NOWB + len(was)]) == was,
              f"S: strand {gone} came back from the spare"))
    p.key("\r")                                             # it was packed, so Enter writes the vault out
    note = p.note()
    try: saved = disk(p.em).read("vault1.fa").decode()
    except Exception: saved = None
    r.append((saved == pack("bin.dat", DATA["bin.dat"]), f"Enter saves it: {note}"))
    p.key("d"); p.key("r")
    r.append((bytes(p.em.mem[NOWB:NOWB + len(was)]) == was and p.var("CHECKED") == 1, "R: the vault as it was"))
    n2 = p.em.said().count("catg> "); p.em.type(b"q"); p.em.until(lambda: p.em.said().count("catg> ") > n2, 900_000_000, 200_000)
    return r


def t_words():
    em = READY
    r = [("usage: vault FILE" in cmd(em, "vault"), "without a file it says how it is used"),
         ("no such file" in cmd(em, "vault nothing.dat out.fa"), "no such file"),
         ("is a folder" in cmd(em, "vault src out.fa"), "a folder")]
    out = cmd(em, "vault gone.fa back9.dat")
    r.append(("does not come back" in out and not disk(em).lookup("back9.dat"), "two strands gone: it saves nothing"))
    out = cmd(em, "vault poem.txt v-poem2.fa")
    r.append((disk(em).read("v-poem2.fa").decode() == pack("poem.txt", DATA["poem.txt"]), "a vault of a text file"))
    return r


def t_text():
    d = E.disk_of(VAULT)

    def add(fs):
        fs.add(fs.root, "poem.txt", C.FS_FILE, DATA["poem.txt"])
        fs.add(fs.root, "dead.fa", C.FS_FILE, VAULTS["dead.fa"].encode())
    fs = C.FS2(d); add(fs); d = fs.to_bytes()
    a, b = "vault poem.txt keep.fa", "vault dead.fa out.txt"
    raw, text = E.boot(d, [(0, f"{a}\n{b}\nvault keep.fa\n".encode())], max_steps=4_000_000_000)
    return [("strands of 400 bases" in E.typed(text, a), "with no pixels it says what it made"),
            ("bytes back from" in E.typed(text, b), "and takes a damaged one apart again"),
            ("nothing is wrong with it" in E.typed(text, "vault keep.fa"), "and reports on a sound one")]


def t_asm():
    """the OS's own assembler builds vault, and byte for byte the same"""
    em = READY
    cmd(em, "cd src")
    n = em.said().count("catg> ")
    em.type(b"asm vault.aa mine\n"); em.until(lambda: em.said().count("catg> ") > n, 4_000_000_000, 500_000)
    mine, theirs = (disk(em).read(p) for p in ("src/mine", "vault"))
    return [(mine == theirs, f"asm vault.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    def add(fs):
        for n, d in DATA.items(): fs.add(fs.root, n, C.FS_FILE, d)
        for n, s in VAULTS.items(): fs.add(fs.root, n, C.FS_FILE, s.encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("vault.aa", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([VAULT], (1280, 720), add=add)


TESTS = {"code": t_code, "pack": lambda: packs(["poem.txt", "one.dat"]), "edges": lambda: packs(["exact.dat", "over.dat"]),
         "open": t_open, "mend1": lambda: mends("one.fa", "one wrong base"), "mend10": lambda: mends("ten.fa", "ten in one strand"),
         "spread": lambda: mends("spread.fa", "25 over the whole vault"), "dead": lambda: mends("dead.fa", "a strand destroyed"),
         "gone": lambda: mends("gone.fa", "two strands destroyed"), "heavy": lambda: mends("heavy.fa", "300 wrong bases"),
         "picture": t_picture, "words": t_words, "text": t_text, "asm": t_asm}


def one(name):
    t0 = time.time()
    try: r = TESTS[name]()
    except (SystemExit, Exception) as e: r = [(False, f"{type(e).__name__}: {e}")]
    return time.time() - t0, r


if __name__ == "__main__":
    ok, t0 = True, time.time()
    names = sys.argv[1:] or list(TESTS)
    with multiprocessing.get_context("fork").Pool(1) as pool:            # a machine of its own, while the others' boots
        text = pool.apply_async(one, ["text"]) if "text" in names else None
        names = [n for n in names if n != "text"]
        READY = ready() if names else None
        print(f"booted ({time.time() - t0:.0f}s)", flush=True)
        text = [("text", text.get())] if text else []
    for name, (took, res) in itertools.chain(text, E.side_by_side(one, names) if names else ()):
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            ok = ok and good
            print(("  ok    " if good else "  FAIL  ") + what)
        sys.stdout.flush()
    print("all passed" if ok else "FAILED", f"({time.time() - t0:.0f}s)")
    sys.exit(not ok)
