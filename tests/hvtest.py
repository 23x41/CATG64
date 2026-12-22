#!/usr/bin/env python3
"""Tests the hypervisor (lib/svm.aa, lib/hv.aa) in QEMU, with real AMD-V.

    python3 tests/hvtest.py             # all of it
    python3 tests/hvtest.py small       # one part

Needs an AMD processor with nested virtualization, /dev/kvm, QEMU and nasm.
The emulator has no AMD-V, so without them only svm.bin is checked, and the
rest is skipped.
"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HV = os.path.join(ROOT, "tests", "hv")
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    ok = ok and bool(cond)


def nasm(source, out):
    subprocess.run(["nasm", "-f", "bin", source, "-o", out], check=True)


def why_not():
    """what is missing to run the guests, or None"""
    try:
        cpu = open("/proc/cpuinfo").read()
    except OSError:
        return "not Linux"
    if " svm " not in cpu:
        return "the processor has no AMD-V"
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        return "/dev/kvm can't be used"
    try:
        if open("/sys/module/kvm_amd/parameters/nested").read().strip() not in ("1", "Y"):
            return "nested virtualization is off"
    except OSError:
        return "kvm_amd is not loaded"
    if not shutil.which("qemu-system-x86_64"):
        return "QEMU is not installed"
    return None


# ---------------------------------------------------------------------
# svm.bin
# ---------------------------------------------------------------------
def test_blob(tmp):
    print("the machine code of lib/svm.asm")
    nasm(os.path.join(ROOT, "lib", "svm.asm"), os.path.join(tmp, "svm.bin"))
    fresh = open(os.path.join(tmp, "svm.bin"), "rb").read()
    check(fresh == open(os.path.join(ROOT, "lib", "svm.bin"), "rb").read(), "lib/svm.bin is what nasm makes of lib/svm.asm")
    # the blob is data in the genome: a program with it has to survive being DNA
    source = os.path.join(tmp, "round.aa")
    with open(source, "w") as f:
        f.write('__SVM_START C H\n.include "svm.aa"\n')
    tool = [sys.executable, os.path.join(ROOT, "CATG64.py")]
    for args in (["build", source, "-o", os.path.join(tmp, "a.img")],
                 ["compile", source, "-o", os.path.join(tmp, "round.fa")],
                 ["build", os.path.join(tmp, "round.fa"), "-o", os.path.join(tmp, "b.img")]):
        subprocess.run(tool + args, check=True, stdout=subprocess.DEVNULL)
    images = [open(os.path.join(tmp, n), "rb").read() for n in ("a.img", "b.img")]
    check(images[0] == images[1] and fresh in images[1], "it goes through DNA unchanged")


# ---------------------------------------------------------------------
# the three small guests
# ---------------------------------------------------------------------
def run_small(tmp, name):
    """builds tests/hv/small.aa with that guest, and gives back what it printed"""
    d = os.path.join(tmp, name)
    os.mkdir(d)
    nasm(os.path.join(HV, name + ".asm"), os.path.join(d, "guest.bin"))
    shutil.copy(os.path.join(HV, "small.aa"), d)
    image = os.path.join(d, "small.img")
    subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "build", os.path.join(d, "small.aa"), "-o", image],
                   check=True, stdout=subprocess.DEVNULL)
    log = os.path.join(d, "serial.txt")
    pc = subprocess.Popen(["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", "512", "-display", "none",
                           "-drive", f"format=raw,file={image}", "-serial", "file:" + log, "-monitor", "none"])
    try:
        for _ in range(100):
            try:
                pc.wait(0.1)
            except subprocess.TimeoutExpired:
                pass
            text = open(log, errors="replace").read().replace("\r", "") if os.path.exists(log) else ""
            if "stop number" in text and text.endswith("\n") or "broken" in text or "no AMD-V" in text:
                break
    finally:
        pc.kill()
        pc.wait()
    return text


def test_small(tmp):
    print("three small guests")
    with ThreadPoolExecutor() as pool:
        hlt, serial, locked = pool.map(lambda n: run_small(tmp, n), ("hlt", "serial", "locked"))
    check("exit 120, stop number 1, rbx 64\n" in hlt, "hlt: stops at once, and its registers come out")
    check("guest: I have a PC of my own\n" in serial and "exit 120" in serial, "serial: prints through COM1")
    check("guest: now I will break out\n" in locked, "locked: can use its memory to the last byte")
    check("exit 1024, outside its memory: 402718720" in locked and "free" not in locked, "locked: can't reach its host")
    if not ok:
        print(hlt, serial, locked, sep="\n---\n")


PARTS = {"blob": test_blob, "small": test_small}


def main():
    wanted = sys.argv[1:] or list(PARTS)
    missing = why_not()
    with tempfile.TemporaryDirectory() as tmp:
        for part in wanted:
            if part != "blob" and missing:
                print(f"  skipped  {part}: {missing}")
                continue
            PARTS[part](tmp)
    print("all ok" if ok else "FAILED")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
