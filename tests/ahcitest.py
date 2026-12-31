#!/usr/bin/env python3
"""Tests the SATA driver (lib/ahci.aa) in QEMU: the OS and its disk on an AHCI controller,
files read, written, and read back here out of the disk's image.

    python3 tests/ahcitest.py

Needs QEMU; without it the test is skipped.
"""
import os, random, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qemu as Q  # noqa: E402
import CATG64 as C  # noqa: E402

BIG = random.Random(43).randbytes(3_000_001)                 # an odd length, over a 2 MB page or two
NOTES = b"".join(b"line %d of a file on a SATA disk\n" % i for i in range(300))


def disk():
    fs = C.FS2(C.make_disk([os.path.join(Q.ROOT, "examples/apps/hello.aa"), os.path.join(Q.ROOT, "examples/apps/primes.aa"), os.path.join(Q.ROOT, "tests/diskwork.aa")], dna=False)[0])
    fs.add(fs.root, "big.bin", C.FS_FILE, BIG); fs.add(fs.root, "notes.txt", C.FS_FILE, NOTES); fs.add(fs.root, "odd.bin", C.FS_FILE, BIG[:5001])
    return fs.to_bytes()


def drives(*files, card="ich9-ahci"):
    """each file a SATA disk, the first one the OS's; writes go to the image itself"""
    out = ["-device", f"{card},id=s"]
    for i, f in enumerate(files):
        kind = "ide-cd" if f == "CD" else "ide-hd"; src = "if=none,id=d%d" % i if f == "CD" else f"format=raw,file={f},if=none,id=d{i},snapshot=" + ("on" if f == "IMG" else "off")
        out += ["-drive", src, "-device", f"{kind},drive=d{i},bus=s.{i}" + (",bootindex=0" if i == 0 else "")]
    return out


def t_files(img):
    """the same work as on an IDE disk, and what is on the disk afterwards"""
    r = []
    with Q.OS(img, disk=disk(), drives=drives("IMG", "DISK"), options=()) as o:
        if not o.wait("catg> ", 40): return [(False, "it did not boot: " + o.text[-400:])]
        d = o.run("disk"); r.append(("SATA (AHCI)" in d and "QEMU HARDDISK" in d and "CATG64FS v2" in d, "disk: SATA, QEMU HARDDISK, CATG64FS"))
        r.append(("Hello from a program" in o.run("hello"), "a program off it runs"))
        r.append(("line 299 of a file" in o.run("cat notes.txt"), "a text to its last line"))
        w = o.run("diskwork", 60); r.append((all(x in w for x in ("copy 0", "folder 0", "text 0", "gone 0", "load 1", "save 0")), "copying, a folder, taking away: " + " ".join(w.split()[1:-3])))
        o.quit(); fs = C.FS2(open(o.path("d.img"), "rb").read())
    r.append((fs.read("copy.bin") == BIG, f"{len(BIG)} bytes read and written again, all the same"))
    r.append((fs.read("odd.txt") == BIG[:5001], "a file into memory at an odd address, and out of it"))
    r.append((fs.read("box/n.txt") == NOTES, "a file in a new folder"))
    try: fs.read("notes.txt"); gone = False
    except Exception: gone = True
    r.append((gone, "a file taken away")); return r


def t_others(img):
    """a DVD drive, a disk with somebody else's data, then ours; nothing is written to the other"""
    with tempfile.TemporaryDirectory() as tmp:
        other = os.path.join(tmp, "other.img"); data = random.Random(1).randbytes(8 << 20); open(other, "wb").write(data)
        with Q.OS(img, disk=disk(), drives=drives("IMG", "CD", other, "DISK")) as o:
            if not o.wait("catg> ", 40): return [(False, "it did not boot: " + o.text[-400:])]
            d = o.run("disk"); o.run("diskwork", 60); o.quit()
            fs = C.FS2(open(o.path("d.img"), "rb").read())
        r = [("CATG64FS v2" in d and fs.read("box/n.txt") == NOTES, "our disk is found behind them"), (open(other, "rb").read() == data, "the other disk is as it was")]
        with Q.OS(img, drives=drives("IMG", other)) as o:
            o.wait("catg> ", 40); d = o.run("disk"); o.quit()
        r.append(("no disk for CATG64 found" in d and open(other, "rb").read() == data, "alone, a disk without our file system is not used at all")); return r


def t_window(img):
    """a task's memory is somewhere else than it seems (lib/task.aa): programs load in windows"""
    with Q.OS(img, disk=disk(), drives=drives("IMG", "DISK"), mem=1024) as o:
        if not o.wait("catg> ", 40): return [(False, "it did not boot: " + o.text[-400:])]
        o.type("gui"); o.wait("items"); o.listen(1); r = []
        for name in ("hello", "primes"):
            for _ in range(6):                               # the first tile is chosen to begin with
                if name == "hello" or o.text.rstrip().endswith(" " + name): break
                o.ser.sendall(b"\x1b[C"); o.listen(.3)
            o.ser.sendall(b"\n"); r.append((o.wait("gui: run " + name) and o.wait("gui: done", 10), f"{name} loads and runs in a window"))
            o.listen(.3)
        r.append(("Hello from a program" in o.text, "and says what it should")); return r


TESTS = {"files": t_files, "others": t_others, "window": t_window}


def main():
    why = Q.missing()
    if why: print("skipped: " + why); return
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        img = Q.image(os.path.join(tmp, "os.img")); names = sys.argv[1:] or list(TESTS)
        with ThreadPoolExecutor(3) as pool:
            for name, res in zip(names, pool.map(lambda n: TESTS[n](img), names)):
                print(name)
                for good, what in res: ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
    print("all passed" if ok else "FAILED"); sys.exit(not ok)


if __name__ == "__main__": main()
