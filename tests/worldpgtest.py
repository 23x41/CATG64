#!/usr/bin/env python3
"""world, played in the browser playground (playground/pg.py's world session).

The page boots the whole OS the way tests/rig.py does -- the kernel from
examples/kernel.aa, a CATG64FS disk with the world program on it and the
genomes the page was given -- types the command at its shell, and then runs
it a slice at a time, painting every frame on a canvas.  This test does all
of that without a browser, and checks what the page would show: the boot
reaching the shell, the island being built out of the genomes, a frame of
the island drawn in the colours of ground and sky, and a key walking the
hero about.

It is slow on purpose: the island is a real island.  About five minutes.

    python3 tests/worldpgtest.py
"""
import json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pg, CATG64 as C  # noqa: E402

fails = 0
PICK = ("human-beta-globin", "human-insulin", "cat-agouti")


def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""), flush=True)
    if not ok: fails += 1


def v(r):
    assert r["ok"], r
    return r["v"]


def step(n=4_000_000):
    return v(json.loads(pg.api("screen_step", n)))


def until(f, steps=600_000_000, slice_=4_000_000):
    """run slices until it is so, or that many steps have gone by"""
    end = pg._screen["emu"].steps + steps
    while pg._screen["emu"].steps < end:
        if f(): return True
        st = step(slice_)
        if not st["running"]: return f()
    return f()


def var(n, i=0):
    return pg._world_var(pg._screen, n, i)


dna = {n: open(os.path.join(C.DNA_DIR, "small", n + ".fa"), encoding="ascii").read() for n in PICK}
t0 = time.time()
st = v(json.loads(pg.api("world_start", dna, "world " + " ".join(PICK), 640, 480, "small")))
check("the machine is ready to boot, with the game and three genomes on its disk",
      st["stage"] == 0 and (st["w"], st["h"]) == (640, 480), st)
check("and the page is told what the stages are",
      st["stages"] == ["booting the OS", "building the island", "playing"], st)

check("the OS boots to its shell, and the command is typed for you",
      until(lambda: pg._screen["stage"] >= 1, 60_000_000),
      (pg._screen["stage"], pg._screen["emu"].steps))
boot = pg._screen["emu"].steps
said = pg.ANSI.sub("", pg._screen["out"].getvalue().decode("latin-1"))
check("the shell says the disk is there", "CATG64FS" in said, said[-200:])

check("the island is built out of them, and the game begins",
      until(lambda: pg._screen["stage"] == 2, 400_000_000),
      (pg._screen["stage"], pg._screen["emu"].steps))
said = pg.ANSI.sub("", pg._screen["out"].getvalue().decode("latin-1"))
check("and the command the shell read was the game with the three genomes",
      "world " + " ".join(PICK) in said, said[-200:])
check("the picture was made small, so that a frame is seconds and not a minute",
      var("G3_MW") == 48 and var("G3_MH") == 36, (var("G3_MW"), var("G3_MH")))
built = pg._screen["emu"].steps

check("and it draws", until(lambda: var("FRAMES") >= 2, 200_000_000), var("FRAMES"))
frame = pg.screen_frame()
check("the frame is the whole canvas, in RGBA", len(frame) == 640 * 480 * 4, len(frame))
colours = {}
for i in range(0, len(frame), 4):
    k = frame[i] << 16 | frame[i + 1] << 8 | frame[i + 2]
    colours[k] = colours.get(k, 0) + 1
green = sum(n for c, n in colours.items() if (c >> 8 & 255) > (c >> 16 & 255) and (c >> 8 & 255) > (c & 255))
check("it is a picture of ground under sky: a good part of it is green",
      green > 20000 and len(colours) > 20, f"{green} green pixels of {640 * 480}, {len(colours)} colours")

# --- a key walks the hero about ---
x0, z0 = var("WALKERS"), var("WALKERS", 1)
v(json.loads(pg.api("screen_key", "w")))
check("W walks you forward", until(lambda: (var("WALKERS"), var("WALKERS", 1)) != (x0, z0), 60_000_000),
      ((x0, z0), (var("WALKERS"), var("WALKERS", 1))))
v(json.loads(pg.api("screen_key", "\t")))
check("Tab opens the info screen", until(lambda: var("RP_OPEN") == 1, 60_000_000), var("RP_OPEN"))
v(json.loads(pg.api("screen_key", "\t")))
check("and Tab closes it again", until(lambda: var("RP_OPEN") == 0, 60_000_000), var("RP_OPEN"))

print(f"\nboot {boot / 1e6:.1f}M steps, the island {(built - boot) / 1e6:.1f}M more, "
      f"{(time.time() - t0) / 60:.1f} minutes in all here")
print("FAILED" if fails else "all passed")
sys.exit(1 if fails else 0)
