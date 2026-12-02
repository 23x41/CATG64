#!/usr/bin/env python3
"""Runs tests/fstest.aa on an emulated disk, then reads the disk with the
Python CATG64FS reader and checks what the kernel's file system wrote."""
import io, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C

img = C.FS2(size_mb=8).to_bytes()
prog = C.assemble(open(os.path.join(ROOT, "tests", "fstest.aa")).read(), "tests/fstest.aa")
out = io.BytesIO()
emu = C.Emulator(prog.items, out=out, inp=io.BytesIO(), disk=img)
why = emu.run(400_000_000)
text = out.getvalue().decode("latin-1")
print(text, f"[{why}]")
fs = C.FS2(bytes(emu.ata.d))
ok = True
def check(cond, msg):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + msg); ok = ok and cond
expect = ["mount: 1", "create /t1: 0 rid 0", "write 10000: 10000", "read back: 10000 same 1",
          "write at 20000 (gap): 4  size 20004", "gap reads zeros: 1", "truncate 5000: 0  size 5000",
          "mkdir /d1: 0 1", "find /d1/f77: 1", "symlink /lnk -> d1/f77: 6", "follow /lnk: 1  no follow: 1",
          "path /d1/../d1/./f05 = 0 /d1/f05", "remove /d1/f03: gone 1", "missing parent: 2", "not a folder: 20",
          "chdir /d1: 0 cwd /d1  f09 1", "empty /d1: 0", "sync: 1", "depth: 0"]
for line in expect: check(line in text, line)
check(why == "halted", "program ran to the end")
t1 = fs.read("/t1")
check(t1 == bytes((i * 7) & 255 for i in range(5000)), "/t1 holds the first 5000 bytes")
names = sorted(e[1] for e in fs.entries(fs.lookup("/d1")[5]))
check(len(names) == 99 and "f03" not in names and "f99" in names, f"/d1 has 99 files ({len(names)})")
check(all(fs.read(f"/d1/{n}") == f"/d1/{n}".encode() for n in names), "every /d1 file holds its own path")
check(len(fs.chain(fs.lookup("/d1")[5])) == 2, "/d1 grew to 2 clusters")
lnk = fs.lookup("/lnk")
check(lnk[2] == C.FS_LINK and fs.read("/lnk") == b"d1/f77", "/lnk is a symlink to d1/f77")
used = sum(1 for v in fs.fat[3:] if v)
want = len(fs.chain(fs.lookup("/t1")[5])) + 2 + 99 + 1
check(used == want, f"no lost clusters: {used} used, {want} expected")

# grow the disk the kernel wrote (what `vbox --disk-size` does): the same files
# on a bigger disk, and the kernel mounts it, follows the link and writes more
print("grow to 64 MB")
big = C.FS2(C.resize_disk(fs, 64))
def meta(f, cl=None):                                   # every entry without its disk position
    cl = f.root if cl is None else cl
    out = []
    for o, name, t, kind, mode, first, size, mtime in sorted(f.entries(cl), key=lambda e: e[1]):
        out.append((name, t, kind, mode, size, mtime, meta(f, first) if t == C.FS_DIR else f.file_data((o, name, t, kind, mode, first, size, mtime))))
    return out
check(big.size_mb() == 64 and big.clusters > 4 * fs.clusters, f"64 MB, {big.clusters} clusters")
check(meta(big) == meta(fs), "same files, folders, link, modes, times and bytes")
check(big.used_clusters() == fs.used_clusters(), "same clusters used")
try: C.FS2(size_mb=C.DISK_MAX_MB + 1); check(False, "a disk over 4096 MB is refused")
except C.CATGError: check(True, "a disk over 4096 MB is refused")
try: C.resize_disk(C.FS2(C.make_disk([os.path.join(ROOT, "examples", "dna")])[0]), 1); check(False, "too small refused")
except C.CATGError as e: check("fit" in str(e), f"too small is refused ({e})")
grow = C.assemble('"mount: " DISKINIT PUTN CR\n'
                  '"total MB: " __FS_TOTAL C K 20 > PUTN CR\n'
                  '"link target size: " &"/lnk" __FS_FIND C D BOOL PUTN " " __FS_GETE C __FS_E K 48 A F PUTN CR\n'
                  '"new: " &"/new" K 1 __FS_RESOLVE C PUTN " " K 1 K 0 K 420 __FS_MKNOD C\n'
                  '  K 0 &"grown" K 5 __FS_WRITE C PUTN CR\n'
                  '"sync: " __FS_SYNC C PUTN CR H\n', "<grow>")
out = io.BytesIO()
emu = C.Emulator(grow.items, out=out, inp=io.BytesIO(), disk=bytes(big.pack()))
why = emu.run(400_000_000)
text = out.getvalue().decode("latin-1")
print(text, f"[{why}]")
for line in ["mount: 1", "total MB: 63", "link target size: 1 7", "new: 0 5", "sync: 1"]: check(line in text, line)
after = C.FS2(bytes(emu.ata.d))
check(after.read("/new") == b"grown" and after.read("/t1") == t1, "the kernel's new file is there, and /t1 too")
img = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"fstest-{os.getpid()}.img")
C.write_image(img, big.pack())
try:
    check(os.path.getsize(img) == 64 << 20 and os.stat(img).st_blocks * 512 < 8 << 20 and
          open(img, "rb").read() == bytes(big.pack()), "written sparse: 64 MB, under 8 MB on the host, same bytes")
finally: os.remove(img)
sys.exit(0 if ok else 1)
