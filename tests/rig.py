#!/usr/bin/env python3
"""What the tests of the picture programs share: a booted machine to fork, a
program running on it whose variables can be read, and the pictures it draws.

    READY = ready([program], {"a.fa": b">a\\nACGT\\n"})
    p = Run(READY, program, "gel a.fa"); p.wait(lambda: p.var("FRAMES") > 2); p.key("E")

Every test runs in a fork of the booted machine (emu.side_by_side), so one
boot serves them all.
"""
import io, multiprocessing, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402
from g3dtest import APPS, Machine, Wire, labels  # noqa: E402

UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"


class Listener(Machine):
    """notes what SOUND and the other routines in `watch` are asked for: [(name, args...)]"""
    watch, calls, room, seg, blind = {}, (), 0, None, {}
    def op_CALL(self, _):
        a = self.rd(self.rbx, 8)
        if a == self.seg: return self.segment()
        if a in self.blind:
            for _ in range(1 + self.blind[a]): self.pop()
            return
        w = self.watch.get(a)
        if w and self.room and self.timer != self.room and w[1]:   # a sound begins: from now on ticks with room to mix it
            self.timer = self.room; self.next_tick = self.steps + self.room
        if w: self.calls.append((w[0], *(C.s64(self.rd(self.rbx + 8 * k, 8)) for k in range(w[1], 0, -1))))
        super().op_CALL(_)
    def segment(self):
        """__SND_SEG (frames level --), which adds one voice's samples to the mix, without the samples:
        it is nearly all the work of the sound driver, and soundtest.py is about what it makes"""
        self.pop(); level, n, v = self.pop(), self.pop(), self.lab
        self.wr(v["__SM_PH"], 8, self.rd(v["__SM_PH"], 8) + self.rd(v["__SM_ST"], 8) * n & (1 << 64) - 1)
        self.wr(v["__SM_P"], 8, self.rd(v["__SM_P"], 8) + 8 * n); self.wr(v["__SM_LT"], 8, level); self.wr(v["__SM_LV"], 8, level)


WATCH = {"__SND_SOUND": ("SOUND", 4), "__SND_BEND": ("BEND", 2), "__SND_STREAM": ("STREAM", 2), "__MUS_PLAY": ("SONG", 3), "__MUS_OFF": ("SONGOFF", 0)}


def ready(programs, files=None, video=(320, 240), sources=(), card=False, folders=()):
    """boot a disk with these programs (at the root), files {path: bytes} and, in /src, the sources
    named.  card: the sound card is there"""
    fs = C.FS2(C.make_disk([*programs, *folders], dna=False)[0]); made = {}
    for path, data in (files or {}).items():
        d, at = fs.root, ""
        *dirs, name = path.split("/")
        for x in dirs:
            at += "/" + x
            if at not in made: made[at] = fs.add(d, x, C.FS_DIR)
            d = made[at]
        fs.add(d, name, C.FS_FILE, data)
    if sources:
        d = fs.add(fs.root, "src", C.FS_DIR)
        for n in sources:
            with open(os.path.join(APPS, n), "rb") as f: fs.add(d, os.path.basename(n), C.FS_FILE, f.read())
    items, _, _ = C.load_program(E.KERNEL); lab = C.load_program.meta.labels
    kw = dict(sound=True) if card else {}
    em = Listener(items, out=io.BytesIO(), inp=Wire(), timer=5000, disk=fs.to_bytes(),
                  bundle=C.build_bundle(C.load_program.meta.builtins), video=video, **kw)
    em.lab = {n: em.addrs[i] for n, i in lab.items()}
    if card: em.room, em.seg = 100_000, em.lab["__SND_SEG"]; em.ac97.tick = em.room
    em.watch, em.calls = {em.lab[n]: w for n, w in WATCH.items()}, []
    em.until(lambda: "catg> " in em.said())
    return em


_labels = {}
class Run:
    def __init__(self, em, program, line):
        if program not in _labels: _labels[program] = labels(program)[0]
        self.em, self.at = em, _labels[program]
        if "FRAMES" in self.at: em.wr(self.at["FRAMES"], 8, 0)      # (what an earlier program left there)
        self.prompts = em.said().count("catg> "); em.calls = []
        em.type(line.encode() + b"\n"); em.until(lambda: not em.inp.buf, chunk=5000)

    def sane(self):
        """nothing has taken more off the data stack than it put on"""
        n = self.em.underflows
        return (n == 0, "the data stack never ran dry" if not n else
                f"{n} pops from an empty data stack: a routine is out of step with what it says it takes")
    def var(self, n, i=0): return C.s64(self.em.rd(self.at[n] + 8 * i, 8))
    def set(self, n, v, i=0): self.em.wr(self.at[n] + 8 * i, 8, v)
    def bytes(self, a, n): a = self.at.get(a, a); return bytes(self.em.mem[a:a + n])
    def wait(self, f, steps=400_000_000, chunk=5000):
        if self.em.timer > 5000: steps, chunk = steps * 20, chunk * 4
        self.em.until(f, steps, chunk)
    def frames(self, n=1): f = self.var("FRAMES") + n; self.wait(lambda: self.var("FRAMES") >= f)
    def key(self, k, n=2):
        self.em.type(k.encode("latin-1")); self.wait(lambda: not self.em.inp.buf)
        if n: self.frames(n)
    def kernel(self, n, v=None):
        if v is None: return C.s64(self.em.rd(self.em.lab[n], 8))
        self.em.wr(self.em.lab[n], 8, v)
    def click(self, x, y, n=2):
        self.kernel("__T_MX", x); self.kernel("__T_MY", y); self.kernel("__T_MOLD", 1); self.frames(n)
        self.kernel("__T_MOLD", 0); self.frames(n)
    def ended(self): self.wait(lambda: self.em.said().count("catg> ") > self.prompts)
    def blind(self):
        """from now on this machine draws nothing: for tests that look at no picture, which are far quicker so"""
        self.em.blind = {self.em.lab[n]: k for n, k in (("__GFX_RECT", 5), ("__GFX_TEXTS", 6), ("__GFX_TEXT", 5), ("__GFX_BLIT", 5))}; return self
    def said(self): return self.em.said().split("catg> ", self.prompts)[-1]
    def picture(self):
        w, h, b = self.em.framebuffer(); f = memoryview(bytes(b)).cast("I")
        return [[f[y * w + x] & 0xFFFFFF for x in range(w)] for y in range(h)]
    def file(self, path): return C.FS2(bytes(self.em.ata.d)).read(path)
    def png(self, path):
        from PIL import Image
        p = self.picture(); im = Image.new("RGB", (len(p[0]), len(p)))
        im.putdata([(c >> 16, c >> 8 & 255, c & 255) for r in p for c in r]); im.save(path)


class Game(Run):
    """a game that includes play.inc and has FRAMES, TICKN, MODE and a DRAW without arguments"""
    def __init__(self, program, line, blind=True, em=None):
        super().__init__(em or READY, program, line)
        if blind: self.blind().em.blind[self.at["DRAW"]] = 0
        self.frames(2)
    def until(self, f): self.wait(f, chunk=800); self.frames(1)          # (and to the end of that tick)
    def ticks(self, n):
        """n ticks of the game, or until it is over (then its clock stops)"""
        end, mode = self.var("TICKN") + n, self.var("MODE"); self.wait(lambda: self.var("TICKN") >= end or self.var("MODE") != mode, chunk=800)
    def hold(self, *ways):
        """these of play.inc's nine ways are down"""
        for w in range(9): self.set("PL_HOLD", 100000 if w in ways else 0, w)
    def later(self, k="x", n=2, ticks=70): self.kernel("__TICKS", self.kernel("__TICKS") + ticks); self.key(k, n)
    def text(self, name="MSG"): return self.bytes(name, 127).split(b"\0")[0].decode("latin-1")
    def quit(self): self.em.type(b"\x1b"); self.ended()


def builds(em, name):
    """the OS's own assembler builds /src/NAME.aa, and byte for byte the same as CATG64.py disk"""
    r = Run(em, os.path.join(APPS, name + ".aa"), "cd src"); r.ended()
    r = Run(em, os.path.join(APPS, name + ".aa"), f"asm {os.path.basename(name)}.aa mine")
    r.wait(lambda: em.said().count("catg> ") > r.prompts, 6_000_000_000, 500_000)
    try: mine = r.file("src/mine")
    except Exception: return [(False, f"asm {name}.aa: {em.said()[-300:]}")]
    return [(mine == r.file(os.path.basename(name)), f"asm {name}.aa: {len(mine)} bytes, the same as CATG64.py disk makes")]


def _one(job):
    fn, t0 = job, time.time()
    try: r = TESTS[fn]()
    except (SystemExit, Exception) as e: r = [(False, f"{type(e).__name__}: {e}")]
    return time.time() - t0, r


TESTS = {}
def main(tests, boot):
    """run the tests named on the command line (or all) side by side, each in a fork of boot()'s machine"""
    global TESTS
    TESTS, ok, t0 = tests, True, time.time()
    names = sys.argv[1:] or list(tests)
    boot(); print(f"booted ({time.time() - t0:.0f}s)", flush=True)
    for name, (took, res) in E.side_by_side(_one, names):
        print(f"{name} ({took:.0f}s)")
        for good, what in res:
            ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
        sys.stdout.flush()
    print("all passed" if ok else "FAILED", f"({time.time() - t0:.0f}s)")
    sys.exit(not ok)
