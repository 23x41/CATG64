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
    watch, calls = {}, ()
    def op_CALL(self, _):
        w = self.watch.get(self.rd(self.rbx, 8))
        if w: self.calls.append((w[0], *(C.s64(self.rd(self.rbx + 8 * k, 8)) for k in range(w[1], 0, -1))))
        super().op_CALL(_)


WATCH = {"__SND_SOUND": ("SOUND", 4), "__SND_BEND": ("BEND", 2), "__MUS_PLAY": ("SONG", 3), "__MUS_OFF": ("SONGOFF", 0)}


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
    em.watch, em.calls = {em.lab[n]: w for n, w in WATCH.items()}, []
    em.until(lambda: "catg> " in em.said())
    return em


_labels = {}
class Run:
    def __init__(self, em, program, line):
        if program not in _labels: _labels[program] = labels(program)[0]
        self.em, self.at = em, _labels[program]
        self.prompts = em.said().count("catg> "); em.calls = []
        em.type(line.encode() + b"\n"); em.until(lambda: not em.inp.buf, chunk=5000)

    def var(self, n, i=0): return C.s64(self.em.rd(self.at[n] + 8 * i, 8))
    def set(self, n, v, i=0): self.em.wr(self.at[n] + 8 * i, 8, v)
    def bytes(self, a, n): a = self.at.get(a, a); return bytes(self.em.mem[a:a + n])
    def wait(self, f, steps=400_000_000, chunk=5000): self.em.until(f, steps, chunk)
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
    def said(self): return self.em.said().split("catg> ", self.prompts)[-1]
    def picture(self):
        w, h, b = self.em.framebuffer(); f = memoryview(bytes(b)).cast("I")
        return [[f[y * w + x] & 0xFFFFFF for x in range(w)] for y in range(h)]
    def file(self, path): return C.FS2(bytes(self.em.ata.d)).read(path)
    def png(self, path):
        from PIL import Image
        p = self.picture(); im = Image.new("RGB", (len(p[0]), len(p)))
        im.putdata([(c >> 16, c >> 8 & 255, c & 255) for r in p for c in r]); im.save(path)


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
