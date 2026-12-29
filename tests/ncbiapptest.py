#!/usr/bin/env python3
"""Tests examples/apps/ncbi.aa, the program that fetches genes from NCBI.

    python3 tests/ncbiapptest.py                 (all of it, side by side)
    python3 tests/ncbiapptest.py terms rank      (only those)
    python3 tests/ncbiapptest.py open            (the file in lens with another, battle, gc and the
                                                  editor, and back; open0 to open27: any one of them)

No network: the kernel's __WEB_GET is answered here, by a small NCBI that
speaks esearch, esummary and efetch and can be told to go wrong (the routine
itself is tested in tests/webgettest.py). The searches it sends, what it takes
for a record's number, and the order of its list are compared with
playground/ncbi.js, run in node on the same questions.
"""
import json, os, random, subprocess, sys, urllib.parse
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig  # noqa: E402
import CATG64 as C  # noqa: E402
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

NCBI, LENS = os.path.join(APPS, "ncbi.aa"), os.path.join(APPS, "lens.aa")
W, H = 480, 360
HITS, HSZ, RBMAX = 0x500000, 256, 0x300000 - 16
F1, F2 = "\x1bOP", "\x1bOQ"
OLD = ">NM_000001.1 an old friend, kept on the disk\nACGTACGTAC\nGGT\n"


def node(js):
    r = subprocess.run(["node", "-e", 'const N=require("./playground/ncbi.js");console.log(JSON.stringify(' + js + "))"],
                       cwd=rig.E.ROOT, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


class Site:
    """a small NCBI: records {uid: (accession, title, bases)}, and hits(term) -> uids"""
    def __init__(self):
        self.asked, self.records, self.hits, self.faults, self.cut = [], {}, lambda t: [], [], 0

    def fasta(self, acc, title, n):
        rnd = random.Random(acc); s = "".join(rnd.choice("ACGT") for _ in range(n))
        return f">{acc} {title}\n" + "".join(s[i:i + 70] + "\n" for i in range(0, n, 70)) + "\n"

    def find(self, name):
        for uid, r in self.records.items():
            if name in (uid, r[0], r[0].split(".")[0]): return uid, r

    def answer(self, url):
        """-> (status, bytes), or -1 or -2 for what __WEB_GET says when nothing comes, or it is stopped"""
        u = urllib.parse.urlsplit(url); q = dict(urllib.parse.parse_qsl(u.query))
        what = u.path.rsplit("/", 1)[1]
        self.asked.append((what, q, url))
        if self.faults:
            f = self.faults.pop(0)
            if f is not None: return f
        if what == "esearch.fcgi":
            ids = self.hits(q["term"])[:int(q["retmax"])]
            return 200, ("<eSearchResult><Count>%d</Count><IdList>\n%s</IdList><TranslationSet/></eSearchResult>"
                         % (len(ids), "".join(f"<Id>{i}</Id>\n" for i in ids))).encode()
        if what == "esummary.fcgi":
            out = '<?xml version="1.0" encoding="UTF-8" ?>\n<eSummaryResult>\n'
            for i in q["id"].split(","):
                got = self.find(i)
                if not got: out += f"\t<ERROR>Invalid uid {i} at position= 0</ERROR>\n"; continue
                uid, (acc, title, n) = got
                out += (f'<DocSum>\n\t<Id>{uid}</Id>\n\t<Item Name="Caption" Type="String">{acc.split(".")[0]}</Item>\n'
                        f'\t<Item Name="Title" Type="String">{escape(title)}</Item>\n\t<Item Name="Gi" Type="Integer">{uid}</Item>\n'
                        f'\t<Item Name="Length" Type="Integer">{n}</Item>\n\t<Item Name="Comment" Type="String"><![CDATA[  ]]></Item>\n'
                        f'\t<Item Name="AccessionVersion" Type="String">{acc}</Item>\n</DocSum>\n\n')
            return 200, (out + "</eSummaryResult>\n").encode()
        uid, r = self.find(q["id"])
        body = self.fasta(*r).encode()
        return 200, body[:len(body) - self.cut]


class Online(rig.Listener):
    site = None
    def op_CALL(self, op):
        if self.site and self.rd(self.rbx, 8) == self.lab["__WEB_GET"]:
            self.pop(); self.hook, size, buf, url = self.pop(), self.pop(), self.pop(), self.pop()
            text = bytes(self.mem[url:self.mem.index(0, url)]).decode()
            assert len(text) < 1024, "the kernel's buffer for an address"
            r = self.site.answer(text)
            why = b"connecting to eutils.ncbi.nlm.nih.gov:443 ... failed: timed out" if r == -1 else b"connected"
            self.mem[self.lab["__WEB_WHY"]:self.lab["__WEB_WHY"] + len(why) + 1] = why + b"\0"
            if isinstance(r, int): self.push(r & (1 << 64) - 1); return
            status, body = r; body = body[:size]
            self.mem[buf:buf + len(body)] = body; self.wr(self.lab["__HG_STATUS"], 8, status)
            self.push(len(body)); return
        super().op_CALL(op)


rig.Listener = Online


def cstr(p, a, n=512): return p.bytes(a, n).split(b"\0")[0].decode("latin-1")


class App(Run):
    def __init__(self, line="ncbi", blind=True, site=None):
        em = rig.READY; em.site = self.site = site or Site()
        super().__init__(em, NCBI, line)
        if blind: self.blind()
        self.frames(2)
    def ask(self, q):
        for _ in range(self.var("QN")): self.em.type(b"\x7f")
        self.key(q + "\r")
    def msg(self): return cstr(self, "MSG")
    def list(self): return [(cstr(self, HITS + i * HSZ + 16, 24), cstr(self, HITS + i * HSZ + 40, 200),
                             int.from_bytes(self.bytes(HITS + i * HSZ, 8), "little")) for i in range(self.var("NHIT"))]
    def saved(self, name):
        try: return self.file("/dna/ncbi/" + name)
        except Exception: return None
    def programs(self):
        """the table PROGS: [(button, program, minimum, gene?, maximum, special)]"""
        a = self.at["PROGS"]; q = lambda i, j: int.from_bytes(self.em.mem[a + 64 * i + 8 * j:a + 64 * i + 8 * j + 8], "little")
        return [(cstr(self, q(i, 0), 16), cstr(self, q(i, 2), 24), q(i, 4), q(i, 5), q(i, 6), q(i, 7)) for i in range((self.at["COLT"] - a) // 64) if q(i, 0) > a and q(i, 2) > a][:self.count]
    count = 28
    def why(self, i): return self.var("WHY", i)
    def button(self, key):
        """where the button (or row) is that stands for this key"""
        for i in range(self.var("NA")):
            x, y, w, h, k = (self.var("ATAB", 5 * i + j) for j in range(5))
            if k == key: return x + w // 2, y + h // 2


def insulin():
    s = Site()
    s.records = {"11": ("NM_001185098.2", "Homo sapiens insulin (INS), transcript variant 3, mRNA", 644),
                 "12": ("NM_000207.3", "Homo sapiens insulin (INS), transcript variant 1, mRNA", 465),
                 "13": ("NG_007114.1", "Homo sapiens insulin <INS> & \"friends\", RefSeqGene", 8416),
                 "14": ("NC_000099.1", "a whole chromosome", 3_000_001)}
    s.hits = lambda t: ["11", "12", "13", "14"] if t.startswith("INS[Gene") else []
    return s


# ---------------------------------------------------------------------
def t_terms():
    """what it asks for, against playground/ncbi.js"""
    qs = ["HBB", "Hbb-bs mouse", "zika virus", "  SARS-CoV-2 ", 'tp53 [homo]  "sapiens"', "BRCA1 Pan troglodytes", "a+b&c=d%"]
    want = node("%s.map(q => N.queries(q).map(x => x.term))" % json.dumps(qs))
    p, r = App(), []
    for q, w in zip(qs, want):
        p.site.asked.clear(); p.ask(q)
        got = [a[1]["term"] for a in p.site.asked]
        r.append((got == w, f"{q!r}: the same {len(w)} searches, in the same order" + ("" if got == w else f"\n{got}\n{w}")))
        r.append(("Nothing found" in p.msg() and p.var("MODE") == 0, "   and nothing found is said")) if q == "HBB" else None
    urls = [a[2] for a in p.site.asked]
    r.append((all(u.startswith("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=nuccore&tool=catg64&") for u in urls),
              "the addresses are NCBI's, over https, and say only which program asks"))
    p.site.asked.clear(); p.ask("   ")
    r.append((not p.site.asked and "Type something first" in p.msg(), "an empty box asks nothing, and says so"))
    return r + [p.sane()]


def t_numbers():
    """what is a record's number and what is a name"""
    qs = ["NM_000518", "nm_000518.5", "NC_045512.2", "M62653.1", "AC_000008", "CP000025", "HBB", "TP53", "NM_00", "NM_0005180000",
          "NM_000518.", "NM_000518.x", "ABC_000518", "NM_000518 x", "12345", "U12345", "NM000518_"]
    want = node("%s.map(N.isAccession)" % json.dumps(qs))
    p, wrong = App(), []
    for q, w in zip(qs, want):
        p.site.asked.clear(); p.ask(q)
        a = p.site.asked[0]
        if (a[0] == "esummary.fcgi") != w or (w and a[1]["id"] != q.upper()): wrong.append(q)
    r = [(not wrong, f"{len(qs)} words, {sum(want)} of them numbers of records, as ncbi.js has it {wrong or ''}")]
    p.ask("NM_999999"); r.append(("NCBI has no DNA record called NM_999999" in p.msg(), "a number nobody has is said to be so"))
    return r + [p.sane()]


def t_rank():
    """the list, and its order, against rank() in playground/ncbi.js"""
    rnd, r = random.Random(49), []
    for word, seed in (("INS", 1), ("lep", 2)):
        rnd.seed(seed); s = Site(); hits = []
        for i in range(40):
            name = rnd.choice([f"insulin ({word.upper()})", f"{word} (X{i})", f"like {word}2 (ABC)", f"receptor ({word}R)", f"x{word} (Q)", f"({word})", word])
            title = f"Homo sapiens {name}" + rnd.choice(["", ", mRNA", f", transcript variant {rnd.randint(1, 30)}, mRNA", ", transcript variant X2, mRNA"])
            acc = f"NM_{rnd.randint(1, 99999):0{rnd.choice([6, 9])}d}.{rnd.randint(1, 9)}"
            s.records[str(1000000000 + i)] = (acc, title, rnd.randint(100, 9999)); hits.append({"acc": acc, "title": title})
        s.hits = lambda t: list(s.records)
        want = node("N.rank(%s, %s).slice(0, 12)" % (json.dumps(hits), json.dumps(word)))
        p = App(site=s) if not r else p; p.em.site = p.site = s
        if p.var("MODE"): p.key("n")
        p.ask(word); got = p.list()
        r.append(([g[0] for g in got] == [w["acc"] for w in want] and [g[1] for g in got] == [w["title"] for w in want],
                  f"{word}: the best 12 of 40, in ncbi.js's order"))
        r.append((all(s.find(g[0])[1][2] == g[2] for g in got), "   each with its own length"))
    return r + [p.sane()]


def back(p, ids):
    """ncbi runs again as program number ids, at its file"""
    p.wait(lambda: p.kernel("__APP_IDS") == ids and p.var("MODE") == 2 and p.var("FRAMES") > 1)


def t_get():
    """a record from the list to the disk, opened again without the network, and on to lens and back"""
    s = insulin(); p = App("ncbi INS", site=s)
    r = [(p.var("MODE") == 1 and p.list()[0][0] == "NM_000207.3", "a search on the command line; variant 1 stands first")]
    r.append((dict((a, t) for a, t, _ in p.list())["NG_007114.1"] == 'Homo sapiens insulin <INS> & "friends", RefSeqGene', "XML's &lt; &gt; and &amp; are read"))
    p.key("\r"); want = s.fasta(*s.records["12"]).encode()
    r.append((p.var("MODE") == 1 and p.saved("NM_000207.fa") == want, f"Enter saves /dna/ncbi/NM_000207.fa, byte for byte ({len(want)}), and stays in the list"))
    s.asked.clear(); p.key("\r")
    r.append((p.var("MODE") == 2 and not s.asked, "Enter again opens it, from the disk"))
    r.append((p.var("FA_LEN") == 465 and cstr(p, "FA_TITLE") == want.decode().split("\n")[0][1:][:77], "it says its name and its 465 bases"))
    p.key("\x1b"); r.append((p.var("MODE") == 1, "Esc goes back to the list"))
    p.key("n"); p.ask("nm_000001")
    r.append((not s.asked and p.var("FA_LEN") == 13 and "an old friend" in cstr(p, "FA_TITLE"), "a number typed in that is here opens from the disk, small letters and all"))
    p.key("n"); p.ask("nm_000207.3")
    r.append(([a[0] for a in s.asked] == ["esummary.fcgi"] and p.var("MODE") == 2, "a version asked for by number is looked up first, and not fetched twice"))
    ids = p.kernel("__APP_IDS"); p.em.blind = {}
    p.em.type(b"l"); q = Run.__new__(Run); q.__dict__.update(p.__dict__); q.at = rig.labels(LENS)[0]
    p.wait(lambda: p.kernel("__APP_IDS") == ids + 1 and q.var("SHOWN") > 0)
    r.append((q.var("FA_LEN") == 465, "L: lens runs in its place, with the file read"))
    r.append((cstr(q, p.kernel("__ARGS"), 64) == "/dna/ncbi/NM_000207.fa", "   and that file as its argument"))
    p.em.type(b"q"); back(p, ids + 2)
    r.append((cstr(p, "FILE", 64) == "/dna/ncbi/NM_000207.fa" and p.var("PSEL") == 0, "when lens ends, this program is back, at the same file"))
    p.blind(); p.key("\x1b"); p.key("\x1b"); p.em.type(b"\x1b"); p.ended()
    r.append((p.kernel("__APP_N") == 0 and p.kernel("__RN_ON") == 0 and p.kernel("__RB_ON") == 0, "and it ends at the shell, with nothing to follow"))
    return r + [p.sane()]


def t_all():
    """Download all: each record that is not here, and Esc in the middle"""
    s = insulin(); p = App("ncbi INS", site=s); r = []
    s.asked.clear(); p.key("a")
    r.append((len(s.asked) == 3 and all(p.saved(f) for f in ("NM_000207.fa", "NM_001185098.fa", "NG_007114.fa")), "three are fetched, the one that is too big is not"))
    r.append((cstr(p, "NOTE") == "Saved 3 more. Left out, too big or not DNA: 1" and not p.msg(), f"it says {cstr(p, 'NOTE')!r}"))
    s.asked.clear(); p.key("a"); r.append((not s.asked, "again: nothing is asked for twice"))
    return r + [p.sane()]


def t_allstop():
    s = insulin(); p = App("ncbi INS", site=s); r = []; s.faults = [None, -2]; p.key("a")
    n = [bool(p.saved(f)) for f in ("NM_000207.fa", "NM_001185098.fa", "NG_007114.fa")]
    r.append((sum(n) == 1 and "The ones that had finished are saved" in p.msg() and p.var("MODE") == 1, "Esc in the second: one is saved, and it says so"))
    return r + [p.sane()]


def t_allnonet():
    s = insulin(); p = App("ncbi INS", site=s); r = []; s.faults = [-1]; s.asked.clear(); p.key("a")
    r.append((len(s.asked) == 1 and "Could not reach NCBI" in p.msg(), "no network: it does not try the others"))
    return r + [p.sane()]


def t_files():
    """my downloads: open, rename, delete, save as"""
    p = App(); r = []
    name = lambda i: cstr(p, 0x510000 + 64 * i, 40)
    files = lambda: sorted(name(i) for i in range(p.var("NFILES")))
    def text(t):
        for _ in range(p.var("PN")): p.em.type(b"\x7f")
        p.key(t + "\r")
    p.key(F2); all3 = files()
    r.append((p.var("MODE") == 5 and len(all3) == 4 and "notes.txt" not in all3, f"F2 lists the .fa files of the folder, and nothing else: {all3}"))
    old = p.button(4000 + [name(i) for i in range(4)].index("NM_000001.fa")); p.click(*old)
    r.append((p.var("MODE") == 2 and p.var("FA_LEN") == 13, "its Open button opens it"))
    p.key("s"); text("my gene")
    r.append((p.saved("my-gene.fa") == OLD.encode() and cstr(p, "FILE", 64) == "/dna/ncbi/my-gene.fa", "Save as `my gene`: a copy, my-gene.fa"))
    p.key("s"); text("/work/deep/x.fa")
    r.append((p.file("/work/deep/x.fa") == OLD.encode() and p.var("MODE") == 2, "Save as /work/deep/x.fa: the folders are made"))
    p.key("s"); text("INS-human")
    r.append((p.var("MODE") == 7 and "Write over it?" in cstr(p, p.var("CTEXT")), "a name that is taken: it asks"))
    p.key("n"); r.append((p.var("MODE") == 6 and p.saved("INS-human.fa") != OLD.encode(), "   no: back to the name, and nothing is lost"))
    p.key("\r"); p.key("y"); r.append((p.saved("INS-human.fa") == OLD.encode() and p.var("MODE") == 2, "   yes: it is written over"))
    p.key("r"); text("a/b"); r.append((p.var("MODE") == 6 and "Type a name" in p.msg(), "Rename takes no folder"))
    text(""); r.append((p.var("MODE") == 6 and "Type a name" in p.msg(), "   and not nothing"))
    text("my-gene"); r.append((p.var("MODE") == 6 and "that name already" in p.msg(), "   and no name that is taken"))
    text("x" * 40); r.append((p.var("MODE") == 6 and "too long" in p.msg(), "   and none that is too long"))
    text("fresh"); r.append((p.saved("fresh.fa") == OLD.encode() and p.saved("INS-human.fa") is None and p.var("MODE") == 2, "Rename: the new name is there, the old one gone"))
    p.key("d"); r.append((p.var("MODE") == 7 and "fresh.fa" in cstr(p, p.var("CTEXT")), "Delete asks"))
    p.key("\r"); r.append((p.var("MODE") == 7, "   and Enter is no answer")); p.key("\x1b")
    r.append((p.var("MODE") == 2 and p.saved("fresh.fa") is not None, "   Esc: it stays"))
    p.key("d"); p.key("y"); r.append((p.saved("fresh.fa") is None and p.var("MODE") == 5 and "fresh.fa" not in files(), "   Y: it goes, and the list shows it"))
    p.key(DOWN * 9); r.append((p.var("FSEL") == p.var("NFILES") - 1, "the arrows stop at the last one"))
    p.key("d"); p.key("y"); n = p.var("NFILES"); r.append((p.var("FSEL") == n - 1, "that deleted, the one before it is picked"))
    for _ in range(n): p.key("d"); p.key("y")
    r.append((p.var("NFILES") == 0 and p.var("MODE") == 5, "with none left it still stands")); p.key("\r"); p.key("d"); p.key("r")
    r.append((p.var("MODE") == 5, "   and Enter, D and R do nothing"))
    return r + [p.sane()]


def t_grey():
    """a program that cannot open the file is grey, and says why"""
    p = App("ncbi /dna/ncbi/NM_000001.fa"); r = []; progs = p.programs()
    name = {b: i for i, (b, *_) in enumerate(progs)}
    r.append((len(progs) == 28 and all(os.path.exists(os.path.join(APPS, q + ".aa")) for _, q, *_ in progs if q != "edit"), "28 buttons, and each program is among the ones on every disk"))
    for b, w, text in (("lens", 2, "needs 20 bases"), ("garden", 3, "needs a gene of 20"), ("dnasong", 8, "no sound card")):
        p.click(*p.button(6000 + name[b])) if p.button(6000 + name[b]) else (p.set("PSEL", name[b]), p.key("\r"))
        r.append((p.why(name[b]) == w and text in p.msg() and p.var("QUITS") == 0, f"{b}: {p.msg()[:70]!r}"))
    r.append((p.why(name["edit"]) == 0 and p.why(name["gc"]) == 0, "gc and edit take it"))
    p.key("\x1b"); r.append((p.var("MODE") == 5, "Esc goes to the downloads, if there was no search"))
    return r + [p.sane()]


def t_two():
    """a file that is not there, and the programs that want two genes"""
    p = App("ncbi /dna/ncbi/nothing.fa"); r = []; name = {b: i for i, (b, *_) in enumerate(p.programs())}
    r.append((p.var("MODE") == 0 and "There is no file" in p.msg(), "a file that is not there: it says so"))
    p.key(F2); p.click(*p.button(4000 + [cstr(p, 0x510000 + 64 * i, 40) for i in range(4)].index("INS-human.fa")))
    p.set("PSEL", name["lens x2"]); p.key("\r"); r.append((p.var("MODE") == 5 and p.var("PICKS") == 1, "lens x2 asks for the second gene"))
    p.key("\x1b"); r.append((p.var("MODE") == 2 and p.var("QUITS") == 0, "Esc: not after all"))
    return r + [p.sane()]


def t_open(i):
    """the file in every program there is: each one starts, reads it, ends, and this one comes back"""
    path = "/dna/ncbi/INS-human.fa"; p = App(f"ncbi {path} {i}"); r = []
    b, prog, *_, special = p.programs()[i]
    if p.why(i): r.append((False, f"{b}: grey, for reason {p.why(i)}")); return r
    p.kernel("__T_NODRAW", 1)                                # (nor does the console draw: what it says comes over the wire)
    ids, n = p.kernel("__APP_IDS"), len(p.em.said()); p.em.type(b"\r")
    if special == 1:
        p.wait(lambda: p.var("PICKS") == 1); p.key(DOWN); p.em.type(b"\r")
    if prog == "edit":
        p.wait(lambda: "INS-human.fa" in p.em.said()[n:] and "GCAGCC" in p.em.said()[n:].upper()); p.em.type(b"\x11"); nid = ids + 1; args = path
    else:
        p.wait(lambda: p.kernel("__APP_IDS") == ids + 1 and p.kernel("__APP_ON"), chunk=2000)
        args = cstr(p, p.kernel("__ARGS"), 192); nid = ids + 2
        # let it run, then ask it to end until it has: some want Esc, some q, some a second one
        text = "[press a key to go back]"
        for k in range(150):
            steps(p, 3_000_000)
            if p.kernel("__APP_IDS") > ids + 1 or text in p.em.said()[n:]: break
            if k % 6 == 2 and p.kernel("__APP_ON"): p.em.type([b"\x1b", b"q", b"y"][k // 6 % 3])     # (one at a time: a second one would be left for ncbi)
        while text in p.em.said()[n:] and p.kernel("__APP_IDS") < nid:        # (more than once: a space just after an Esc is one key)
            p.em.type(b" "); steps(p, 1_000_000)
    out = p.em.said()[n:]
    back(p, nid)
    bad = [w for w in ("usage", "no such file", "exception", "not a program", "too short", "too big", "text only") if w in out]
    want = {2: "/dna/ncbi", 3: "/dna/ncbi"}.get(special, path)
    r.append((not bad and args.startswith(want) and cstr(p, "FILE", 64) == path and p.var("PSEL") == i, f"{b}: `{prog} {args}`, and back {bad or ''}"))
    return r


def steps(p, n):
    end = [0]
    def done(): end[0] += 1; return end[0] > n // 50000
    p.wait(done, chunk=50000)


def t_wrong():
    """everything that can go wrong says so, and leaves no file"""
    s = insulin(); p = App(site=s); r = []
    def tell(what, text, *none):
        r.append((text in p.msg() and not any(p.saved(n) for n in none or ("NM_000207.fa",)), f"{what}: {p.msg()[:75]!r}"))
    s.faults = [-1]; p.ask("INS"); tell("no network", "Could not reach NCBI. Is this computer online? (connecting");
    s.faults = [-2]; p.ask("INS"); tell("Esc during it", "Stopped.")
    s.faults = [(500, b"oh no")]; p.ask("INS"); tell("an error of theirs", "error 500")
    s.faults = [(429, b"{}")] * 3; p.ask("INS"); tell("busy three times", "NCBI is busy")
    s.asked.clear(); s.faults = [(429, b"{}")]; p.ask("INS")
    r.append((p.var("MODE") == 1 and len(s.asked) == 3, "busy once: it waits and asks again by itself"))
    s.faults = [(200, b"Error: F a i l e d")]; p.key("\r"); tell("not DNA, though the status is 200", "not DNA")
    s.cut = 40; p.key("\r"); tell("broken off", "The download broke off: 427 of 465 bases"); s.cut = 0
    r.append((p.var("MODE") == 1, "and the list is still there"))
    s.asked.clear(); n = [h[0] for h in p.list()].index("NC_000099.1")
    p.key(DOWN * n + "\r"); tell("too big", "3,000,001", "NC_000099.fa")
    r.append((not s.asked, "   without asking for it"))
    p.key(UP * n + "\r"); r.append(( p.saved("NM_000207.fa") is not None, "after all that, the same record is saved"))
    return r + [p.sane()]


def t_help():
    """the instructions: five pages, and every text fits a small window"""
    s = insulin(); p = App(site=s); r = []
    ah = p.var("UI_AH")
    for i in range(5):
        p.key(F1 if i == 0 else RIGHT)
        r.append((p.var("MODE") == 3 and p.var("HPAGE") == i and p.var("WRY") <= ah, f"page {i + 1} ends at {p.var('WRY')} of {ah} rows"))
    p.key(RIGHT); p.key(LEFT); r.append((p.var("HPAGE") == 3, "it stops at the last page, and goes back"))
    p.key("\x1b"); r.append((p.var("MODE") == 0 and p.var("WRY") <= ah, "Esc closes it; the first screen fits too"))
    p.ask("INS"); p.key(F1); p.key("\x1b"); r.append((p.var("MODE") == 1, "over the list, it goes back to the list"))
    p.key("\r\r"); p.frames(2); r.append((p.var("MODE") == 2, "Enter, Enter: got and opened"))
    p.key("s"); p.key(F1); r.append((p.var("MODE") == 6 and p.var("WRY") <= ah, "a name is typed: F1 does not take it away, and the text fits")); p.key("\x1b")
    p.key("\x1b\x1b"); r.append((p.var("MODE") == 0, "Esc, Esc: back at the box"))
    for c in "abc": p.key(c)
    p.key("\x7f"); r.append((cstr(p, "QB").endswith("ab"), "letters go into the box, F1 and Esc do not"))
    p.em.type(b"\x1b"); p.ended()
    return r + [(True, "Esc at the box ends it"), p.sane()]


def t_mouse():
    s = insulin(); p = App(site=s); r = []
    p.click(*p.button(1011)); r.append((p.var("MODE") == 3, "the Help button")); p.key("\x1b")
    p.click(*p.button(3003)); r.append((p.var("MODE") == 2 and p.var("FA_LEN") == 465 and p.saved("NM_000207.fa") is not None, "a click on the example NM_000207 fetches it"))
    p.click(*p.button(ord("N"))); r.append((p.var("MODE") == 0 and p.var("QN") == 0, "New search empties the box"))
    p.key("INS"); p.click(*p.button(10)); r.append((p.var("MODE") == 1, "the Search button"))
    n = [h[0] for h in p.list()].index("NG_007114.1")
    p.click(*p.button(3100 + n)); r.append((p.var("MODE") == 1 and p.var("SEL") == n, "a click picks a record"))
    p.click(*p.button(3100 + n)); r.append((p.var("MODE") == 1 and p.saved("NG_007114.fa") is not None, "a second one gets it"))
    p.click(*p.button(4000)); r.append((p.saved("NM_000207.fa") is not None and p.var("MODE") == 2, "the button of one that is here opens it"))
    p.click(*p.button(1012)); r.append((p.var("MODE") == 5, "the My downloads button"))
    p.click(*p.button(ord("N"))); p.ask("INS"); m = [h[0] for h in p.list()].index("NM_001185098.2")
    p.click(*p.button(4000 + m)); r.append((p.var("MODE") == 1 and p.saved("NM_001185098.fa") is not None, "a Download button downloads"))
    p.click(*p.button(ord("A"))); r.append(("Left out" in cstr(p, "NOTE") or "saved already" in cstr(p, "NOTE"), "the Download all button"))
    before = p.em.rbx; p.key(F1); p.key("\x1b"); p.kernel("__TICKS", p.kernel("__TICKS") + 500); p.frames(20)
    r.append((p.em.rbx == before or abs(p.em.rbx - before) <= 64, "drawing leaves nothing on the data stack"))
    return r + [p.sane()]


def t_pixels():
    """the list as it is drawn: the record picked is the one lit"""
    p = App("ncbi INS", blind=False, site=insulin()); a = p.picture()
    y = [p.button(3100 + i)[1] for i in range(4)]
    r = [([a[v][W - 5] for v in y] == [0x2A0F45] + [0x080412] * 3, "the first record is lit, and only that one"),
         (any(0x00F0FF in row for row in a[y[1] - 18:y[1]]) and any(0xF0F6FF in row for row in a[y[1]:y[1] + 18]), "each has its number and its name")]
    return r + [p.sane()]


def t_asm(): return rig.builds(rig.READY, "ncbi")


def boot(every=False):
    dna = lambda n: open(os.path.join(rig.E.ROOT, "examples", "dna", "small", n), "rb").read()
    files = {"dna/ncbi/NM_000001.fa": OLD.encode(), "dna/ncbi/INS-human.fa": dna("human-insulin.fa"), "dna/ncbi/HBB-human.fa": dna("human-beta-globin.fa"),
             "dna/ncbi/ASIP-cat.fa": dna("cat-agouti.fa"), "dna/ncbi/notes.txt": b"not DNA"}
    if every: files["dna/small/arabidopsis-leafy.fa"] = dna("arabidopsis-leafy.fa")      # (world's garden)
    progs = [os.path.join(APPS, f) for f in sorted(os.listdir(APPS)) if f.endswith(".aa")] + [os.path.join(APPS, "games", "helix.aa")] if every else [os.path.join(APPS, n + ".aa") for n in ("ncbi", "lens", "garden", "dnasong", "gc")]
    rig.READY = rig.ready(progs, files, video=(W, H), sources=("ncbi.aa", "ui.inc", "fasta.inc", "dna.inc"))


if __name__ == "__main__":
    tests = {"terms": t_terms, "numbers": t_numbers, "rank": t_rank, "get": t_get, "all": t_all, "allstop": t_allstop, "allnonet": t_allnonet, "two": t_two, "files": t_files, "grey": t_grey,
             "wrong": t_wrong, "help": t_help, "mouse": t_mouse, "pixels": t_pixels, "asm": t_asm}
    if any(a.startswith("open") for a in sys.argv[1:]):      # (with every program on the disk)
        tests = {f"open{k}": (lambda k=k: t_open(k)) for k in range(28) if "open" not in sys.argv or k in (1, 16, 20, 27)}
        if "open" in sys.argv: sys.argv[1:] = []
        rig.main(tests, lambda: boot(True))
    rig.main(tests, boot)
