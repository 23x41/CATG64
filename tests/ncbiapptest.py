#!/usr/bin/env python3
"""Tests examples/apps/ncbi.aa, the program that fetches genes from NCBI.

    python3 tests/ncbiapptest.py                 (all of it, side by side)
    python3 tests/ncbiapptest.py terms rank      (only those)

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
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

NCBI, LENS = os.path.join(APPS, "ncbi.aa"), os.path.join(APPS, "lens.aa")
W, H = 480, 360
HITS, HSZ, RBMAX = 0x500000, 256, 0x300000 - 16
F1 = "\x1bOP"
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


def t_get():
    """a record from the list to the disk, opened again without the network, and on to lens"""
    s = insulin(); p = App("ncbi INS", site=s)
    r = [(p.var("MODE") == 1 and p.list()[0][0] == "NM_000207.3", "a search on the command line; variant 1 stands first")]
    r.append((dict((a, t) for a, t, _ in p.list())["NG_007114.1"] == 'Homo sapiens insulin <INS> & "friends", RefSeqGene', "XML's &lt; &gt; and &amp; are read"))
    p.key("\r"); want = s.fasta(*s.records["12"]).encode()
    r.append((p.var("MODE") == 2 and p.saved("NM_000207.fa") == want, f"Enter saves /dna/ncbi/NM_000207.fa, byte for byte ({len(want)})"))
    r.append((p.var("NBASE") == 465 and cstr(p, "NAMEB") == want.decode().split("\n")[0][1:], "it says its name and its 465 bases"))
    p.key("\x1b"); r.append((p.var("MODE") == 1, "Esc goes back to the list"))
    s.asked.clear(); p.key("\r")
    r.append((p.var("MODE") == 2 and not s.asked and p.var("FRESH") == 0, "got again, it comes from the disk"))
    p.key("n"); p.ask("nm_000001")
    r.append((not s.asked and p.var("NBASE") == 13 and "an old friend" in cstr(p, "NAMEB"), "and so does a number typed in, small letters and all"))
    p.key("n"); p.ask("nm_000207.3")
    r.append((len(s.asked) == 1 and p.var("MODE") == 2, "a version asked for by number is looked up first"))
    ids = p.kernel("__APP_IDS"); p.em.blind = {}
    p.em.type(b"l"); q = Run.__new__(Run); q.__dict__.update(p.__dict__); q.at = rig.labels(LENS)[0]
    p.wait(lambda: p.kernel("__APP_IDS") == ids + 1 and q.var("SHOWN") > 0)
    r.append((q.var("FA_LEN") == 465, "L: lens runs in its place, with the file read"))
    r.append((cstr(q, p.kernel("__ARGS"), 64) == "/dna/ncbi/NM_000207.fa", "   and that file as its argument"))
    p.em.type(b"q"); p.ended()
    r.append((p.kernel("__APP_N") == 0 and p.kernel("__RN_ON") == 0, "lens ends at the shell, and nothing follows it"))
    return r + [p.sane()]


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
    p.key(UP * n + "\r"); r.append((p.var("MODE") == 2 and p.saved("NM_000207.fa") is not None, "after all that, the same record is saved"))
    return r + [p.sane()]


def t_help():
    """the instructions: three pages, and every text fits a small window"""
    s = insulin(); p = App(site=s); r = []
    ah = p.var("UI_AH")
    for i in range(3):
        p.key(F1 if i == 0 else RIGHT)
        r.append((p.var("MODE") == 3 and p.var("HPAGE") == i and p.var("WRY") <= ah, f"page {i + 1} ends at {p.var('WRY')} of {ah} rows"))
    p.key(RIGHT); p.key(LEFT); r.append((p.var("HPAGE") == 1, "it stops at the last page, and goes back"))
    p.key("\x1b"); r.append((p.var("MODE") == 0 and p.var("WRY") <= ah, "Esc closes it; the first screen fits too"))
    p.ask("INS"); p.key(F1); p.key("\x1b"); r.append((p.var("MODE") == 1, "over the list, it goes back to the list"))
    p.key("\r"); p.frames(2); r.append((p.var("MODE") == 2 and p.var("WRY") <= ah, "the last screen fits"))
    p.key("\x1b\x1b"); r.append((p.var("MODE") == 0, "Esc, Esc: back at the box"))
    for c in "abc": p.key(c)
    p.key("\x7f"); r.append((cstr(p, "QB").endswith("ab"), "letters go into the box, F1 and Esc do not"))
    p.em.type(b"\x1b"); p.ended()
    return r + [(True, "Esc at the box ends it"), p.sane()]


def t_mouse():
    s = insulin(); p = App(site=s); r = []
    p.click(*p.button(1011)); r.append((p.var("MODE") == 3, "the Help button")); p.key("\x1b")
    p.click(*p.button(3003)); r.append((p.var("MODE") == 2 and p.saved("NM_000207.fa") is not None, "a click on the example NM_000207 fetches it"))
    p.click(*p.button(ord("N"))); r.append((p.var("MODE") == 0 and p.var("QN") == 0, "New search empties the box"))
    p.key("INS"); p.click(*p.button(10)); r.append((p.var("MODE") == 1, "the Search button"))
    n = [h[0] for h in p.list()].index("NG_007114.1")
    p.click(*p.button(3100 + n)); r.append((p.var("MODE") == 1 and p.var("SEL") == n, "a click picks a record"))
    p.click(*p.button(3100 + n)); r.append((p.var("MODE") == 2 and p.saved("NG_007114.fa") is not None, "a second one gets it"))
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


def boot():
    rig.READY = rig.ready([NCBI, LENS], {"dna/ncbi/NM_000001.fa": OLD.encode()}, video=(W, H), sources=("ncbi.aa", "ui.inc"))


if __name__ == "__main__":
    rig.main({"terms": t_terms, "numbers": t_numbers, "rank": t_rank, "get": t_get, "wrong": t_wrong,
              "help": t_help, "mouse": t_mouse, "pixels": t_pixels, "asm": t_asm}, boot)
