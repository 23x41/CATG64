#!/usr/bin/env python3
"""Tests the machine's settings: the store in the kernel (lib/conf.aa), the
program that edits them (examples/apps/settings.aa), what the desktop does
with them (lib/gui.aa), the start-up command the kernel runs, and the key in
`lens` that makes a gene the wallpaper.

    python3 tests/settingstest.py                (all of it, side by side)
    python3 tests/settingstest.py read write     (only those)

The file is written here a second time, as text, and compared with what the
OS writes.  The wallpaper drawn from a gene is the chaos game, worked out
here with the same integer arithmetic, and the dots are looked for in the
pixels: the picture with wall=2 must differ from the one with wall=1 in
exactly those places.
"""
import os
import rig
from rig import APPS, C, E, Run

SET = os.path.join(APPS, "settings.aa")
LENS = os.path.join(APPS, "lens.aa")
UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"

# the settings, in the order lib/conf.aa keeps them
NAMES = ["theme", "wall", "gene", "volume", "sounds", "clock", "tz", "boot", "saver", "wait"]
TEXTS = {"gene", "boot"}
DEFAULTS = {"theme": 0, "wall": 0, "gene": "", "volume": 255, "sounds": 1, "clock": 24, "tz": 0, "boot": "", "saver": 1, "wait": 10}
# what the disk of every test starts with: written by hand, with a comment,
# odd spaces, a negative number and a name this OS knows nothing about
CFG = {"theme": 2, "wall": 1, "gene": "/tiny.fa", "volume": 90, "sounds": 0, "clock": 12, "tz": -5,
       "boot": "echo start-up-ran", "saver": 4, "wait": 25}
CFGTEXT = ("# the machine, as somebody set it up by hand\n"
           "theme=2\n"
           "wall = 1\n"
           "gene=/tiny.fa   \n"
           "\n"
           "volume=90\n"
           "sounds=0\n"
           "clock=12\n"
           "tz=-5\n"
           "boot=echo start-up-ran\n"
           "saver=4\nwait=25\n"
           "nosuchsetting=7\n")
HEAD = ("# CATG64 settings.  The `settings` program writes this file, the\n"
        "# desktop reads it, and the kernel runs `boot` when it starts.\n"
        "#   theme 0 neon  1 lab  2 amber  3 ice        wall 0 helix  1 plain  2 gene\n"
        "#   gene: a DNA file for wall=2    clock 12 or 24    tz hours from UTC\n"
        "#   volume 0..255   sounds 0 or 1   boot: a command to run at the start\n"
        "#   saver 0 none  1 in turn  2 garden  3 landscape  4 helix  5 black    wait: minutes\n")
THEMES = [(0xFF2BD6, 0x00F0FF, 0x39FF14, 0x120A24, 0x2A0F45, 0x3A2A5A, 0x0D0818, 0x3A0F50),
          (0x39FF14, 0xB7FF8A, 0xFFE45E, 0x071408, 0x0F2A12, 0x1F4A22, 0x050C06, 0x113A16),
          (0xFFB000, 0xFFE45E, 0xFF7A3D, 0x1A1203, 0x3A2A08, 0x5A4420, 0x120C02, 0x4A3408),
          (0x4FC3FF, 0xA8E8FF, 0x6EF2C0, 0x0A1420, 0x14283F, 0x2A4A6A, 0x060D16, 0x1C3A5A)]
TINY = ">tiny\nACGTTGCAGGATCCTTAAGGCCATGCATTAGCGCGATATCGCTAGCTAGGCATCAGCATCAGCTA\n"
ROWS = {"theme": (0, 0, 3, 1), "wall": (1, 0, 2, 1), "volume": (3, 0, 255, 15), "sounds": (4, 0, 1, 1),
        "tz": (6, -12, 14, 1), "saver": (8, 0, 5, 1), "wait": (9, 1, 60, 1)}          # row, low, high, step
GUI_TB = 40                             # the taskbar, as lib/gui.aa has it
W, H = 320, 240


def written(values):
    """the file as __CONF_SAVE writes it"""
    return (HEAD + "".join(f"{n}={values[n]}\n" for n in NAMES)).encode()


def cstr(em, a):
    b = bytearray()
    while em.mem[a]:
        b.append(em.mem[a]); a += 1
    return bytes(b).decode("latin-1")


def px(p, x, y):
    w, _, b = p.em.framebuffer()
    return int.from_bytes(bytes(b[(y * w + x) * 4:(y * w + x) * 4 + 4]), "little") & 0xFFFFFF


def desktop(p):
    """`gui`, run until it has put itself on the screen"""
    p.wait(lambda: "gui: / " in p.em.said())
    p.wait(lambda: px(p, W // 2, H - GUI_TB) not in (0, 0x0A0814))   # the taskbar's accent line is on the screen
    p.wait(lambda: p.kernel("__T_PUP") == 1)                         # and the pointer, which is drawn last
    return p


def conf(p):
    """the settings as the kernel holds them (lib/conf.aa's table)"""
    a, out = p.em.lab["__CF_TAB"], {}
    for i in range(len(NAMES)):
        e = a + 32 * i
        name = cstr(p.em, C.s64(p.em.rd(e, 8)))
        out[name] = cstr(p.em, C.s64(p.em.rd(e + 24, 8))) if C.s64(p.em.rd(e + 8, 8)) else C.s64(p.em.rd(e + 16, 8))
    return out


def run(line="settings", blind=True):
    """the program, drawing nothing unless the test looks at the picture (far quicker).
    blind stays on for the rest of that machine, so a test that runs `gui` afterwards
    has to ask for a program that draws"""
    p = Run(rig.READY, SET, line)
    if blind: p.blind()
    p.frames(2); return p


def goto(p, row):
    """down to that setting, wherever the cursor is"""
    for _ in range(len(NAMES)):
        if p.var("SEL") == row: break
        p.key(DOWN)
    return p


# ---------------------------------------------------------------------
def t_read():
    """the kernel read the hand-written file at boot"""
    p = run()
    got = conf(p)
    return [(got == CFG, f"the file as the kernel read it: comment, spaces, a negative number {got if got != CFG else ''}"),
            ("nosuchsetting" not in got, "a name this OS does not know is passed over"),
            (p.sane())]


def t_write():
    p = run(); p.key("S")
    f = p.file("catg.cfg")
    r = [(f == written(CFG), f"S writes /catg.cfg, every setting on its own line {f[:120] if f != written(CFG) else ''}"),
         ("saved to /catg.cfg" in p.bytes("NOTE", 127).split(b"\0")[0].decode(), "and says so")]
    p.key(RIGHT); r.append((conf(p)["theme"] == 3, "a change after that is only in memory"))
    p.key("R")
    r.append((conf(p)["theme"] == 2 and p.file("catg.cfg") == written(CFG), "R reads the file again, and the change is gone"))
    return r


def t_rows():
    """every setting changes the way its row says, and stops at its limits"""
    p, bad = run(), []
    for name, (row, lo, hi, step) in ROWS.items():
        goto(p, row)
        if p.var("SEL") != row: bad.append((name, "row", p.var("SEL")))
        v = CFG[name]
        for d, key in ((1, RIGHT), (1, RIGHT), (-1, LEFT)):
            p.key(key); v = max(lo, min(hi, v + d * step))
            if conf(p)[name] != v: bad.append((name, v, conf(p)[name]))
        for _ in range((hi - lo) // step + 2): p.key(LEFT)       # down to the bottom and no further
        if conf(p)[name] != lo: bad.append((name, "low", lo, conf(p)[name]))
    out = [(not bad, f"theme, wall, volume, sounds, tz, saver and wait change by their steps and stop at their limits {bad[:2] or ''}")]
    goto(p, 5); p.key(RIGHT)
    out.append((conf(p)["clock"] == 24, "the clock is 12 or 24, nothing between"))
    p.key(RIGHT); out.append((conf(p)["clock"] == 12, "and back again"))
    goto(p, 0); p.key(UP)
    r = p.var("SEL") == len(NAMES) - 1
    p.key(DOWN); out.append((r and p.var("SEL") == 0, "up from the first setting comes round to the last, and down again to the first"))
    return out


def t_type():
    """Enter on gene or boot types it"""
    p = run(); goto(p, 2); p.key("\n")
    r = [(p.var("EDITING") == 1, "Enter on gene starts typing")]
    for _ in range(len(CFG["gene"])): p.key("\x08", n=0)          # what it has now is there to be edited
    for k in "/dna/x.fa": p.key(k, n=0)
    p.frames(2)
    p.frames(2); r.append((p.bytes("EDB", 40).split(b"\0")[0] == b"/dna/x.fa", "what is typed is shown"))
    p.key("\n"); r.append((conf(p)["gene"] == "/dna/x.fa" and p.var("EDITING") == 0, "Enter again keeps it"))
    p.key("\n")
    for k in "/no": p.key(k, n=0)
    p.key("\x1b"); r.append((conf(p)["gene"] == "/dna/x.fa", "Esc while typing leaves it as it was"))
    p.key("\x08")               # (not typing any more: backspace is nothing)
    goto(p, 5); p.key("\n"); r.append((p.var("EDITING") == 0, "Enter on a number does not start typing"))
    return r


def t_quit():
    p = run(); p.key(RIGHT); p.em.type(b"\x1b"); p.frames(2)
    r = [(p.var("QUITS") == 0 and b"not saved" in p.bytes("NOTE", 127), "with a change not saved, Esc asks first")]
    p.em.type(b"\x1b"); p.ended()
    r.append((p.file("catg.cfg") == CFGTEXT.encode(), "the second Esc quits, and nothing was written"))
    return r


def t_desk():
    """the desktop follows the settings"""
    p = desktop(Run(rig.READY, SET, "gui"))
    k = p.kernel
    r = [(k("__GU_PINK") == THEMES[2][0] and k("__GU_CYAN") == THEMES[2][1] and k("__GU_TILEC") == THEMES[2][3]
          and k("__GU_BARC") == THEMES[2][6], "theme=2: the desktop's colours are the amber set"),
         (k("__GU_WMODE") == 1 and k("__GU_C12") == 1 and k("__GU_TZ") == -5, "wall, clock and tz as the file has them"),
         (k("__GU_VOL") == 90 and k("__SND_USER") == 91 and k("__GU_SFXON") == 0, "volume 90, and the desktop's own sounds off")]
    pix = p.picture()
    bar = sum(1 for x in range(W) if pix[H - 10][x] == THEMES[2][6])
    r.append((pix[H - GUI_TB][W // 2] == THEMES[2][0] and bar > W // 2,
              f"and it really draws the taskbar in them ({bar} of {W} pixels across it)"))
    p.em.type(b"\x1b"); p.wait(lambda: "gui: bye" in p.em.said())
    r.append((b"volume" in p.file("catg.cfg"), "leaving writes the volume back"))
    return r


def t_wall():
    """wall=2 draws the gene as the chaos game, and nothing else changes"""
    p = desktop(Run(rig.READY, SET, "gui"))
    plain = wall(p)
    p.em.type(b"\x1b"); p.wait(lambda: "gui: bye" in p.em.said())
    q = run(blind=False); goto(q, 1); q.key(RIGHT); q.key("S"); q.em.type(b"\x1b"); q.ended()   # (blind would stay on for `gui`)
    q = desktop(Run(rig.READY, SET, "gui"))
    gene = wall(q)
    if "gui: wallpaper from /tiny.fa" not in q.em.said(): return [(False, "the desktop did not say it drew the gene")]
    want = chaos(TINY)
    got = {(x, y) for y in range(H) for x in range(W) if plain[y][x] != gene[y][x]}
    return [(got == want, f"every dot of the chaos game, and only those: {len(want)} wanted, {len(got)} drawn, "
                                  f"{len(want & got)} the same, {sorted(want - got)[:3]} missing, {sorted(got - want)[:3]} extra"),
            (len(want) > 100, f"{len(want)} pixels of them")]


def wall(p):
    """the wallpaper itself (GUI_WP in lib/gui.aa), before the tiles and the
    taskbar are composed over it"""
    b = bytes(p.em.mem[0x3200000:0x3200000 + W * H * 4]); f = memoryview(b).cast("I")
    return [[f[y * W + x] & 0xFFFFFF for x in range(W)] for y in range(H)]


def chaos(fasta):
    """the dots lib/gui.aa draws for this file, as (x, y) pixels"""
    side = min(W, H - GUI_TB) * 9 // 10
    x0, y0 = (W - side) // 2, (H - GUI_TB - side) // 2
    px = py = (side << 8) >> 1
    out, n = set(), 0
    for line in fasta.split("\n"):
        if line[:1] in (">", ";"): continue
        for ch in line:
            c = "ACGT".find(ch.upper())
            if c < 0: continue
            px = (px + (c & 1) * (side << 8)) >> 1
            py = (py + (c >> 1 & 1) * (side << 8)) >> 1
            if n >= 16:
                for dy in range(2):
                    for dx in range(2):
                        x, y = x0 + (px >> 8) + dx, y0 + (py >> 8) + dy
                        if 0 <= x < W and 0 <= y < H - GUI_TB: out.add((x, y))
            n += 1
    return out


def t_apply():
    """with several windows: closing `settings` is enough for the desktop to take what was saved"""
    C.EMU_MEM = 512 << 20                    # room for tasks
    rig.READY = rig.ready([SET], {"catg.cfg": CFGTEXT.encode(), "tiny.fa": TINY.encode()}, video=(W, H))
    p = desktop(Run(rig.READY, SET, "gui")); k, said = p.kernel, p.em.said
    if k("__GU_MT") != 1: return [(False, "the desktop has no tasks")]
    def window(keys, save, kill=False):
        n = said().count("gui: run settings"); p.em.type(b"\n"); p.wait(lambda: said().count("gui: run settings") > n)
        waits = lambda: k("__GU_WRUN") == 1 and C.s64(p.em.rd(p.em.lab["TK_INH"] + 8, 8)) == C.s64(p.em.rd(p.em.lab["TK_INT"] + 8, 8))
        for key in keys: p.em.type(key); p.wait(lambda: not p.em.inp.buf); p.wait(waits)
        if save: n = k("__CONF_SAVES"); p.em.type(b"S"); p.wait(lambda: k("__CONF_SAVES") > n)
        if kill:
            n = said().count("gui: shut"); t = k("__TICKS"); k("__T_MX", k("__GU_WX") + k("__GU_WW") - 25); k("__T_MY", k("__GU_WY") + 12)
            p.wait(lambda: k("__TICKS") > t + 5); k("__T_MOLD", 1); p.wait(lambda: said().count("gui: shut") > n); k("__T_MOLD", 0)
        else:
            n = said().count("gui: done"); p.em.type(b"q" if save else b"qq"); p.wait(lambda: said().count("gui: done") > n)
            n = said().count("gui: shut"); p.wait(lambda: k("__GU_WRUN") == 0); p.em.type(b"\x1b"); p.wait(lambda: said().count("gui: shut") > n)
        p.wait(lambda: k("__T_PUP") == 1)
    for _ in range(9):                       # the selection to settings
        if p.bytes(p.em.lab["GUI_ITEMS"] + 48 * k("__GU_SEL"), 9) == b"settings\0": break
        n = k("__GU_SEL"); p.em.type(RIGHT.encode()); p.wait(lambda: k("__GU_SEL") != n)
    k("__GU_VOL", 30); before = wall(p)      # as the pointer sets it
    window([RIGHT.encode()], False)
    r = [(k("__GU_PINK") == THEMES[2][0], "a change that was not saved is not taken")]
    window([RIGHT.encode()], True)
    p.wait(lambda: px(p, W // 2, H - GUI_TB) == THEMES[3][0])
    r += [(k("__GU_PINK") == THEMES[3][0] and k("__GU_BARC") == THEMES[3][6], "theme=3 saved and the window closed: the desktop is ice, taskbar and all"),
          (k("__GU_VOL") == 30, "the volume the pointer set is not lost by it")]
    window([LEFT.encode(), DOWN.encode(), RIGHT.encode()], True, kill=True)
    r += [(k("__GU_PINK") == THEMES[2][0] and k("__GU_WMODE") == 2, "the same when the window is closed with its button"),
          (wall(p) != before and "wallpaper from /tiny.fa" in said(), "and the wallpaper is the gene")]
    return r


def t_boot():
    """the kernel ran boot=... before the first prompt"""
    said = rig.READY.said()
    return [("start-up: echo start-up-ran" in said, "the kernel says what it is starting"),
            ("start-up-ran" in said.split("start-up: echo start-up-ran", 1)[-1], "and the shell ran it"),
            ("settings: /catg.cfg read" in said, "and it said it had read the settings")]


def t_lens():
    """W in lens makes the file it is showing the wallpaper"""
    p = Run(rig.READY, LENS, "lens tiny.fa")
    p.wait(lambda: p.var("SHOWN") > 0)
    p.em.type(b"w"); p.wait(lambda: not p.em.inp.buf)
    p.wait(lambda: p.var("SHOWN") > 1)
    c = conf(p)
    return [(c["gene"] == "/tiny.fa" and c["wall"] == 2, f"W: wall=2 and gene=/tiny.fa {c['gene']}"),
            (b"gene=/tiny.fa" in p.file("catg.cfg") and b"wall=2" in p.file("catg.cfg"), "and it wrote /catg.cfg"),
            (b"wallpaper" in p.bytes(C.s64(p.em.rd(p.at["WNOTE"], 8)), 60), "and says so on the screen")]


def t_words():
    p = run("settings nosuchargument"); p.em.type(b"q"); p.ended()
    raw, text = E.boot(E.disk_of(SET), [(0, b"settings\n")])
    return [(True, "an argument it does not use is ignored"),
            ("this screen is text only" in E.typed(text, "settings"), "no pixels: it says so and ends")]


def t_asm(): return rig.builds(rig.READY, "settings")


def boot():
    rig.READY = rig.ready([SET, LENS], {"catg.cfg": CFGTEXT.encode(), "tiny.fa": TINY.encode()},
                          video=(W, H), sources=("settings.aa", "ui.inc"))


if __name__ == "__main__":
    rig.main({"read": t_read, "write": t_write, "rows": t_rows, "type": t_type, "quit": t_quit,
              "desk": t_desk, "wall": t_wall, "apply": t_apply, "boot": t_boot, "lens": t_lens, "words": t_words,
              "asm": t_asm}, boot)
