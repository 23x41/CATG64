#!/usr/bin/env python3
"""Tests the USB driver (lib/usb.aa) in QEMU, in a PC that has no PS/2 keyboard and mouse at
all: what is typed and moved can only have come over USB.

    python3 tests/usbtest.py [keys mouse hubs plug ring high old]

Needs QEMU; without it the test is skipped.
"""
import os, re, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qemu as Q  # noqa: E402
import CATG64 as C  # noqa: E402

NOPS2 = "pc,i8042=off"
XHCI = ["-device", "qemu-xhci,id=x"]
KBD, MOUSE = ["-device", "usb-kbd,bus=x.0,id=k"], ["-device", "usb-mouse,bus=x.0,id=m"]


def dev(kind, port, id): return ["-device", f"{kind},bus=x.0,port={port},id={id}"]


def disk(): return C.make_disk([os.path.join(Q.ROOT, "tests/usbwork.aa")], dna=False)[0]


def start(o, n):
    """to the prompt, and n keyboards and mice found (none: it says nothing)"""
    good = o.wait("catg> ", 40); return good and (f"USB: keyboards and mice: {n}" in o.text if n else "USB" not in o.text), f"it starts, {n} keyboards and mice"


def press(o, keys, gap=.12):
    for k in keys.split(): o.order("sendkey " + k + " 40"); o.listen((gap + .1 * k.count("-")) * (1 if Q.KVM else 3))


def watch(o): o.type("usbwork"); return o.wait("watching")
def ends(o): o.ser.sendall(b"q"); return o.wait("done")
def said(o, since, what): return [tuple(map(int, m.groups())) for m in re.finditer(what, o.text[since:])]


def t_keys(img):
    with Q.OS(img, options=XHCI + KBD, disk=disk(), machine=NOPS2) as o:
        r = [start(o, 1)]
        press(o, "a shift-b 1 shift-1 minus shift-minus dot slash shift-slash semicolon apostrophe bracket_left comma equal spc z ret"); r.append((o.wait("unknown command: aB1!-_./?;'[,="), "letters, digits and signs, with and without Shift: " + o.text[-60:].strip().split("\n")[0]))
        press(o, "caps_lock x caps_lock y backspace z ret"); r.append((o.wait("unknown command: Xz"), "caps lock, backspace"))
        watch(o); n = len(o.text)
        o.order("sendkey a 1500"); o.listen(2.2); keys = said(o, n, r"key (97) ;"); r.append((10 <= len(keys) <= 32, f"a key held down for 1.5 s comes {len(keys)} times"))
        r.append((said(o, n, r"down (\d+) ;") == [(1,), (0,)], "KEYDOWN: down once, up once"))
        n = len(o.text); o.order("sendkey shift-up 300"); o.listen(1.8); d = said(o, n, r"down (\d+) ;")   # (QEMU waits so long between all four)
        r.append(((6,) in d and d[-1] == (0,), "two keys at once, both let go")); n = len(o.text); press(o, "f1 ctrl-c f11 delete end", .25); o.listen(.3)
        got = [k[0] for k in said(o, n, r"key (\d+) ;")]; r.append((got == [1011, 3, 1021, 1009, 1006], f"F1, Ctrl+C, F11, Delete, End: {got}"))
        press(o, "q"); r.append((o.wait("done"), "q ends it")); return r


def mouse(o, r):
    watch(o); o.listen(.3); n = len(o.text)
    o.order("mouse_move 40 20"); o.listen(.4); o.order("mouse_move -15 5"); o.listen(.4); a = said(o, n, r"mouse (\d+) (\d+) (\d+) ;")
    r.append((len(a) >= 2 and (a[-1][0] - a[0][0], a[-1][1] - a[0][1]) == (-15, 5), f"it moves as far and the way it should: {a}"))
    n = len(o.text)
    for b in (1, 0, 2, 0): o.order(f"mouse_button {b}"); o.listen(.25)
    b = [x[2] for x in said(o, n, r"mouse (\d+) (\d+) (\d+) ;")]; r.append((len(b) == 4 and b[1] == b[3] == 0 and b[0] == 1 and b[2] in (2, 4), f"its buttons: {b}"))


def t_mouse(img):
    with Q.OS(img, options=XHCI + MOUSE, disk=disk(), machine=NOPS2) as o:
        r = [start(o, 1)]; mouse(o, r); r.append((ends(o), "it ends")); return r


def t_hubs(img):
    """keyboard and mouse behind two hubs, one behind the other"""
    with Q.OS(img, options=XHCI + dev("usb-hub", "1", "h") + dev("usb-hub", "1.2", "i") + dev("usb-mouse", "1.1", "m") + dev("usb-kbd", "1.2.3", "k"), disk=disk(), machine=NOPS2) as o:
        r = [start(o, 2)]; press(o, "h i ret"); r.append((o.wait("unknown command: hi"), "typed behind two hubs")); mouse(o, r); r.append((ends(o), "it ends")); return r


def t_plug(img):
    """nothing there at first; plugged in, pulled out with a key held down, plugged in again, a hundred reports each time"""
    with Q.OS(img, options=XHCI, disk=disk(), machine=NOPS2) as o:
        r = [start(o, 0)]
        for i in range(4):
            o.order(f"device_add usb-kbd,bus=x.0,id=k{i}"); o.listen(1.5); press(o, "o k ret"); r.append((o.wait("unknown command: ok"), "plugged in: it types"))
            watch(o); o.order("sendkey a 5000"); o.listen(.8); n = len(o.text); o.order(f"device_del k{i}"); o.listen(1.2)
            m = len(o.text); o.listen(.8); r.append(((0,) in said(o, n, r"down (\d+) ;") and "key" not in o.text[m:], "pulled out: the key is up and stops coming")); ends(o)
        o.order("device_add usb-kbd,bus=x.0,id=k"); o.order("device_add usb-mouse,bus=x.0,id=m"); o.listen(2); press(o, "o k ret"); r.append((o.wait("unknown command: ok"), "both at once")); mouse(o, r); ends(o)
        return r


def t_ring(img):
    """more reports than a ring has entries (64) and the event ring (256)"""
    with Q.OS(img, options=XHCI + KBD, disk=disk(), machine=NOPS2) as o:
        r = [start(o, 1)]; watch(o); n = len(o.text); want = "abcdefghij" * 20
        for c in want: o.order(f"sendkey {c} 15"); o.listen(.045 if Q.KVM else .3)
        o.listen(.5); got = "".join(chr(k[0]) for k in said(o, n, r"key (\d+) ;")); r.append((got == want, f"{len(got)} of {len(want)} keys, in their order")); r.append((ends(o), "it ends")); return r


def t_high(img):
    """the controller's registers above 4 GB, on a newer kind of PC; the older NEC controller"""
    r = []
    with Q.OS(img, options=["-object", "memory-backend-ram,id=b,size=2G,reserve=off", "-device", "ivshmem-plain,memdev=b"] + XHCI + KBD, disk=disk(), machine="q35,i8042=off",
              drives=["-drive", "format=raw,file=IMG,if=ide,snapshot=on", "-drive", "format=raw,file=DISK,if=ide"]) as o:
        r.append(start(o, 1)); at = re.findall(r"BAR0: 64 bit memory at (0x\w+)", o.order("info pci").split("USB controller")[-1]); press(o, "o k ret")
        r.append((o.wait("unknown command: ok"), f"it types, registers at {at[0] if at else '?'}"))
    with Q.OS(img, options=["-device", "nec-usb-xhci,id=x"] + KBD, disk=disk(), machine=NOPS2) as o:
        r.append(start(o, 1)); press(o, "o k ret"); r.append((o.wait("unknown command: ok"), "NEC's controller")); return r


def t_old(img):
    """both kinds of keyboard; no USB at all; little memory"""
    r = []
    for what, opt, mem, n in (("a PS/2 keyboard beside it", XHCI + KBD, 512, 1), ("no USB", [], 512, 0), ("256 MB: too little for USB, the old keyboard goes on", XHCI + ["-device", "usb-mouse,bus=x.0"], 256, 0)):
        with Q.OS(img, options=opt, disk=disk(), mem=mem) as o:
            r.append(start(o, n)); press(o, "o k ret"); r.append((o.wait("unknown command: ok"), what))
    return r


TESTS = {"keys": t_keys, "mouse": t_mouse, "hubs": t_hubs, "plug": t_plug, "ring": t_ring, "high": t_high, "old": t_old}


def main():
    why = Q.missing()
    if why: print("skipped: " + why); return
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        img = Q.image(os.path.join(tmp, "os.img")); names = sys.argv[1:] or list(TESTS)
        with ThreadPoolExecutor(4) as pool:
            for name, res in zip(names, pool.map(lambda n: TESTS[n](img), names)):
                print(name)
                for good, what in res: ok = ok and bool(good); print(("  ok    " if good else "  FAIL  ") + what)
    print("all passed" if ok else "FAILED"); sys.exit(not ok)


if __name__ == "__main__": main()
