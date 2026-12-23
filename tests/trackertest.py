#!/usr/bin/env python3
"""Tests tracker (examples/apps/tracker.aa), the music editor, song.inc, which
keeps a song as a gene, and music with such a gene.

    python3 tests/trackertest.py            (all of it, side by side)

A song is built here in Python from the same keys and clicks, and compared
byte for byte with what the editor gives the kernel to play and with the DNA it
saves.
"""
import os, sys
import rig
import songdna as D
from rig import APPS, C, DOWN, E, LEFT, RIGHT, Run, UP

sys.path.insert(0, os.path.join(E.ROOT, "tools"))
import mksongs as M  # noqa: E402

TRACKER, MUSIC = os.path.join(APPS, "tracker.aa"), os.path.join(APPS, "music.aa")
CTRL_S, DEL, PGDN, PGUP = "\x13", "\x1b[3~", "\x1b[6~", "\x1b[5~"
STARTI = bytes([1, 130, 220, 0, 0, 0, 0, 0, 3, 110, 200, 0, 0, 0, 0, 0, 2, 200, 144, 1, 0, 0, 0, 0, 5, 110, 88, 2, 0, 0, 0, 0,
                4, 255, 170, 0, 226, 0, 0, 0, 6, 110, 130, 0, 0, 36, 0, 0, 6, 45, 40, 0, 0, 48, 0, 0, 4, 120, 188, 2, 0, 12, 0, 0])
SONGS = {n: M.SONGS[n] for n in ("drift.song", "replication.song", "transcription.song")}
ODD = SONGS["drift.song"][:12] + b"\5\0" + SONGS["drift.song"][14:16 + 32] + bytes([0, 1, 2, 1, 2]) + SONGS["drift.song"][16 + 32 + 6:]
ODD = ODD[:12] + bytes([5, 0]) + ODD[14:]
CUT = D.fasta("cut", ODD).replace("\n", "|", 1).replace("\n", ""); CUT = CUT.replace("|", "\n"); K = CUT.index("\n") + 1; CUT = CUT[:K + 300] + "TAA" + CUT[K + 303:]


class Song:
    """a new song of the editor's"""
    ticks, rows, ch, order, loop, vol, ins = 12, 32, 4, [0], 0, 220, STARTI
    def __init__(self): self.pat = [{}]
    def bytes(self, only=None):
        order, loop = (self.order, self.loop) if only is None else ([only], 0)
        b = b"CATGSONG" + bytes([self.ticks, self.rows, self.ch, len(self.pat), len(order), loop, len(self.ins) // 8, self.vol]) + self.ins + bytes(order)
        return b + b"".join(bytes(p.get((r, c), (0, 0))) for p in self.pat for r in range(self.rows) for c in range(self.ch))


def tune(line, blind=True):
    p = Run(rig.READY, TRACKER, line)
    if blind: p.blind()
    p.frames(2); return p
def playing(p):
    c = [c for c in p.em.calls if c[0] == "SONG"][-1]; return bytes(p.em.mem[0x29F0000:0x29F0000 + c[2]]), c[3]
def note(p): return p.bytes("NOTE", 199).split(b"\0")[0].decode()


def t_keys():
    p, s, r = tune("tracker"), Song(), []
    p.key("zcb2"); s.pat[0].update({(i, 0): (n, 0) for i, n in enumerate((60, 64, 67, 73))})
    p.key(" "); r.append((playing(p) == (s.bytes(), 1), "four notes, and space plays the song round and round"))
    r.append((all(("SOUND", 1, v, 130, 220) in p.em.calls for v in (26163, 32963, 39200, 55437)), "each sounded when it was typed"))
    p.key(" "); r.append((p.em.calls[-1][0] == "SONGOFF" and not p.var("PLAYING"), "space stops it"))
    p.key(UP + UP + RIGHT + "3" + RIGHT + "a"); s.pat[0][2, 0] = (67, 3); s.pat[0][3, 0] = (73, 0xA0)
    p.key(RIGHT + "q"); s.pat[0][4, 1] = (72, 0); p.key(LEFT * 3 + "z" + UP + DEL)
    p.key(" "); got, want = playing(p)[0], s.bytes()
    r.append((got == want, f"instrument 3, volume A, a note in the next channel {[(i, a, b) for i, (a, b) in enumerate(zip(got, want)) if a != b][:4] or ''}"))
    p.key(" "); p.key(CTRL_S)
    r.append((p.file("song1.fa").decode() == D.fasta("a CATG64 song: a gene that plays (lib/music.aa)", s.bytes()), "saved as song1.fa: the DNA Python makes of it"))
    p.key("."); r.append((p.var("DIRTY") == 1, "a change")); p.key("\x1b", 3); r.append((not p.var("QUITS") and "not saved" in note(p), "Esc asks first"))
    p.em.type(b"\x1b"); p.ended(); r.append((True, "Esc again quits"))
    return r


def t_mouse():
    p, s, r = tune("tracker"), Song(), []; ts = 1; gx, gy, px = p.var("GX0"), p.var("GY0"), p.var("PX")
    p.click(gx + 72 + 10, gy + 16 * 6 + 5); r.append(((p.var("ROW"), p.var("CHAN"), p.var("COLU")) == (6, 1, 0), "a click on a cell"))
    p.key("n"); s.pat[0][6, 1] = (69, 0)
    p.click(gx + 72 + 33, gy + 16 * 6 + 5); r.append((p.var("COLU") == 1, "and on its instrument")); p.key("5"); s.pat[0][6, 1] = (69, 5)
    def field(i, up, n=1):
        for _ in range(n): p.click(px + (210 if up else 140), gy + 20 * i + 8)
    field(0, 0, 3); s.ticks = 9; field(1, 0, 4); s.rows = 16; field(2, 1); s.ch = 5; field(6, 0); s.vol = 215
    field(3, 1, 2); s.order = [0, 0, 0]; p.click(20, gy + 16 + 5); r.append((p.var("POS") == 1, "a click in the order"))
    field(4, 1); s.order = [0, 1, 0]; s.pat.append({}); field(5, 1); s.loop = 1
    p.click(gx + 5, gy + 5); p.key("z"); s.pat[1][0, 0] = (60, 0)
    field(8, 1); field(9, 1, 2); field(10, 1); field(11, 0); field(12, 1); field(13, 0, 2); field(14, 1)
    i = bytearray(s.ins); i[8:16] = bytes([5 | 16, 105, 220, 0, 254, 1, 0, 0]); s.ins = bytes(i)
    p.click(10, 10); got, want = playing(p)[0], s.bytes()
    r.append((got == want, f"tempo, rows, channels, order, a new pattern, where it goes round, an instrument {[(i, a, b) for i, (a, b) in enumerate(zip(got, want)) if a != b][:4] or ''}"))
    p.click(88 * 2 + 10, 10); r.append((not p.var("PLAYING"), "the stop button"))
    p.click(88 + 10, 10); r.append((playing(p)[0] == s.bytes(only=p.var("CURP")), "the pattern button: only this pattern"))
    p.click(88 * 3 + 10, 10); r.append((D.decode("".join(p.file("song1.fa").decode().split("\n")[1:])) == s.bytes(), "the save button"))
    return r


def t_panel():
    p, r = tune("tracker", blind=False), []
    p.key("\t" + DOWN + DOWN + RIGHT + RIGHT); r.append((p.var("NCH") == 6, "Tab, down, right: the numbers with keys"))
    p.key(LEFT * 9); r.append((p.var("NCH") == 1, "none goes below its least")); p.key("\t" + DOWN); r.append((p.var("ROW") == 1, "Tab: back to the notes"))
    return r


def songs(name, data):
    p, r = tune(f"tracker {name}"), []; base = name.rsplit(".", 1)[0]
    p.key(" "); r.append((playing(p)[0] == data, f"{name}: the {len(data)} bytes it was"))
    seen = set()
    for _ in range(3): p.wait(lambda: p.var("PLROW") not in seen); seen.add(p.var("PLROW"))
    at = p.kernel("__MUS_ROWS") - 1; r.append((p.var("ROW") == p.var("PLROW") and abs(at % p.var("NROWS") - p.var("ROW")) <= 1, "the cursor goes along with it"))
    p.key(" "); p.key(CTRL_S); f = p.file(base + ".fa").decode(); r.append((D.decode("".join(f.split("\n")[1:])) == data and f == D.fasta(f[1:f.index("\n")], data), f"saved as {base}.fa"))
    p.em.type(b"\x1b"); p.ended(); p = Run(rig.READY, MUSIC, f"music {base}.fa once"); p.ended()
    r.append((playing(p) == (data, 2), f"music {base}.fa plays the gene")); Run(rig.READY, MUSIC, "music off").ended()
    p = tune(f"tracker {base}"); p.key(" "); r.append((playing(p)[0] == data, f"tracker {base} opens it again"))
    return r


def t_gene():
    r = []
    for n, b in {**SONGS, "odd": ODD}.items():
        s = D.encode(b); inside = [s[i:i + 3] for i in range(0, len(s) - 3, 3)]
        r.append((D.decode(s) == b and not {"TAA", "TAG", "TGA"} & set(inside), f"{n}: one open reading frame of {len(s) // 3 - 1} codons"))
    p = Run(rig.READY, TRACKER, "replica.fa"); p.ended(); r.append(("codons" in p.said() and "exception" not in p.said(), "and it runs as a program"))
    return r


def t_bad():
    r = []
    for line, want in (("tracker cut.fa", "cut short by a stop codon"), ("tracker other.fa", "is DNA, but not a song"), ("tracker hurt.song", "that song is damaged"),
                       ("music cut.fa", "cut short"), ("music other.fa", "not a song"), ("music nothing", "no such song: nothing")):
        p = Run(rig.READY, TRACKER, line); p.ended(); r.append((want in p.said(), f"{line}: {want}"))
    raw, text = E.boot(E.disk_of(TRACKER), [(0, b"tracker\n")]); return r + [("this screen is text only" in text, "no pixels: it says so")]


def boot():
    f = {**SONGS, "odd.song": ODD, "replica.fa": D.fasta("replica", SONGS["replication.song"]).encode(), "cut.fa": CUT.encode(), "other.fa": b">x\nATGGCAGCATAA\n" * 3, "hurt.song": SONGS["drift.song"][:-1]}
    rig.READY = rig.ready([TRACKER, MUSIC], f, video=(640, 480), sources=("tracker.aa", "music.aa", "fasta.inc", "ui.inc", "song.inc"), card=True)


if __name__ == "__main__":
    rig.main({"keys": t_keys, "mouse": t_mouse, "panel": t_panel, "gene": t_gene, "bad": t_bad,
              **{n: (lambda n=n, b=b: songs(n, b)) for n, b in {**SONGS, "odd.song": ODD}.items()},
              "asm": lambda: rig.builds(rig.READY, "tracker"), "asm-music": lambda: rig.builds(rig.READY, "music")}, boot)
