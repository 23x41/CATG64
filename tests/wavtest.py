#!/usr/bin/env python3
"""Tests wav and scope (examples/apps/wav.aa, scope.aa, vis.inc) and the kernel
calls under them: SNDSTREAM, SNDFEED, SNDHEARD, FSREAD.

    python3 tests/wavtest.py            (all of it, side by side)

What the card played is compared with the file sample for sample, over several
refills, in each format; the spectrum with a Fourier transform in Python.
"""
import cmath, math, os, random, struct, sys
import rig
from rig import APPS, C, DOWN, E, LEFT, RIGHT, Run

sys.path.insert(0, os.path.join(E.ROOT, "tools"))
import mkwav  # noqa: E402

WAV, SCOPE, MUSIC = (os.path.join(APPS, n + ".aa") for n in ("wav", "scope", "music"))
TICK = 500_000


def chunk(name, b): return name + struct.pack("<I", len(b)) + b + b"\0" * (len(b) & 1)
def wav(rate, bits, sides, extra=b"", long=False, tag=1, cut=None):
    """sides: a list of samples for each channel"""
    n = bits // 8
    body = b"".join((v + 128 if bits == 8 else v).to_bytes(n, "little", signed=bits != 8) for t in zip(*sides) for v in t)
    k = len(sides); f = struct.pack("<HHIIHH", 0xFFFE if long else tag, k, rate, rate * k * n, k * n, bits)
    if long: f += struct.pack("<HHIH14s", 22, bits, 3, tag, b"\0\0\0\0\x10\0\x80\0\0\xaa\0\x38\x9b\x71")
    b = b"WAVE" + chunk(b"fmt ", f) + extra + chunk(b"data", body)
    return (b"RIFF" + struct.pack("<I", len(b)) + b)[:cut]


R = random.Random(20)
def noise(n, top): return [R.choice((-1, 1)) * top] + [R.randint(-top, top) for _ in range(n - 1)]
def smooth(n, hz, rate, top): return [round(top * math.cos(2 * math.pi * hz * i / rate)) for i in range(n)]
A, B = noise(40000, 30000), noise(3000, 30000)
L24, R24 = noise(2500, 8000000), noise(2500, 8000000)
E8 = noise(2000, 120); F32 = noise(2000, 2000000000)
SOUNDS = {      # name: (file, rate, the mono 16-bit samples it should become)
    "long": (wav(48000, 16, [A]), 48000, A),
    "stereo": (wav(44100, 16, [A[:9000], A[9000:18000]], extra=chunk(b"LIST", b"odd")), 44100, [(x + y) >> 1 for x, y in zip(A[:9000], A[9000:18000])]),
    "eight": (wav(8000, 8, [E8]), 8000, [v << 8 for v in E8]),
    "deep": (wav(22050, 24, [L24, R24], long=True), 22050, [((x >> 8) + (y >> 8)) >> 1 for x, y in zip(L24, R24)]),
    "wide": (wav(96000, 32, [F32]), 96000, [v >> 16 for v in F32]),
    "cut": (wav(48000, 16, [B], cut=44 + 4001), 48000, B[:2000]),
}
BAD = {"text": (b"hello, this is no sound at all, only a text of some length, really", "does not begin with RIFF"), "float": (wav(48000, 32, [F32], tag=3), "not plain whole ones"),
       "nodata": (b"RIFF\x24\0\0\0WAVE" + chunk(b"fmt ", bytes(16)), "no sound in it"), "short": (b"RIFF", "does not begin"),
       "zero": (wav(48000, 16, [B[:0]]), "makes no sense"), "rate": (wav(0, 16, [B]), "makes no sense")}


def play(name, keys=None, real=True):
    em = rig.READY
    if real: em.seg, em.room, em.ac97.tick = None, TICK, TICK
    p = Run(em, WAV, f"wav {name}").blind(); em.blind[p.at["VIS_DRAW"]] = 5
    if keys: keys(p)
    p.ended(); em.ac97.advance(); return p
def left(p): b = bytes(p.em.ac97.pcm); return struct.unpack(f"<{len(b) // 2}h", b)[::2]


def sound(name):
    _, rate, s = SOUNDS[name]
    p = play(name + ".wav"); d = left(p); step = (rate << 32) // 48000; lead = rate // 10 + 1
    want = [(s[k - lead] if 0 <= (k := i * step >> 32) - lead < len(s) else 0) >> 1 for i in range(48000 * (len(s) + lead) // rate + 480)]
    a, b = next((i for i, v in enumerate(d) if v), 0), next(i for i, v in enumerate(want) if v)
    got = list(d[a - b:a - b + len(want)]); got += [0] * (len(want) - len(got)); wrong = [i for i, (x, y) in enumerate(zip(got, want)) if x != y]
    return [(not wrong, f"{name}: {len(s)} samples at {rate} Hz, every one the card played is right {wrong[:3] or ''}"),
            (not any(d[a - b + len(want):]) and p.em.ac97.gaps == 0, "nothing after it, and no gap")]


def t_bad():
    r = []
    for n, (_, want) in BAD.items():
        p = Run(rig.READY, WAV, f"wav {n}.wav"); p.ended(); r.append((want in p.said() and "exception" not in p.said(), f"{n}: {want}"))
    for line, want in (("wav", "usage"), ("wav none.wav", "no such file")): p = Run(rig.READY, WAV, line); p.ended(); r.append((want in p.said(), f"{line}: {want}"))
    return r


def t_keys():
    r, rate = [], 8000
    def keys(p):
        def now(): return max(0, p.kernel("__TICKS") - p.var("BEGAN")) / 100 + p.var("FROM") / rate
        def seek(k, by, what): a = now(); t = p.kernel("__TICKS"); p.key(k); f = p.var("FROM") / rate; r.append((a + by - 0.01 <= f <= a + by + (p.kernel("__TICKS") - t) / 100 or f == 20, f"{what}: from {a:.1f} to {f:.1f} s"))
        p.frames(30); a = p.var("FED"); r.append((28672 - 200 <= a <= 28672 + 8192, f"{a} samples given, as many as there is room for"))
        seek(RIGHT, 5, "right"); seek(LEFT, -5, "left"); p.key("\x1b[H")
        p.key(" ", 5); f = p.var("FROM"); r.append((p.var("PAUSED") == 1, "space pauses")); p.frames(40); r.append((p.var("FROM") == f, "and it stays there"))
        p.key(" ", 5); r.append((not p.var("PAUSED") and p.var("FROM") == f and p.var("FED") > f, "space goes on from there"))
        p.key(DOWN); r.append((p.kernel("__SND_VOL") == 239, "down: quieter")); p.key("\x1b[H"); r.append((p.var("FROM") == 0, "Home: from the beginning"))
        p.click(160, 240 - 40 - 8); f = p.var("FROM"); r.append((abs(f - 80000) < 400, f"a click in the middle of the line: {f / rate:.1f} of 20 s"))
        p.key("v"); r.append((p.var("MODE") == 0, "v: another picture")); p.em.type(b"q")
    p = play("quiet.wav", keys, real=False); p.wait(lambda: not p.kernel("__SND_RUN")); return r + [(p.kernel("__SND_VOL") == 255, "q stops it, and the volume is as it was")]


def spectrum(s):
    """what VIS_FFT should make of 1024 samples"""
    x = [v * (1 - math.cos(2 * math.pi * i / 1024)) / 2 for i, v in enumerate(s)]
    def f(x):
        if len(x) == 1: return x
        a, b = f(x[::2]), f(x[1::2]); w = [cmath.exp(-2j * math.pi * k / len(x)) * b[k] for k in range(len(b))]
        return [p + q for p, q in zip(a, w)] + [p - q for p, q in zip(a, w)]
    return f(x)


def t_fft():
    """scope is stopped as it begins to draw, and given sounds to look at"""
    r = []; em = rig.READY; em.seg = None
    p = Run(em, SCOPE, "scope"); p.set("MODE", 0); p.frames(1); p.blind(); em.blind[em.lab["__SND_HEARD"]] = 2
    edge = [struct.unpack("<H", p.bytes(p.at["VF_EDGE"] + 2 * i, 2))[0] for i in range(33)]
    for what, s in (("a full sine", smooth(1024, 1500, 48000, 32767)), ("noise", noise(1024, 32767)), ("a quiet low note", smooth(1024, 110, 48000, 300)), ("a click", [0] * 500 + [32767] + [0] * 523), ("nothing", [0] * 1024)):
        em.mem[0xDE0000:0xDE1000] = bytes(2048) + struct.pack("<1024h", *s); p.frames(3)
        f = spectrum(s); re, im = (struct.unpack("<1024q", p.bytes(a, 8192)) for a in (0xDE2000, 0xDE4000)); worst = max(abs(complex(a, b) - c) for a, b, c in zip(re, im, f))
        r.append((worst < 60 + max(map(abs, f)) / 5000, f"{what}: the transform is within {worst:.1f} of Python's, the peak is {max(map(abs, f)):.0f}"))
        band = struct.unpack("<32q", p.bytes("VF_BAND", 256)); want = [min(3071, max(0, 256 * math.log2(max(1, max(abs(c) for c in f[a:b]))) - 2816)) for a, b in zip(edge, edge[1:])]
        off = [abs(a - b) for a, b, k in zip(band, want, range(32)) if b > 0 or a > 0]
        r.append((max(off, default=0) < 40, f"and its bars are right to {max(off, default=0) / 256 * 6.02:.1f} dB"))
    return r


def t_scope():
    """SNDHEARD during a song, against the card's own output"""
    em = rig.READY; em.seg, em.room, em.ac97.tick = None, TICK, TICK
    Run(em, MUSIC, "music drift").ended(); p = Run(em, SCOPE, "scope").blind(); em.blind[p.at["VIS_BANDS"]] = 0; p.frames(60)
    got = struct.unpack("<2048h", p.bytes(0xDE0000, 4096))
    p.frames(6); em.ac97.advance(); d = struct.unpack(f"<{len(em.ac97.pcm) // 2}h", em.ac97.pcm)[::2]
    at = [i for i in range(len(d) - 2048, max(0, len(d) - 2048 - 480 * 40), -1) if d[i:i + 16] == got[:16] and d[i:i + 2048] == got]
    r = [(any(got) and len(at) >= 1, f"SNDHEARD gave 2048 samples that the card did play, {(len(d) - 2048 - at[0]) / 480 if at else -1:.0f} buffers ago"), (p.kernel("__MUS_ROWS") > 0, "and the song goes on")]
    em.type(b"q"); p.ended(); p = Run(em, MUSIC, "music off"); p.ended(); p.wait(lambda: not p.kernel("__SND_RUN"))
    p = Run(em, SCOPE, "scope").blind(); em.blind[p.at["VIS_BANDS"]] = 0; p.frames(3); r.append((not any(p.bytes(0xDE0000, 4096)), "with nothing playing it hears nothing")); return r


def t_file():
    with open(os.path.join(APPS, "songs", "bells.wav"), "rb") as f: a = f.read()
    b = mkwav.data(); return [(len(a) == len(b) and a[:44] == b[:44] and all(abs(x - y) <= 1 for x, y in zip(*(struct.unpack(f"<{len(v) // 2 - 22}h", v[44:]) for v in (a, b)))), "songs/bells.wav is what tools/mkwav.py makes")]


def boot():
    f = {**{n + ".wav": v[0] for n, v in SOUNDS.items()}, **{n + ".wav": v[0] for n, v in BAD.items()}, "quiet.wav": wav(8000, 8, [[5, -5] * 80000]), "songs/drift.song": open(os.path.join(APPS, "songs", "drift.song"), "rb").read()}
    rig.READY = rig.ready([WAV, SCOPE, MUSIC], f, video=(320, 240), sources=("wav.aa", "scope.aa", "fasta.inc", "ui.inc", "vis.inc"), card=True)


if __name__ == "__main__":
    rig.main({**{n: (lambda n=n: sound(n)) for n in SOUNDS}, "keys": t_keys, "fft": t_fft, "scope": t_scope, "bad": t_bad, "file": t_file,
              "asm": lambda: rig.builds(rig.READY, "wav"), "asm-scope": lambda: rig.builds(rig.READY, "scope")}, boot)
