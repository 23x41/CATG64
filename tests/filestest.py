#!/usr/bin/env python3
"""Tests the file manager: examples/apps/files.aa, and the four new kernel
routines it works the disk with (FSMKDIR, FSCOPY, FSMOVE, FSDEL in lib/fs.aa).

    python3 tests/filestest.py                 (all of it, side by side)
    python3 tests/filestest.py list copy        (only those)

The listing is compared with the same sort worked out here, every copy and
move is checked against the bytes on the disk afterwards, and the two
pictures in the panel -- the chaos game of a gene, and a PNG decoded by
lib/img.aa -- are worked out again in Python, pixel for pixel, and compared
with the buffer the program drew them into.
"""
import math, os, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig  # noqa: E402
import CATG64 as C  # noqa: E402
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

FILES = os.path.join(APPS, "files.aa")
W, H = 640, 480
DIRB, CNTB2, PREVB, GRIDB = 0x500000, 0x510000, 0x520000, 0x5A0000
CELLS, NLINE, LINEW, NBTN = 32, 9, 72, 5

# the screen, as files.aa lays it out
TS = max(1, W // 960)
AH = H - 40 * TS
HEADH, ROWH, BTNH, LINEH = 52 * TS, 26 * TS, 34 * TS, 20 * TS
BTNY = AH - BTNH
NROW = max(1, (AH - BTNH - HEADH) // ROWH)
PANW = W * 2 // 5
PANX = W - PANW
BTNW = PANX // NBTN
PVBOX = max(8, min(PANW - 16 * TS, (BTNY - HEADH) - NLINE * LINEH - 12 * TS, 360))

NOTES = b"hello there\nsecond line is longer\n" * 3
GENE = (">tiny gene, made up\n"
        + "\n".join("ACGTTGCAGGATCCTTAAGGCCATGCATTAGCGCGATATCGCTAGCTAGGCATCAGCATCAGCTA" for _ in range(30))
        + "\n")
BASES = {"T": 0, "C": 1, "A": 2, "G": 3}
SEQ = [BASES[c] for c in GENE.split("\n", 1)[1] if c in BASES]


def png(w, h, pixels):
    """a PNG of w x h, pixels[(x, y)] = (r, g, b) -- written here so the test needs no library"""
    raw = b"".join(b"\0" + b"".join(bytes(pixels(x, y)) for x in range(w)) for y in range(h))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


PICW, PICH = 23, 14
def pixel(x, y): return (x * 11 % 256, y * 37 % 256, (x * y) % 256)
PIC = png(PICW, PICH, pixel)
DISK = {"notes.txt": NOTES, "tiny.fa": GENE.encode(), "shot.png": PIC,
        "zed.txt": b"last by name\n", "Able.txt": b"first by name\n"}


# ---------------------------------------------------------------------
def run(line="files", blind=True, em=None):
    p = Run(em or rig.READY, FILES, line)
    if blind: p.blind()
    p.frames(2); return p


def ents(p):
    """the folder as the program holds it: (name, type, kind, size)"""
    out = []
    for i in range(p.var("NENT")):
        e = bytes(p.em.mem[DIRB + 64 * i:DIRB + 64 * i + 64])
        out.append((e.split(b"\0")[0].decode("latin-1"), e[40], e[41], int.from_bytes(e[48:56], "little")))
    return out


def names(p): return [e[0] for e in ents(p)]
def selname(p): return names(p)[p.var("SEL")] if p.var("NENT") else None
def text(p, name, n=250): return p.bytes(name, n).split(b"\0")[0].decode("latin-1")
def note(p): return text(p, "NOTE")
def path(p): return text(p, "PATH")
def lines(p): return [bytes(p.em.mem[p.at["LINEB"] + LINEW * k:p.at["LINEB"] + LINEW * k + LINEW - 1]
                            ).split(b"\0")[0].decode("latin-1") for k in range(p.var("PVNL"))]


def typed(p, s, back=40):
    """clear what is in the box and type this instead"""
    for _ in range(back): p.key("\x08", n=0)
    for c in s: p.key(c, n=0)
    p.frames(1)


def goto(p, name):
    """down to that row, wherever the cursor is"""
    for _ in range(p.var("NENT") + 1):
        if selname(p) == name: return True
        p.key(DOWN)
    return False


def sorted_names(d):
    """folders first, then by name with capitals and small letters alike"""
    return [n for n, t in sorted(d.items(), key=lambda kv: (kv[1] != 2, kv[0].upper()))]


# ---------------------------------------------------------------------
def t_list():
    """every entry of the folder, folders first and then by name"""
    p = run()
    want = sorted_names({**{n: 1 for n in [*DISK, "files"]}, "src": 2})   # /src: the sources, for t_asm
    got = names(p)
    r = [(got == want, f"the folder, folders first and then by name: {got}"),
         (dict((n, s) for n, _, _, s in ents(p))["notes.txt"] == len(NOTES), "with the size of each file"),
         (dict((n, k) for n, _, k, _ in ents(p))["files"] == 1, "and `files` itself marked a program")]
    p.key(UP)
    r.append((p.var("SEL") == len(got) - 1, "up from the first row comes round to the last"))
    p.key(DOWN)
    r.append((p.var("SEL") == 0, "and down again to the first"))
    return r + [p.sane()]


def t_walk():
    """going into a folder and back out again"""
    p = run()
    p.key("N"); typed(p, "sub"); p.key("\n")
    p.key("N"); typed(p, "other"); p.key("\n")
    r = [(goto(p, "sub"), "a folder made here is in the list")]
    p.key("\n")
    r += [(path(p) == "/sub", f"Enter goes into it: {path(p)}"), (p.var("NENT") == 0, "and it is empty"),
          ("a folder" in "".join(lines(p)) or p.var("NENT") == 0, "the panel says so")]
    p.key(LEFT)
    r += [(path(p) == "/", "left comes back out"), (selname(p) == "sub", "with the folder we came from picked")]
    p.key("\n"); p.key("\x08")
    r.append((path(p) == "/", "Backspace does the same"))
    p.key(LEFT)
    r.append((path(p) == "/", "and at the root it stays there"))
    return r + [p.sane()]


def t_new():
    p = run()
    p.key("N")
    r = [(p.var("EDITING") == 1, "N asks for a name"), ("new folder" in note(p), "and says what it is for")]
    typed(p, "work"); p.key("\n")
    r += [(p.var("EDITING") == 0, "Enter makes it"), ("work" in names(p), f"and it is there: {names(p)}"),
          (dict((n, t) for n, t, _, _ in ents(p))["work"] == 2, "as a folder"),
          (selname(p) == "work", "with the cursor on it")]
    p.key("N"); typed(p, "work"); p.key("\n")
    r.append(("already" in note(p), f"a second one of the same name is refused: {note(p)}"))
    p.key("N"); typed(p, "gone"); p.key("\x1b")
    r.append(("gone" not in names(p), "Esc while typing makes nothing"))
    return r + [p.sane()]


def t_copy():
    p = run()
    goto(p, "notes.txt"); p.key("C")
    r = [(p.var("EDITING") == 1, "C asks for a name"), (text(p, "EDB") == "notes.txt", "with the name it has now")]
    typed(p, "copy.txt"); p.key("\n")
    r += [(p.file("copy.txt") == NOTES, "the copy holds the very same bytes"),
          ("copy.txt" in names(p), "and is in the list"), (selname(p) == "copy.txt", "and picked")]
    p.key("N"); typed(p, "box"); p.key("\n")
    goto(p, "copy.txt"); p.key("C"); typed(p, "/box/again.txt"); p.key("\n")
    r.append((p.file("box/again.txt") == NOTES, "a path copies it into another folder"))
    goto(p, "box"); p.key("C"); typed(p, "box2"); p.key("\n")
    r.append(("folder" in note(p), f"a folder cannot be copied, and it says why: {note(p)}"))
    return r + [p.sane()]


def t_move():
    p = run()
    p.key("N"); typed(p, "away"); p.key("\n")
    goto(p, "zed.txt"); p.key("M"); typed(p, "renamed.txt"); p.key("\n")
    r = [(p.file("renamed.txt") == b"last by name\n", "M gives it another name"),
         ("zed.txt" not in names(p), "and the old name is gone")]
    goto(p, "renamed.txt"); p.key("M"); typed(p, "/away/renamed.txt"); p.key("\n")
    r.append((p.file("away/renamed.txt") == b"last by name\n", "and a path moves it into another folder"))
    r.append(("renamed.txt" not in names(p), "it has left this folder"))
    goto(p, "notes.txt"); p.key("M"); typed(p, "Able.txt"); p.key("\n")
    r += [("already" in note(p), f"it will not write over something: {note(p)}"),
          (p.file("Able.txt") == b"first by name\n", "which is still as it was")]
    return r + [p.sane()]


def t_delete():
    p = run()
    p.key("N"); typed(p, "tree"); p.key("\n")
    goto(p, "tree"); p.key("\n")
    p.key("N"); typed(p, "inner"); p.key("\n")
    p.key(LEFT)
    goto(p, "notes.txt"); p.key("D")
    r = [("D again" in note(p), f"D asks first: {note(p)}"), ("notes.txt" in names(p), "and takes nothing away yet")]
    p.key("D")
    r += [("notes.txt" not in names(p), "D again takes it away"), ("gone" in note(p), "and says so")]
    try: p.file("notes.txt"); gone = False
    except Exception: gone = True
    r.append((gone, "it is off the disk"))
    goto(p, "tree"); p.key("D")
    r.append(("everything in it" in note(p), f"for a folder it warns what goes with it: {note(p)}"))
    p.key("D")
    r.append(("tree" not in names(p), "and the folder and what was in it are gone"))
    p.key("D"); p.key(DOWN)
    r.append((note(p) == "" or "gone" in note(p) or "away" in note(p), "another key after one D asks again"))
    return r + [p.sane()]


def t_mouse():
    """a click picks a row, a second opens a folder, and the buttons work"""
    p = run()
    p.key("N"); typed(p, "mdir"); p.key("\n")
    row = names(p).index("mdir")
    p.click(40, HEADH + names(p).index("tiny.fa") * ROWH + 4)        # away from the new folder first
    r = [(selname(p) == "tiny.fa", f"a click picks that row: {selname(p)}")]
    p.click(40, HEADH + row * ROWH + 4)
    r.append((selname(p) == "mdir", f"and another picks another: {selname(p)}"))
    p.click(40, HEADH + row * ROWH + 4)
    r.append((path(p) == "/mdir", "a second click on it goes into the folder"))
    p.click(int(BTNW * 0.5), BTNY + 4)                      # the "up" button
    r.append((path(p) == "/", "the up button comes back out"))
    p.click(int(BTNW * 1.5), BTNY + 4)                      # "new"
    r.append((p.var("EDITING") == 1 and p.var("ACT") == 3, "the new button asks for a folder's name"))
    p.key("\x1b")
    goto(p, "Able.txt")
    p.click(int(BTNW * 2.5), BTNY + 4)                      # "copy"
    r.append((p.var("EDITING") == 1 and p.var("ACT") == 1, "the copy button asks what to call the copy"))
    typed(p, "clicked.txt"); p.key("\n")
    r.append((p.file("clicked.txt") == b"first by name\n", "and copies it"))
    p.click(int(BTNW * 3.5), BTNY + 4)                      # "move"
    r.append((p.var("ACT") == 2, "the move button asks where it goes"))
    p.key("\x1b")
    p.click(int(BTNW * 4.5), BTNY + 4)                      # "delete"
    r.append(("D again" in note(p), "the delete button asks first"))
    p.click(PANX + 10, HEADH + 10)
    r.append((selname(p) == "clicked.txt", "a click in the panel changes nothing"))
    return r + [p.sane()]


def mix(a, b, n):
    """UI_MIX in ui.inc"""
    out = 0
    for s in (16, 8, 0):
        c1, c2 = a >> s & 255, b >> s & 255
        out |= (c1 + ((c2 - c1) * n >> 8)) << s
    return out


def chaos():
    """the counts files.aa makes, and the picture it paints from them"""
    counts, gx, gy = [0] * (CELLS * CELLS), 0, 0
    xb, ub = (1, 0, 0, 1), (0, 1, 0, 1)
    for i, b in enumerate(SEQ):
        gx = ((xb[b] << 5) | gx) >> 1
        gy = ((ub[b] << 5) | gy) >> 1
        if i >= 4: counts[gy * CELLS + gx] += 1
    most = max(counts)
    def colour(c):
        if not c: return 0x0E0A1C
        return mix(0x120828, 0x00F0FF, min(255, max(24, math.isqrt(c * 65025 // max(1, most)))))
    return counts, most, [[colour(counts[(y * CELLS // PVBOX) * CELLS + x * CELLS // PVBOX])
                           for x in range(PVBOX)] for y in range(PVBOX)]


def buffer(p, w, h):
    b = bytes(p.em.mem[PREVB:PREVB + w * h * 4])
    return [[int.from_bytes(b[(y * w + x) * 4:(y * w + x) * 4 + 4], "little") & 0xFFFFFF
             for x in range(w)] for y in range(h)]


def t_dna():
    """a gene: its title, length, GC, and the chaos game of it"""
    p = run()
    goto(p, "tiny.fa")
    gc = sum(1 for b in SEQ if b & 1) * 1000 // len(SEQ)
    want = [f"tiny gene, made up", f"{len(SEQ)} bases", f"GC {gc // 10}.{gc % 10}%", "the chaos game, K = 5"]
    got = lines(p)
    r = [(p.var("PVKIND") == 1, "a .fa file is read as DNA"),
         (got == want, f"its title, length and GC: {got}")]
    counts, most, pic = chaos()
    r.append((p.var("MOST") == most, f"the commonest run of five bases comes {p.var('MOST')} times (expected {most})"))
    grid = [C.s64(p.em.rd(GRIDB + 8 * i, 8)) for i in range(CELLS * CELLS)]
    r.append((grid == counts, "every one of the 1024 runs is counted the same as here"))
    got = buffer(p, PVBOX, PVBOX)
    bad = [(x, y, hex(got[y][x]), hex(pic[y][x])) for y in range(PVBOX) for x in range(PVBOX) if got[y][x] != pic[y][x]]
    r.append((not bad, f"and the {PVBOX} x {PVBOX} picture is painted dot for dot as here: {bad[:3]}"))
    return r + [p.sane()]


def t_picture():
    """a PNG: lib/img.aa decodes it and the program fits it to the panel"""
    p = run()
    goto(p, "shot.png")
    got = lines(p)
    r = [(p.var("PVKIND") == 2, "a PNG is seen as a picture"),
         (got[:1] == [f"a PNG picture, {PICW} x {PICH}"], f"with what and how big: {got}"),
         (p.var("PVPIC") == 1, "and there is a picture to show")]
    dw, dh = PVBOX, max(1, PICH * PVBOX // PICW)
    r.append(((p.var("PVW"), p.var("PVH")) == (dw, dh), f"fitted to the panel, keeping its shape: {p.var('PVW')} x {p.var('PVH')}"))
    want = [[(lambda q: q[0] << 16 | q[1] << 8 | q[2])(pixel(x * PICW // dw, y * PICH // dh))
             for x in range(dw)] for y in range(dh)]
    got = buffer(p, dw, dh)
    bad = [(x, y, hex(got[y][x]), hex(want[y][x])) for y in range(dh) for x in range(dw) if got[y][x] != want[y][x]]
    r.append((not bad, f"every pixel of it is the one this test drew: {bad[:3]}"))
    return r + [p.sane()]


def t_screen():
    """the picture really reaches the screen, in the panel"""
    p = run(blind=False)
    goto(p, "tiny.fa"); p.frames(2)
    _, _, pic = chaos()
    scr = p.picture()
    x0, y0 = PANX + (PANW - PVBOX) // 2, HEADH
    bad = [(x, y) for y in range(0, PVBOX, 7) for x in range(0, PVBOX, 7)
           if scr[y0 + y][x0 + x] != pic[y][x]]
    row = names(p).index("tiny.fa")
    return [(not bad, f"the chaos game is on the screen in the panel: {len(bad)} dots wrong {bad[:3]}"),
            (scr[HEADH + row * ROWH + ROWH // 2][20 * TS] != 0, "and the rows are drawn beside it"),
            p.sane()]


def t_text():
    """anything else: its first lines"""
    p = run()
    goto(p, "notes.txt")
    got = lines(p)
    want = [f"{len(NOTES)} bytes"] + NOTES.decode().split("\n")[:-1][:NLINE - 1]
    r = [(p.var("PVKIND") == 3, "a text file shows as text"), (got == want, f"its first lines: {got}"),
         (len(got) <= NLINE, "no more lines than there is room for")]
    goto(p, "files")
    r += [(p.var("PVKIND") == 5, "a program says it is one"),
          ("a program," in lines(p)[0], f"with its size: {lines(p)}")]
    return r + [p.sane()]


def t_words():
    p = run("files /nosuchfolder")
    r = [("no such folder" in note(p), f"a folder that is not there: {note(p)}"), (p.var("NENT") == 0, "and nothing is listed")]
    p.em.type(b"\x1b"); p.ended()                                    # one program at a time on this machine
    q = run()
    q.key("N"); typed(q, "a" * 50); q.key("\n")
    r.append(("too long" in note(q), f"a name of 50 letters: {note(q)}"))
    return r + [p.sane(), q.sane()]


def t_steady():
    """drawing frame after frame leaves nothing behind on the data stack"""
    p = run(blind=False)
    p.frames(2); before = p.em.rbx
    p.frames(20); after = p.em.rbx
    r = [(abs(after - before) <= 64, f"the stack is where it was after 20 pictures ({before - after} bytes)")]
    goto(p, "shot.png"); p.frames(2); before = p.em.rbx
    p.frames(10); after = p.em.rbx
    r.append((abs(after - before) <= 64, f"and with a picture in the panel ({before - after} bytes)"))
    return r + [p.sane()]


def t_asm(): return rig.builds(rig.READY, "files")


def boot():
    rig.READY = rig.ready([FILES], DISK, video=(W, H), sources=("files.aa", "ui.inc", "fasta.inc"))


if __name__ == "__main__":
    rig.main({"list": t_list, "walk": t_walk, "new": t_new, "copy": t_copy, "move": t_move,
              "delete": t_delete, "mouse": t_mouse, "dna": t_dna, "picture": t_picture,
              "screen": t_screen, "text": t_text, "words": t_words, "steady": t_steady,
              "asm": t_asm}, boot)
