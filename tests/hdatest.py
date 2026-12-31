#!/usr/bin/env python3
"""Tests the HD Audio driver (lib/hda.aa) in QEMU: the OS plays notes, QEMU writes what came
out of the card to a file, and the pitch, the length and the silence after it are measured.

    python3 tests/hdatest.py

Two controllers and three codecs, whose widgets are wired differently; and an AC'97 beside
an HD Audio card, which is used then.  Needs QEMU; without it the test is skipped.
"""
import os, struct, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qemu as Q  # noqa: E402

CARDS = {
    "ich6 hda-output": (["-device", "intel-hda", "-device", "hda-output,audiodev=a"], "HD Audio"),
    "ich9 hda-duplex": (["-device", "ich9-intel-hda", "-device", "hda-duplex,audiodev=a"], "HD Audio"),
    "ich6 hda-micro": (["-device", "intel-hda", "-device", "hda-micro,audiodev=a"], "HD Audio"),
    "no codec, then one that plays": (["-device", "intel-hda,id=x", "-device", "ich9-intel-hda,id=y", "-device", "hda-output,audiodev=a,bus=y.0"], "HD Audio"),
    "behind a bridge": (["-device", "pci-bridge,id=b,chassis_nr=1", "-device", "intel-hda,bus=b,addr=3", "-device", "hda-output,audiodev=a"], "HD Audio"),
    "an AC'97 beside it": (["-device", "AC97,audiodev=a", "-device", "intel-hda"], "AC'97"),
}


def pieces(samples, gap=480):
    """the sounds in it: [(first, last)], apart when there are 10 ms of silence"""
    out = []
    for i, v in enumerate(samples):
        if abs(v) < 40: continue
        if out and i - out[-1][1] <= gap: out[-1][1] = i
        else: out.append([i, i])
    return out


def pitch(s):
    """cycles a second, from the upward crossings of zero"""
    up = [i - s[i] / (s[i] - s[i - 1]) for i in range(1, len(s)) if s[i - 1] < 0 <= s[i]]
    return (len(up) - 1) * 48000 / (up[-1] - up[0]) if len(up) > 2 else 0


def one(name, img):
    options, kind = CARDS[name]; res = []
    with Q.OS(img, ["-audiodev", "wav,id=a,path=DIR/a.wav,out.frequency=48000", *options]) as o:
        if not o.wait("catg> ", 40): return [(False, "it did not boot: " + o.text[-300:])]
        res.append((f"sound: {kind}, 48 kHz" in o.text, f"found: {kind}"))
        o.run("beep 1000 400"); o.listen(1.2); o.run("beep 440 300"); o.listen(1.2)
        o.quit()
        data = open(o.path("a.wav"), "rb").read()[44:]
    both = struct.unpack(f"<{len(data) // 4 * 2}h", data[:len(data) // 4 * 4]); left, right = both[::2], both[1::2]
    p = pieces(left)
    res.append((len(p) == 2, f"two notes and nothing else ({len(p)} sounds in {len(left) / 48000:.2f} s)"))
    for (a, b), hz, ms in zip(p, (1000, 440), (400, 300)):
        f, long = pitch(left[a:b]), (b - a) / 48
        res.append((abs(f - hz) < hz / 100, f"{hz} Hz: {f:.1f}")); res.append((ms * .7 < long < ms + 40, f"{ms} ms: {long:.0f}"))
    res.append((max(left, default=0) > 1000 and left == right, f"the same on both sides, as loud as {max(left, default=0)}"))
    return res


def main():
    why = Q.missing()
    if why: print("skipped: " + why); return
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        img = Q.image(os.path.join(tmp, "os.img")); names = sys.argv[1:] or list(CARDS)
        with ThreadPoolExecutor(3) as pool:
            for name, res in zip(names, pool.map(lambda n: one(n, img), names)):
                print(name)
                for good, what in res: ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
    print("all passed" if ok else "FAILED"); sys.exit(not ok)


if __name__ == "__main__": main()
