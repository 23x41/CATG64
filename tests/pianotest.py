#!/usr/bin/env python3
"""Tests piano (examples/apps/piano.aa): keys and mouse against the notes they
should sound, a recording against the times the keys were struck, and the tune
as DNA, read back by piano, music and Python.

    python3 tests/pianotest.py            (all of it, side by side)
"""
import os, sys
import rig
import songdna as D
from rig import APPS, C, DOWN, LEFT, RIGHT, Run, UP

PIANO, MUSIC = os.path.join(APPS, "piano.aa"), os.path.join(APPS, "music.aa")
KEYS = "zsxdcvgbhnjmq2w3er5t6y7ui9o0p"
SOUNDS = [(4, 200, 1000), (5, 150, 800), (2, 190, 400), (1, 120, 500), (0, 100, 200), (3, 120, 400), (7, 110, 1500), (4, 220, 150)]
HEAD = b"CATGSONG" + bytes([6, 64, 8])
INS = b"".join(bytes([w, v, ms & 255, ms >> 8, 0, 0, 0, 0]) for w, v, ms in SOUNDS)
TITLE = "a tune for CATG64: a gene that plays (piano.aa)"


def pitch(note): return round(440 * 2 ** ((note - 69) / 12) * 100)
def tune(cells):
    """{(row, channel): (note, sound)} -> the song"""
    n = max(r for r, _ in cells) // 64 + 1
    return HEAD + bytes([n, n, 0, 8, 230]) + INS + bytes(range(n)) + b"".join(bytes(cells.get((r, c), (0, 0))) for r in range(64 * n) for c in range(8))
def start(line, blind=True):
    p = Run(rig.READY, PIANO, line)
    if blind: p.blind()
    p.frames(2); return p
def sounds(p): return [c[1:] for c in p.em.calls if c[0] == "SOUND"]
def close(a, b): return len(a) == len(b) and all(x[0] == y[0] and abs(x[1] - y[1]) <= 1 and x[2:] == y[2:] for x, y in zip(a, b))
def note(p): return p.bytes("NOTE", 199).split(b"\0")[0].decode()
def dna(p, name): f = p.file(name).decode(); return f, D.decode("".join(f.split("\n")[1:]))


def t_keys():
    p, r = start("piano"), []
    for k in KEYS: p.key(k, 1)
    r.append((close(sounds(p), [(4, pitch(60 + i), 200, 1000) for i in range(29)]), "29 keys, C4 to E6"))
    p.em.calls = []; p.key(UP + "z" + DOWN * 9 + "z,"); r.append((close(sounds(p), [(4, pitch(72), 200, 1000), (4, pitch(24), 200, 1000), (4, pitch(36), 200, 1000)]), "up and down: the octave, 1 to 7"))
    p.em.calls = []
    for _ in range(8): p.key(RIGHT + "z")
    r.append((close(sounds(p), [(w, pitch(24), v, ms) for w, v, ms in SOUNDS[1:] + SOUNDS[:1]]), "right: eight sounds")); p.key(LEFT); r.append((p.var("SND") == 7, "left: back"))
    p.key(" "); r.append(("nothing to save" in note(p) or "no tune" in note(p) or "nothing" in note(p), f"space with no tune: {note(p)}"))
    p.em.type(b"\x1b"); p.ended(); return r + [(True, "Esc quits at once, there is nothing to lose")]


def t_mouse():
    p, r = start("piano"), []; kx, kw, ky, kh = (p.var(n) for n in ("KX", "KW", "KY", "KH")); white = [0, 2, 4, 5, 7, 9, 11]; want = []
    for i in range(17): p.click(kx + kw * i + kw // 2, ky + kh - 4); want.append((4, pitch(60 + white[i % 7] + i // 7 * 12), 200, 1000))
    r.append((close(sounds(p), want), "the white ones")); p.em.calls = []; want = []
    for i in range(16):
        if i % 7 in (2, 6): continue
        p.click(kx + kw * (i + 1) + (-2 if i % 2 else 1), ky + 5); want.append((4, pitch(61 + white[i % 7] + i // 7 * 12), 200, 1000))
    r.append((close(sounds(p), want), "the black ones, that lie on top")); p.em.calls = []
    p.click(kx - 2, ky + kh - 4); p.click(kx + 9, ky - 3); r.append((not sounds(p), "beside them there is nothing"))
    p.kernel("__T_MX", kx + 3); p.kernel("__T_MY", ky + kh - 4); p.kernel("__T_MOLD", 1); p.frames(3)
    p.kernel("__T_MX", kx + kw + 3); p.frames(3); p.kernel("__T_MOLD", 0); p.frames(2)
    r.append((close(sounds(p), [(4, pitch(n), 200, 1000) for n in (60, 62)]), "drawn over the keys with the button down")); return r


def t_record():
    p, r = start("piano"), []; cells, clock = {}, lambda: p.kernel("__TICKS")
    p.key("\r"); r.append((p.var("RECING") == 1 and not p.var("STARTED"), "Enter: it waits for the first note"))
    def strike(k, wait):
        p.kernel("__TICKS", clock() + wait); n = len(sounds(p)); p.key(k, 2); return n
    began = None
    for k, wait, sound in (("z", 0, 0), ("c", 30, 0), ("b", 30, 0), ("q", 200, 0), ("m", 380, 0)):
        strike(k, wait); began = p.var("BEGAN") if began is None else began
        row = max(r for r in range(p.var("ROWS_")) if any(p.bytes(0x500000 + 16 * r, 16))); cells[row, 0] = (60 + KEYS.index(k), sound)
        late = (clock() - began + 3) / 6 - row; r.append((0 <= late < 2.5, f"{k}: row {row}"))
    p.key("\r"); r.append((not p.var("RECING"), "Enter again stops")); want = tune(cells)
    p.key(" "); song = [c for c in p.em.calls if c[0] == "SONG"][-1]; got = bytes(p.em.mem[song[1]:song[1] + song[2]])
    r.append((got == want and song[3] == 0, f"space plays it: {len(got)} bytes, {len(want)} wanted")); r.append((p.var("PLAYING") == 1, "it is playing"))
    p.key("\r"); p.key("t", 3); free = p.var("BEGAN"); p.key("\r")                 # over it
    more = [(r, c) for r in range(p.var("ROWS_")) for c in range(8) if p.bytes(0x500000 + 16 * r + 2 * c, 1)[0] and (r, c) not in cells]
    r.append((more == [(0, 1)], f"played over: into the channel that is free, {more}")); cells[0, 1] = (79, 0)
    p.key("\x13", 3); f, data = dna(p, "tune1.fa"); r.append((data == tune(cells) and f == D.fasta(TITLE, data), "Ctrl+S: tune1.fa, the DNA Python makes of it")); r.append((not p.var("DIRTY"), "and saved"))
    return r


def t_files():
    cells = {(0, 0): (60, 0), (3, 1): (64, 3), (70, 7): (67, 7)}; r = []
    p = start("piano mine.fa"); r.append((p.var("ROWS_") == 71, "a tune from a file, as long as its last note"))
    p.key("z\x13", 3); f, data = dna(p, "mine.fa"); r.append((data == tune(cells), "saved again as it was: only what is recorded counts"))
    p.em.type(b"\x1b"); p.ended()
    p = Run(rig.READY, MUSIC, "music mine.fa"); p.ended(); r.append((any(c[0] == "SONG" for c in p.em.calls) and "exception" not in p.said(), "music plays it")); Run(rig.READY, MUSIC, "music off").ended()
    for line, want in (("piano drift.song", "piano cannot take"), ("piano other.fa", "not a song"), ("piano short.fa", "cut short")):
        p = Run(rig.READY, PIANO, line); p.ended(); r.append((want in p.said(), f"{line}: {want}"))
    p = start("piano new"); p.key("\rz\r"); p.key("\x1b", 3); r.append(("not saved" in note(p), "Esc asks first")); p.key("\x13", 3); r.append((len(dna(p, "new.fa")[1]) == 80 + 1025, "saved under the name given, new.fa"))
    return r


def boot():
    import mksongs as M
    t = D.fasta(TITLE, tune({(0, 0): (60, 0), (3, 1): (64, 3), (70, 7): (67, 7)}))
    rig.READY = rig.ready([PIANO, MUSIC], {"mine.fa": t.encode(), "short.fa": t[:3000].encode(), "other.fa": b">x\nATGGCAGCATAA\n" * 3, "drift.song": M.SONGS["drift.song"]},
                          video=(400, 240), sources=("piano.aa", "fasta.inc", "ui.inc", "song.inc"), card=True)


sys.path.insert(0, os.path.join(rig.E.ROOT, "tools"))
if __name__ == "__main__":
    rig.main({"keys": t_keys, "mouse": t_mouse, "record": t_record, "files": t_files, "asm": lambda: rig.builds(rig.READY, "piano")}, boot)
