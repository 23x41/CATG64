#!/usr/bin/env python3
"""Tests the spreadsheet: examples/apps/sheet.aa.

    python3 tests/sheettest.py                 (all of it, side by side)
    python3 tests/sheettest.py formula dna      (only those)

The formula language is written out again here in Python -- the same
grammar, the same truncating division, the same way a ring of cells and a
cell of text are read -- and whole sheets of formulas are compared cell by
cell with what the program works out. The DNA fill is checked against the
bases counted here, the saved file against the same text built here, and
the cursor and its highlight against the pixels on the screen.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig  # noqa: E402
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

SHEET = os.path.join(APPS, "sheet.aa")
W, H = 480, 360
NCOL, NROW, CSZ = 16, 128, 32
TEXTB, VALB, KINDB = 0x500000, 0x510000, 0x514000

# the screen, as sheet.aa lays it out
TS = max(1, W // 960)
AH = H - 40 * TS
CHARW, RH, TOPH, HDRW = 8 * TS, 22 * TS, 46 * TS, 40 * TS
CW = CHARW * 12
NVC = max(1, min(NCOL, (W - HDRW) // CW))
NVR = max(1, min(NROW, (AH - TOPH) // RH))

GENE1 = ">one gene\n" + "ACGTTGCAGGATCCTTAAGGCCATGCATTAGCGCGATATCGCTAGCTAG\n" * 4
GENE2 = ">two\nGGCCGGCCAT\nNNNNacgt\n"
START = b"3\t4\t=A1+B1\n10\t=A1*B1\t=SUM(A1:C1)\nwords\t=AVG(A1:B2)\t=MAX(A1:C2)\n"
DISK = {"t.tsv": START, "dna/one.fa": GENE1.encode(), "dna/two.fna": GENE2.encode(),
        "dna/notes.txt": b"not a gene\n"}
BASES = {"T": 0, "C": 1, "A": 2, "G": 3}


# ---------------------------------------------------------------------
# the same spreadsheet, in Python
# ---------------------------------------------------------------------
def tdiv(a, b): return 0 if b == 0 else -(-a // b) if (a < 0) != (b < 0) else a // b


class Err(Exception): pass


class Model:
    """cells[(row, col)] = text; .kind(r, c) is 0 empty, 1 number, 2 text, 3 error"""
    FNS = ("SUM", "AVG", "MIN", "MAX", "COUNT")

    def __init__(self, cells): self.cells, self.done, self.busy = dict(cells), {}, set()

    def text(self, r, c): return self.cells.get((r, c), "")

    def eval(self, r, c):
        if (r, c) in self.done: return self.done[(r, c)]
        t = self.text(r, c)
        if t == "": out = (0, 0)
        elif t.startswith("="):
            self.busy.add((r, c))
            try:
                self.p, self.i = t[1:], 0
                v = self.expr()
                self.sp()
                if self.i < len(self.p): raise Err()
                out = (1, v)
            except Err: out = (3, 0)
            finally: self.busy.discard((r, c))
        else:
            try: out = (1, self.strict(t))
            except ValueError: out = (2, 0)
        self.done[(r, c)] = out
        return out

    @staticmethod
    def strict(t):
        s, d = (t[1:], -1) if t.startswith("-") else (t, 1)
        if not s or not s.isdigit(): raise ValueError(t)
        return d * int(s)

    def cellv(self, r, c):
        """a cell inside a formula: text is nothing, an error or a ring is one here too"""
        if (r, c) in self.busy: raise Err()
        k, v = self.eval(r, c)
        if k == 3: raise Err()
        return v if k == 1 else 0

    # the reader
    def at(self): return self.p[self.i] if self.i < len(self.p) else ""
    def sp(self):
        while self.at() == " ": self.i += 1

    def expr(self):
        v = self.term()
        while True:
            self.sp()
            if self.at() == "+": self.i += 1; v += self.term()
            elif self.at() == "-": self.i += 1; v -= self.term()
            else: return v

    def term(self):
        v = self.fact()
        while True:
            self.sp()
            if self.at() == "*": self.i += 1; v *= self.fact()
            elif self.at() == "/":
                self.i += 1; d = self.fact()
                if d == 0: raise Err()
                v = tdiv(v, d)
            elif self.at() == "%":
                self.i += 1; d = self.fact()
                if d == 0: raise Err()
                v = v - tdiv(v, d) * d
            else: return v

    def fact(self):
        self.sp()
        c = self.at()
        if c == "-": self.i += 1; return -self.fact()
        if c == "+": self.i += 1; return self.fact()
        if c == "(":
            self.i += 1; v = self.expr(); self.sp()
            if self.at() != ")": raise Err()
            self.i += 1; return v
        if c.isdigit(): return self.number()
        if c.isalpha(): return self.named()
        raise Err()

    def number(self):
        v = 0
        while self.at().isdigit(): v = v * 10 + int(self.at()); self.i += 1
        return v

    def name(self):
        n = ""
        while self.at().isalpha(): n += self.at().upper(); self.i += 1
        return n[:7]

    def ref(self):
        """after a name: the digits of a reference -> (row, col), or None"""
        n = self.name()
        if not self.at().isdigit(): return None
        row = self.number() - 1
        col = 0
        for ch in n: col = col * 26 + ord(ch) - ord("A") + 1
        col -= 1
        return (row, col) if 0 <= col < NCOL and 0 <= row < NROW else None

    def named(self):
        keep = self.i
        n = self.name()
        if self.at() == "(":
            if n not in self.FNS: raise Err()
            return self.func(self.FNS.index(n))
        self.i = keep
        at = self.ref()
        if at is None: raise Err()
        return self.cellv(*at)

    def func(self, fn):
        self.i += 1
        acc, cnt = 0, 0

        def add(v):
            nonlocal acc, cnt
            if fn == 2: acc = v if cnt == 0 else min(acc, v)
            elif fn == 3: acc = v if cnt == 0 else max(acc, v)
            else: acc += v
            cnt += 1
        while True:
            self.sp()
            if self.at() == ")": break
            self.arg(add)
            self.sp()
            if self.at() != ",": break
            self.i += 1
        self.sp()
        if self.at() != ")": raise Err()
        self.i += 1
        if fn == 4: return cnt
        if cnt == 0: return 0
        return tdiv(acc, cnt) if fn == 1 else acc

    def arg(self, add):
        self.sp()
        keep = self.i
        if self.at().isalpha():
            a = self.ref()
            if a is not None and self.at() == ":":
                self.i += 1
                self.sp()
                if not self.at().isalpha(): raise Err()
                b = self.ref()
                if b is None: raise Err()
                for r in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
                    for c in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                        if (r, c) in self.busy: raise Err()
                        k, v = self.eval(r, c)
                        if k == 3: raise Err()
                        if k == 1: add(v)
                return
            self.i = keep
        add(self.expr())


def model_of(texts):
    m = Model(texts)
    return {at: m.eval(*at) for at in [(r, c) for r in range(NROW) for c in range(NCOL)]}


def parse_tsv(data):
    """the same split sheet.aa's PARSEIN does"""
    out = {}
    for r, line in enumerate(data.decode("latin-1").replace("\r", "").split("\n")):
        for c, cell in enumerate(line.split("\t")):
            if cell and r < NROW and c < NCOL: out[(r, c)] = cell[:31]
    return out


def save_text(texts):
    """and the same text SAVEFILE writes back"""
    rows = max([r + 1 for (r, c) in texts if texts[(r, c)]] + [0])
    out = ""
    for r in range(rows):
        cols = max([c + 1 for (rr, c) in texts if rr == r and texts[(rr, c)]] + [0])
        out += "\t".join(texts.get((r, c), "") for c in range(cols)) + "\n"
    return out.encode("latin-1")


# ---------------------------------------------------------------------
# driving the program
# ---------------------------------------------------------------------
def run(line="sheet t.tsv /dna", blind=True):
    p = Run(rig.READY, SHEET, line)
    if blind: p.blind()
    p.frames(2)
    return p


def cell(p, r, c):
    j = r * NCOL + c
    return bytes(p.em.mem[TEXTB + j * CSZ:TEXTB + j * CSZ + CSZ]).split(b"\0")[0].decode("latin-1")


def kind(p, r, c): return p.em.mem[KINDB + r * NCOL + c]
def value(p, r, c): return rig.C.s64(p.em.rd(VALB + (r * NCOL + c) * 8, 8))
def note(p): return p.bytes("NOTE", 255).split(b"\0")[0].decode("latin-1")


def texts(p):
    return {(r, c): cell(p, r, c) for r in range(NROW) for c in range(NCOL) if cell(p, r, c)}


def fill(p, cells):
    """write the cell texts straight into the sheet, then ^R to work them out"""
    p.em.mem[TEXTB:TEXTB + NROW * NCOL * CSZ] = bytes(NROW * NCOL * CSZ)
    for (r, c), t in cells.items():
        j = r * NCOL + c
        b = t.encode("latin-1")[:31]
        p.em.mem[TEXTB + j * CSZ:TEXTB + j * CSZ + len(b)] = b
    p.key("\x12")


def compare(p, cells, what):
    """every cell of the sheet against the Python model"""
    fill(p, cells)
    want, bad = model_of(cells), []
    for at, (k, v) in want.items():
        if (kind(p, *at), value(p, *at)) != (k, v):
            bad.append(f"{chr(65 + at[1])}{at[0] + 1}={cells.get(at, '')!r}"
                       f" gave kind {kind(p, *at)} value {value(p, *at)}, wanted {k} {v}")
    return (not bad, f"{what}: {len(cells)} cells against the same in Python"
            + ("" if not bad else " -- " + "; ".join(bad[:4])))


def typed(p, s):
    for ch in s: p.key(ch, 0)
    p.frames(1)


def quit(p):
    """leave the program, so the next one on this machine gets the keys"""
    p.em.type(b"\x1b\x1b")
    p.ended()


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_read():
    """the file on the disk becomes the cells it says"""
    p = run()
    want = parse_tsv(START)
    r = [(texts(p) == want, f"t.tsv read into {len(want)} cells")]
    m = model_of(want)
    r.append(((kind(p, 0, 2), value(p, 0, 2)) == m[(0, 2)], f"C1 = A1+B1 = {value(p, 0, 2)} (want 7)"))
    r.append(((kind(p, 1, 2), value(p, 1, 2)) == m[(1, 2)], f"C2 = SUM(A1:C1) = {value(p, 1, 2)} (want 14)"))
    r.append(((kind(p, 2, 1), value(p, 2, 1)) == m[(2, 1)], f"B3 = AVG(A1:B2) = {value(p, 2, 1)} (want 7)"))
    r.append((kind(p, 2, 0) == 2, "a cell of words is text, not a number"))
    r.append((cell(p, 0, 0) == "3" and kind(p, 0, 0) == 1, "and one of digits is a number"))
    quit(p)
    q = run("sheet nosuch.tsv")
    r.append(("not there yet" in note(q), f"a file that is not there: {note(q)}"))
    r.append((not texts(q), "and an empty sheet with it"))
    return r + [p.sane(), q.sane()]


def t_formula():
    """every sum in the grammar, against the same grammar in Python"""
    p = run()
    cells = {(0, 0): "6", (0, 1): "-4", (0, 2): "7", (1, 0): "words", (1, 1): "", (1, 2): "100"}
    for i, f in enumerate([
            "=1", "=1+2*3", "=(1+2)*3", "=10/3", "=-10/3", "=10%3", "=-10%3", "=2*-3",
            "=A1", "=A1+B1", "=A1*B1-C1", "=A1/B1", "=B1%A1", "=A2", "=B2", "=C2/A1",
            "= 1 + 2 ", "=((A1))", "=-(A1+B1)", "=A1+", "=*3", "=(1+2", "=1)", "=ZZ9",
            "=A0", "=A129", "=Q1", "=1/0", "=A1/B2", "=FOO(1)", "=A1 2", "=+5"]):
        cells[(4 + i, 0)] = f
    return [compare(p, cells, "numbers, brackets and cells"), p.sane()]


def t_funcs():
    """SUM, AVG, MIN, MAX and COUNT, over ranges and over lists"""
    p = run()
    cells = {(0, 0): "5", (1, 0): "-3", (2, 0): "12", (3, 0): "note", (4, 0): "",
             (0, 1): "2", (1, 1): "=A1*2", (2, 1): "=SUM(A1:A3)"}
    for i, f in enumerate([
            "=SUM(A1:A5)", "=AVG(A1:A5)", "=MIN(A1:A5)", "=MAX(A1:A5)", "=COUNT(A1:A5)",
            "=SUM(A1:B3)", "=COUNT(A1:B3)", "=SUM(1,2,3)", "=MAX(A1,B1,99)", "=AVG(2,3)",
            "=MIN()", "=SUM()", "=COUNT()", "=SUM(A1:A3)+MAX(B1:B3)", "=SUM(A1:A3,100)",
            "=AVG(SUM(A1:A2),MAX(A1:A3))", "=SUM(A3:A1)", "=SUM(B3:A1)", "=SUM(A1:)",
            "=SUM(A1:A3", "=COUNT(A1:A5)*2"]):
        cells[(6 + i, 3)] = f
    return [compare(p, cells, "the five functions"), p.sane()]


def t_ring():
    """cells that need each other are marked, and do not hang the program"""
    p = run()
    cells = {(0, 0): "=A1", (1, 0): "=B2", (1, 1): "=A2",
             (2, 0): "=A3+1", (3, 0): "=SUM(A4:A4)", (4, 0): "=B5", (4, 1): "=C5", (4, 2): "=A5",
             (5, 0): "=A1", (6, 0): "7", (6, 1): "=A7+1"}
    r = [compare(p, cells, "rings of cells")]
    r.append((kind(p, 0, 0) == 3 and kind(p, 1, 0) == 3 and kind(p, 4, 0) == 3,
              "a cell that needs itself, a pair, and a ring of three: all #err"))
    r.append((kind(p, 6, 1) == 1 and value(p, 6, 1) == 8, "a plain cell beside them still works"))
    r.append((p.var("FRAMES") > 0, "and the program is still drawing"))
    p.frames(2)
    return r + [p.sane()]


def t_keys():
    """typing into cells, moving about, Backspace, Esc"""
    p = run()
    r = [(p.var("CURC") == 0 and p.var("CURR") == 0, "the cursor starts at A1")]
    p.key(DOWN); p.key(DOWN); p.key(RIGHT)
    r.append((p.var("CURC") == 1 and p.var("CURR") == 2, f"two downs and a right: B3 ({p.var('CURR')},{p.var('CURC')})"))
    p.key(UP); p.key(LEFT); p.key(LEFT)
    r.append((p.var("CURC") == 0 and p.var("CURR") == 1, "and up and two lefts: A2, not off the edge"))
    p.key("\t")
    r.append((p.var("CURC") == 1, "Tab goes right"))
    typed(p, "42")
    r.append((p.var("EDITING") == 1, "a digit begins typing"))
    p.key("\n")
    r.append((cell(p, 1, 1) == "42" and value(p, 1, 1) == 42, f"Enter keeps it: B2 = {cell(p, 1, 1)!r}"))
    r.append((p.var("CURR") == 2, "and the cursor drops a row"))
    p.key(UP)
    p.key("\n")
    r.append((p.var("EDITING") == 1 and p.bytes("EDB", 8).split(b"\0")[0] == b"42",
              "Enter on a full cell types it again"))
    typed(p, "7")
    p.key("\x7f")
    p.key("\x7f")
    r.append((p.bytes("EDB", 8).split(b"\0")[0] == b"4", "Backspace rubs out one letter at a time"))
    p.key("\x1b")
    r.append((cell(p, 1, 1) == "42" and p.var("EDITING") == 0, "Esc leaves the cell as it was"))
    p.key("\x7f")
    r.append((cell(p, 1, 1) == "" and kind(p, 1, 1) == 0, "Backspace on a cell empties it"))
    p.key("\x1b")
    r.append((p.var("ASKQ") == 1 and p.var("QUITS") == 0, "Esc with unsaved work asks first"))
    p.key("x")
    r.append((p.var("ASKQ") == 0 and p.var("QUITS") == 0, "another key stays in the sheet"))
    p.key("\x1b"); p.key("\x1b", 0)
    p.ended()
    return r + [(True, "and Esc twice leaves the program")]


def t_wide():
    """a cell of 31 letters, and the edges of the sheet"""
    p = run("sheet t.tsv")
    typed(p, "a" * 40)
    p.key("\n")
    r = [(cell(p, 0, 0) == "a" * 31, f"a long cell is cut at 31 letters ({len(cell(p, 0, 0))})")]
    for _ in range(NCOL + 3): p.key(RIGHT, 0)
    p.frames(1)
    r.append((p.var("CURC") == NCOL - 1, f"right stops at the last column ({p.var('CURC')})"))
    r.append((p.var("TOPC") == NCOL - NVC, f"and the sheet has scrolled to show it (TOPC {p.var('TOPC')})"))
    for _ in range(NROW + 3): p.key(DOWN, 0)
    p.frames(1)
    r.append((p.var("CURR") == NROW - 1, f"down stops at the last row ({p.var('CURR')})"))
    r.append((p.var("TOPR") == NROW - NVR, "and that row is on the screen"))
    return r + [p.sane()]


def t_save():
    """^S writes the file, ^O reads it again"""
    p = run()
    cells = {(0, 0): "3", (0, 1): "4", (1, 0): "=A1+B1", (3, 2): "deep"}
    fill(p, cells)
    p.key("\x13")
    want = save_text(cells)
    got = p.file("t.tsv")
    r = [(got == want, f"saved {got!r}"), ("saved" in note(p), f"and said so: {note(p)}"),
         (p.var("DIRTY") == 0, "nothing is unsaved now")]
    fill(p, {(0, 0): "999"})
    p.key("\x0f")
    r.append((texts(p) == parse_tsv(want), "^O reads the file again, over what was typed"))
    p.key("\x12")
    r.append((value(p, 1, 0) == 7, "and the formulas are worked out again"))
    quit(p)
    q = run("sheet dna")
    q.key("\x13")
    r.append(("would not save" in note(q), f"saving onto a folder says why: {note(q)}"))
    return r + [p.sane(), q.sane()]


def t_dna():
    """^D fills the sheet from a folder of FASTA files"""
    p = run()
    p.key("\x04")
    p.frames(2)
    got = texts(p)
    head = [got.get((0, c), "") for c in range(7)]
    r = [(head == ["name", "bases", "GC%", "A", "C", "G", "T"], f"the heading row: {head}")]
    rows = {}
    for name, data in (("one.fa", GENE1), ("two.fna", GENE2)):
        seq = [BASES[c] for c in data.split("\n", 1)[1].upper() if c in BASES]
        n = {b: sum(1 for x in seq if x == i) for b, i in BASES.items()}
        rows[name] = [name, str(len(seq)), str((n["G"] + n["C"]) * 100 // len(seq)),
                      str(n["A"]), str(n["C"]), str(n["G"]), str(n["T"])]
    for i, name in enumerate(sorted(rows) if got.get((1, 0), "") == sorted(rows)[0] else list(rows)):
        line = [got.get((1 + i, c), "") for c in range(7)]
        r.append((line == rows[name], f"{name}: {line} (want {rows[name]})"))
    r.append((got.get((3, 0), "") == "=COUNT(B2:B3)", f"the row under them counts the genes: {got.get((3, 0), '')!r}"))
    r.append((value(p, 3, 0) == 2 and kind(p, 3, 0) == 1, f"= {value(p, 3, 0)}, not an error"))
    want = sum(int(rows[n][1]) for n in rows)
    r.append((value(p, 3, 1) == want, f"and sums the bases: {value(p, 3, 1)} (want {want})"))
    avg = sum(int(rows[n][2]) for n in rows) // 2
    r.append((value(p, 3, 2) == avg, f"and averages the GC: {value(p, 3, 2)} (want {avg})"))
    r.append(("notes.txt" not in str(got.values()), "a file that is not FASTA is left out"))
    quit(p)
    q = run("sheet t.tsv /nosuch")
    q.key("\x04")
    r.append(("no such folder" in note(q), f"a folder that is not there: {note(q)}"))
    return r + [p.sane(), q.sane()]


def t_screen():
    """the cursor's highlight, the column letters and the row numbers"""
    p = run("sheet t.tsv", blind=False)
    p.frames(2)
    pic = p.picture()
    r = []
    x, y = HDRW + CW // 2, TOPH + RH // 2
    r.append((pic[y][x] == 0x2A0F45, f"A1 is under the cursor and highlighted ({pic[y][x]:#08x})"))
    r.append((pic[y][HDRW + 1] == 0xFF2BD6, "with a pink bar down its left edge"))
    x2 = HDRW + CW + CW // 2
    r.append((pic[y][x2] == 0x080412, f"B1 beside it is plain ({pic[y][x2]:#08x})"))
    p.key(RIGHT); p.key(DOWN)
    p.frames(2)
    pic = p.picture()
    y2 = TOPH + RH + RH // 2
    r.append((pic[y2][x2] == 0x2A0F45 and pic[y][x] == 0x080412,
              "and after a right and a down the highlight is on B2"))
    ink = sum(1 for yy in range(TOPH, TOPH + RH * NVR) for xx in range(0, HDRW) if pic[yy][xx] != 0x080412)
    r.append((ink > 20, f"the row numbers are drawn down the left ({ink} dots)"))
    head = sum(1 for yy in range(TOPH - RH, TOPH) for xx in range(HDRW, W) if pic[yy][xx] != 0x080412)
    r.append((head > 20, f"and the column letters above ({head} dots)"))
    return r + [p.sane()]


def t_steady():
    """drawing frame after frame leaves nothing behind on the data stack"""
    p = run("sheet t.tsv", blind=False)
    p.frames(2); before = p.em.rbx
    p.frames(20); after = p.em.rbx
    r = [(abs(after - before) <= 64, f"the stack is where it was after 20 pictures ({before - after} bytes)")]
    fill(p, {(r0, c0): "=SUM(A1:P60)" for r0 in range(4) for c0 in range(3)})
    p.frames(2); before = p.em.rbx
    p.frames(10); after = p.em.rbx
    r.append((abs(after - before) <= 64, f"and with twelve big sums in it ({before - after} bytes)"))
    return r + [p.sane()]


def t_asm(): return rig.builds(rig.READY, "sheet")


def boot():
    rig.READY = rig.ready([SHEET], DISK, video=(W, H), sources=("sheet.aa", "ui.inc", "fasta.inc"))


if __name__ == "__main__":
    rig.main({"read": t_read, "formula": t_formula, "funcs": t_funcs, "ring": t_ring,
              "keys": t_keys, "wide": t_wide, "save": t_save, "dna": t_dna,
              "screen": t_screen, "steady": t_steady, "asm": t_asm}, boot)
