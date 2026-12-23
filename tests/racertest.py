#!/usr/bin/env python3
"""Tests racer (examples/apps/racer.aa): the track it makes of a gene, the steering, walls, light and
music against the same rules in Python; the road in the picture; and a bot that wins with two keys.

    python3 tests/racertest.py            (all of it, side by side)
"""
import math, os, random, sys
import rig
from rig import APPS, C, Game

RACER = os.path.join(APPS, "racer.aa")
INS = os.path.join(rig.E.ROOT, "examples/dna/small/human-insulin.fa")
LEFT, RIGHT = 0, 1
CHORDS = [(57, 60, 64, 69), (53, 57, 60, 65), (55, 60, 64, 67), (55, 59, 62, 67)]
MADE = {f"m{n}.fa": "".join(random.Random(n).choices("TCAG", (3, 2, 3, 2), k=n)) for n in (60, 399, 400, 1200, 5000)}
def insulin():
    with open(INS) as f: return "".join(x.strip() for x in f if x[0] != ">")


def track(s):
    """DNA -> the bases of the race, what stands at each, and the bends"""
    n = len(s) if len(s) >= 400 else (399 + len(s)) // len(s) * len(s); n = min(n, 1200); b = ["TCAG".index(s[i % len(s)]) for i in range(n)]; t = "".join("TCAG"[x] for x in b) + "T" * 9
    wall, last = [0] * n, 0
    for i in range(20, n - 12):
        c = t[i:i + 3]
        if c == "ATG": wall[i] = 3
        elif c in ("TAA", "TAG", "TGA") and i >= last + 12: wall[i], last = 1 if t[i + 3] in "AG" else 2, i
    def bend(bit):
        x = [v >> bit & 1 for v in b]; m = sum(x)
        return [int((sum(x[(i + k - 12) % n] for k in range(24)) * n - m * 24) * 160 / n) for i in range(n)]
    return b, wall, bend(0), bend(1)
def near(a, b): return (a - b + 512) % 1024 - 512
def start(line="racer ins.fa", blind=True):
    g = Game(RACER, line, blind); g.later("x", 1); assert g.var("MODE") == 0; return g


def tracks(some):
    r = []
    for name, s in some:
        g = Game(RACER, f"racer {name}"); b, wall, bx, by = track(s); n = g.var("LONG")
        r.append((n == len(b) and list(g.em.mem[0x600000:0x600000 + n]) == b, f"{name}: a race of {n} pairs")); r.append((list(g.em.mem[0x601000:0x601000 + n]) == wall, f"{sum(w in (1, 2) for w in wall)} walls and {wall.count(3)} lights, each where Python has it"))
        got = [[C.s64(g.em.rd(a + 8 * i, 8)) for i in range(n)] for a in (0x602000, 0x605000)]; r.append((got == [bx, by], f"it bends by {min(bx)} to {max(bx)}, and up and down by {min(by)} to {max(by)}")); g.quit()
    return r


def t_track1(): return tracks([("ins.fa", insulin()), ("m399.fa", MADE["m399.fa"])])
def t_track2(): return tracks([(n, MADE[n]) for n in ("m60.fa", "m400.fa")])
def t_track3(): return tracks([(n, MADE[n]) for n in ("m1200.fa", "m5000.fa")])
def t_refused():
    r = []
    for line, want in (("racer none.fa", "no such file"), ("racer tiny.fa", "60 bases")):
        g = rig.Run(rig.READY, RACER, line); g.ended(); r.append((want in g.said(), want))
    return r


def t_ride():
    """every tick against Python, with keys, walls and lights"""
    g, r = start(), []; b, wall, *_ = track(insulin()); R = random.Random(5); hits = lights = checked = 0
    pos, speed, ang, w, heli, hit, light = (g.var(n) for n in ("POS", "SPEED", "ANG", "WSPEED", "HELI", "HITS", "LIGHTS")); t = g.var("TICKN"); bad = []
    stops = [i for i, x in enumerate(wall) if x]
    for turn in range(24):
        d = R.choice((-1, 0, 0, 1)); i = stops[turn % len(stops)]; g.set("POS", i - 3 << 16); g.set("ANG", (i * 24 + 427 * (wall[i] == 2) + R.randrange(-60, 60)) % 1024 << 8); g.set("WSPEED", 0); g.hold(*{-1: (LEFT,), 0: (), 1: (RIGHT,)}[d]); g.set("HELI", -10 ** 9); g.frames(1); now = g.var("TICKN")
        if g.var("MODE"): break
        # the frame the keys changed in may have had a tick or more with the old ones: compare whole frames from here on
        pos, speed, ang, w, hit, light = (g.var(n) for n in ("POS", "SPEED", "ANG", "WSPEED", "HITS", "LIGHTS")); t = now; g.ticks(25); g.frames(1); now = g.var("TICKN")
        for _ in range(now - t):
            w = max(-2000, min(2000, w + 130 * d)) if d else int(w * 7 / 8); ang = (ang + w + (speed * 24 * 154 >> 16)) % 2 ** 18
            o = [near(ang >> 8, (pos * 24 >> 16) + k) for k in (0, 427)]; on = min(map(abs, o)) < 78; speed = min(17000, speed + 26) if on else max(6000, speed - 34); a = pos >> 16; pos += speed
            for i in range(a + 1, (pos >> 16) + 1):
                if i < len(wall) and wall[i] in (1, 2) and abs(o[wall[i] - 1]) < 92: speed = 4500; hit += 1; hits += 1
                elif i < len(wall) and wall[i] == 3 and on: speed = min(17000, speed + 2500); light += 1; lights += 1
        got = [g.var(n) for n in ("POS", "SPEED", "ANG", "WSPEED", "HITS", "LIGHTS")]; checked += now - t
        if got != [pos, speed, ang, w, hit, light]: bad.append((got, [pos, speed, ang, w, hit, light]))
    r.append((not bad and checked > 200, f"{checked} ticks as in Python, {hits} walls hit, {lights} lights {bad[:2] or ''}")); r.append((hits > 2 and lights > 0, "walls and lights among them"))
    g.hold(); g.set("HELI", g.var("POS") + 1); g.frames(2); r.append((g.var("MODE") == 3, "the helicase catches you")); g.later(); r.append((g.var("MODE") == 0 and g.var("POS") < 65536 * 9, "a key: from the start"))
    g.key("p"); t = g.var("TICKN"); g.frames(9); r.append((g.var("TICKN") == t, "P pauses")); g.key("p"); g.ticks(9); r.append((g.var("TICKN") > t, "and goes on")); g.em.type(b"q"); g.ended(); r.append(("pairs in" in g.said(), "Q quits")); return r


def t_music():
    """a note at every pair, in the gene's order"""
    g, r = start(), []; b, *_ = track(insulin()); g.em.calls = []; g.set("HELI", -10 ** 9); first = g.var("POS") >> 16; g.ticks(1100); g.frames(1); last = g.var("POS") >> 16; notes = [c for c in g.em.calls if c[0] == "SOUND" and c[1] == 4 and c[3] == 120]; hz = lambda n: 44000 * 2 ** ((n - 69) / 12)
    want = []
    for i in range(first + 1, last + 1): j = i & ~15; want.append(hz(CHORDS[(b[j] + b[j + 1]) % 4][b[i]] + 12 * (i % 2)) if j or i else 0)
    ok = [abs(c[2] - w) < 3 for c, w in zip(notes, want)]; r.append((len(notes) == len(want) and all(ok[16 - first % 16:]), f"pairs {first + 1} to {last}: {len(notes)} notes, {len(want)} wanted, each its base's"))
    r.append((sum(c[1] == 2 for c in g.em.calls if c[0] == "SOUND") == sum(i % 8 == 0 for i in range(first + 1, last + 1)), "a bass note every eighth")); r.append((sum(c[1] == 6 and c[4] == 60 for c in g.em.calls if c[0] == "SOUND") == sum(i % 4 == 0 for i in range(first + 1, last + 1)), "a drum every fourth")); return r


def t_picture():
    """the road's colours, seen where Python says each tile is"""
    g = start(); r = []; b, wall, bx, by = track(insulin()); g.key("p"); g.em.blind = {}; g.set("BARAT", -1); k0 = next(i for i in range(30, 400) if wall[i] in (1, 2)); colour = [0xF03838, 0x3878F0, 0x30C850, 0xF0C020]; good = seen = red = 0
    for at, offs in ((47, (0,)), (k0 - 6, (0, 500)), (333, (700,))):
        for off in offs:
            g.set("POS", at << 16); g.set("ANG", (at * 24 + off) % 1024 << 8); g.frames(2); W, H, V, Z = (g.var(n) for n in ("G3_W", "G3_H", "G3_VIEW", "G3_ZB")); f0 = at - 4; hx = hy = x = y = 0; mid = []
            for k in range(44): mid.append((x, y)); x += hx; y += hy; i = max(0, min(len(b) - 1, f0 + k)); hx += bx[i]; hy += by[i]
            for k in range(3, 20):
                i = f0 + k
                if not 0 <= i < len(b) or wall[i] == 3: continue
                for s, base in ((0, b[i]), (427, b[i] ^ 2)):
                    a = ((i + .5) * 24 + s - g.var("ANG") / 256) * math.pi / 512; px = (mid[k][0] + mid[k + 1][0]) / 131072 + 1.95 * math.sin(a); py = (mid[k][1] + mid[k + 1][1]) / 131072 - 1.95 * math.cos(a) + 56000 / 65536; z = k + .5
                    sx, sy = W / 2 + px * W * .8 / z, H / 2 - py * W * .8 / z
                    if not (2 < sx < W - 2 and 2 < sy < H - 2): continue
                    o = V + 4 * (int(sy) * W + int(sx)); c = g.em.rd(o, 4); d = g.em.rd(Z + 4 * (int(sy) * W + int(sx)), 4); depth = 2 ** 45 / 65536 / max(d, 1) / 1
                    c3 = [c >> 16 & 255, c >> 8 & 255, c & 255]; w3 = [colour[base] >> 16 & 255, colour[base] >> 8 & 255, colour[base] & 255]; seen += 1
                    good += sum(p * q for p, q in zip(c3, w3)) > .93 * math.sqrt(sum(p * p for p in c3) * sum(q * q for q in w3))
            red += at == k0 - 6 and any((c >> 16 & 255) > 200 and (c >> 8 & 255) < 45 and (c & 255) < 75 for c in (g.em.rd(V + 4 * i, 4) for i in range(0, W * H, 7)))
    r.append((seen > 40 and good > .85 * seen, f"{good} of {seen} tiles have their base's colour (the rest are behind the craft, a wall or a bend)")); r.append((red > 0, "a wall stands on the strand")); return r


def bot(line, seconds=140):
    g = start(line); wall = None; b, wall, *_ = track(insulin() if "ins" in line else MADE[line.split()[1]]); strand = 0
    while not g.var("MODE") and g.var("TICKN") < seconds * 100:
        p = g.var("POS"); i = p >> 16; nxt = next((wall[k] for k in range(i + 1, min(len(wall), i + 14)) if wall[k] in (1, 2)), 0)
        if nxt: strand = 1 if nxt == 1 else 0
        e = near((p * 24 >> 16) + 427 * strand, g.var("ANG") >> 8) - g.var("WSPEED") * 8 // 256
        if strand and e < -400 or not strand and e > 400: e = -e
        g.hold(*([RIGHT] if e > 12 else [LEFT] if e < -12 else [])); g.ticks(3)
    return [(g.var("MODE") == 2, f"{line}: the bot is through in {g.var('TICKN') / 100:.1f} s, {g.var('HITS')} walls hit, {g.var('LIGHTS')} lights, the helicase {(g.var('POS') - g.var('HELI')) >> 16} behind")]


def t_bot1(): return bot("racer ins.fa")
def t_bot2(): return bot("racer m1200.fa")
def t_bot3():
    g = start(); g.until(lambda: g.var("MODE")); return [(g.var("MODE") == 3, f"with no key at all the helicase has you after {g.var('TICKN') / 100:.0f} s, at pair {g.var('POS') >> 16}")]
def t_asm(): return rig.builds(rig.READY, "racer")


def boot():
    files = {n: f">made up {n}\n{s}\n".encode() for n, s in MADE.items()} | {"tiny.fa": b">t\nATGC\n"}
    with open(INS, "rb") as f: files["ins.fa"] = f.read()
    rig.READY = rig.ready([RACER], files, sources=("racer.aa", "fasta.inc", "g3d.inc", "ui.inc", "song.inc", "play.inc"), video=(200, 150))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
