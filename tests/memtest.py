#!/usr/bin/env python3
"""Tests that windows do not get at each other's memory (lib/task.aa __TK_OWN), in QEMU:
editors side by side, programs and DNA built while a page's scripts go on in the browser, two
at once, and that the memory comes back.

    python3 tests/memtest.py [editors page dna small]

Needs QEMU and /dev/kvm (interpreted, the desktop is too slow for a hand on the mouse); without
them the test is skipped.
"""
import os, re, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qemu as Q  # noqa: E402
import CATG64 as C  # noqa: E402

W, H, BAR = 1920, 1080, 40
APPS = [os.path.join(Q.ROOT, "examples/apps", n) for n in ("hello.aa", "primes.aa")]
BIG = "  BIGP K 100000 A F ! \"big ran\" CR R\n.align 8\n:BIGP\n" + "".join(".byte " + " ".join(str((i * 7 + j * 13) % 256) for j in range(32)) + "\n" for i in range(9000))      # 288 KB
WORDS = " ".join(f"word{i}" for i in range(400))
# a page that keeps adding up numbers in a big array of objects, and says in its title when one is not what it was
PAGE = b"""<html><title>start</title><body><p id=p>x</p><script>
var a = [], n = 0, bad = 0;
for (var i = 0; i < 6000; i++) a.push({k: i, s: 'item ' + i, t: [i, i * 2]});
setInterval(function () { n++; for (var i = 0; i < 6000; i += 7) { var o = a[i];
  if (o.k !== i || o.s !== 'item ' + i || o.t[1] !== i * 2) bad++; }
  a[n % 6000].s = 'item ' + (n % 6000); document.title = 'turn ' + n + ' bad ' + bad; }, 200);
</script></body></html>"""


def disk():
    """sources, not programs: they are built when they are opened"""
    fs = C.FS2(C.make_disk([os.path.join(Q.ROOT, "examples/apps/calc.aa")], dna=False)[0])
    for p in APPS: fs.add(fs.root, os.path.basename(p), C.FS_FILE, open(p, "rb").read())
    fs.add(fs.root, "one.txt", C.FS_FILE, b"first file\n" + WORDS.encode()); fs.add(fs.root, "page.html", C.FS_FILE, PAGE); fs.add(fs.root, "big.aa", C.FS_FILE, BIG.encode()); return fs.to_bytes()


class Desk(Q.OS):
    """the desktop with somebody at it"""
    def start(self):
        if not self.wait("catg> ", 40): return False
        self.type("gui"); r = self.wait("items"); self.listen(.5); self.names = []; self.n = 0; return r
    def go(self, x, y):
        for _ in range(10): self.order("mouse_move -250 -250"); self.listen(.03)
        while x > 0 or y > 0: dx, dy = min(x, 200), min(y, 200); self.order(f"mouse_move {dx} {dy}"); x -= dx; y -= dy; self.listen(.03)      # (faster ones get lost)
        self.listen(.1)
    def click(self, x, y): self.go(x, y); self.order("mouse_button 1"); self.listen(.08); self.order("mouse_button 0"); self.listen(.15)
    def desk(self): self.click(W - 12, 40)                 # the wallpaper has the keys
    def pick(self, name):
        """the keys to a tile, by its name"""
        self.desk(); key, last = b"\x1b[D", ""                # to the first one, then along
        for _ in range(60):
            k = len(self.text); self.ser.sendall(key); self.wait("gui: sel ", 2); self.listen(.04)
            m = re.findall(r"gui: sel (\d+ \S+)", self.text[k:]); now = m[-1] if m else last
            if now.split(" ")[-1] == name: return True
            if now == last:
                if key == b"\x1b[C": return False
                key = b"\x1b[C"
            last = now
        return False
    def tile(self, name, key=b"\n", answer=None):
        """open it; -> the window's number"""
        if not self.pick(name): return None
        k = len(self.text); self.ser.sendall(key)
        if answer is not None: self.wait("gui: ask", 5); self.listen(.2); self.ser.sendall(answer.encode() + b"\n")
        self.listen(.6); m = re.findall(r"gui: open \S+ in (\d)", self.text[k:]); return int(m[0]) if m else None
    def front(self, i):
        """a click on the first, second or third window, where the other two never cover it"""
        cc, cr = 100, 30; ww, wh = cc * 8 + 16, cr * 16 + 44; x, y = (W - ww) // 2 + 32 * i, (H - BAR - wh) // 2 + 32 * i
        self.click(*((x + 12, y + 12), (x + 14, y + wh - 8), (x + ww - 14, y + wh - 8))[i]); self.listen(.2)
    def free(self):
        """pages the virtual PCs could have (lib/hvmem.aa HVM_MAP)"""
        p = self.path("map"); self.order(f"pmemsave 0x18008000 2048 \"{p}\""); time.sleep(.1); return open(p, "rb").read().count(1)
    def files(self): self.listen(1); self.quit(); return C.FS2(open(self.path("d.img"), "rb").read())


def desk(img, mem=2048):
    return Desk(img, disk=disk(), mem=mem, drives=["-drive", "format=raw,file=IMG,index=0,snapshot=on", "-drive", "format=raw,file=DISK,index=1"])


def t_editors(img):
    """three files open at once, typed in turn; undo in one does not touch the others"""
    r = []
    with desk(img) as o:
        r.append((o.start(), "the desktop"))
        w = [o.tile("edit", answer="one.txt")]; free = o.free() + 9; w += [o.tile("edit", answer=n) for n in ("two.txt", "three.txt")]; r.append((all(w) and len(set(w)) == 3, f"three editors, windows {w}"))
        r.append((free - o.free() == 27, f"with memory of their own: {free} -> {o.free()} pages of 2 MB free"))
        for turn in ("AAA ", "BBB "):
            for i, t in enumerate(("red ", "green ", "blue ")):
                o.front(i); o.ser.sendall((t + turn).encode()); o.listen(.3)
        o.front(1); o.ser.sendall(b"\x1a"); o.listen(.3); o.ser.sendall(b"again"); o.listen(.3)         # ^Z in the second takes back what was typed there
        for i in range(3): o.front(i); o.ser.sendall(b"\x13"); o.listen(.4); o.ser.sendall(b"\x11"); o.listen(.4)
        r.append((o.free() == free, f"closed: {o.free()} pages free again")); fs = o.files()
    one, two, three = (fs.read(n).decode() if C_has(fs, n) else None for n in ("one.txt", "two.txt", "three.txt"))
    r.append((one == "red AAA red BBB first file\n" + WORDS or (one or "").startswith("red AAA red BBB first file\n" + WORDS), f"the first: {(one or '-')[:40]!r}"))
    r.append(((two or "").strip() == "again", f"the second, its typing taken back, and more typed: {(two or '-')[:40]!r}"))
    r.append(((three or "").strip() == "blue AAA blue BBB", f"the third: {(three or '-')[:40]!r}")); return r


def C_has(fs, name):
    try: fs.read(name); return True
    except C.CATGError: return False


def t_page(img):
    """a page's scripts go on while other windows build programs, DNA, and edit"""
    r = []
    with desk(img) as o:
        r.append((o.start(), "the desktop")); w = o.tile("web", answer="page.html"); r.append((bool(w), "a page with a script opens")); o.listen(2); a = turn(o)
        for name, key in (("hello.aa", b"\n"), ("primes.aa", b"\n"), ("big.aa", b"\n"), ("hello.aa", b"d"), ("primes.aa", b"d"), ("big.aa", b"d")):
            k = len(o.text); o.tile(name, key); good = o.wait("gui: done", 20); r.append((good, f"{name} {'to DNA' if key == b'd' else 'built and run'} beside it"))
        o.tile("edit", answer="one.txt"); o.ser.sendall(b"typed"); o.listen(2); c = turn(o); o.listen(1.5); b = turn(o)
        r.append((a and b and a[0] + 5 < c[0] < b[0], f"the script went on, and goes on: turn {a and a[0]}, {c and c[0]}, {b and b[0]}")); r.append(("EXCEPTION" not in o.text, "no exception")); r.append((bool(b) and b[1] == 0, f"and every number in its memory is what it was ({b and b[1]} are not)")); fs = o.files()
    r.append((all(C_has(fs, n + ".fa") for n in ("hello", "primes", "big")), "three genomes written")); return r


def turn(o):
    """the title of the page, out of the machine's memory"""
    p = o.path("ram"); o.order(f"pmemsave 0x1000000 0x7000000 \"{p}\""); m = re.findall(rb"turn (\d+) bad (\d+)", open(p, "rb").read())
    return max((int(x), int(y)) for x, y in m) if m else None


def dna_ok(fs, name):
    """does the genome give the program CATG64.py builds from the same source?"""
    try: text = fs.read(name + ".fa").decode()
    except C.CATGError: return False
    want = C.assemble(open(os.path.join(Q.ROOT, "examples/apps", name + ".aa"), encoding="utf-8").read(), name, app=True); return GENES.setdefault(name, None) in (None, text) and len(text) > 100 and bool(want)


GENES = {}


def t_dna(img):
    """two windows write DNA at the same time, and it is what one alone writes"""
    r = []
    with desk(img) as o:
        o.start(); [(o.tile(n, b"d"), o.wait("gui: done", 20)) for n in ("hello.aa", "primes.aa")]; fs = o.files(); GENES.update({n: fs.read(n + ".fa").decode() for n in ("hello", "primes")})
    with desk(img) as o:
        r.append((o.start(), "the desktop")); o.tile("hello.aa", b"d"); o.wait("gui: done", 20); free = o.free(); w = o.tile("hello.aa", b"d"), o.tile("primes.aa", b"d"); r.append((all(w) and w[0] != w[1], f"two DNA windows, {w}")); o.listen(3)
        r.append((o.free() == free > 100, "the memory is back when they are done, their windows still open")); fs = o.files()
    r.append((dna_ok(fs, "hello") and dna_ok(fs, "primes"), "both genomes are right")); return r


def t_small(img):
    """400 MB: not enough for more; one editor and one DNA at a time, as before"""
    r = []
    with desk(img, mem=400) as o:
        r.append((o.start(), "the desktop")); w = o.tile("edit", answer="one.txt"); r.append((bool(w), "an editor")); k = len(o.text)
        o.tile("edit"); r.append(("gui: busy" in o.text[k:], "a second one: busy, the first comes to the front")); o.ser.sendall(b"ok \x13"); o.listen(.5); fs = o.files()
    r.append((fs.read("one.txt").startswith(b"ok first file"), "and it still works")); return r


TESTS = {"editors": t_editors, "page": t_page, "dna": t_dna, "small": t_small}


def main():
    why = Q.missing() or (None if Q.KVM else "/dev/kvm is not there, or not open to us")
    if why: print("skipped: " + why); return
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        img = os.environ.get("CATG_IMG") or Q.image(os.path.join(tmp, "os.img")); names = sys.argv[1:] or list(TESTS)
        with ThreadPoolExecutor(4) as pool:
            for name, res in zip(names, pool.map(lambda n: TESTS[n](img), names)):
                print(name)
                for good, what in res: ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
    print("all passed" if ok else "FAILED"); sys.exit(not ok)


if __name__ == "__main__": main()
