#!/usr/bin/env python3
"""Tests the disk programs calc, date and games/snake: boots examples/kernel.aa
in the emulator with a disk holding them, types at the shell and checks what
comes back.

    python3 tests/apptest.py

calc is checked against Python's own arithmetic, date against time.gmtime, and
snake against what it must do on its own clock: draw a board, move, turn when a
key says to, pause, die at the wall, and give the screen back.

The emulator, the paced input and the output tidying are in tests/emu.py, which
tests/gametest.py uses as well.
"""
import os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402

ROOT = E.ROOT

ok = True
def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)

DISK = E.disk_of("examples/apps/calc.aa", "examples/apps/date.aa", "examples/apps/games")
lines = E.typed


def boot(script, max_steps=400_000_000):
    """run the kernel with that disk and that input; give back what it printed"""
    raw, text = E.boot(DISK, script, max_steps)
    return raw, text, None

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
# what it scores is the food's lottery -- where the food lands moves with the clock -- so the
# check is that it says a score at all, not which
check(bool(re.search(r"snake: stopped - score \d+$", lines(text, "games/snake"))),
      f"q leaves, with the score ({lines(text, 'games/snake')[-24:]!r})")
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
