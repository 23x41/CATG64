#!/usr/bin/env python3
"""Tests the other processor cores (lib/smp.aa) in QEMU, and one core in the emulator.

    python3 tests/smptest.py [NAME...]

tests/smpwork.aa does 24 sums on all cores and again on one, then 200 small jobs, then lets a core
crash.  Machines with 1 to 16 processors, too little memory, and the desktop's
windows, two at once.  tests/g3dwork.aa draws the same 3-D scenes on one core and on more.
Needs QEMU, and /dev/kvm for the windows; what cannot run is skipped.
"""
import os, re, shutil, struct, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import qemu as Q  # noqa: E402
import CATG64 as C  # noqa: E402
from memtest import Desk  # noqa: E402

WORK = os.path.join(Q.ROOT, "tests", "smpwork.aa")


def want():
    """the 24 sums: k * part % 1000003 for k = 1 .. 1000000"""
    s, p = 0, 1000003                               # p is a prime: over k = 1 .. p-1 it is every rest once
    for m in range(1, 24): s += p * (p - 1) // 2 - sum(m * k % p for k in range(1000001, p))
    return s


def judge(text, cores, crash=True):
    r = []; got = re.findall(r"cores (\d+)\nok (\d)  sum (\d+)", text)
    r.append((got == [(str(cores), "1", str(want()))], f"{cores} at work, all sums right" if got else f"no answer: {text[-300:]!r}"))
    one = re.search(r"alone (\d+)  ticks (\d+) and (\d+)", text)
    r.append((bool(one) and int(one[1]) == want(), f"together {one and one[2]} ticks, alone {one and one[3]}"))
    r.append(("jobs 200\n" in text and "wrong" not in text, "200 small jobs, each right"))
    if cores > 1: r.append((f"after a crash 0  cores {cores}\nthen ok 1  sum {want()}\n" in text, "a core crashes: the program is told, and the next time all work again"))
    r.append((text.rstrip().endswith("catg>") or "end\n" in text, "and the shell is back")); return r


def machine(img, n, cores, *more, mem=1024, **kw):
    with Q.OS(img, ["-smp", str(n), *more], disk=C.make_disk([WORK], dna=False)[0], mem=mem, **kw) as o:
        if not o.wait("catg> ", 60): return [(False, "it did not start")]
        o.at = len(o.text); r = judge(o.run("smpwork", 60), cores)
        t = o.run("cpu"); r.append((f"cores:  {cores}\n" in t, "cpu says how many there are"))
        return r


def windows(img):
    """two at once, each a task with its program in another place in memory"""
    if not Q.KVM: return [(True, "skipped: no /dev/kvm")]
    r = []; disk = C.make_disk([WORK], dna=False)[0]
    with Desk(img, ["-smp", "4"], disk=disk, mem=2048, drives=["-drive", "format=raw,file=IMG,index=0,snapshot=on", "-drive", "format=raw,file=DISK,index=1"]) as o:
        r.append((o.start(), "the desktop")); w = [o.tile("smpwork"), o.tile("smpwork")]
        r.append((all(w) and w[0] != w[1], f"it runs in windows {w}")); o.listen(4)
        r.append(("EXCEPTION" not in o.text and o.pick("smpwork"), "the desktop goes on")); o.listen(1); o.quit()
        got = struct.unpack("<5q", C.FS2(open(o.path("d.img"), "rb").read()).read("smp.bin"))
    r.append((got[0] == got[3] == want() and got[1] == 4 and got[2] == 1 and got[4] == 200, f"cores {got[1]}, sums right, {got[4]} small jobs")); return r


def pictures(img):
    """tests/g3dwork.aa: four scenes at once, on all cores, and with a list that is full again and again"""
    def sums(n):
        with tempfile.TemporaryDirectory() as d:         # (an include lies in the program's own folder)
            for f in (("tests", "g3dwork.aa"), ("examples", "apps", "g3d.inc")): shutil.copy(os.path.join(Q.ROOT, *f), d)
            disk = C.make_disk([os.path.join(d, "g3dwork.aa")], dna=False)[0]
        with Q.OS(img, ["-smp", str(n)], disk=disk, mem=1024) as o:
            if not o.wait("catg> ", 60): return 0, []
            t = o.run("g3dwork", 90); c = re.search(r"cores (\d+)", t); return int(c[1]) if c else 0, re.findall(r"scene (\d)  (\S+) (\S+)", t)
    r = []; c1, one = sums(1); r.append((c1 == 1 and one[:4] == one[4:] and [s[0] for s in one[:4]] == list("0123") and len(set(one)) == 4, f"one core: {len(one)} pictures")); one = one[:4]
    for n in (2, 4):
        c, got = sums(n); r.append((c == n and len(one) == 4 and got == one * 3, f"{c} cores: {len(got)} pictures, the same dots and depths"))
    return r


def alone(_):
    """the emulator has one core: the same program, one part after the other"""
    src = open(WORK).read().replace("K 1000000\n", "K 300\n").replace("K 200 L", "K 5 L"); d = tempfile.mkdtemp(); p = os.path.join(d, "smpwork.aa"); open(p, "w").write(src)
    _, text = E.boot(C.make_disk([p], dna=False)[0], [(0, b"smpwork\n")]); os.remove(p); os.rmdir(d)
    s = sum(m * k % 1000003 for m in range(24) for k in range(1, 301))
    return [(f"cores 1\nok 1  sum {s}\n" in text.replace("  still 23", "") and f"alone {s} " in text and "jobs 5\n" in text, "one core, and every part done")]


TESTS = {"1 processor": lambda i: machine(i, 1, 1), "2 processors": lambda i: machine(i, 2, 2), "4 processors": lambda i: machine(i, 4, 4),
         "8 processors": lambda i: machine(i, 8, 8),
         "16: eight work": lambda i: machine(i, 16, 8), "too little memory": lambda i: machine(i, 4, 1, mem=400),
         "windows": windows, "pictures": pictures, "the emulator": alone}


def main():
    names = sys.argv[1:] or list(TESTS); why = Q.missing(); ok = True
    if why: print("skipped, but for the emulator: " + why); names = ["the emulator"]
    with tempfile.TemporaryDirectory() as tmp:
        img = os.environ.get("CATG_IMG") or (None if why else Q.image(os.path.join(tmp, "os.img")))
        with ThreadPoolExecutor(3) as pool:
            for name, res in zip(names, pool.map(lambda n: TESTS[n](img), names)):
                print(name)
                for good, what in res: ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
    print("all passed" if ok else "FAILED"); sys.exit(not ok)


if __name__ == "__main__": main()
