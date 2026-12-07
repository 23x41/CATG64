#!/usr/bin/env python3
"""Tests the disk programs calc, date and games/snake: boots examples/kernel.aa
in the emulator with a disk holding them, types at the shell and checks what
comes back.

    python3 tests/apptest.py

calc is checked against Python's own arithmetic, date against time.gmtime, and
snake against what it must do on its own clock: draw a board, move, turn when a
key says to, pause, die at the wall, and give the screen back.

Keys() paces input in emulator steps (see Emulator.port_in): a game only reads
a key when it is ready for one, so a test that hands over the whole script at
once can never see a second step.
"""
import io, os, re, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)

APPS = [os.path.join(ROOT, "examples", "apps", n) for n in ("calc.aa", "date.aa")]
GAMES = os.path.join(ROOT, "examples", "apps", "games")
KERNEL = os.path.join(ROOT, "examples", "kernel.aa")


class Keys:
    """Input for the emulator, paced in steps: [(delay, bytes), ...], each
    delay counted from the moment the chunk before it was taken.  The line
    looks idle in between, and the run ends once the last chunk is used."""
    def __init__(self, script):
        self.script, self.buf, self.due = list(script), b"", None
    def waiting(self, emu):
        if not self.buf and self.script:
            if self.due is None: self.due = emu.steps + self.script[0][0]
            if emu.steps >= self.due:
                self.buf = self.script.pop(0)[1]
                self.due = None
        return bool(self.buf) or not self.script
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


def boot(script, max_steps=400_000_000):
    """run the kernel with that disk and that input; give back what it printed"""
    items, _, _ = C.load_program(KERNEL)
    bundle = C.build_bundle(C.load_program.meta.builtins)
    out = io.BytesIO()
    emu = C.Emulator(items, out=out, inp=Keys(script), timer=5000, disk=DISK, bundle=bundle)
    why = emu.run(max_steps)
    raw = out.getvalue().decode("latin-1").replace("\r", "")
    if why not in ("halted", "input exhausted"):
        print(raw[-3000:]); raise SystemExit(f"the kernel stopped: {why}")
    return raw, re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw), emu


def lines(text, cmd):
    """what one shell command printed"""
    after = text.split("catg> " + cmd + "\n", 1)
    return after[1].split("catg>")[0].strip() if len(after) > 1 else ""


with tempfile.TemporaryDirectory() as d:
    DISK, _ = C.make_disk(APPS + [GAMES], dna=False)

# ---------------------------------------------------------------------
print("calc")
SUMS = ["2+3*(10-4)", "0xFF00 >> 8", "1<<40", "-5 % 3", "-7/2", "0xdead * -1",
        "255 & 0x0f | 0x30", "7 ^ 2 + 1", "~0", "-(3*-4)", "1000000 * 1000000"]
# / and % are the x86 idiv the opcodes compile to: they truncate toward zero,
# as C does.  Python's floor away from it when an operand is negative, so the
# two expressions that shows up in are given their value here instead.
TRUNCATES = {"-5 % 3": -2, "-7/2": -3}
def pyval(e):
    if e in TRUNCATES: return TRUNCATES[e]
    return eval(e, {"__builtins__": {}})                            # noqa: S307  (our own strings)
raw, text, _ = boot([(0, ("".join("calc " + s + "\n" for s in SUMS) +
                          "calc 1/0\ncalc (2+3\ncalc 12 34\ncalc\n").encode())])
for s in SUMS:
    got = lines(text, "calc " + s).split()
    want = pyval(s)
    check(got and got[0] == str(want), f"calc {s} = {want} (said {' '.join(got) or 'nothing'})")
    check(len(got) > 1 and got[1] == ("-" if want < 0 else "") + hex(abs(want)),
          f"calc {s} in hex is {('-' if want < 0 else '') + hex(abs(want))}")
check(lines(text, "calc 1/0") == "calc: divide by zero", "calc 1/0 says divide by zero")
check(lines(text, "calc (2+3") == "calc: a ( with no )", "calc (2+3 says a ( with no )")
check(lines(text, "calc 12 34") == "calc: cannot read 34", "calc 12 34 reports the leftover")
check(lines(text, "calc").startswith("usage: calc"), "calc with no argument prints its usage")

# ---------------------------------------------------------------------
print("date")
EPOCHS = [0, 1, 951782400, 1000000000, 1796041925, 2147483647, 4102444800]
raw, text, _ = boot([(0, ("".join(f"date {e}\n" for e in EPOCHS) + "date\n").encode())])
for e in EPOCHS:
    want = time.strftime("%a %Y-%m-%d %H:%M:%S UTC", time.gmtime(e))
    got = lines(text, f"date {e}").split("\n")
    check(got[0] == want, f"date {e} is {want} (said {got[0]})")
    check(len(got) > 1 and got[1] == f"epoch {e}  (given, not read)", f"date {e} says the epoch back")
now = lines(text, "date").split("\n")
m = re.match(r"\w\w\w (\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d) UTC$", now[0] if now else "")
check(bool(m), f"date reads the clock: {now[0] if now else 'nothing'}")
if m:
    read = time.mktime(time.strptime(now[0][4:23], "%Y-%m-%d %H:%M:%S")) - time.timezone
    check(abs(read - time.time()) < 180, "the clock it read is the host's clock, within 3 minutes")
check(len(now) > 1 and now[1].endswith("(the CMOS clock, read as UTC)"), "date says where the time came from")

# ---------------------------------------------------------------------
print("games/snake")
HEAD, BODY, FOOD, EDGE = "48;5;46m", "48;5;34m", "48;5;196m", "48;5;238m"
# A snake step is DELAY = 10 timer ticks, and the emulator's timer is one tick
# per --timer steps; but it drops a tick delivered while interrupts are off,
# which is about half of them here, so a step costs about 100_000 steps.
STEP = 100_000
raw, text, _ = boot([(0, b"games/snake\n"), (8 * STEP, b"s"), (4 * STEP, b"d"),
                     (2 * STEP, b"p"), (6 * STEP, b"p"), (4 * STEP, b"q"), (STEP, b"halt\n")])
check("\x1b[?1049h" in raw and "\x1b[?25l" in raw, "snake takes the alternate screen and hides the cursor")
check(raw.count(EDGE) > 20, f"it draws a border ({raw.count(EDGE)} border pieces)")
check(FOOD in raw, "it puts food on the board")
check(raw.count(HEAD) > 12, f"the snake keeps moving ({raw.count(HEAD)} head draws)")
check(raw.count(BODY) > 11, f"the body follows the head ({raw.count(BODY)} body draws)")
check("[paused]" in text, "p pauses")
check(lines(text, "games/snake").endswith("snake: stopped - score 0"), "q leaves, with the score")
check(raw.rindex("\x1b[?1049l") > raw.rindex(HEAD), "it gives the screen back when it goes")
check("snake: game over" not in text, "nothing killed it in that time")

# the rows the head was drawn on, in order: s then d must bend the path
rows = [int(m.group(1)) for m in re.finditer(r"\x1b\[(\d+);(\d+)H\x1b\[" + HEAD, raw)]
cols = [int(m.group(2)) for m in re.finditer(r"\x1b\[(\d+);(\d+)H\x1b\[" + HEAD, raw)]
check(len(set(rows)) > 1 and len(set(cols)) > 1, "it went along two axes, so the turns took")
check(rows == sorted(rows), "the only turn down was the one that was typed")

# left alone it runs into the wall
raw2, text2, _ = boot([(0, b"games/snake\n"), (60 * STEP, b" "), (STEP, b"halt\n")])
m = re.search(r"snake: game over - score (\d+)", text2)
check(bool(m), "left alone it dies at the wall and says so")
check("game over - any key" in raw2, "it shows a banner and waits for a key")
check(raw2.rindex("\x1b[?1049l") > raw2.rindex("game over - any key"),
      "the banner goes up before the screen is given back")

print("ok" if ok else "FAILED")
sys.exit(0 if ok else 1)
