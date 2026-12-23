#!/usr/bin/env python3
"""Tests the desktop's sounds and the volume on its taskbar (lib/gui.aa,
lib/sound.aa).

    python3 tests/desksoundtest.py            (all of it, side by side)
"""
import os, struct, sys, tempfile
import rig
from rig import APPS, C, E, Run

HELLO = os.path.join(APPS, "hello.aa")
OPEN, SHUT, WRONG, TICK = (2, 52325, 90, 110), (2, 65926, 90, 110), (0, 11654, 90, 260), (4, 88000, 70, 50)
NAMES = {OPEN: "open", SHUT: "close", WRONG: "wrong", TICK: "tick"}


def desktop(blind=True):
    em = rig.READY; p = Run(em, HELLO, "gui")
    if blind: p.blind(); em.blind.update({em.lab[n]: k for n, k in (("__GU_WALL", 0), ("__GU_FLIP", 2), ("__GU_TILES", 0), ("__GFX_LINE", 5))})
    until(em, "gui: / "); em.go(2_000_000 if blind else 25_000_000); em.calls = []; return p
def until(em, text, n=1): em.until(lambda: em.said().count(text) >= n, 6_000_000_000, 100_000)
def heard(em): return [NAMES.get(c[1:], c[1:]) for c in em.calls if c[0] == "SOUND"]
def sel(p, name):
    """the arrow keys to that tile"""
    em = p.em; at = em.lab["GUI_ITEMS"]; n = p.kernel("__GU_N")
    items = [bytes(em.mem[at + 48 * i:at + 48 * i + 40]).split(b"\0")[0].decode() for i in range(n)]; em.wr(em.lab["__GU_SEL"], 8, items.index(name)); return items.index(name)
def key(p, k, text, n=1): p.em.type(k.encode()); until(p.em, text, n)
def click(p, x, y, hold=None):
    em = p.em; p.kernel("__T_MX", x); p.kernel("__T_MY", y); em.go(1_500_000); p.kernel("__T_MOLD", 1); em.go(1_500_000)
    if hold: p.kernel("__T_MX", hold); em.go(1_500_000)
    p.kernel("__T_MOLD", 0); em.go(1_500_000)


def t_windows():
    p = desktop(); em = p.em; r = []
    sel(p, "hello"); key(p, "\r", "gui: done"); em.go(1_000_000); r.append((heard(em) == ["open"], f"a program opens: {heard(em)}"))
    em.calls = []; key(p, "\x1b", "gui: shut"); em.go(1_000_000); r.append((heard(em) == ["close"], f"and closes: {heard(em)}"))
    em.calls = []; sel(p, "oops"); key(p, "\r", "gui: done", 2); em.go(1_000_000); r.append((heard(em) == ["open", "wrong"], f"a program that crashes: {heard(em)}"))
    b = [c[1] for c in em.calls if c[0] == "BEND"]; r.append((b == [78399, 8731], "one goes up, the other down")); key(p, "\x1b", "gui: shut", 2)
    em.calls = []; key(p, "\x1b", "gui: bye"); em.go(1_000_000); r.append((p.kernel("__APP_BADHOOK") == 0, "after the desktop crashes are quiet again"))
    q = Run(em, HELLO, "oops"); q.ended(); r.append(("stopped by" in q.said() and not heard(em), "in the shell a crash makes no sound")); return r


def t_volume():
    p = desktop(); em = p.em; r = []; vol, user = lambda: p.kernel("__GU_VOL"), lambda: p.kernel("__SND_USER")
    key(p, "-", "gui: volume 229"); key(p, "--", "gui: volume 177"); r.append((user() == 178, "- three times: 255 to 177")); key(p, "m", "gui: sound off"); r.append((user() == 0 and vol() == 177, "m: silent"))
    key(p, "+", "gui: volume 203", 2); r.append((user() == 204, "+ makes it heard again")); em.type(b"+" * 6); until(em, "gui: volume 255"); em.go(500_000); r.append((user() == 256, "never over 255"))
    w, h = 800, 600; x = w - 188; em.calls = []
    click(p, x + 5, h - 20); r.append((user() == 0, "a click on the loudspeaker: silent")); click(p, x + 5, h - 20); r.append((user() == 256 and heard(em) == ["tick"], "another: as it was"))
    click(p, x + 22 + 25, h - 20); r.append((vol() == 25 * 255 // 51, f"a click on the bar: {vol()}")); click(p, x + 40, h - 20, hold=x + 22 + 10); r.append((vol() == 10 * 255 // 51, f"drawn along it: {vol()}"))
    click(p, x + 40, h - 20, hold=5); r.append((vol() == 0 and user() == 0, "to its left end: silent")); v = vol(); p.kernel("__T_MX", x + 60); em.go(1_500_000); r.append((vol() == v, "with the button up it stays"))
    click(p, x + 22 + 51, h - 20); n = em.said().count("gui: volume"); click(p, 300, 300); click(p, x + 88, h - 20); click(p, x - 8, h - 20); r.append((em.said().count("gui: volume") == n and vol() == 255, "clicks beside it do nothing")); return r


def t_picture():
    p = desktop(blind=False); em = p.em; px = p.picture(); r = []; x, y = 800 - 188, 600 - 40
    r.append(([px[y + 21][x + i] for i in (1, 5, 8, 13)] == [0x00F0FF] * 4 and all(px[y + 20][x + 22 + i] == 0x00F0FF for i in range(52)), "the loudspeaker, and a full bar"))
    key(p, "-----", "gui: volume 125"); em.go(6_000_000); px = p.picture(); n = 125 * 52 // 255; r.append(([px[y + 20][x + 22 + i] for i in range(52)] == [0x00F0FF] * n + [0x3A2A5A] * (52 - n), f"half: {n} of 52 dots"))
    key(p, "m", "gui: sound off"); em.go(6_000_000); px = p.picture(); r.append((px[y + 21][x + 1] == 0x5A6488 and any(px[j][i] == 0xFF2BD6 for j in range(y + 9, y + 33) for i in range(x, x + 16)), "off: grey, with a stroke through it")); return r


def t_mixer():
    """what the card plays at each volume, with real mixing"""
    em = rig.READY; em.seg, em.room, em.ac97.tick = None, 500_000, 500_000; top = []
    for u in (256, 128, 64, 0):
        em.wr(em.lab["__SND_USER"], 8, u); em.ac97.advance(); n = len(em.ac97.pcm); p = Run(em, HELLO, "beep 1000 100"); p.ended()
        p.wait(lambda: not p.kernel("__SND_RUN")); em.ac97.advance(); d = struct.unpack(f"<{(len(em.ac97.pcm) - n) // 2}h", em.ac97.pcm[n:]); top.append(max(map(abs, d), default=0))
    a = top[0]; return [(a > 3000 and abs(top[1] - a / 2) <= 2 and abs(top[2] - a / 4) <= 2 and top[3] == 0, f"the loudest sample at full, half, a quarter and none: {top}")]


def t_nocard():
    rig.READY = rig.ready([HELLO], {}, video=(800, 600)); p = desktop(blind=False); em = p.em; px = p.picture()
    r = [(all(c == 0x0D0818 for row in px[565:595] for c in row[612:700]), "without a sound card there is nothing on the taskbar")]
    key(p, "-m", "gui: "); em.go(3_000_000); return r + [("exception" not in em.said(), "and the keys do no harm")]


def boot():
    d = tempfile.mkdtemp(); f = os.path.join(d, "oops.aa")
    with open(f, "w") as o: o.write('"about to fail" CR\nK 0x123456789000 F ! R\n')
    rig.READY = rig.ready([HELLO, f], {}, video=(800, 600), card=True)


if __name__ == "__main__":
    rig.main({"windows": t_windows, "volume": t_volume, "picture": t_picture, "mixer": t_mixer, "nocard": t_nocard}, boot)
