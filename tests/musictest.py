#!/usr/bin/env python3
"""Tests songs in the background (lib/music.aa) and FSSAVE, on the emulator's
AC'97 card.

    python3 tests/musictest.py

The song is worked out here from its bytes (which note, when, how loud, how
long), and compared with every sound the timer interrupt starts: while the
shell waits, while a program makes sounds of its own without a pause, and when
the program that started it ends.
"""
import io, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import soundtest as T  # noqa: E402
import CATG64 as C  # noqa: E402

sys.path.insert(0, os.path.join(E.ROOT, "tools"))
import mksongs as M  # noqa: E402

TICKS = 7
SONG = M.song(TICKS, 4, [(1, 200, 150, 0, 0), (4 | 16, 100, 90, -12, 12), (6, 40, 40, 0, 0)], [0, 1, 0, 2], [
    ["A4 . C5 .", "@1 A2 . . !5 E3"],
    ["C4 E4 G4 B4", "@1 . F2 . .", "@2 !15 C5"],
    [". . C8 B7", "@1 . . . C0"],
], loop=1, volume=200)

BUSY = SONG[:12] + b"\2\0" + SONG[14:40] + SONG[40:42] + SONG[44:]          # its first two patterns: the emulator is slow at this one


def notes(b, turns=1):
    """[(row, wave, pitch, volume, ms)] of a song, as lib/music.aa should play it"""
    ticks, rows, ch, npat, olen, loop, nins, vol = b[8:16]
    ins, order, pat = b[16:16 + 8 * nins], b[16 + 8 * nins:][:olen], b[16 + 8 * nins + olen:]
    seq = list(order) + list(order[loop:]) * (turns - 1)
    s8 = lambda x: x - 256 if x > 127 else x
    out = []
    for r in range(len(seq) * rows):
        p = pat[(seq[r // rows] * rows + r % rows) * ch * 2:][:ch * 2]
        for n, how in zip(p[::2], p[1::2]):
            if not n: continue
            i = ins[8 * (how & 15):][:8]
            hz = 44000 * 2 ** ((n + s8(i[5]) - 69) / 12)
            out.append((r, i[0], hz, i[1] * (how >> 4 or 15) * vol // 3825, i[2] + 256 * i[3]))
    return out


def same(calls, want, slack=0):
    """are these the song's notes, each on its tick (or, with slack, at most that much late)?"""
    if len(calls) != len(want): return f"{len(calls)} notes, not {len(want)}"
    t0 = calls[0][0] - want[0][0] * TICKS
    for (t, _, (w, hz, v, ms)), (r, w2, hz2, v2, ms2) in zip(calls, want):
        if (w, v, ms) != (w2, v2, ms2) or abs(hz - hz2) > 2 + hz2 * 1e-4: return f"row {r}: {(w, hz, v, ms)}, not {(w2, hz2, v2, ms2)}"
        if not 0 <= t - t0 - r * TICKS <= slack: return f"row {r} came at tick {t - t0}"
    return ""


def machine():
    """soundtest's, listening where the interrupt starts its notes too"""
    em = T.boot(FILES)
    labels = C.load_program.meta.labels
    em.watch = {em.addrs[labels["__SND_SOUND0"]]: ("SOUND", 4), em.addrs[labels["__SND_BEND0"]]: ("BEND", 2)}
    return em


def sung(em): return [c for c in em.calls if c[1] == "SOUND" and c[2][3] != 30]       # (musprog's own last 30 ms)


def t_shell():
    want = notes(SONG)
    text, d, em = T.run([(0, b"music t.song once\n"), (30 * T.TICK, b"echo hello\n"), (170 * T.TICK, b"music off\n")], READY)
    bad = same(sung(em), want)
    bends = [c for c in em.calls if c[1] == "BEND"]
    return [("playing t.song" in text and "hello" in text, "music NAME comes straight back, and the shell goes on"),
            (not bad, f"its {len(want)} notes: wave, pitch, volume, length, each on its tick {bad}"),
            (len(bends) == sum(n[1] == 20 for n in want), "an instrument that slides does"),
            (max(d) > 5000 and em.ac97.gaps == 0, "and the card played it without a gap")]


def t_round():
    text, d, em = T.run([(0, b"music t.song\n"), (260 * T.TICK, b"music\n"), (0, b"music off\n"), (40 * T.TICK, b"\n")], READY)
    got = sung(em)
    want = notes(SONG, 9)
    bad = same(got, want[:len(got)])
    last = got[-1][0]
    return [(len(got) > len(notes(SONG)) + 10 and not bad, f"after the end it goes on at the loop ({len(got)} notes) {bad}"),
            ("one is playing" in text, "music alone says that one plays"),
            (not any(d[-10 * T.BUF:]) and em.rd(em.ticks, 8) - last > 30, "music off stops it")]


def t_busy():
    text, _, em = T.run([(0, b"musprog a\n"), (0, b"\n")], READY)
    bad = same(sung(em), notes(BUSY), 1)
    own = sum(c[1] == "SOUND" and c[2][3] == 30 for c in em.calls)
    return [("song 1" in text and own > 500, f"a program starts {own} sounds of its own while it plays"),
            (not bad, f"no note is lost or wrong, or more than a tick late {bad}"),
            ("over -1" in text, "SONGAT: -1 when it is over"),
            ("short 0" in text, "a song with its last byte missing is refused")]


def t_ends():
    text, d, em = T.run([(0, b"musprog b\n"), (110 * T.TICK, b"\n")], READY)
    got = sung(em)
    rows = int(text.split("left 0 at ")[1].split()[0])
    return [("left 0 at" in text and 6 <= rows <= 8, f"SNDLEFT leaves the song out; SONGAT counts its rows ({rows})"),
            (not same(got, notes(SONG, 9)[:len(got)]) and got[-1][0] - got[0][0] <= 52 and not any(d[-10 * T.BUF:]),
             "the program ends, and its song with it")]


def t_bad():
    text, _, em = T.run([(0, b"".join(b"music bad%d.song\n" % i for i in range(len(BAD)))), (0, b"music nothing\n")], READY)
    return [(all(f"bad{i}.song is not a song" in text for i in range(len(BAD))) and not em.calls, f"{len(BAD)} broken songs are refused"),
            ("no such song: nothing" in text and "songs: replication" in text, "one that is not there")]


def real(name):
    """the first seconds of a song that comes with it"""
    global TICKS
    data = M.SONGS[name]
    TICKS = data[8]
    _, _, em = T.run([(0, b"music " + name.encode() + b"\n"), (150 * T.TICK, b"music off\n")], READY)
    got, want = sung(em), notes(data)
    bad = same(got, want[:len(got)])
    return [(len(got) > 3 and not bad and em.ac97.gaps == 0, f"{name}: its first {len(got)} notes {bad}")]


def t_replication(): return real("replication.song")
def t_drift(): return real("drift.song")
def t_transcription(): return real("transcription.song")


def t_save():
    """FSSAVE: a file made, replaced and read back"""
    text, _, _ = T.run([(0, b"saveprog\ncat out.txt\nsaveprog x\ncat out.txt\n")], READY)
    parts = text.split("catg> ")
    return [("saved 0" in parts[1] and "a longer first text" in parts[2], "FSSAVE makes a file"),
            ("saved 0" in parts[3] and "second" in parts[4] and "text" not in parts[4], "and replaces it, with nothing of the old one left"),
            ("folder 21" in text, "a folder is not a file: errno 21")]


TESTS = {n[2:]: f for n, f in list(globals().items()) if n.startswith("t_")}
def broken(at, v): return SONG[:at] + bytes([v]) + SONG[at + 1:]
BAD = [broken(0, 88), broken(8, 0), broken(9, 65), broken(10, 9), broken(11, 2), broken(12, 3), broken(13, 4), broken(14, 0),
       broken(16 + 8 * 3, 3), SONG + b"\0", SONG[:15], b"hello"]


def one(name):
    t0 = time.time()
    try: res = TESTS[name]()
    except SystemExit as e: res = [(False, str(e))]
    return time.time() - t0, res


if __name__ == "__main__":
    ok, t0 = True, time.time()
    if subprocess.run([sys.executable, os.path.join(E.ROOT, "tools", "mksongs.py"), "--check"]).returncode: ok = False
    with tempfile.TemporaryDirectory() as tmp:
        FILES = [os.path.join(E.ROOT, p) for p in ("tests/musprog.aa", "tests/saveprog.aa", "examples/apps/music.aa")]
        for n, data in [("t.song", SONG), ("busy.song", BUSY)] + [(f"bad{i}.song", b) for i, b in enumerate(BAD)] + list(M.SONGS.items()):
            open(os.path.join(tmp, n), "wb").write(data)
            FILES.append(os.path.join(tmp, n))
        os.mkdir(os.path.join(tmp, "box"))
        FILES.append(os.path.join(tmp, "box"))
        READY = machine()
        print(f"booted ({time.time() - t0:.0f}s)", flush=True)
        for name, (took, res) in E.side_by_side(one, sys.argv[1:] or TESTS):
            print(f"{name} ({took:.0f}s)")
            for good, what in res:
                print(("  ok    " if good else "  FAIL  ") + what, flush=True)
                ok = ok and bool(good)
    print(("all passed" if ok else "FAILED") + f" ({time.time() - t0:.0f}s)")
    sys.exit(0 if ok else 1)
