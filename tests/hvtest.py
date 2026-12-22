#!/usr/bin/env python3
"""Tests the hypervisor (lib/svm.aa, lib/hv.aa) in QEMU, with real AMD-V.

    python3 tests/hvtest.py             # all of it
    python3 tests/hvtest.py blob        # one part

Needs an AMD processor with nested virtualization, /dev/kvm, QEMU and nasm.
The emulator has no AMD-V, so without them only svm.bin is checked, and the
rest is skipped.
"""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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


PARTS = {"blob": test_blob}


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
