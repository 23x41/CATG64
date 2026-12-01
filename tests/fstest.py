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
sys.exit(0 if ok else 1)
