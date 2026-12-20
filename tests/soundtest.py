#!/usr/bin/env python3
"""Tests the sound driver (lib/sound.aa) and the programs that use it, on the
emulator's AC'97 card, by measuring the samples the card played.

    python3 tests/soundtest.py

tests/sndprog.aa makes the sounds; pitch, level, length and what is mixed are
measured here.  dnasong's codons are checked as the calls it makes (which
sound, when) and tune's melody as the pitches it asks for.

The OS boots once; each scenario is a fork of that machine, waiting at the
prompt, and they run side by side (the one with no card boots its own).
"""
import concurrent.futures as cf, io, math, multiprocessing, os, re, struct, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

TICK = 500_000          # emulator steps in a 10 ms tick: room to mix eight voices
RATE, BUF = 48000, 480


class Machine(C.Emulator):
    """notes every call of SOUND and BEND: (tick, name, arguments)"""
    def op_CALL(self, _):
        a = self.rd(self.rbx, 8)
        if a in self.watch:
            name, n = self.watch[a]
            args = tuple(C.s64(self.rd(self.rbx + 8 * k, 8)) for k in range(n, 0, -1))
            if self.timer != TICK:                       # boot with short ticks, then leave room for the mixing
                self.timer = TICK
                self.next_tick = self.steps + TICK
            self.calls.append((self.rd(self.ticks, 8), name, args))
        super().op_CALL(_)


class Idle:
    """a keyboard nobody touches"""
    def waiting(self, emu): return False


def boot(files, sound=True):
    """a machine that has come as far as the shell's first prompt"""
    items, _, _ = C.load_program(E.KERNEL)
    labels = C.load_program.meta.labels
    em = Machine(items, out=io.BytesIO(), inp=Idle(), timer=5000, disk=C.make_disk(files, dna=False)[0],
                 bundle=C.build_bundle(C.load_program.meta.builtins), sound=sound)
    em.calls, em.ticks = [], em.addrs[labels["__TICKS"]]
    if em.ac97: em.ac97.tick = TICK
    em.watch = {em.addrs[labels["__SND_SOUND"]]: ("SOUND", 4), em.addrs[labels["__SND_BEND"]]: ("BEND", 2),
                em.addrs[labels["__SND_PLAY"]]: ("PLAY", 4)}
    while b"catg> " not in E.ANSI.sub("", em.out.getvalue().decode("latin-1")).encode("latin-1"):
        why = em.run(em.steps + 500_000)
        if not why.startswith("step limit") or em.steps > 100_000_000: raise SystemExit(f"the kernel did not boot: {why}")
    return em


def run(script, em=None):
    """type that at the machine -> (what it printed, the left channel, the machine)"""
    em = em or READY
    em.inp = E.Keys(script)
    why = em.run(em.steps + 3_000_000_000)                # (a WAIT jumps to the next tick: most cost nothing)
    text = E.ANSI.sub("", em.out.getvalue().decode("latin-1").replace("\r", ""))
    if why != "input exhausted": raise SystemExit(f"the kernel stopped: {why}\n{text[-2000:]}")
    if not em.ac97: return text, [], em
    em.ac97.advance()
    both = struct.unpack(f"<{len(em.ac97.pcm) // 2}h", em.ac97.pcm)
    em.same = both[::2] == both[1::2]
    return text, both[::2], em


def path(*p): return os.path.join(E.ROOT, *p)


def sounds(d):
    """the stretches between silences: [(start, samples)], each from its first
    sample that is not 0 and a whole number of buffers long"""
    loud = [any(d[i:i + BUF]) for i in range(0, len(d), BUF)]
    out, i = [], 0
    while i < len(loud):
        j = i
        while j < len(loud) and loud[j]: j += 1
        if j > i:
            a, b = i * BUF, min(j * BUF, len(d))
            while not d[a]: a += 1
            while not d[b - 1]: b -= 1
            n = round((b - a) / BUF) * BUF
            out.append((a, (d[a:b] + (0,) * BUF)[:n]))
        i = j + 1
    return out


def level(d, hz):
    """how much of hz is in d (Goertzel), as the amplitude of a sine"""
    w = 2 * math.pi * hz / RATE
    c, a, b = 2 * math.cos(w), 0.0, 0.0
    n = len(d)
    for i, x in enumerate(d): a, b = x * (0.5 - 0.5 * math.cos(2 * math.pi * i / n)) + c * a - b, a
    return 4 / n * math.sqrt(max(a * a + b * b - c * a * b, 0))


def pitch(d):
    """from the first upward zero crossing to the last"""
    up = [i + a / (a - b) for i, (a, b) in enumerate(zip(d, d[1:])) if a < 0 <= b]
    return (len(up) - 1) * RATE / (up[-1] - up[0]) if len(up) > 1 else 0


def near(a, b, pct=1): return abs(a - b) <= b * pct / 100


# ---------------------------------------------------------------------
def t_calls():
    r = []
    text, d, em = run([(0, b"sndprog\n")])
    s = sounds(d)
    r.append(("card 1" in text and "sound: AC'97" in text, "the kernel found the card"))
    r.append((em.same, "left and right are the same"))
    r.append((len(s) == 8, f"eight sounds with silence between ({len(s)})"))
    if len(s) != 8: return r
    tone, chord, bend, play, half, loud, off, end = (x for _, x in s)
    r.append((len(tone) == 30 * BUF and near(pitch(tone), 440, 0.2), f"TONE 440 300: {len(tone) // 48} ms at {pitch(tone):.1f} Hz"))
    e = [max(map(abs, tone[k * BUF:(k + 1) * BUF])) for k in range(30)]
    r.append((all(a >= b for a, b in zip(e[1:], e[2:])) and near(e[15], e[1] / 4, 15), "it fades, with the square of the time left"))
    r.append((max(abs(a - b) for a, b in zip(tone[:200], tone[1:200])) < 1000, "it starts without a click"))
    mid = chord[BUF * 5:BUF * 25]
    lv = [level(mid, f) for f in (261.63, 329.63, 392.0)]
    r.append((all(near(x, 16350 * 120 / 255, 3) for x in lv) and level(mid, 440) < 100,
              f"three sines at once: {', '.join(f'{x:.0f}' for x in lv)}, and nothing between"))
    r.append(("left 3" in text, "SNDLEFT counts them"))
    q = [pitch(bend[k * BUF:(k + 4) * BUF]) for k in (2, 18, 34)]
    r.append((near(q[0], 390, 8) and near(q[1], 750, 5) and near(q[2], 1110, 4), f"BEND 300 to 1200 Hz: {q[0]:.0f}, {q[1]:.0f}, {q[2]:.0f}"))
    body = play[BUF:BUF * 18]
    r.append((near(pitch(body), 600, 0.2) and set(map(abs, body)) <= {5999, 6000} and len(play) == 20 * BUF,
              f"SNDPLAY: 2400 samples at 12000 a second are {len(play) // 48} ms of {pitch(body):.0f} Hz, levels {sorted(set(map(abs, body)))[:4]}"))
    r.append((near(max(half), max(off) / 2, 2), "SNDVOL 127 is half as loud"))
    r.append((max(loud) == 32767 and min(loud) == -32768, "eight loud voices together are cut off at full scale, not wrapped"))
    r.append(("left 8" in text, "ten sounds: eight voices"))
    r.append((len(off) // BUF < 30, f"SNDOFF stops a five-second sound ({len(off) // 48} ms)"))
    r.append((len(end) // BUF < 30 and "bye" in text, f"the program's end stops one too ({len(end) // 48} ms)"))
    # it ends by running dry only when the kernel rests the card, and never in the middle
    r.append((em.ac97.gaps == 0, f"the card never ran out of buffers ({em.ac97.gaps} gaps)"))
    return r


def t_crash():
    text, d, em = run([(0, b"sndprog x\n"), (60 * TICK, b"beep 1000 100\n"), (60 * TICK, b"\n")])
    s = [x for _, x in sounds(d)]
    at = [f"{len(x) // 48} ms" for x in s]
    return [("program stopped by exception" in text and len(s) == 2 and len(s[0]) // BUF < 30, f"a crash stops its sound ({at})"),
            (len(s) == 2 and near(pitch(s[1]), 1000) and len(s[1]) == 10 * BUF, "beep 1000 100 in the shell, afterwards")]


def t_nocard():
    text, _, _ = run([(0, b"sndprog\nbeep\ndnasong\ntune\n")], boot(PROGRAMS, sound=False))
    return [("sound: AC'97" not in text, "no card: the boot log does not mention one"),
            ("card 0" in text and "-1 left 0 play -1" in text, "the calls do nothing, and leave the stack right"),
            ("no sound card" in text and "dnasong needs" in text and "tune needs" in text, "beep, dnasong and tune say so")]


SCALE = [11000, 13081, 14683, 16481, 19600, 22000, 26163, 29366, 32963, 39200, 44000, 52325, 58733, 65926, 78399, 88000]
CODONS = [a + b + c for a in "TCAG" for b in "TCAG" for c in "TCAG"]


def half(name):
    """dnasong on half of the codons -> (what it showed, {tick: calls}, gaps, loudest, seconds)"""
    text, d, em = run([(0, b"dnasong " + name + b"\n"), (0, b"++"), (400 * TICK, b"q")])
    if "G bass" not in text: raise SystemExit(f"dnasong did not start; the machine said:\n{text[-1500:]}")
    by = {}                                              # a codon is everything asked for in one tick
    for t, what, args in em.calls: by.setdefault(t, []).append((what,) + (args[:-1] if what == "BEND" else args))
    return re.findall(r"\b[ACGT]{3}\b", text.split("G bass")[1]), by, em.ac97.gaps, max(d), len(d) / RATE


def t_codons1(): return half(b"codons1.fa")
def t_codons2(): return half(b"codons2.fa")


def codons(one, two):
    r = []
    r.append((one[0] + two[0] == CODONS, "dnasong shows the 64 codons in order"))
    ticks = [sorted(h[1]) for h in (one, two)]
    r.append(([len(t) for t in ticks] == [32, 32], f"one sound a codon ({len(ticks[0])} + {len(ticks[1])})"))
    if [len(t) for t in ticks] != [32, 32]: return r
    # the first codon of each half is sung before "+ +" is read, so its length differs: leave lengths out
    got = {c: tuple(call[:4] for call in h[1][t])
           for h, t, c in zip([one] * 32 + [two] * 32, ticks[0] + ticks[1], CODONS)}
    r.append((len(set(got.values())) == 64, f"every codon is a different sound ({len(set(got.values()))} of 64)"))
    r.append(({b - a for t in ticks for a, b in zip(t[2:], t[3:])} <= {6, 7, 8}, "7 ticks apart, after + +"))
    fam = {"C": (1, 2), "A": (5, 2), "G": (19, 0.5)}
    good = all(got[c][0][1:3] == (fam[c[0]][0], int(SCALE[CODONS.index(c) % 16] * fam[c[0]][1]))
               for c in CODONS if c[0] in fam and c != "ATG")
    r.append((good, "C A G codons: the instrument of the first base, the note of the other two"))
    r.append((len(got["ATG"]) == 4 and all(len(got[c]) == 4 and got[c][1][0] == "BEND" for c in ("TAA", "TAG", "TGA")),
              "ATG and the three stops have sounds of their own"))
    r.append((one[2] == two[2] == 0 and min(one[3], two[3]) > 8000, f"and the card played it without a gap ({one[4] + two[4]:.1f} s)"))
    return r


def t_anyfile():
    bases = "".join("ACGT"[x >> s & 3] for x in BYTES for s in (6, 4, 2, 0))
    want = [bases[i:i + 3] for i in range(0, len(bases) - 2, 3)]
    text, _, em = run([(0, b"dnasong some.bin\n"), (60 * TICK, b" "), (60 * TICK, b" "), (45 * TICK, b"+"), (45 * TICK, b"q")])
    body, _, rest = text.split("G bass")[1].partition("played ")
    shown = re.findall(r"\b[ACGT]{3}\b", body)
    ticks = sorted({t for t, _, _ in em.calls})
    steps = [b - a for a, b in zip(ticks, ticks[1:])]
    return [(len(shown) > 5 and shown == want[:len(shown)], f"any file plays: its bytes as codons ({len(shown)} of {len(want)})"),
            (max(steps) >= 60, "space pauses it and starts it again"),
            (min(steps[-2:]) <= 11, "+ makes it faster"),
            (rest.startswith(f"{len(shown)} of {len(want)} codons"), "q stops it, and it says how far it came")]


def t_tune():
    text, d, em = run([(0, b"tune\n"), (310 * TICK, b"x")])
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    opening = "D5 G4 A4 B4 C5 D5 G4 G4".split()
    hz = [440 * 2 ** ((names.index(n[:-1]) + 12 * int(n[-1]) - 57) / 12) for n in opening]
    got = [a[1] / 100 for _, n, a in em.calls if n == "SOUND" and a[0] == 1]
    return [(" ".join(opening) in " ".join(text.split()), "tune: the minuet's first two bars, by name"),
            (len(got) >= 8 and all(near(a, b, 0.1) for a, b in zip(got, hz)), "in tune (equal temperament, A4 = 440)"),
            ("stopped" in text and em.ac97.gaps == 0, "a key stops it; no gaps")]


TESTS = [t_calls, t_crash, t_nocard, t_codons1, t_codons2, t_anyfile, t_tune]
BYTES = bytes(range(0, 256, 23)) + b"not DNA at all!!"


def one(k):
    t0 = time.time()
    try: res = TESTS[k]()
    except SystemExit as e: res = [(False, str(e))]
    return time.time() - t0, res


if __name__ == "__main__":
    ok, t0 = True, time.time()
    with tempfile.TemporaryDirectory() as tmp:
        files = {"codons1.fa": b">half\n" + "".join(CODONS[:32]).encode(), "codons2.fa": b">half\n" + "".join(CODONS[32:]).encode(),
                 "some.bin": BYTES}
        for n, data in files.items():
            with open(os.path.join(tmp, n), "wb") as f: f.write(data)
        PROGRAMS = [path("tests/sndprog.aa"), path("examples/apps/dnasong.aa"), path("examples/apps/tune.aa")]
        READY = boot(PROGRAMS + [os.path.join(tmp, n) for n in files])
    print(f"booted ({time.time() - t0:.0f}s)", flush=True)
    with cf.ProcessPoolExecutor(min(len(TESTS), os.cpu_count() or 1), multiprocessing.get_context("fork")) as pool:
        done = [pool.submit(one, k) for k in range(len(TESTS))]
        results = {t.__name__[2:]: f.result() for t, f in zip(TESTS, done)}
    a, b = results.pop("codons1"), results.pop("codons2")
    bad = [x for x in (a, b) if isinstance(x[1], list)]
    results["codons"] = (max(a[0], b[0]), bad[0][1] if bad else codons(a[1], b[1]))
    for name, (took, res) in results.items():
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            print(("  ok    " if good else "  FAIL  ") + what)
            ok = ok and bool(good)
    print(("all passed" if ok else "FAILED") + f" ({time.time() - t0:.0f}s)")
    sys.exit(0 if ok else 1)
