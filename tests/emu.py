#!/usr/bin/env python3
"""Driving the OS in the emulator from a test: a disk, a script of keys, and
what came back.  Used by tests/apptest.py and tests/gametest.py.

    img = disk_of("examples/apps/games")
    raw, text = boot(img, [(0, b"games/nim\n"), (0, b"1 5\n")])

Keys() paces input in emulator steps, which is what makes an interactive
program testable at all: the emulator's COM1 says a byte is ready for as long
as there is one and ends the run when the input is used up, so a game that
reads a key only when it is ready for one would swallow a whole script on its
first poll and never see a second step.  An input object with a waiting(emu)
method says when its next byte is due instead (see Emulator.port_in), and the
line reads idle until then.
"""
import io, multiprocessing, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

KERNEL = os.path.join(ROOT, "examples", "kernel.aa")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class Keys:
    """[(delay, bytes), ...], each delay in emulator steps from the moment the
    chunk before it was taken.  The run ends once the last chunk is used."""
    def __init__(self, script):
        self.script, self.buf, self.due = list(script), b"", None

    def waiting(self, emu):
        if not self.buf and self.script:
            if self.due is None:
                self.due = emu.steps + self.script[0][0]
            if emu.steps >= self.due:
                self.buf = self.script.pop(0)[1]
                self.due = None
        return bool(self.buf) or not self.script

    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


def disk_of(*paths):
    """a disk image holding those files or folders, without /dna"""
    img, _ = C.make_disk([os.path.join(ROOT, p) for p in paths], dna=False)
    return img


# the shell prompt is "◈ /folder catg> ": only "catg> " is kept, so the text
# before the next prompt is what a command printed
PROMPT = re.compile(r"(?m)^[^\n]*catg> ")


def boot(disk, script, max_steps=2_000_000_000, kernel=KERNEL):
    """run the kernel with that disk and that input.  Gives back what it
    printed, raw and with the escape sequences taken out."""
    items, _, _ = C.load_program(kernel)
    bundle = C.build_bundle(C.load_program.meta.builtins)
    out = io.BytesIO()
    emu = C.Emulator(items, out=out, inp=Keys(script), timer=5000, disk=disk, bundle=bundle)
    why = emu.run(max_steps)
    raw = out.getvalue().decode("latin-1").replace("\r", "")
    if why not in ("halted", "input exhausted"):
        print(raw[-3000:])
        raise SystemExit(f"the kernel stopped: {why}")
    return raw, PROMPT.sub("catg> ", ANSI.sub("", raw))


def typed(text, cmd):
    """what one shell command printed, escape sequences already gone"""
    after = text.split("catg> " + cmd + "\n", 1)
    return after[1].split("catg>")[0].strip() if len(after) > 1 else ""


def lines(script_text):
    """a list of lines as one input chunk at the start"""
    return [(0, script_text.encode())]


def screen(raw, rows=30, cols=200):
    """Lay the output out as a character grid, the way a terminal would: the
    cursor moves and 256-colour backgrounds of a full-screen game, rendered so
    a test can look at what it drew.  A coloured space becomes the first digit
    of its colour number, so the shapes show up in a diff."""
    if "\x1b[?1049h" in raw:                  # one full-screen game's own screen,
        raw = raw[raw.index("\x1b[?1049h"):]    # and nothing printed after it left
        if "\x1b[?1049l" in raw:
            raw = raw[:raw.index("\x1b[?1049l")]
    grid = [[" "] * cols for _ in range(rows)]
    row = col = 1
    bg = None
    i = 0
    while i < len(raw):
        m = re.match(r"\x1b\[(\d+);(\d+)H", raw[i:])
        if m:
            row, col = int(m.group(1)), int(m.group(2))
            i += m.end()
            continue
        m = re.match(r"\x1b\[(48;5;\d+|38;5;\d+|[01])m", raw[i:])
        if m:
            v = m.group(1)
            bg = v.split(";")[2] if v.startswith("48;5;") else (None if v in ("0", "1") else bg)
            i += m.end()
            continue
        m = re.match(r"\x1b\[[0-9;?]*[A-Za-z]", raw[i:])
        if m:
            i += m.end()
            continue
        ch = raw[i]
        i += 1
        if ch == "\n":
            row, col = row + 1, 1
            continue
        if 0 <= row < rows and 0 <= col < cols:
            grid[row][col] = (bg[0] if ch == " " and bg else ch)
        col += 1
    return ["".join(r).rstrip() for r in grid]


def side_by_side(fn, args):
    """fn(a) for every a, at the same time: gives (a, what it returned) as each
    one ends.  Each runs in a fork of its own.  A process that ran a second one
    would hand it a machine the first has already used, which only shows on a
    computer with fewer processors than there are tests."""
    args = list(args)
    calls = [(fn, a) for a in args]
    with multiprocessing.get_context("fork").Pool(min(len(args), os.cpu_count() or 1), maxtasksperchild=1) as pool:
        yield from pool.imap_unordered(_call, calls, chunksize=1)


def _call(job):
    fn, a = job
    return a, fn(a)
