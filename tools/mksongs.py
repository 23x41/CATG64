#!/usr/bin/env python3
"""Writes the songs in examples/apps/songs/ (the format is in lib/music.aa).

    python3 tools/mksongs.py            write them
    python3 tools/mksongs.py --check    are the files what this makes?

A song here is a list of patterns; a pattern is one line of text a channel.
A line is notes with spaces between them, a row each: C4 (60, middle C), F#3,
. for nothing.  `@3` before a note picks instrument 3 from there on, `!8` the
volume (1..15).  A line that is shorter than the pattern repeats.
"""
import os, re, sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "apps", "songs")
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SQUARE, PULSE, TRI, SAW, SINE, ORGAN, NOISE, METAL, HOLD = 0, 1, 2, 3, 4, 5, 6, 7, 16


def note(s):
    m = re.fullmatch(r"([A-G]#?)(\d)", s)
    return NAMES.index(m[1]) + 12 * (int(m[2]) + 1)


def line(text, rows):
    ins, vol, out = 0, 0, []
    for w in text.split():
        if w[0] == "@": ins = int(w[1:])
        elif w[0] == "!": vol = int(w[1:])
        else: out.append((0, 0) if w == "." else (note(w), ins | vol << 4))
    assert rows % len(out) == 0, (len(out), rows, text)
    return out * (rows // len(out))


def song(ticks, rows, instruments, order, patterns, loop=0, volume=255):
    ch = max(len(p) for p in patterns)
    b = b"CATGSONG" + bytes([ticks, rows, ch, len(patterns), len(order), loop, len(instruments), volume])
    for wave, vol, ms, slide, move in instruments:
        b += bytes([wave, vol, ms & 255, ms >> 8, slide & 255, move & 255, 0, 0])
    b += bytes(order)
    for p in patterns:
        lines = [line(t, rows) for t in p] + [[(0, 0)] * rows] * (ch - len(p))
        for r in range(rows):
            for c in lines: b += bytes(c[r])
    return b


def arp(*chords):
    """each chord's four notes, twice round"""
    return " ".join(f"{c} {c}" for c in chords)


KICK, SNARE, HAT = (SINE, 255, 170, -30, 0), (NOISE, 110, 130, 0, 36), (NOISE, 45, 40, 0, 48)

# replication: quick, bright, in A minor: a pulse running over the chords
_i = [(PULSE, 80, 220, 0, 0), (SAW | HOLD, 70, 200, 0, 0), KICK, SNARE, HAT, (TRI, 170, 420, 0, 0)]
_drums = ["@2 C3 . . . C3 . . . C3 . . . C3 . C3 .", "@4 . . C5 . . . C5 . . . C5 . . . C5 C5", "@3 . . . . C5 . . . . . . . C5 . . ."]
_bass = "@1 A2 . A2 . A2 . A2 E3 F2 . F2 . F2 . F2 C3 C3 . C3 . C3 . C3 G2 G2 . G2 . G2 . B2 D3"
_arp = "@0 " + arp("A4 C5 E5 A5", "F4 A4 C5 F5", "C5 E5 G5 C6", "G4 B4 D5 G5")
_lead1 = "@5 E5 . . . . . D5 C5 A4 . . . . . . . G4 . . . C5 . . . B4 . . . D5 . . ."
_lead2 = "@5 A5 . . G5 . . E5 . F5 . . E5 . . C5 . E5 . . D5 . . C5 . D5 . B4 . G4 . B4 ."
REPLICATION = song(11, 32, _i, [0, 1, 2, 3, 2, 3, 1, 4], [
    [_arp],
    [_arp, _bass, _drums[0]],
    [_arp, _bass] + _drums + [_lead1],
    [_arp, _bass] + _drums + [_lead2],
    [". ", _bass] + _drums + [_lead1],
], loop=1)

# drift: slow and wide, organ and sine, no drums: for looking at pictures
_i = [(SINE | HOLD, 60, 3000, 0, 0), (ORGAN, 60, 2600, 0, 0), (TRI, 120, 2800, 0, 0), (SINE, 90, 1500, 0, 12)]
def _pad(a, b, c, d): return f"{a} . . . . . . . {b} . . . . . . . {c} . . . . . . . {d} . . . . . . ."
DRIFT = song(17, 32, _i, [0, 1, 2, 1, 2, 3], [
    ["@0 " + _pad("D3", "A2", "B2", "G2"), "@1 " + _pad("F#4", "E4", "D4", "D4")],
    ["@0 " + _pad("D3", "A2", "B2", "G2"), "@1 " + _pad("F#4", "E4", "D4", "D4"), "@1 " + _pad("A4", "C#5", "F#4", "B4"),
     "@3 . . . A4 . . D5 . . . . E5 . . . . . . . F#5 . . D5 . . . B4 . . . A4 ."],
    ["@0 " + _pad("G2", "D3", "E3", "A2"), "@1 " + _pad("B4", "A4", "G4", "E4"), "@1 " + _pad("D5", "F#4", "B4", "A4"),
     "@3 . . B4 . . . . . F#5 . . . E5 . . . . . D5 . . B4 . . . . . . C#5 . . ."],
    ["@2 " + _pad("D2", "D2", "G2", "A2"), "@1 " + _pad("F#4", "D4", "B4", "C#5")],
], loop=1)

# transcription: a walking bass and offbeat organ, in D dorian
_i = [(SAW, 90, 190, 0, 0), (ORGAN, 60, 110, 0, 0), KICK, SNARE, HAT, (PULSE, 90, 300, 0, 0)]
_walk = ["@0 D2 . F2 . A2 . C3 . D3 . C3 . A2 . F2 .", "@0 G2 . B2 . D3 . F3 . G3 . F3 . D3 . B2 ."]
_off = [["@1 . . F4 . . . F4 . . . F4 . . F4 . .", "@1 . . A4 . . . A4 . . . A4 . . A4 . .", "@1 . . C5 . . . C5 . . . C5 . . C5 . ."],
        ["@1 . . F4 . . . F4 . . . F4 . . F4 . .", "@1 . . B4 . . . B4 . . . B4 . . B4 . .", "@1 . . D5 . . . D5 . . . D5 . . D5 . ."]]
_kit = ["@2 C3 . . . @3 C5 . . . @2 C3 . C3 . @3 C5 . . .", "@4 C5 . C5 C5"]
TRANSCRIPTION = song(9, 16, _i, [0, 0, 1, 1, 2, 3, 4, 5, 2, 3, 4, 5], [
    [_walk[0], _kit[0]],
    [_walk[1], _kit[0]],
    [_walk[0], *_off[0], *_kit, "@5 D5 . . C5 . . A4 . . . C5 . D5 . F5 ."],
    [_walk[0], *_off[0], *_kit, "@5 E5 . D5 . C5 . A4 . . . . . . . . ."],
    [_walk[1], *_off[1], *_kit, "@5 F5 . . D5 . . B4 . . . D5 . F5 . G5 ."],
    [_walk[1], *_off[1], *_kit, "@5 F5 . D5 . B4 . G4 . . . . . A4 . C5 ."],
], loop=4)

SONGS = {"replication.song": REPLICATION, "drift.song": DRIFT, "transcription.song": TRANSCRIPTION}

if __name__ == "__main__":
    bad = []
    os.makedirs(OUT, exist_ok=True)
    for name, data in SONGS.items():
        path = os.path.join(OUT, name)
        if sys.argv[1:] == ["--check"]:
            if not os.path.exists(path) or open(path, "rb").read() != data: bad.append(name)
        else:
            open(path, "wb").write(data)
            print(f"{path}: {len(data)} bytes")
    if bad: print("not what tools/mksongs.py makes:", *bad)
    sys.exit(1 if bad else 0)
