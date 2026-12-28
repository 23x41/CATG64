#!/usr/bin/env python3
"""Tests the notes and calendar program: examples/apps/notes.aa.

    python3 tests/notestest.py                  (all of it, side by side)
    python3 tests/notestest.py calendar grid     (only those)

The calendar is checked against Python's own datetime -- the weekday of a
day, and how long a month is, over leap years and century years and years
before 1970 -- the grid by clicking every square of a month and asking
which day it picked, and the file by comparing /notes.txt byte for byte
with the same text built here after every change.
"""
import datetime, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig  # noqa: E402
from rig import APPS, Run, UP, DOWN, RIGHT, LEFT  # noqa: E402

NOTES = os.path.join(APPS, "notes.aa")
W, H = 480, 360
NTXT, NW, NDMAX = 0x500000, 96, 31
ENTB, ESZ = 0x520000, 112

TS = max(1, W // 960)
AH = H - 40 * TS
PANW = W * 2 // 5
PANX = W - PANW
TOPH = 76 * TS
CELLW = PANX // 7
CELLH = (AH - TOPH) // 6

START = ("2026-12-07 the mice arrive\n"
         "2026-12-24 Ada's birthday\n"
         "2027-01-03 new year walk\n")
DISK = {"notes.txt": START.encode()}
WEEK = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def entries(text):
    """the same lines notes.aa keeps, in the same order"""
    out = []
    for line in text.split("\n"):
        if len(line) < 11 or line[4] != "-" or line[7] != "-" or line[10] != " ": continue
        try: d = datetime.date(int(line[:4]), int(line[5:7]), int(line[8:10]))
        except ValueError: continue
        out.append((d, line[11:][:NW - 2]))
    return out


def file_text(ents):
    return "".join(f"{d.year:04d}-{d.month:02d}-{d.day:02d} {t}\n" for d, t in ents).encode("latin-1")


def month_cells(y, m):
    """(col, row) -> the day that square shows, 0 for an empty one"""
    first = (datetime.date(y, m, 1).toordinal() - datetime.date(1970, 1, 1).toordinal() + 4) % 7
    last = (datetime.date(y + m // 12, m % 12 + 1, 1) - datetime.date(y, m, 1)).days
    out = {}
    for row in range(6):
        for col in range(7):
            d = row * 7 + col - first + 1
            out[(col, row)] = d if 1 <= d <= last else 0
    return out


# ---------------------------------------------------------------------
def run(line="notes 2026 12", blind=True):
    p = Run(rig.READY, NOTES, line)
    if blind: p.blind()
    p.frames(2)
    return p


def quit(p):
    p.em.type(b"\x1b\x1b")
    p.ended()


def nat(p, d):
    a = NTXT + (d - 1) * NW
    return bytes(p.em.mem[a:a + NW]).split(b"\0")[0].decode("latin-1")


def month(p):
    return {d: nat(p, d) for d in range(1, NDMAX + 1) if nat(p, d)}


def ents(p):
    out = []
    for i in range(p.var("NENT")):
        a = ENTB + i * ESZ
        day = rig.C.s64(p.em.rd(a, 8))
        out.append((datetime.date(1970, 1, 1) + datetime.timedelta(days=day),
                    bytes(p.em.mem[a + 8:a + ESZ]).split(b"\0")[0].decode("latin-1")))
    return out


def note(p): return p.bytes("NOTE", 255).split(b"\0")[0].decode("latin-1")
def dstr(p): return p.bytes("DAYB", 63).split(b"\0")[0].decode("latin-1")


def typed(p, s):
    for ch in s: p.key(ch, 0)
    p.frames(1)


def write(p, text):
    p.key("\n")
    typed(p, text)
    p.key("\n")


def click_cell(p, col, row):
    p.click(col * CELLW + CELLW // 2, TOPH + row * CELLH + CELLH // 2)
    if p.var("EDITING"): p.key("\x1b")


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_read():
    """the file on the disk, and the month taken out of it"""
    p = run()
    want = entries(START)
    r = [(p.var("NENT") == len(want), f"{p.var('NENT')} notes read (want {len(want)})"),
         (ents(p) == want, f"and they are the lines of the file: {ents(p)}")]
    r.append((month(p) == {7: "the mice arrive", 24: "Ada's birthday"},
              f"December's two: {month(p)}"))
    r.append((p.var("YR") == 2026 and p.var("MON") == 12, "the month asked for on the command line"))
    quit(p)
    q = run("notes 2027 1")
    r.append((month(q) == {3: "new year walk"}, f"January's one: {month(q)}"))
    quit(q)
    s = run("notes 2026 11")
    r.append((month(s) == {} and s.var("NENT") == 3,
              "a month with none still knows about the other three"))
    return r + [p.sane(), q.sane(), s.sane()]


def t_calendar():
    """the weekday of a day, against Python"""
    p = run()
    r, bad = [], []
    days = [(2026, 12, 1), (2026, 12, 25), (2027, 1, 1), (2024, 2, 29), (2000, 2, 29),
            (1999, 12, 31), (1970, 1, 1), (1969, 12, 31), (1900, 3, 1), (2100, 2, 28),
            (2026, 6, 15), (1972, 2, 29)]
    for y, m, d in days:
        p.set("YR", y); p.set("MON", m); p.set("DAY", d)
        p.frames(1)
        want = f"{y}-{m:02d}-{d:02d} {WEEK[(datetime.date(y, m, d).weekday() + 1) % 7]}"
        if dstr(p) != want: bad.append(f"{dstr(p)!r} wanted {want!r}")
    r.append((not bad, f"{len(days)} days read the way Python reads them"
              + ("" if not bad else " -- " + "; ".join(bad))))
    bad = []
    for y, m in [(2024, 3), (2023, 3), (2000, 3), (1900, 3), (2026, 1), (2026, 8), (1972, 3)]:
        p.set("YR", y); p.set("MON", m); p.set("DAY", 1)
        p.frames(1)
        p.key(LEFT)
        pm = datetime.date(y, m, 1) - datetime.timedelta(days=1)
        if (p.var("YR"), p.var("MON"), p.var("DAY")) != (pm.year, pm.month, pm.day):
            bad.append(f"{y}-{m:02d} back one day gave {p.var('YR')}-{p.var('MON')}-{p.var('DAY')}, wanted {pm}")
    r.append((not bad, "the day before the first of seven months, leap years and 1900 included"
              + ("" if not bad else " -- " + "; ".join(bad))))
    return r + [p.sane()]


def t_grid():
    """every square of a month, by clicking it"""
    p = run("notes 2026 11")
    want, bad = month_cells(2026, 11), []
    p.set("DAY", 15)
    p.frames(1)
    for row in range(6):
        for col in range(7):
            was = p.var("DAY")
            click_cell(p, col, row)
            d = want[(col, row)]
            got = p.var("DAY")
            if got != (d if d else was): bad.append(f"({col},{row}) picked {got}, wanted {d or was}")
    r = [(not bad, "all 42 squares of November 2026 pick the day Python says"
          + ("" if not bad else " -- " + "; ".join(bad[:4])))]
    q = month_cells(2026, 11)
    r.append((q[(0, 0)] == 1, "the 1st is a Sunday that month, so it is the first square"))
    return r + [p.sane()]


def t_write():
    """writing a note, and the file it leaves behind"""
    p = run()
    for _ in range(6): p.key(RIGHT, 1)
    p.frames(1)
    r = [(p.var("DAY") == 7, f"six rights from the 1st: the 7th ({p.var('DAY')})")]
    p.key("\n")
    r.append((p.var("EDITING") == 1 and p.bytes("EDB", 40).split(b"\0")[0] == b"the mice arrive",
              "Enter brings up the note that is there"))
    typed(p, " at last")
    p.key("\n")
    r.append((nat(p, 7) == "the mice arrive at last", f"and keeps what was typed: {nat(p, 7)!r}"))
    want = entries(START)
    want[0] = (want[0][0], "the mice arrive at last")
    r.append((p.file("notes.txt") == file_text(want), f"the file is written at once: {p.file('notes.txt')!r}"))
    r.append((p.var("DIRTY") == 0 and "saved" in note(p), f"and it says so: {note(p)}"))
    p.key(DOWN)
    r.append((p.var("DAY") == 14, "a down is a week on"))
    write(p, "nothing much")
    want.insert(1, (datetime.date(2026, 12, 14), "nothing much"))
    r.append((p.file("notes.txt") == file_text(want), "a new note goes in by its day, not at the end"))
    r.append((p.var("NENT") == 4, f"four notes now ({p.var('NENT')})"))
    p.key("\n")
    typed(p, "no")
    p.key("\x1b")
    r.append((nat(p, 14) == "nothing much" and p.var("EDITING") == 0, "Esc leaves the note alone"))
    return r + [p.sane()]


def t_rub():
    """Backspace takes the note away, and the line with it"""
    p = run()
    for _ in range(6): p.key(RIGHT, 1)
    p.frames(1)
    p.key("\x7f")
    want = [e for e in entries(START) if e[0] != datetime.date(2026, 12, 7)]
    r = [(nat(p, 7) == "", "the 7th is clear again"),
         (p.var("NENT") == 2, f"two notes left ({p.var('NENT')})"),
         (p.file("notes.txt") == file_text(want), f"and the file has lost that line: {p.file('notes.txt')!r}")]
    p.key("\x7f")
    r.append((p.var("NENT") == 2, "Backspace on a day with no note changes nothing"))
    for d in (24,):
        p.set("DAY", d); p.frames(1); p.key("\x7f")
    p.set("YR", 2027); p.set("MON", 1); p.set("DAY", 3)
    p.frames(1)
    p.key("R")
    p.key("\x7f")
    r.append((p.var("NENT") == 0 and p.file("notes.txt") == b"",
              f"with the last one gone the file is empty ({p.file('notes.txt')!r})"))
    return r + [p.sane()]


def t_months():
    """N and P walk the months, and the year turns with them"""
    p = run()
    r = []
    p.key("N")
    r.append(((p.var("YR"), p.var("MON")) == (2027, 1), f"December then N: {p.var('YR')}-{p.var('MON')}"))
    r.append((month(p) == {3: "new year walk"}, "and January's note is on the screen"))
    p.key("P"); p.key("P")
    r.append(((p.var("YR"), p.var("MON")) == (2026, 11), f"two Ps: {p.var('YR')}-{p.var('MON')}"))
    for _ in range(13): p.key("N", 1)
    p.frames(1)
    r.append(((p.var("YR"), p.var("MON")) == (2027, 12), f"thirteen Ns from November 2026: {p.var('YR')}-{p.var('MON')}"))
    p.set("MON", 1); p.set("DAY", 31); p.frames(1)
    p.key("N")
    r.append((p.var("DAY") == 28 and p.var("MON") == 2,
              f"the 31st of January, then N: the 28th of February ({p.var('DAY')})"))
    p.set("YR", 2026); p.set("MON", 12); p.set("DAY", 31); p.frames(1)
    p.key(RIGHT)
    r.append(((p.var("YR"), p.var("MON"), p.var("DAY")) == (2027, 1, 1),
              "a right on the last day of the year lands on the first of the next"))
    p.key(LEFT)
    r.append(((p.var("YR"), p.var("MON"), p.var("DAY")) == (2026, 12, 31), "and a left comes back"))
    p.key("T")
    r.append(((p.var("YR"), p.var("MON"), p.var("DAY")) == (p.var("TYR"), p.var("TMON"), p.var("TDAY")),
              f"T goes to today, {p.var('TYR')}-{p.var('TMON'):02d}-{p.var('TDAY'):02d}"))
    return r + [p.sane()]


def t_mouse():
    """a click picks a day, a second click on it begins writing"""
    p = run("notes 2026 12", blind=False)
    cells = month_cells(2026, 12)
    at = [k for k, v in cells.items() if v == 10][0]
    p.click(at[0] * CELLW + CELLW // 2, TOPH + at[1] * CELLH + CELLH // 2)
    r = [(p.var("DAY") == 10, f"a click on the 10th: {p.var('DAY')}"),
         (p.var("EDITING") == 0, "and it is not writing yet")]
    p.click(at[0] * CELLW + CELLW // 2, TOPH + at[1] * CELLH + CELLH // 2)
    r.append((p.var("EDITING") == 1, "a second click on the same day begins writing"))
    typed(p, "by hand")
    p.key("\n")
    r.append((nat(p, 10) == "by hand", f"and what is typed is kept: {nat(p, 10)!r}"))
    p.click(PANX + 20, TOPH + 20)
    r.append((p.var("DAY") == 10, "a click in the panel on the right picks nothing"))
    p.click(10, 10)
    r.append((p.var("DAY") == 10, "and one in the title does not either"))
    return r + [p.sane()]


def t_screen():
    """the day under the cursor, today, and the notes in the panel"""
    p = run("notes 2026 12", blind=False)
    cells = month_cells(2026, 12)
    at = [k for k, v in cells.items() if v == 1][0]
    pic = p.picture()
    x, y = at[0] * CELLW + CELLW // 2, TOPH + at[1] * CELLH + CELLH // 2
    r = [(pic[y][x] == 0x2A0F45, f"the 1st is under the cursor and highlighted ({pic[y][x]:#08x})"),
         (pic[y][at[0] * CELLW + 1] == 0xFF2BD6, "with a pink bar down its left edge")]
    at7 = [k for k, v in cells.items() if v == 7][0]
    ink = sum(1 for yy in range(TOPH + at7[1] * CELLH + 20 * TS, TOPH + at7[1] * CELLH + CELLH)
              for xx in range(at7[0] * CELLW, at7[0] * CELLW + CELLW) if pic[yy][xx] == 0x00F0FF)
    r.append((ink > 10, f"the 7th has its note under the number, in cyan ({ink} dots)"))
    at8 = [k for k, v in cells.items() if v == 8][0]
    ink8 = sum(1 for yy in range(TOPH + at8[1] * CELLH + 20 * TS, TOPH + at8[1] * CELLH + CELLH)
               for xx in range(at8[0] * CELLW, at8[0] * CELLW + CELLW) if pic[yy][xx] == 0x00F0FF)
    r.append((ink8 == 0, "the 8th, with none, has nothing there"))
    panel = sum(1 for yy in range(30 * TS, AH) for xx in range(PANX + 4, W) if pic[yy][xx] != 0x0C0820)
    r.append((panel > 40, f"the panel on the right lists the month's notes ({panel} dots)"))
    p.set("TYR", 2026); p.set("TMON", 12); p.set("TDAY", 20)
    p.frames(2)
    pic = p.picture()
    at20 = [k for k, v in cells.items() if v == 20][0]
    green = sum(1 for yy in range(TOPH + at20[1] * CELLH, TOPH + at20[1] * CELLH + 20 * TS)
                for xx in range(at20[0] * CELLW, at20[0] * CELLW + CELLW) if pic[yy][xx] == 0x39FF14)
    r.append((green > 5, f"today is green ({green} dots)"))
    return r + [p.sane()]


def t_steady():
    """drawing frame after frame leaves nothing behind on the data stack"""
    p = run("notes 2026 12", blind=False)
    p.frames(2); before = p.em.rbx
    p.frames(20); after = p.em.rbx
    r = [(abs(after - before) <= 64, f"the stack is where it was after 20 pictures ({before - after} bytes)")]
    p.key("\n")
    typed(p, "a note while it draws")
    p.frames(2); before = p.em.rbx
    p.frames(10); after = p.em.rbx
    r.append((abs(after - before) <= 64, f"and while a note is being typed ({before - after} bytes)"))
    p.key("\x1b")
    return r + [p.sane()]


def t_asm(): return rig.builds(rig.READY, "notes")


def boot():
    rig.READY = rig.ready([NOTES], DISK, video=(W, H), sources=("notes.aa", "ui.inc"))


if __name__ == "__main__":
    rig.main({"read": t_read, "calendar": t_calendar, "grid": t_grid, "write": t_write,
              "rub": t_rub, "months": t_months, "mouse": t_mouse, "screen": t_screen,
              "steady": t_steady, "asm": t_asm}, boot)
