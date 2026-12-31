#!/usr/bin/env python3
"""Tests games/helix, the 3-D shooter, and KEYDOWN, the kernel call it needed.

    python3 tests/helixtest.py            (all of it, side by side)
    python3 tests/helixtest.py rays keys  (only those)

The maps are read here and walked by a flood fill.  The walls are checked
against a raycaster in Python (floating point, the picture's columns one by
one, doors half open too).  Then a bot plays every level to its end: it finds
its way with a breadth-first search and presses keys on an emulated PS/2
keyboard, scancodes and releases, as a person would.

The screen is tiny (80 x 64), because the emulator is slow: the game draws
whatever fits.
"""
import collections, io, math, os, random, struct, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
import genemap  # noqa: E402

HELIX = os.path.join(E.ROOT, "examples/apps/games/helix.aa")
GENES = {n: os.path.join(E.ROOT, "examples/dna", p) for n, p in (("human-insulin.fa", "small/human-insulin.fa"), ("zebrafish-insulin.fa", "small/zebrafish-insulin.fa"), ("phage-lambda.fa", "large/phage-lambda.fa"))}
def gene(n):
    with open(GENES[n]) as f: return "".join(ln.strip().upper() for ln in f if ln[0] != ">")
KEYPROG = os.path.join(E.ROOT, "tests/keyprog.aa")
TICK = 20_000                                            # emulator steps in 10 ms, while playing
ONE = 65536
W_, S_, A_, D_, SPACE, E_, UP, LEFT, RIGHT = 0x11, 0x1F, 0x1E, 0x20, 0x39, 0x12, 0xC8, 0xCB, 0xCD


class Wire:
    """COM1: bytes given out when the test says so"""
    buf = b""
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


class Machine(C.Emulator):
    """with a PS/2 keyboard: key() sends a scancode and raises IRQ 1"""
    scan = ()
    def port_in(self, port, size):
        if self.scan and port == 0x64: return 1
        if self.scan and port == 0x60:
            c, self.scan = self.scan[0], self.scan[1:]
            return c
        return super().port_in(port, size)

    def go(self, n):
        why = self.run(self.steps + n)
        if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}\n{self.said()[-1500:]}")

    def key(self, code, down=True):
        for c in ([0xE0] if code & 0x80 else []) + [code & 0x7F | (0 if down else 0x80)]:
            while not self.iflag: self.go(50)
            self.scan = (c,)
            self.interrupt(33, self.pc)
            while self.scan: self.go(50)
        self.down = (self.down | {code}) if down else (self.down - {code})

    def hold(self, *codes):                              # these keys down, and no others
        for c in self.down - set(codes): self.key(c, False)
        for c in set(codes) - self.down: self.key(c)

    def said(self): return E.ANSI.sub("", self.out.getvalue().decode("latin-1").replace("\r", ""))

    def until(self, f, steps=80_000_000, chunk=50_000):
        end = self.steps + steps
        while not f():
            if self.steps >= end: return False
            self.go(chunk)
        return True

    # the game's variables
    def __getitem__(self, name): return C.s64(self.rd(GAME[name], 8))
    def __setitem__(self, name, v): self.wr(GAME[name], 8, v & C.M64)
    def things(self):
        return [[C.s64(self.rd(a + 8 * k, 8)) for k in range(6)] + [a]
                for a in range(GAME["THG"], self["THEND"], 96)]


def program(path):
    """its labels and constants -> addresses"""
    prog = C.assemble(open(path, encoding="utf-8").read(), path, app=True)
    _, addrs = C.codegen(prog.items, C.APP_BASE)
    names = {n: addrs[i] for n, i in prog.labels.items()}
    import re
    here = os.path.dirname(path)
    for f in [path] + [os.path.join(here, i) for i in re.findall(r'^\.include "(.+?)"', open(path, encoding="utf-8").read(), re.M)]:
        for n, v in re.findall(r"^\.const (\w+)\s+(\w+)", open(f, encoding="utf-8").read(), re.M): names[n] = int(v, 0)
    return names


def boot(video):
    items, _, _ = C.load_program(E.KERNEL)
    labels = C.load_program.meta.labels
    em = Machine(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=E.disk_of(HELIX, KEYPROG, *GENES.values()),
                 bundle=C.build_bundle(C.load_program.meta.builtins), video=video)
    em.down, em.labels = set(), {n: em.addrs[i] for n, i in labels.items()}
    em.until(lambda: "catg> " in em.said(), 100_000_000, 500_000)
    return em


def start(level, key=b"x", line=None):
    """the game, on its first frame of that level"""
    em = READY
    em.timer = TICK
    em.inp.buf = line or b"helix %d\n" % level
    em.until(lambda: em.rd(GAME["SCDRAW"], 8) == GAME["TITLE"])
    em.go(60 * TICK)
    em.inp.buf = key
    em.until(lambda: em["FRAMES"] > 0)
    return em


def frame(em, n=2):
    f = em["FRAMES"]
    return em.until(lambda: em["FRAMES"] >= f + n, chunk=10_000)


# ---------------------------------------------------------------------
# the maps
# ---------------------------------------------------------------------
def maps():
    src = open(HELIX, encoding="utf-8").read()
    out = []
    for k in "123":
        body = src.split(f"\n:MAP{k}\n")[1].split("\n.byte 0")[0]
        out.append([ln.split('"')[1] for ln in body.split("\n")])
    return out


def find(m, ch): return [(x, y) for y, r in enumerate(m) for x, c in enumerate(r) if c in ch]


def flood(m, start, shut):
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if p not in seen and m[p[1]][p[0]] not in shut: seen.add(p); todo.append(p)
    return seen


def t_genemaps():
    """the rules in Python: 1500 made-up genes, all of whose levels can be won"""
    R, bad, sizes, chars = random.Random(22), [], collections.Counter(), collections.Counter()
    for i in range(1500):
        g = R.random(); s = "".join(R.choices("ACGT", (1 - g, g, g, 1 - g), k=int(30 * 1500 ** R.random()))); level = i % 3 + 1; m = genemap.build(s, level)
        sizes[len(m)] += 1; chars.update("".join(m))
        for good, what in check(m, i):
            if not good: bad.append((i, what))
    return [(not bad, f"1500 made-up genes: every level is walled in and can be won {bad[:3] or ''}"), (set(sizes) == {13, 17, 21, 25, 29}, f"3 x 3 to 7 x 7 rooms: {dict(sorted(sizes.items()))}"),
            (all(chars[c] for c in "#%&DN123ha"), f"with all there is: {' '.join(f'{c} {chars[c]}' for c in '#%&D123ha')}")]


def levels(genes):
    """the machine's maps against Python's: the game is given other bases between two levels"""
    r = []; em = start(1, line=b"helix human-insulin.fa\n"); em["VW"], em["VH"], em["VPIT"], em["PROJ"] = 4, 8, 16, 4 * 49648
    level = 1
    for name, s in genes:
        em.mem[GAME["GM_SEQ"]:GAME["GM_SEQ"] + len(s)] = bytes("TCAG".index(c) for c in s); em["GM_LEN"] = len(s); bad = []
        for _ in range(3):
            em["ENDED"] = 2; last = level == 3; em.until(lambda: em["SCDRAW"] == GAME["WINSC" if last else "CLEARED"]); em.go(60 * TICK); level = level % 3 + 1
            em.inp.buf = b"x"; em.until(lambda: em["LEVEL"] == level and em["TICKN"] > 1 and em["ENDED"] == 0); m = genemap.build(s, level); n = len(m)
            got = [bytes(em.mem[GAME["GM_MAP"] + 33 * y:GAME["GM_MAP"] + 33 * y + n + 1]).split(b"\0")[0].decode("latin-1") for y in range(n + 1)]
            if got != m + [""]: bad.append((level, [(x, y) for y in range(n) for x, (a, b) in enumerate(zip(got[y], m[y])) if a != b][:4]))
            codes = {".": 0, "#": 1, "%": 2, "&": 3, "D": 4, "N": 5}; grid = em.mem[GAME["GRID"]:GAME["GRID"] + 1024]
            if any(grid[32 * y + x] != codes.get(m[y][x], 0) for y in range(n) for x in range(n)): bad.append((level, "the grid"))
            if em["LVIR"] != sum(c in "123" for row in m for c in row): bad.append((level, "viruses", em["LVIR"]))
        r.append((not bad, f"{name}, {len(s)} bases: three levels of {n} x {n}, cell for cell {bad or ''}"))
    return r


def made(seed, n, g): return "".join(random.Random(seed).choices("ACGT", (1 - g, g, g, 1 - g), k=n))
def t_genes1(): return levels([(n, gene(n)) for n in GENES])
def t_genes2(): return levels([("made up", made(k, n, g)) for k, (n, g) in enumerate(((30, .5), (31, .2), (500, .8), (501, .5)))])
def t_genes3(): return levels([("made up", made(k, n, g)) for k, (n, g) in enumerate(((1500, .3), (1501, .6), (5000, .5), (5001, .1)))])
def t_genes4(): return levels([("made up", made(k, n, g)) for k, (n, g) in enumerate(((20000, .5), (20001, .9), (60000, .35)))])


def t_file():
    r = []
    for line, want in ((b"helix nothing.fa\n", "no such file: nothing.fa"), (b"helix helix.txt\n", "no such file")):
        em = READY; n = em.said().count("catg> "); em.inp.buf = line; em.until(lambda: em.said().count("catg> ") > n); r.append((want in em.said(), want))
    em = start(1, line=b"helix phage-lambda.fa\n"); s = gene("phage-lambda.fa"); r.append((em["GM_LEN"] == len(s) and bytes(em.mem[GAME["GM_SEQ"]:GAME["GM_SEQ"] + len(s)]) == bytes("TCAG".index(c) for c in s), f"{len(s)} bases read right"))
    return r


def t_maps():
    r = []
    for k, m in enumerate(maps(), 1): r += check(m, k)
    return r


def check(m, k):
    r = []
    w, h = len(m[0]), len(m)
    r.append(({len(x) for x in m} == {w} and w <= 32 and h <= 32 and
              all(m[y][x] in "#%&" for y in range(h) for x in range(w) if x in (0, w - 1) or y in (0, h - 1)),
              f"level {k}: {w} x {h}, walled in"))
    you, = find(m, "><v^")
    near, far = flood(m, you, "#%&N"), flood(m, you, "#%&")
    r.append((all(len(find(m, b)) == 1 and find(m, b)[0] in near for b in "ACGT"), "the four bases can be reached"))
    r.append((len(find(m, "X")) == 1 and not set(find(m, "X")) & near and find(m, "X")[0] in far,
              "the nucleus can, but only through the purple door"))
    r.append((all(p in far for p in find(m, "123ha")), "and so can everything else"))
    r.append((all((m[y][x - 1] in "#%&" and m[y][x + 1] in "#%&") != (m[y - 1][x] in "#%&" and m[y + 1][x] in "#%&")
                  for x, y in find(m, "DN")), "every door hangs between two walls"))
    r.append((len(find(m, "123")) + len(find(m, "ACGThaX")) <= 64, "it fits the table of things"))
    return r


# ---------------------------------------------------------------------
# the walls
# ---------------------------------------------------------------------
def ray(m, doors, px, py, dx, dy):
    """distance along (dx, dy) to the first wall, or a door in the middle of its cell"""
    x, y, t = int(px), int(py), 0.0
    while True:
        tx = ((x + (dx > 0)) - px) / dx if dx else math.inf
        ty = ((y + (dy > 0)) - py) / dy if dy else math.inf
        t = min(tx, ty)
        side = tx >= ty                                  # 0: through a left or right edge
        if side: y += 1 if dy > 0 else -1
        else: x += 1 if dx > 0 else -1
        c = m[y][x]
        if c in "#%&": return t
        if c in "DN":
            mid = ((y if side else x) + 0.5 - (py if side else px)) / (dy if side else dx)
            at = px + mid * dx if side else py + mid * dy
            if int(at // 1) == (x if side else y) and at % 1 >= doors.get((x, y), 0): return mid


def t_rays():
    em, m = start(1), maps()[0]
    r, worst, checked, doors = [], 0, 0, {}
    cols = em["VW"]
    sin = [C.s64(em.rd(GAME["SINT"] + 8 * i, 8)) for i in range(1024)]
    r.append((all(abs(s - 65536 * math.sin(i * math.pi / 512)) < 3 for i, s in enumerate(sin)), "the table of sines"))
    for t in em.things():                                # nobody to disturb the view
        if t[0] < 4: em.wr(t[6], 8, 0)
    em["MSG"] = 0
    poses = [(1.5, 1.5, 0, 0), (3.5, 3.5, 40, 0), (9.3, 3.4, 512, 0.5), (9.3, 3.4, 250, 0.3), (12.1, 9.7, 700, 1),
             (20.2, 4.6, 333, 0.8), (9.4, 13.6, 770, 0)]
    for x, y, a, op in poses:
        for dx, dy in find(m, "DN"):
            doors[dx, dy] = op; em.wr(GAME["DOPN"] + 8 * (dy * 32 + dx), 8, int(op * ONE))
        em["PX"], em["PY"], em["ANG"] = int(x * ONE), int(y * ONE), a
        em["DX"], em["DY"] = sin[(a + 256) % 1024], sin[a]
        frame(em, 2)
        c, s = math.cos(a * math.pi / 512), math.sin(a * math.pi / 512)
        near = 0
        for i in range(cols):
            k = (2 * i + 1 - cols) / cols * 0.66
            want = ray(m, doors, x, y, c - s * k, s + c * k)
            got = em.rd(GAME["ZBUF"] + 8 * i, 8) / ONE
            near += abs(got - max(want, 3000 / ONE)) < 0.01 * want + 0.005
            worst = max(worst, abs(got - want) / want)
        checked += cols
        r.append((near >= cols - 1, f"at {x} {y}, angle {a}, doors {op:.0%} open: {near} of {cols} columns the right distance"))
    return r


# ---------------------------------------------------------------------
# a bot that plays a level to its end
# ---------------------------------------------------------------------
class Bot:
    def __init__(self, level, file=None):
        self.m = genemap.build(gene(file), level) if file else maps()[level - 1]
        em = self.em = start(level, line=file and b"helix %s\n" % file.encode())
        if file and level > 1: em["LEVEL"], em["ENDED"] = level - 1, 2; em.until(lambda: em["SCDRAW"] == GAME["CLEARED"]); em.go(60 * TICK); em.inp.buf = b"x"; em.until(lambda: em["LEVEL"] == level and em["TICKN"] > 1 and em["ENDED"] == 0)
        # a picture of 4 x 8: the drawing is most of the work, and t_rays looks at that
        em["VW"], em["VH"], em["VPIT"], em["PROJ"] = 4, 8, 16, 4 * 49648
        em.timer = 7000

    def open(self, x, y): return self.em.rd(GAME["DOPN"] + 8 * (y * 32 + x), 8) >= 52000

    def solid(self, x, y):
        c = self.m[int(y)][int(x)]
        return c in "#%&" or c in "DN" and not self.open(int(x), int(y))

    def sees(self, x, y):
        px, py = self.at
        n = int(max(abs(x - px), abs(y - py)) * 8) + 1
        return not any(self.solid(px + (x - px) * i / n, py + (y - py) * i / n) for i in range(n))

    def path(self, goals):
        shut = "#%&" + ("" if self.em["BASES"] == 15 else "N")
        a = (int(self.at[0]), int(self.at[1]))
        back, todo = {a: None}, collections.deque([a])
        while todo:
            p = todo.popleft()
            if p in goals:
                way = []
                while p != a: way.append(p); p = back[p]
                return way[::-1]
            for q in ((p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)):
                if q not in back and self.m[q[1]][q[0]] not in shut: back[q] = p; todo.append(q)
        return []

    def toward(self, x, y):
        """how far to turn (1024 a circle), and how far away"""
        dx, dy = x - self.at[0], y - self.at[1]
        want = math.atan2(dy, dx) * 512 / math.pi
        return (want - self.em["ANG"] + 512) % 1024 - 512, math.hypot(dx, dy)

    def play(self, seconds):
        em, t0 = self.em, self.em["TICKN"]
        while em["ENDED"] == 0 and em["TICKN"] - t0 < seconds * 100:
            self.at = em["PX"] / ONE, em["PY"] / ONE
            th = [(t[0], t[1] / ONE, t[2] / ONE, t[4]) for t in em.things() if t[0]]
            foes = [(math.hypot(x - self.at[0], y - self.at[1]), x, y) for k, x, y, st in th if k < 4 and st != 3]
            foes = [f for f in foes if f[0] < 7 and self.sees(f[1], f[2])]
            keys = []
            if foes and em["AMMO"] > 0:
                d, x, y = min(foes)
                err, _ = self.toward(x, y)
                if abs(err) > 10: keys.append(RIGHT if err > 0 else LEFT)
                if abs(math.sin(err * math.pi / 512) * d) < 0.3 and abs(err) < 200: keys.append(SPACE)
                if d < 1.6: keys.append(S_)
            else:
                want = {(int(x), int(y)) for k, x, y, _ in th if 4 <= k <= 7} or \
                       {(int(x), int(y)) for k, x, y, _ in th if k == 10}
                if em["HP"] < 50: want = {(int(x), int(y)) for k, x, y, _ in th if k == 8} or want
                here = int(self.at[0]), int(self.at[1])
                way = [here] if here in want else self.path(want)          # in its cell, but not near enough yet: to the middle
                if not way: return "no way"
                step = way[0]
                if len(way) > 1 and math.hypot(step[0] + .5 - self.at[0], step[1] + .5 - self.at[1]) < 0.3: step = way[1]
                err, d = self.toward(step[0] + .5, step[1] + .5)
                if abs(err) > 14: keys.append(RIGHT if err > 0 else LEFT)
                shut = self.m[step[1]][step[0]] in "DN" and not self.open(*step)
                if shut and abs(err) < 60 and em.rd(GAME["DOPN"] + 8 * (step[1] * 32 + step[0]), 8) == 0: keys.append(E_)
                elif not shut and abs(err) < 70: keys.append(W_)
            em.hold(*keys)
            em.until(lambda f=em["FRAMES"]: em["FRAMES"] > f or em["ENDED"], chunk=5_000)
        em.hold()
        return {0: "out of time", 1: "died", 2: "through"}[em["ENDED"]]


def bot(level, file=None):
    b = Bot(level, file)
    em = b.em
    how = b.play(240)
    secs, hp, kills, all_ = em["TICKN"] / 100, em["HP"], em["KILLS"], em["LVIR"]
    r = [(how == "through", f"level {level}: the bot {how} after {secs:.0f} s, health {hp}, {kills} of {all_} viruses, at "
                            f"{em['PX'] / ONE:.1f} {em['PY'] / ONE:.1f}, bases {em['BASES']:04b}"),
         (em["BASES"] == 15 and kills > 0, "with all four bases, and some viruses shot")]
    if how != "through": return r
    end = "WINSC" if level == 3 else "CLEARED"
    r.append((em.until(lambda: em["SCDRAW"] == GAME[end]), "its last screen comes: " + end.lower()))
    em.go(60 * TICK)
    em.inp.buf = b"x"
    nxt = level % 3 + 1
    r.append((em.until(lambda: em["LEVEL"] == nxt and em["TICKN"] < 100 and em["BASES"] == 0), f"a key, and level {nxt} starts"))
    return r


def t_gene1(): return bot(1, "human-insulin.fa")
def t_gene2(): return bot(2, "human-insulin.fa")
def t_gene3(): return bot(3, "zebrafish-insulin.fa")


def t_level1(): return bot(1)
def t_level2(): return bot(2)
def t_level3(): return bot(3)


# ---------------------------------------------------------------------
# the rest
# ---------------------------------------------------------------------
def t_serial():
    """over COM1 there are no releases: a press is a short step"""
    em = start(1)
    r = []
    x = em["PX"]
    em.inp.buf = b"w"
    em.until(lambda: em["PX"] > x); em.go(40 * TICK)
    d = (em["PX"] - x) / ONE
    r.append((0.2 < d < 0.6 and em["WF"] == 0, f"one w over serial walks a short way and stops ({d:.2f} cells)"))
    em.inp.buf = b"\x1b[C"
    em.until(lambda: em["ANG"] > 0); em.go(40 * TICK)
    r.append((20 <= em["ANG"] <= 60, f"a right arrow turns a little ({em['ANG'] * 360 / 1024:.0f} degrees)"))
    em.inp.buf = b" "
    r.append((em.until(lambda: em["AMMO"] == 29, 20_000_000), "space shoots"))
    em.inp.buf = b"p"
    r.append((em.until(lambda: em["SCDRAW"] == GAME["PAUSESC"], 20_000_000), "p pauses"))
    t = em["TICKN"]; em.go(80 * TICK)
    r.append((em["TICKN"] == t, "and the world stands still"))
    em.inp.buf = b"x"
    r.append((em.until(lambda: em["TICKN"] > t + 5, 20_000_000) and em["TICKN"] < t + 40, "a key goes on, without a jump"))
    # a virus next to you, and little health left
    v = next(t for t in em.things() if t[0] == 3 or t[0] == 1)
    em.wr(v[6] + 8, 8, em["PX"] + ONE // 2); em.wr(v[6] + 16, 8, em["PY"])
    em["HP"] = 3
    r.append((em.until(lambda: em["SCDRAW"] == GAME["DEADSC"]), "a virus that touches you can finish you"))
    em.go(60 * TICK)
    em.inp.buf = b"x"
    r.append((em.until(lambda: em["HP"] == 100 and em["LEVEL"] == 1 and em["AMMO"] == 30), "a key, and the level starts again"))
    frame(em)
    em.inp.buf = b"q"
    r.append((em.until(lambda: "frames in" in em.said()) and em.until(lambda: em.said().rstrip().endswith("catg>")),
              "q quits, back in the shell"))
    return r


def t_text():
    raw, text = E.boot(E.disk_of(HELIX), [(0, b"helix\n")])
    return [("helix draws pixels, and this screen is text only" in E.typed(text, "helix"), "with no pixels it says so and ends")]


def t_keys():
    em = READY
    em.inp.buf = b"keyprog\n"
    last = lambda: [ln for ln in em.said().split("\n") if ln.startswith("keys ")][-1:]
    r = [(em.until(lambda: last() == ["keys 1"]), "KEYDOWN 0: in the shell the keyboard is the program's")]
    em.key(W_)
    r.append((em.until(lambda: last() == ["keys 3"], 5_000_000), "W down"))
    em.go(2_000_000)
    r.append((last() == ["keys 3"], "and it stays down"))
    em.key(UP)
    r.append((em.until(lambda: last() == ["keys 7"], 5_000_000), "the up arrow (E0) as well"))
    em.key(W_, False)
    r.append((em.until(lambda: last() == ["keys 5"], 5_000_000), "W up: only the arrow is left"))
    em.key(0x48)                                         # 8 on the keypad: the same code without E0
    em.key(UP, False)
    r.append((em.until(lambda: last() == ["keys 1"], 5_000_000), "the keypad's 8 is not the arrow"))
    em.inp.buf = b"q"
    r.append((em.until(lambda: "keyprog ends" in em.said()), "it ends"))
    return r


def t_desktop():
    """two windows: only the one in front sees the keys"""
    C.EMU_MEM = 512 << 20                                # room for tasks
    em = boot((640, 480))
    def poke(name, v): em.wr(em.labels[name], 8, v)
    def click(x, y):
        poke("__T_MX", x); poke("__T_MY", y); poke("__T_MOLD", 1); em.go(1_500_000)
        poke("__T_MOLD", 0); em.go(1_500_000)
    def after(mark, what, steps=400_000_000): return em.until(lambda: what in em.said()[mark:], steps, 500_000)
    em.inp.buf = b"gui\n"
    r = [(after(0, " items\n"), "the desktop")]
    names = ["helix", "keyprog"]
    mark = len(em.said())
    em.inp.buf = b"\x1b[C"
    after(mark, "gui: sel 1"); em.inp.buf = b"\n"
    r.append((after(mark, "gui: open keyprog") and after(mark, "keys 1"), "keyprog in a window, with the keyboard"))
    mark = len(em.said())
    em.key(W_)
    r.append((after(mark, "keys 3", 60_000_000), "it sees W held"))
    mark = len(em.said())
    click(630, 60)                                       # the desktop, beside the window
    r.append((after(mark, "keys 0", 60_000_000), "a click on the desktop: no keyboard, and W is not down for it"))
    em.key(W_, False)
    mark = len(em.said())
    click(320, 240)
    r.append((after(mark, "keys 1", 60_000_000), "a click on the window: it has the keyboard back"))
    return r


TESTS = {n[2:]: f for n, f in list(globals().items()) if n.startswith("t_")}


def one(name):
    t0 = time.time()
    try: res = TESTS[name]()
    except SystemExit as e: res = [(False, str(e))]
    return time.time() - t0, res


GAME = program(HELIX)
if __name__ == "__main__":
    ok, t0 = True, time.time()
    names = sys.argv[1:] or list(TESTS)
    READY = boot((80, 64)) if set(names) - {"maps", "text", "desktop"} else None
    print(f"booted ({time.time() - t0:.0f}s)", flush=True)
    for name, (took, res) in E.side_by_side(one, names):
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            print(("  ok    " if good else "  FAIL  ") + what, flush=True)
            ok = ok and bool(good)
    print(("all passed" if ok else "FAILED") + f" ({time.time() - t0:.0f}s)")
    sys.exit(0 if ok else 1)
