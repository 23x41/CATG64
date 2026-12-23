#!/usr/bin/env python3
"""Tests secret (examples/apps/secret.aa), which hides a message in a gene.

    python3 tests/secrettest.py              (all of it, side by side)
    python3 tests/secrettest.py type asm     (only those)

The code is written here a second time.  What the program saves must be, byte
for byte, the file this one makes; the protein must be the same; and what
either has hidden the other must read.
"""
import binascii, itertools, multiprocessing, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, boot, labels  # noqa: E402
from gardentest import CODE  # noqa: E402

SECRET = os.path.join(APPS, "secret.aa")
CODONS = list(CODE)                                         # in the order T C A G
SAME = {c: [d for d in CODONS if CODE[d] == CODE[c]] for c in CODONS}
NBITS = {c: 0 if CODE[c] == "*" else (0, 0, 1, 1, 2, 2, 2)[len(SAME[c])] for c in CODONS}
FLIP = str.maketrans("ACGT", "TGCA")


# ---------------------------------------------------------------------
# the code, again
# ---------------------------------------------------------------------
def letters(text):
    """a FASTA file's bases, and where in the text each is"""
    at, i = [], 0
    for ln in text.splitlines(True):
        if ln[0] not in ">;": at += [i + k for k, ch in enumerate(ln) if ch.upper() in "ACGTU"]
        i += len(ln)
    return "".join(text[k] for k in at).upper().replace("U", "T"), at


def genes(seq):
    """[(amino acids, strand, first base in that strand, codons)], longest first"""
    r = []
    for sign, s in ((1, seq), (-1, seq[::-1].translate(FLIP))):
        for f in range(3):
            start, cod = None, [s[i:i + 3] for i in range(f, len(s) - 2, 3)]
            for k, c in enumerate(cod + ["end"]):
                if start is None:
                    if c == "ATG": start = k
                elif c == "end" or CODE[c] == "*":
                    r.append((k - start, sign, f + 3 * start, cod[start:k + 1])); start = None
    return sorted((g for g in r if g[0] >= 20), key=lambda g: -g[0])


def room(cod): return min(255, max(0, sum(NBITS[c] for c in cod[:8192]) - 24) // 7)


def bits_of(msg):
    b = bytes([len(msg)]) + msg.encode()
    return f"{len(msg):08b}{binascii.crc_hqx(b, 0xFFFF):016b}" + "".join(f"{x:07b}" for x in b[1:])


def hide(cod, msg):
    bits, out = bits_of(msg), list(cod)
    for i, c in enumerate(cod):
        if not bits: break
        n = NBITS[c]
        if not n: continue
        v = int(bits[:n].ljust(n, "0"), 2); bits = bits[n:]
        if SAME[c].index(c) % 2 ** n != v: out[i] = SAME[c][v]
    assert not bits
    return out


def read(cod):
    b = "".join(f"{SAME[c].index(c) % 2 ** NBITS[c]:0{NBITS[c]}b}" for c in cod if NBITS[c])
    n = int(b[:8] or "0", 2)
    if not n or 24 + 7 * n > len(b): return None
    m = "".join(chr(int(b[24 + 7 * i:31 + 7 * i], 2)) for i in range(n))
    return m if bits_of(m) == b[:24 + 7 * n] else None


def put(text, gene, cod):
    """the file with this gene's codons changed, and nothing else"""
    seq, at = letters(text); out = list(text); rna = "U" in "".join(text[k] for k in at).upper()
    for j, new in enumerate("".join(cod)):
        k = gene[2] + j
        if gene[1] < 0: k, new = len(seq) - 1 - k, new.translate(FLIP)
        if new != seq[k]:
            new = "U" if rna and new == "T" else new
            out[at[k]] = new.lower() if text[at[k]].islower() else new
    return "".join(out)


# ---------------------------------------------------------------------
# files
# ---------------------------------------------------------------------
rnd = random.Random("secret")


def made(n, stop="TAA"):
    return "ATG" + "".join(rnd.choice([c for c in CODONS if CODE[c] != "*"]) for _ in range(n)) + stop


def dna(name, size="small"):
    with open(os.path.join(E.ROOT, "examples", "dna", size, name + ".fa")) as f: return f.read()


def wrap(s, n): return "\n".join(s[i:i + n] for i in range(0, len(s), n)) + "\n"


FILES = {"globin": dna("human-beta-globin"), "insulin": dna("human-insulin"), "phix": dna("phage-phix174"),
         # on the other strand; small letters, N, two records, a comment, uneven lines, no newline at the end
         "minus": ">one >x\n" + wrap("CC" + made(150)[::-1].translate(FLIP) + "GG", 47).lower().replace("\n", "nN\n", 2)
                  + "; atg note\n>two ATG\r\nACCGTTACCAAA",
         "rna": ">rna\n" + wrap("GG" + made(90) + "CC", 60).replace("T", "U"),
         "open": ">no stop\n" + wrap(made(100, ""), 70),
         "tiny": ">tiny\n" + made(20) + "\n", "none": ">none\n" + "ACGT" * 30 + "\n"}


def disk(em): return C.FS2(bytes(em.ata.d))


def cmd(em, line):
    """type a command and give back what it printed"""
    n, was = em.said().count("catg> "), len(em.said())
    em.type(line.encode() + b"\n"); em.until(lambda: em.said().count("catg> ") > n)
    return em.said()[was:]


def flat(s): return " ".join(s.split())


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_code():
    """the tables, and the code here against itself"""
    at, _ = labels(SECRET); em = READY
    cmd(em, "secret none.fa"); em.type(b"secret globin.fa\n"); em.until(lambda: C.s64(em.rd(at["BARAT"], 8)) == 0 and em.rd(at["PLACES"], 8))
    ops = [bytes(em.mem[at["OPS"] + 8 * i:at["OPS"] + 8 * i + 8]).rstrip(b"\0").decode() for i in range(64)]
    r = [(ops == [C.CODON_TO_OP[c] for c in CODONS], "the names of the 64 opcodes")]
    nb = list(em.mem[at["NBITS"]:at["NBITS"] + 64]); no = list(em.mem[at["NUMBER"]:at["NUMBER"] + 64])
    r.append((nb == [NBITS[c] for c in CODONS] and no == [SAME[c].index(c) for c in CODONS], "the bits and the number of every codon"))
    bad = 0
    for n in range(200):
        cod = [CODONS[CODONS.index(c)] for c in map("".join, zip(*[iter(made(rnd.randrange(60, 400)))] * 3))]
        m = "".join(chr(rnd.randrange(32, 127)) for _ in range(rnd.randrange(1, room(cod) + 1))); h = hide(cod, m)
        bad += read(h) != m or [CODE[c] for c in h] != [CODE[c] for c in cod]
    return r + [(not bad, "200 messages hidden and read in Python, no protein changed")]


def hidden(name, text):
    """secret FILE NEWFILE TEXT, and read it again"""
    em, src = READY, FILES[name]; g = genes(letters(src)[0])[0]
    out = cmd(em, f"secret {name}.fa new.fa {text}"); want = put(src, g, hide(g[3], text))
    got = disk(em).read("new.fa").decode()
    swaps = sum(a != b for a, b in zip(g[3], hide(g[3], text)))
    r = [(got == want, f"{name}: the file is the one Python makes, {swaps} of {len(g[3])} codons swapped"),
         (f"{swaps} of {len(g[3])} codons swapped" in out, "it says how many")]
    first = next(i for i, (a, b) in enumerate(zip(g[3], hide(g[3], text))) if a != b)
    a, b = g[3][first], hide(g[3], text)[first]
    r.append((f"codon {first + 1} {CODE[a]} {a} {C.CODON_TO_OP[a]} becomes {b} {C.CODON_TO_OP[b]}" in flat(out), "and which"))
    h = genes(letters(got)[0]); mine = [x for x in h if x[1:3] == g[1:3]]
    r.append((len(mine) == 1 and [CODE[c] for c in mine[0][3]] == [CODE[c] for c in g[3]] and read(mine[0][3]) == text,
              "the protein is the same, and Python reads the message"))
    base = g[2] + 1 if g[1] > 0 else len(letters(src)[0]) - g[2]
    r.append((f"in the gene at base {base} ({g[0]} amino acids): {text}\n" in peek(em, "new.fa"), "the program reads it"))
    return r


def peek(em, name):
    """what it prints about a file, after its picture"""
    at, _ = labels(SECRET); n, was = em.said().count("catg> "), len(em.said())
    em.wr(at["PLACES"], 8, 0)
    em.type(f"secret {name}\n".encode()); em.until(lambda: em.rd(at["PLACES"], 8) and not em.rd(at["BARAT"], 8))
    em.type(b"\x1b"); em.until(lambda: em.said().count("catg> ") > n)
    return em.said()[was:]


class Picture:
    def __init__(self, name):
        self.em, self.at = READY, labels(SECRET)[0]
        self.em.type(f"secret {name}\n".encode()); self.em.until(lambda: self.var("PLACES") and not self.var("BARAT"))
        self.rest()

    def var(self, n): return C.s64(self.em.rd(self.at[n], 8))
    def text(self, n): b = bytes(self.em.mem[self.at[n]:self.at[n] + 264]); return b[:b.index(0)].decode()
    def codons(self, at): return [CODONS[c] for c in self.em.mem[at:at + self.var("GN")]]
    def rest(self): self.em.go(3_000_000)

    def key(self, k):
        self.em.type(k.encode()); self.em.until(lambda: not self.em.inp.buf); self.rest()
        self.em.until(lambda: not self.var("BARAT"))

    def shown(self):
        """each place is what it should be, and is on the screen"""
        old, now, bad = self.codons(0x500000), self.codons(0x502000), []
        msg, tag, pos = self.text("MSGT"), {}, 0
        for i, c in enumerate(old):
            if msg and pos < 24 + 7 * len(msg) and NBITS[c]: tag[i] = pos; pos += NBITS[c]
        for p in range(self.var("PLACES")):
            i = self.var("TOP") + p; w = C.s64(self.em.rd(0x50A000 + 8 * p, 8))
            if i >= len(old): want = -2
            else:
                hue = 0 if i not in tag else 1 if tag[i] < 24 else 2 + (tag[i] - 24) // 7 % 4
                c = (old if self.var("ASFILE") else now)[i]
                want = CODONS.index(c) | hue << 8 | (old[i] != now[i]) << 16 | (i in tag) << 17
            if w != want: bad.append((p, w, want)); continue
            x = self.var("LEFT") + p % self.var("ACROSS") * self.var("CW"); y = 32 * self.var("TS") + p // self.var("ACROSS") * self.var("CH")
            pix = self.pix(x + 1, y + 1); tint = 0x080814 if want == -2 else self.em.rd(self.at["TINTS"] + 4 * (want >> 8 & 255), 4)
            if pix != tint: bad.append((p, hex(pix), hex(tint)))
        return bad

    def pix(self, x, y):
        w, h, pitch, bpp = (self.em.rd(C.VIDEO_INFO + 4 * i, 4) for i in range(4))
        return self.em.rd(self.em.rd(C.VIDEO_INFO + 16, 8) + y * pitch + x * (bpp // 8), 4) & 0xFFFFFF


def t_type():
    p = Picture("globin.fa"); src = FILES["globin"]; g = genes(letters(src)[0]); r = []
    r.append((p.var("ROOM") == room(g[0][3]) and p.var("GN") == len(g[0][3]), f"room for {p.var('ROOM')} letters, {p.var('GN')} codons"))
    r.append((not p.shown(), f"the gene is on the screen {p.shown()[:2] or ''}"))
    p.key("hello z"); p.key("\x7f")
    want = hide(g[0][3], "hello "); bad = p.shown()
    r.append((p.text("MSGT") == "hello " and p.codons(0x502000) == want and not bad, f"typed, and a letter taken away {bad[:2] or ''}"))
    p.key("\t"); bad = p.shown(); r.append((p.var("ASFILE") == 1 and not bad, f"Tab: as in the file {bad[:2] or ''}"))
    p.key("x" * 60); full = "hello " + "x" * (room(g[0][3]) - 6)
    r.append((p.text("MSGT") == full and p.text("NOTE") == "the gene is full" and p.codons(0x502000) == hide(g[0][3], full) and not p.var("ASFILE"),
              "no more letters than there is room for"))
    p.key("\r"); r.append(("saved as secret1.fa" in p.text("NOTE"), p.text("NOTE")))
    p.key("\r"); fs = disk(p.em)
    r.append((fs.read("secret1.fa").decode() == fs.read("secret2.fa").decode() == put(src, g[0], hide(g[0][3], full)), "Enter: the file Python makes, twice"))
    p.key("\x1b[C"); cut = full[:room(g[1][3])]
    r.append((p.var("SEL") == 1 and p.text("MSGT") == cut and (not cut or p.codons(0x502000) == hide(g[1][3], cut)), f"right: the next gene, with room for {len(cut)}"))
    p.key("\x1b[D"); r.append((p.var("SEL") == 0 and not p.shown(), "left: back"))
    n = p.em.said().count("catg> "); p.em.type(b"\x1b"); p.em.until(lambda: p.em.said().count("catg> ") > n)
    return r


def t_pages():
    """a gene longer than the screen"""
    p = Picture("phix.fa"); r = []; n = p.var("PLACES")
    r.append((p.var("GN") > n and not p.shown(), f"{p.var('GN')} codons, {n} on the screen"))
    p.key("\x1b[B"); r.append((p.var("TOP") == n and not p.shown(), "down"))
    p.key("\x1b[A"); p.key("\x1b[A"); r.append((p.var("TOP") == 0 and not p.shown(), "up, and no farther"))
    p.key("a long message that goes on and on, over the end of the screen")
    r.append((p.var("TOP") <= p.var("USED") - 1 < p.var("TOP") + n and not p.shown(), f"typing follows the message, to codon {p.var('USED')}"))
    return r


def t_words():
    em = READY
    r = [("usage: secret FILE" in cmd(em, "secret") and "usage" in cmd(em, "secret globin.fa x.fa"), "it says how it is used"),
         ("no gene of 20" in cmd(em, "secret none.fa"), "no gene"),
         ("tiny.fa is there already" in cmd(em, "secret globin.fa tiny.fa hello"), "it does not write over a file"),
         ("too long: 40 letters" in cmd(em, "secret tiny.fa x.fa " + "a" * 40), "a message too long"),
         ("no message in it" in peek(em, "globin.fa"), "a file without one")]
    return r + [(disk(em).read("tiny.fa").decode() == FILES["tiny"] and not disk(em).lookup("x.fa"), "and nothing was saved")]


def both():
    """phix with messages in two genes that share no bases"""
    g = genes(letters(FILES["phix"])[0]); one = put(FILES["phix"], g[0], hide(g[0][3], "one"))
    away = next(x for x in g[1:] if x[1] == g[0][1] and room(x[3]) > 9 and (x[2] >= g[0][2] + 3 * len(g[0][3]) or x[2] + 3 * len(x[3]) <= g[0][2]))
    return put(one, away, hide(away[3], "and two"))


def t_two():
    s = peek(READY, "both.fa")
    return [("): one\n" in s and "): and two\n" in s, "messages in two genes of a file: both are read")]


def t_dna():
    """there is no message in any file of /dna by chance"""
    n, bad = 0, []
    for size in ("small", "medium", "large"):
        for f in sorted(os.listdir(os.path.join(E.ROOT, "examples", "dna", size))):
            if f.endswith(".fa"):
                for g in genes(letters(dna(f[:-3], size))[0]):
                    n += 1
                    if read(g[3]): bad.append((f, g[:3], read(g[3])))
    return [(not bad, f"{n} genes in the files of /dna, no message {bad or ''}")]


def t_text():
    d = E.disk_of(SECRET, "examples/dna/small/human-insulin.fa")
    a, b = "secret human-insulin.fa love.fa see you at noon", "secret love.fa"
    raw, text = E.boot(d, [(0, f"{a}\n{b}\nsecret human-insulin.fa\n".encode())])
    return [("the protein is the same" in E.typed(text, a), "with no pixels: it hides"), (E.typed(text, b).endswith(": see you at noon"), "and reads"),
            ("no message in it" in E.typed(text, "secret human-insulin.fa"), "and says when there is none")]


def t_asm():
    """the OS's own assembler builds secret, and byte for byte the same"""
    em = READY
    cmd(em, "cd src"); n = em.said().count("catg> ")
    em.type(b"asm secret.aa mine\n"); em.until(lambda: em.said().count("catg> ") > n, 3_000_000_000, 500_000)
    mine, theirs = (disk(em).read(p) for p in ("src/mine", "secret"))
    return [(mine == theirs, f"asm secret.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def ready():
    FILES["both"] = both()
    def add(fs):
        for n, s in FILES.items(): fs.add(fs.root, n + ".fa", C.FS_FILE, s.encode())
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in ("secret.aa", "fasta.inc", "dna.inc"):
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
    return boot([SECRET], (640, 480), add=add)


TESTS = {"code": t_code, "globin": lambda: hidden("globin", "meet me at noon"), "phix": lambda: hidden("phix", "the crow flies at midnight ~!"),
         "minus": lambda: hidden("minus", "Other strand"), "rna": lambda: hidden("rna", "RNA"), "open": lambda: hidden("open", "no stop"),
         "type": t_type, "pages": t_pages, "two": t_two, "words": t_words, "dna": t_dna, "text": t_text, "asm": t_asm}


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
