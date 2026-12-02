#!/usr/bin/env python3
"""Tests getting files back out of a VM's disk, and keeping that disk between runs:
read_disk_image on a real VirtualBox .vdi (tests/data/tiny.vdi.gz, made by
VBoxManage convertfromraw from tests/data/tiny.img.gz), `CATG64.py pull`, and
the keep / --fresh choice in vbox_disk (with a stand-in for VBoxManage).
Needs no VirtualBox.

    python3 tests/pulltest.py
"""
import contextlib, gzip, io, os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what); ok = ok and bool(cond)

def pull(*argv):
    """run `CATG64.py pull ...` -> (exit code, what it printed)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): rc = C.main(["pull", *argv])
    return rc, out.getvalue()

tmp = tempfile.mkdtemp()
data = os.path.join(ROOT, "tests", "data")
raw = gzip.open(os.path.join(data, "tiny.img.gz")).read()
vdi = os.path.join(tmp, "tiny.vdi")
open(vdi, "wb").write(gzip.open(os.path.join(data, "tiny.vdi.gz")).read())

print("reading a VirtualBox .vdi")
check(C.read_disk_image(vdi) == raw, "tiny.vdi reads back byte for byte as the raw image VirtualBox made it from")
check(C.FS2(C.read_disk_image(vdi)).read("work/deep.fa") == b">mine\nATGAAATAG\n", "a file in a folder reads back from it")
plain = os.path.join(tmp, "plain.img"); open(plain, "wb").write(raw)
check(C.read_disk_image(plain) == raw, "a raw image reads as itself")

print("pull")
rc, text = pull(vdi, "-o", os.path.join(tmp, "out1"))
check(rc == 0 and open(os.path.join(tmp, "out1", "note.txt"), "rb").read() == b"saved inside the OS\n"
      and os.path.isfile(os.path.join(tmp, "out1", "work", "deep.fa")), "pulls every file, folders included")
check(int(os.path.getmtime(os.path.join(tmp, "out1", "note.txt"))) == 1764633600, "keeps each file's time")
disk = os.path.join(tmp, "vm.img")                       # a raw image whose VM disk is the .vdi next to it
open(disk, "wb").write(raw); open(disk + ".vdi", "wb").write(open(vdi, "rb").read())
rc, text = pull(disk, "work", "-o", os.path.join(tmp, "out2"))
check(rc == 0 and "reading the VM's disk" in text and os.listdir(os.path.join(tmp, "out2")) == ["work"],
      "given X.img, reads the VM's X.img.vdi; a folder name pulls just that folder")
rc, text = pull(disk, "nothing-here", "-o", os.path.join(tmp, "out3"))
check(rc != 0 and "nothing on the disk matches" in text, "a path that matches nothing is an error")
img, _ = C.make_disk([], dna=True)                       # every disk's /dna: left out unless changed
fs = C.FS2(img); d = fs.lookup("dna/small")[5]
fs.add(d, "mine.fa", C.FS_FILE, b">m\nATG\n")
withdna = os.path.join(tmp, "dna.img"); open(withdna, "wb").write(fs.to_bytes())
rc, text = pull(withdna, "-o", os.path.join(tmp, "out4"))
got = sorted(os.path.relpath(os.path.join(dp, f), os.path.join(tmp, "out4")) for dp, _, fs_ in os.walk(os.path.join(tmp, "out4")) for f in fs_)
check(rc == 0 and got == [os.path.join("dna", "small", "mine.fa")] and "unchanged files in /dna" in text,
      "the genes every disk comes with are left out; a file added to /dna is pulled")

print("vbox keeps the VM's disk")
calls = []
class R: returncode, stdout, stderr = 0, 'storagecontrollername0="IDE"', ""
def vb(*a, check=True):
    calls.append(a[0])
    if a[0] == "convertfromraw": open(a[2], "wb").write(b"vdi from " + open(a[1], "rb").read()[:4])
    return R()
src = os.path.join(tmp, "apps.img"); open(src, "wb").write(raw)
def attach(fresh=False):
    calls.clear(); out = io.StringIO()
    with contextlib.redirect_stdout(out): C.vbox_disk(vb, "VM", src, fresh=fresh)
    return out.getvalue()
attach()
check("convertfromraw" in calls and os.path.exists(src + ".vdi"), "first run: makes apps.img.vdi")
open(src + ".vdi", "ab").write(b" + what the OS saved")
text = attach()
check("convertfromraw" not in calls and open(src + ".vdi", "rb").read().endswith(b"what the OS saved") and "keeping" in text,
      "next run: keeps it, with what the OS saved")
t = time.time() + 5; os.utime(src, (t, t))
text = attach()
check("convertfromraw" not in calls and "--fresh" in text and "pull" in text, "an image newer than the VM's disk: kept, and says how to use the new one")
text = attach(fresh=True)
check("convertfromraw" in calls and not open(src + ".vdi", "rb").read().endswith(b"what the OS saved"), "--fresh: rebuilt from the image")

print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
