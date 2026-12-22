#!/usr/bin/env python3
"""Tests the 3-D library (examples/apps/g3d.inc) and strand, which draws a DNA
file as a double helix with it.

    python3 tests/g3dtest.py              (all of it, side by side)
    python3 tests/g3dtest.py solids asm   (only those)

Scenes are made up here (from fixed seeds), written as a CATG64 program and
drawn by it on the emulator.  The picture is checked pixel by pixel, colour
and depth, against a ray caster in floating point: a ray through the middle
of each pixel, met with every triangle.  The library works the other way
round (it projects corners and fills rows), so the two share no method.
A pixel on an edge may go either way: there, a ray a little to the side must
give what was drawn.
"""
import io, itertools, math, multiprocessing, os, random, shutil, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

APPS = os.path.join(E.ROOT, "examples", "apps")
STRAND = os.path.join(APPS, "strand.aa")
W, H, ONE, NEAR, LENS = 80, 60, 65536, 0.25, 205
FOCAL = W * LENS / 256
SW, SH = 4 * W, 4 * H                                     # the screen
TOP, LOW, AMB = 0x101030, 0x303060, 80


# ---------------------------------------------------------------------
# the machine
# ---------------------------------------------------------------------
class Wire:
    """COM1: bytes given out when the test says so"""
    buf = b""
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


class Machine(C.Emulator):
    def go(self, n):
        why = self.run(self.steps + n)
        if not why.startswith("step limit"): raise SystemExit(f"the kernel stopped: {why}\n{self.said()[-1500:]}")

    def said(self): return E.ANSI.sub("", self.out.getvalue().decode("latin-1").replace("\r", ""))

    def until(self, f, steps=400_000_000, chunk=50_000):
        end = self.steps + steps
        while not f():
            if self.steps >= end: raise SystemExit(f"it never came to that\n{self.said()[-1500:]}")
            self.go(chunk)

    def type(self, s): self.inp.buf += s


def boot(paths, video, dna=False, add=None):
    img, _ = C.make_disk(paths, dna=dna)
    if add:
        fs = C.FS2(img); add(fs); img = fs.to_bytes()
    items, _, _ = C.load_program(E.KERNEL)
    em = Machine(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=img,
                 bundle=C.build_bundle(C.load_program.meta.builtins), video=video)
    em.until(lambda: "catg> " in em.said())
    return em


def labels(path):
    prog = C.assemble(open(path, encoding="utf-8").read(), path, app=True)
    code, addrs = C.codegen(prog.items, C.APP_BASE)
    return {n: addrs[i] for n, i in prog.labels.items()}, code


# ---------------------------------------------------------------------
# a scene: the same things for the program and for the ray caster
# ---------------------------------------------------------------------
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(a): n = math.sqrt(dot(a, a)); return tuple(x / n for x in a)
def dim(c, n): return tuple(x * n for x in c)
def rgb(c): return (c >> 16 & 255, c >> 8 & 255, c & 255)


def basis(yaw, pitch, roll):
    """right, up and ahead of something turned so"""
    y, p, r = (a * math.pi / 512 for a in (yaw, pitch, roll))
    ahead = (math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p))
    right = (math.cos(y), 0, -math.sin(y))
    up = cross(ahead, right)
    return (tuple(math.cos(r) * a - math.sin(r) * b for a, b in zip(right, up)),
            tuple(math.sin(r) * a + math.cos(r) * b for a, b in zip(right, up)), ahead)


class Scene:
    def __init__(self):
        self.src, self.tris, self.balls = ["  G3_BEGIN C", "  K 0 K 0 K 0 G3_FOG C"], [], []       # corners as the camera sees them
        self.fog, self.both = None, False
        self.at((0, 0, 0), (0, 0, 0)); self.world()
        self.light((-2, 3, -2))

    def say(self, name, *args):
        self.src.append("  " + " ".join(f"K {round(a * ONE) if isinstance(a, float) else a}" for a in args) + f" {name} C")

    def at(self, pos, turn):
        self.eye, self.cam = pos, basis(*turn)
        self.say("G3_CAMERA", *map(float, pos), *turn)

    def light(self, d): self.lamp = unit(d); self.say("G3_LIGHT", *d)
    def set_fog(self, near, far, c): self.fog = (near, far, rgb(c)); self.say("G3_FOG", float(near), float(far), c)

    def world(self):
        self.obj, self.pos, self.size = basis(0, 0, 0), (0, 0, 0), 1

    def place(self, pos, turn, size):
        self.obj, self.pos, self.size = basis(*turn), pos, size
        self.say("G3_PLACE", *map(float, pos), *turn, float(size))

    def view(self, p):
        w = [self.pos[k] + self.size * sum(p[j] * self.obj[j][k] for j in range(3)) for k in range(3)]
        d = sub(w, self.eye)
        return tuple(dot(r, d) for r in self.cam)

    def add(self, a, b, c, col, both=None):
        """a triangle, and the colour light and fog give it"""
        n = unit(cross(sub(c, a), sub(b, a)))                            # out of its front
        front = dot(n, a) < 0
        if not front and not (self.both if both is None else both): return
        z = (a[2] + b[2] + c[2]) / 3
        out = rgb(col)
        if not col >> 24:
            lamp = tuple(dot(r, self.lamp) for r in self.cam)
            out = dim(out, (AMB + (256 - AMB) * max(0, dot(n, lamp) * (1 if front else -1))) / 256)
        if self.fog:
            near, far, fc = self.fog
            if z > far: return
            f = min(1, max(0, (z - near) / (far - near)))
            out = tuple(x * (1 - f) + y * f for x, y in zip(out, fc))
        self.tris.append((a, b, c, out))

    def tri(self, a, b, c, col):
        for p in (a, b, c): self.say("G3_POINT", *map(float, p))
        self.src.append(f"  K {col} G3_TRI C")
        self.add(*(self.view(p) for p in (a, b, c)), col)

    def mesh(self, name, pts, faces):
        self.src.append(f"  {name} G3_MESH C")
        v = [self.view(p) for p in pts]
        for a, b, c, col in faces: self.add(v[a], v[b], v[c], col)

    def rod(self, p, q, r, col):
        self.say("G3_ROD", *map(float, p), *map(float, q), float(r), col)
        a, b = self.view(p), self.view(q)
        d = sub(b, a)
        u = unit(cross(d, a)); w = unit(cross(d, u)); r *= self.size
        rim = [tuple(r * (math.sin(t) * x + math.cos(t) * y) for x, y in zip(u, w)) for t in (-math.pi / 2, -math.pi / 6, math.pi / 6, math.pi / 2)]
        def on(e, k): return tuple(x + y for x, y in zip(e, rim[k]))
        for k in range(3):
            self.add(on(a, k), on(a, k + 1), on(b, k + 1), col)
            self.add(on(a, k), on(b, k + 1), on(b, k), col)

    def ball(self, p, r, col):
        self.say("G3_BALL", *map(float, p), float(r), col)
        c = self.view(p)
        if c[2] - r * self.size >= NEAR: self.balls.append((c, r * self.size, col))

    def ray(self, px, py):
        """-> (depth, colour, is it a ball) of the nearest thing at that place of the picture"""
        d = ((px - W / 2) / FOCAL, (H / 2 - py) / FOCAL, 1)
        best = (math.inf, None, False)
        for a, b, c, col in self.tris:
            e, f = sub(b, a), sub(c, a)
            h = cross(d, f); det = dot(e, h)
            if abs(det) < 1e-12: continue
            s = tuple(-x for x in a)
            u = dot(s, h) / det
            if not 0 <= u <= 1: continue
            q = cross(s, e); v = dot(d, q) / det
            if v < 0 or u + v > 1: continue
            t = dot(f, q) / det
            if NEAR <= t < best[0]: best = (t, col, False)
        for c, r, col in self.balls:                                    # round on the picture, and bulging toward you
            x, y = (px - W / 2 - c[0] / c[2] * FOCAL) * c[2] / FOCAL / r, (py - H / 2 + c[1] / c[2] * FOCAL) * c[2] / FOCAL / r
            if x * x + y * y < 1:
                t = 1 / (1 / c[2] * (1 + math.sqrt(1 - x * x - y * y) * r / c[2]))
                if t < best[0]: best = (t, rgb(col), True)
        return best


def background(y):
    n = y * 256 // H
    return tuple((a * (256 - n) + b * n) / 256 for a, b in zip(rgb(TOP), rgb(LOW)))


def judge(sc, pix, depth):
    """-> (pixels wrong, pixels only right a little to the side, pixels with something on them)"""
    wrong, edge, solid = [], 0, 0
    def fits(hit, y, i):
        z, col, ball = hit
        got, zi = rgb(pix[i]), depth[i]
        if col is None: return zi == 0 and all(abs(a - b) <= 2 for a, b in zip(got, background(y)))
        if not zi or abs(2 ** 29 / zi - z) > 0.006 * z + 0.01 * (ball * z): return False
        if ball:                                                        # its hue: no channel brighter than it should be
            return pix[i] == 0xFFFFFF or max(range(3), key=lambda k: got[k]) == max(range(3), key=lambda k: col[k])
        return all(abs(a - b) <= 3 for a, b in zip(got, col))
    for y in range(H):
        for x in range(W):
            i = y * W + x
            solid += depth[i] != 0
            if fits(sc.ray(x + .5, y + .5), y, i): continue
            for r in (.03, .15):
                if any(fits(sc.ray(x + .5 + r * math.cos(a), y + .5 + r * math.sin(a)), y, i) for a in [k * math.pi / 4 for k in range(8)]):
                    edge += 1; break
            else: wrong.append((x, y, hex(pix[i]), sc.ray(x + .5, y + .5)))
    return wrong, edge, solid


# ---------------------------------------------------------------------
# the scenes
# ---------------------------------------------------------------------
CUBE = [(x, y, z) for x in (-1., 1.) for y in (-1., 1.) for z in (-1., 1.)]
def quad(a, b, c, d, col): return [(a, b, c, col), (a, c, d, col)]
CUBEF = (quad(0, 4, 6, 2, 0xFF4060) + quad(5, 1, 3, 7, 0x40FF60) + quad(1, 0, 2, 3, 0x4060FF) +
         quad(4, 5, 7, 6, 0xFFC030) + quad(2, 6, 7, 3, 0xC040FF) + quad(1, 5, 4, 0, 0x30E0E0))


def solids(rnd, n):
    s = Scene()
    s.at(tuple(rnd.uniform(-1, 1) for _ in "xyz"), (rnd.randrange(-60, 60), rnd.randrange(-60, 60), rnd.randrange(1024)))
    s.light((rnd.randint(-9, 9), 5, rnd.randint(-9, 9)))
    if n % 2: s.set_fog(3, 14, 0x203050)
    for _ in range(5):
        s.place((rnd.uniform(-3, 3), rnd.uniform(-2, 2), rnd.uniform(3, 12)), [rnd.randrange(1024) for _ in "ypr"], rnd.uniform(.4, 1.4))
        s.mesh("CUBE", CUBE, CUBEF)
    return s


def near(rnd, n):
    """things all around and through the camera, so that much is cut at the near plane"""
    s = Scene()
    s.both = True; s.src.append("  K 1 G3_BOTH T")
    s.at((.3, .2, -.4), (rnd.randrange(1024), rnd.randrange(-100, 100), rnd.randrange(1024)))
    s.src.append("  G3_WORLD C")
    for k in range(14):
        far = 40 if k < 3 else 2.5                                      # some reach far out of the picture
        a, b, c = [tuple(rnd.uniform(-far, far) for _ in "xyz") for _ in "abc"]
        s.tri(a, b, c, rnd.choice((0xFF4060, 0x40FF60, 0x4060FF, 0xFFC030, 0x1FFFFFF)))
    s.src.append("  K 0 G3_BOTH T")
    return s


def round_ones(rnd, n):
    s = Scene()
    s.at((0, 1, -1), (rnd.randrange(-20, 20), -40, rnd.randrange(-50, 50)))
    s.place((0, -1, 5), (rnd.randrange(1024), 0, 0), 1.5)
    s.mesh("CUBE", CUBE, CUBEF)
    p = [tuple(rnd.uniform(-2, 2) for _ in "xyz") for _ in range(5)]
    for a, b in zip(p, p[1:]): s.rod(a, b, .2, 0x20C0F0)
    s.place((0, 0, 6), (0, 0, 0), 1)
    for _ in range(4): s.ball([rnd.uniform(-2, 2) for _ in "xyz"], rnd.uniform(.3, 1), rnd.choice((0xFF2020, 0x20FF20, 0x2020FF, 0x1FFFFFF)))
    s.ball((0, 0, -7), .5, 0xFF2020)                                    # behind you
    return s


KINDS = {"solids": (solids, 6), "near": (near, 6), "round": (round_ones, 5)}


def program(scenes):
    out = ['  MAIN B', '.include "g3d.inc"', ':MAIN', '  GBEGIN', f'  K 0x900000 K {W} K {H} G3_INIT C']
    for k, s in enumerate(scenes):
        out += s.src + [f"  G3_SHOW C  K {k + 1} DONE T  GETC !"]
    out += ["  GEND R", ".align 8", ":DONE .quad 0", ":CUBE .quad 8 12"]
    out += [".quad " + " ".join(str(round(v * ONE)) for v in p) for p in CUBE]
    out += [".dword " + " ".join(map(str, f)) for f in CUBEF]
    return "\n".join(out) + "\n"


def scenes(kind):
    at, sc = PROGRAMS[kind]
    em = READY
    em.type(kind.encode() + b"\n")
    r = []
    def cells(name): a = em.rd(at[name], 8); return memoryview(bytes(em.mem[a:a + 4 * W * H])).cast("I")
    for n, s in enumerate(sc):
        em.until(lambda: em.rd(at["DONE"], 8) == n + 1)
        pix = cells("G3_VIEW")
        wrong, edge, solid = judge(s, pix, cells("G3_ZB"))
        fb = memoryview(bytes(em.framebuffer()[2])).cast("I")          # each dot is 4 x 4 on the screen
        shown = all(fb[y * SW + x] == pix[y // 4 * W + x // 4] for y in range(SH) for x in range(SW))
        r.append((not wrong and edge < 0.06 * W * H and solid > 100 and shown,
                  f"scene {n + 1}: {solid} of {W * H} pixels covered, {edge} on an edge, {len(wrong)} wrong {wrong[:3] or ''}"
                  + ("" if shown else ", and the screen shows something else")))
        em.type(b"x")
    return r


def ready():
    """a machine at its prompt with everything on its disk; each test is a fork of it"""
    tmp = tempfile.mkdtemp()
    try:
        shutil.copy(os.path.join(APPS, "g3d.inc"), tmp)
        for kind, (make, count) in KINDS.items():
            sc = [make(random.Random(f"{kind}{n}"), n) for n in range(count)]
            path = os.path.join(tmp, kind + ".aa")
            with open(path, "w") as f: f.write(program(sc))
            PROGRAMS[kind] = labels(path)[0], sc
        def add(fs):
            fs.add(fs.root, "none.fa", C.FS_FILE, b">nothing\n")
            d = fs.add(fs.root, "src", C.FS_DIR)                        # for the OS's own assembler
            for n in ("strand.aa", "g3d.inc", "fasta.inc"):
                with open(os.path.join(APPS, n), "rb") as f: fs.add(d, n, C.FS_FILE, f.read())
        return boot([os.path.join(tmp, k + ".aa") for k in KINDS] + [STRAND], (SW, SH), dna=True, add=add)
    finally: shutil.rmtree(tmp)


PROGRAMS = {}


# ---------------------------------------------------------------------
# strand
# ---------------------------------------------------------------------
GENE = "dna/small/human-beta-globin.fa"


COLOURS = dict(zip("TCAG", (0xFF3048, 0x4A8CFF, 0x39E030, 0xFFC030)))
PAIR = dict(zip("ACGT", "TGCA"))


def start_strand(em, at):
    """strand at base 61: a small picture of a short piece, for the emulator is slow"""
    em.type(f"strand {GENE} 61\n".encode())
    em.until(lambda: em.rd(at["G3_NEW"], 8))
    em.wr(at["G3_MW"], 8, W); em.wr(at["G3_MH"], 8, H); em.wr(at["G3_SW"], 8, 0)
    em.wr(at["BEHIND"], 8, 2); em.wr(at["AHEAD"], 8, 4)
    return "".join(ln.strip() for ln in open(os.path.join(E.ROOT, "examples", GENE)) if ln[0] != ">").upper()


def t_strand():
    at, _ = labels(STRAND)
    em = READY
    def var(n): return C.s64(em.rd(at[n], 8))
    r = []
    em.type(b"strand none.fa\n"); em.until(lambda: "no bases in it" in em.said())
    r.append((True, "a file with no bases: it says so"))
    seq = start_strand(em, at)
    em.until(lambda: var("FRAMES") >= 2)
    r.append((var("FA_LEN") == len(seq), f"{len(seq)} bases read"))
    p0 = var("POS")
    em.until(lambda: var("HERE") >= 62)
    em.until(lambda: var("BARAT") == var("HERE"), 60_000_000)
    r.append((p0 >= 60 << 16, "it starts at the base asked for and moves along; so do the letters below"))
    em.type(b" "); em.until(lambda: var("AUTO") == 0)
    f = var("FRAMES"); em.until(lambda: var("FRAMES") > f); p = var("POS")
    em.type(b"\x1b[A"); em.until(lambda: var("POS") != p)
    r.append((var("POS") == p + 65536, "the up arrow over a serial line: one base on"))
    em.type(b"q"); em.until(lambda: "strand: " in em.said())
    r.append((True, "q ends it"))
    return r


def pair(letter):
    """the pair in the middle, at bases that are this letter: the colour of each half of it, where nothing is in front"""
    at, _ = labels(STRAND)
    em = READY
    def var(n): return C.s64(em.rd(at[n], 8))
    seq = start_strand(em, at)
    em.type(b" "); em.until(lambda: var("AUTO") == 0)
    cam, eye = basis(-76, -36, 0), (4, 2, -6)
    seen, r = set(), []
    for n, k in enumerate([k for k in range(75, 135) if seq[k] == letter][:8]):
        turn = 60 - 427 * (n % 2)                                       # one half in front, then the other
        a = turn * math.pi / 512; b = a + 427 * math.pi / 512
        P, Q = (math.cos(a), math.sin(a), 0), (math.cos(b), math.sin(b), 0)
        em.wr(at["POS"], 8, k << 16); em.wr(at["SPIN"], 8, -(k * 2048 // 21) + turn)
        f = var("FRAMES"); em.until(lambda: var("FRAMES") > f)          # a picture that starts now, and stop right after it:
        em.wr(at["G3_NEW"], 8, 1); em.until(lambda: not var("G3_NEW"), chunk=1000)     # the letters below it clear this
        w, h = var("G3_W"), var("G3_H")
        for side, (s, t, base) in enumerate(((P, Q, letter), (Q, P, PAIR[letter]))):
            m = sub(tuple(x + (y - x) * .27 for x, y in zip(s, t)), eye)
            x, y, z = (dot(c, m) for c in cam)
            fo = w * LENS / 256
            i = int(h / 2 - y / z * fo) * w + int(w / 2 + x / z * fo)
            got, zi = rgb(em.rd(var("G3_VIEW") + 4 * i, 4)), em.rd(var("G3_ZB") + 4 * i, 4)
            if not zi or abs(2 ** 29 / zi - z) > .25: continue          # (the bar is .15 thick) something else is in front there
            q = max(got) / max(rgb(COLOURS[base]))
            if any(abs(g - c * q) > 12 for g, c in zip(got, rgb(COLOURS[base]))): r.append((False, f"base {k + 1} side {side}: {base} is {got}"))
            seen.add(side)
        if len(seen) == 2: break
    return r + [(len(seen) == 2, f"{letter} in the file and the {PAIR[letter]} it pairs with, each in its colour ({len(seen)} of 2 seen)")]


def t_text():
    raw, text = E.boot(E.disk_of(STRAND, "examples/dna/small/viroid-pstvd.fa"), [(0, b"strand\nstrand viroid-pstvd.fa\n")])
    return [("usage: strand FILE" in E.typed(text, "strand"), "without a file it says how it is used"),
            ("this screen is text only" in E.typed(text, "strand viroid-pstvd.fa"), "with no pixels it says so and ends")]


def t_asm():
    """the OS's own assembler builds strand, and byte for byte the same"""
    em = READY
    before = em.said().count("catg> ")
    em.type(b"cd src\nasm strand.aa mine\n")
    em.until(lambda: em.said().count("catg> ") >= before + 2, 3_000_000_000, 500_000)
    fs = C.FS2(bytes(em.ata.d))
    mine, theirs = (fs.read(n) for n in ("src/mine", "strand"))
    return [(mine == theirs, f"asm strand.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


TESTS = {**{k: (lambda k=k: scenes(k)) for k in KINDS}, "strand": t_strand, **{f"pair-{c}": (lambda c=c: pair(c)) for c in "ACGT"}, "text": t_text, "asm": t_asm}


def one(name):
    t0 = time.time()
    try: r = TESTS[name]()
    except (SystemExit, Exception) as e: r = [(False, f"{type(e).__name__}: {e}")]
    return time.time() - t0, r


if __name__ == "__main__":
    ok, t0 = True, time.time()
    names = sys.argv[1:] or list(TESTS)
    with multiprocessing.get_context("fork").Pool(1) as pool:            # a machine of its own, while the others' boots
        text = pool.apply_async(one, ["text"]) if "text" in names else None
        names = [n for n in names if n != "text"]
        READY = ready() if names else None
        print(f"booted ({time.time() - t0:.0f}s)", flush=True)
        text = [("text", text.get())] if text else []
    for name, (took, res) in itertools.chain(text, E.side_by_side(one, names) if names else ()):
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            ok = ok and good
            print(("  ok    " if good else "  FAIL  ") + what)
        sys.stdout.flush()
    print("all passed" if ok else "FAILED", f"({time.time() - t0:.0f}s)")
    sys.exit(not ok)
