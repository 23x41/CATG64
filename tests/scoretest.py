#!/usr/bin/env python3
"""Tests the best scores and the saved game that the games keep on the disk
(examples/apps/hiscore.inc), what helix makes of them, and the scores program.

The table's rules are written out again in Python here -- where a score goes, what it
pushes out, what rank comes back -- and a small program built on the include is given
hundreds of scores and asked what it made of them, score for score and note for note.
The text file itself is read: a table written by hand is taken as it is meant, and what
the include writes is read back the same.  Then helix: what easy, normal and hard begin
with and how they change a virus, a game put by on the disk and taken up again, and the
score that goes in the table when you die.  Codonfall and the arcade end a game and their
tables are looked at too.

    python3 tests/scoretest.py            (all of it, side by side)
    python3 tests/scoretest.py table      (one test)
"""
import os, random, re, shutil, sys, tempfile
import rig
from rig import APPS, Run
import CATG64 as C

INC = os.path.join(APPS, "hiscore.inc")
GINC = os.path.join(APPS, "games", "hiscore.inc")
HELIX = os.path.join(APPS, "games", "helix.aa")
SCORES = os.path.join(APPS, "scores.aa")
CODONFALL = os.path.join(APPS, "codonfall.aa")
ARCADE = os.path.join(APPS, "arcade.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
GENE = "human-insulin.fa"
CF_CELLS = 0xA00000                           # codonfall's well
THG, TSZ = 0x904000, 96                       # helix's things: kind at +0, health at +24
HS_MAX, HS_NOTEB = 8, 32                      # as the include has them

# a program of a few lines on the include: every number on its line is a score, and it
# says what rank each came in and what the table holds afterwards
PROG = '''  MAIN B
.include "hiscore.inc"
:MAIN
  ARGV HS_P T                        # HS_P, HS_SKIPSP and HS_NUMBER are the include's own
  HS_SKIPSP C                        # reading of a file; here they read the command line
  NAMEB HS_NEW C
:NL
  HS_P F FETCH8 D K 33 ULT N NW *    # the first word is the game
  !
  HS_P F MYP T
  NAMEB HS_GAME C                    # (which reads the table, and moves HS_P with it)
  MYP F HS_P T
  LOOP B
:NW
  HS_ADDC C
  HS_P F K 1 A HS_P T NL B
:LOOP
  CNT F K 32 GE DONE *
  HS_SKIPSP C
  HS_P F FETCH8 K 48 S K 10 ULT N DONE *
  CNT F K 1 A CNT T
  HS_NUMBER C
  NOTEB HS_NEW C  &"note " HS_ADDT C  D HS_ADDN C
  NOTEB HS_ADD C PUTN " "
  LOOP B
:DONE
  "="
  K 0
:SL
  D HS_N C GE SE *
  D HS_SCORE C PUTN "|" D HS_NOTE C PUTS ";"
  K 1 A SL B
:SE
  ! CR R
.align 8
:MYP   .quad 0
:CNT   .quad 0
:NOTEB .zero 64
:NAMEB .zero 32
'''


def table(scores, cap=HS_MAX):
    """the include's rules, in Python: the rows, and the rank each score came in"""
    rows, ranks = [], []
    for s in scores:
        if s < 1: ranks.append(0); continue
        i = 0
        while i < len(rows) and rows[i][0] >= s: i += 1
        if i >= cap: ranks.append(0); continue
        rows.insert(i, (s, ("note %d" % s)[:HS_NOTEB - 1]))
        del rows[cap:]
        ranks.append(i + 1)
    return rows, ranks


def says(r):
    """what the program printed: ([ranks], [(score, note)])"""
    out = r.said().split("\n")[1]
    ranks, rows = out.split("=")
    rows = [p.split("|") for p in rows.split(";") if p]
    return [int(x) for x in ranks.split()], [(int(s), n) for s, n in rows]


def t_table():
    """a few hundred scores through the program, against the rules in Python"""
    r, R = [], random.Random(29)
    runs = [[7], [3, 3, 3], [1, 2, 3, 4, 5], [5, 4, 3, 2, 1], [0, 9, 0],
            list(range(1, 12)), list(range(12, 0, -1)), [100] * 10]
    runs += [[R.randrange(0, 400) for _ in range(R.randrange(1, 12))] for _ in range(6)]
    for k, scores in enumerate(runs):
        p = Run(rig.READY, PROG_FILE, "hsprog t%d %s" % (k, " ".join(str(s) for s in scores))); p.ended()
        ranks, rows = says(p)
        want, wrank = table(scores)
        good = rows == want and ranks == wrank
        r.append((good, f"{len(scores)} scores: {len(rows)} rows, ranks {ranks}" +
                  ("" if good else f" -- wanted {wrank} and {want}, got {rows}")))
        if not good: break
        if k == 0:
            r.append((p.file("t0.hi").startswith(b"# CATG64 best scores: t0\n"),
                      "the file says whose table it is"))
        r.append(p.sane())
    return r


def t_text():
    """the file is text: written by hand it is read all the same, and what it writes comes back"""
    r = []
    p = Run(rig.READY, PROG_FILE, "hsprog two 50")
    p.ended()
    r.append((says(p)[1] == [(50, "note 50")], "a score, and the file is written"))
    one = p.file("two.hi")
    p = Run(rig.READY, PROG_FILE, "hsprog two 40")                       # the same machine: it read the file
    p.ended()
    r.append((says(p)[1] == [(50, "note 50"), (40, "note 40")], "and read again next time"))
    r.append((p.file("two.hi") == one + b"  40  note 40\n", f"a line a score: {p.file('two.hi')!r}"))
    return r


def t_hand():
    """a table written by hand, with odd spaces, comments and too many rows"""
    r = []
    p = Run(rig.READY, PROG_FILE, "hsprog hand 60"); p.ended()
    rows = says(p)[1]
    r.append((rows[:2] == [(900, "the best, by hand"), (300, "")],
              f"a hand-written table is taken as it is meant: {rows[:3]}"))
    r.append((len(rows) == HS_MAX, f"never more than {HS_MAX} rows: {len(rows)}"))
    r.append((all(n == "x" for _, n in rows[2:7]), f"a note is what follows the number: {rows[2:4]}"))
    return r


def t_saved():
    """the bytes a game puts by, and takes up again"""
    p = Run(rig.READY, SAVE_FILE, "savprog"); p.ended()
    said = p.said().split("\n")[1]
    return [(said == "has 0 / put 1 has 1 / got 32 CATGSAVE / dropped has 0",
             f"put by, found, read back, dropped: {said}"), p.sane()]


# ---------------------------------------------------------------------
# helix
# ---------------------------------------------------------------------
def bump(em, n=100): em.wr(em.lab["__TICKS"], 8, em.rd(em.lab["__TICKS"], 8) + n)


def away(p):
    """Esc, and helix is done"""
    p.em.type(b"\x1b"); p.wait(lambda: p.var("QUITS") == 1, chunk=20_000); p.ended()


def title(line="helix"):
    """helix, standing on its title screen"""
    p = Run(rig.READY, HELIX, line)
    p.set("SCDRAW", 0)                                    # (what the run before it left there)
    p.wait(lambda: p.var("SCDRAW") == p.at["TITLE"], chunk=20_000)
    return p


def play(p, key=b"x"):
    bump(p.em); p.em.type(key); p.wait(lambda: p.var("FRAMES") > 0, chunk=20_000)
    return p


def source(name):
    """a table of numbers out of helix.aa"""
    s = open(HELIX, encoding="utf-8").read()
    return [int(x) for x in re.search(r"^:%s\s+\.quad ([-\d ]+)" % name, s, re.M).group(1).split()]


def t_hard():
    """easy, normal and hard: on the command line, on the title screen, and what they change"""
    r, hp, ammo, pct, tgh, mult = [], *(source(n) for n in ("DHP", "DAMMO", "DPCT", "DTGH", "DMULT"))
    pace, bite, tough = source("PACE"), source("BITE"), source("TOUGH")
    for k, name in enumerate(("easy", "normal", "hard")):
        p = title("helix " + name)
        r.append((p.var("DIFF") == k and p.var("GENE") == 0, f"games/helix {name}: no file, and it is {name}"))
        play(p)
        r.append((p.var("HP") == hp[k] and p.var("MAXHP") == hp[k] and p.var("AMMO") == ammo[k],
                  f"{name} begins with {p.var('HP')} health and {p.var('AMMO')} antibodies"))
        got = [(C.s64(p.em.rd(a, 8)), C.s64(p.em.rd(a + 24, 8)))              # kind and health
               for a in range(THG, p.var("THEND"), TSZ)]
        want = [(kind, max(1, tough[kind] + tgh[k]) if tough[kind] else 0) for kind, _ in got]
        r.append((got == want and any(h for _, h in got),
                  f"and every virus on the level takes {['one hit fewer', 'the hits it is written with', 'one hit more'][k]}"
                  + ("" if got == want else f": {got[:4]} wanted {want[:4]}")))
        away(p)
    p = title()
    for key, k in ((b"1", 0), (b"3", 2), (b"2", 1)):
        bump(p.em); p.em.type(key)
        p.wait(lambda: p.var("DIFF") == k, chunk=20_000)
        r.append((p.var("DIFF") == k, f"{key.decode()} on the title screen: {('easy', 'normal', 'hard')[k]}"))
    play(p)                                               # normal, as 2 asked
    kinds = [1, 2, 3]
    got = [(p.var("PACE", i), p.var("BITE", i), p.var("TOUGH", i)) for i in kinds]
    r.append((got == [(pace[i], bite[i], tough[i]) for i in kinds], "the tables themselves do not change"))
    worth = []
    for i in kinds:                                       # what the game works them out to be
        worth.append((max(1, pace[i] * pct[1] // 100), max(1, bite[i] * pct[1] // 100), max(1, tough[i] + tgh[1])))
    r.append((worth == [(pace[i], bite[i], tough[i]) for i in kinds], "normal is the plain speed, bite and hits"))
    r.append((p.var("SCORE") == 0, "and nothing is scored yet"))
    away(p)
    r.append((mult == [1, 2, 4], f"a game counts {mult[0]}, {mult[1]} and {mult[2]} times"))
    return r


def t_record():
    """the score of a game that ends goes in the table, counted as hard as it was played"""
    r = []
    p = play(title("helix hard"))
    p.set("SCORE", 70); p.set("KILLS", 7); p.set("LEVEL", 2)
    p.set("ENDED", 1)                                     # you are infected
    p.wait(lambda: p.var("SCDRAW") == p.at["DEADSC"], chunk=20_000)
    r.append((p.var("RANK") == 1 and p.file("helix.hi") == b"# CATG64 best scores: helix\n  280  hard, level 2\n",
              f"hard counts four times: {p.file('helix.hi')!r} (rank {p.var('RANK')})"))
    bump(p.em); p.em.type(b"\x1b"); p.ended()
    r.append(("score 280 -- number 1 of the best" in p.said(), f"and it says so: {p.said().splitlines()[-2]}"))
    p = play(title("helix easy"))
    p.set("SCORE", 70); p.set("ENDED", 1)
    p.wait(lambda: p.var("SCDRAW") == p.at["DEADSC"], chunk=20_000)
    r.append((p.var("RANK") == 2 and b"\n  70  easy, level 1\n" in p.file("helix.hi"),
              f"easy counts once, and comes second: {p.file('helix.hi')!r}"))
    bump(p.em); p.em.type(b"\x1b"); p.ended()
    return r


def t_putby():
    """a game put by on the disk, and taken up again"""
    r = []
    p = play(title("helix 2"))
    p.set("SCORE", 70); p.set("KILLS", 7); p.set("HP", 44); p.set("AMMO", 11)
    p.em.type(b"p"); p.wait(lambda: p.var("SCDRAW") == p.at["PAUSESC"], chunk=20_000)
    bump(p.em); p.em.type(b"s"); p.ended()
    r.append((len(p.file("helix.sav")) == 160 and p.var("SAVEDQ") == 1,
              f"S on the pause screen: {len(p.file('helix.sav'))} bytes on the disk"))
    r.append(("the game is on the disk" in p.said(), "and it says where it went"))
    p = title()
    bump(p.em); p.em.type(b"r"); p.wait(lambda: p.var("FRAMES") > 0, chunk=20_000)
    got = [p.var(n) for n in ("LEVEL", "HP", "AMMO", "KILLS", "SCORE", "DIFF")]
    r.append((got == [2, 44, 11, 7, 70, 1], f"R on the title screen takes it up again: {got}"))
    r.append((p.file("helix.sav") == b"", "and the disk does not hold it twice")) 
    away(p)
    p = play(title("helix dna/small/" + GENE))                       # a game whose levels are a gene's
    p.em.type(b"p"); p.wait(lambda: p.var("SCDRAW") == p.at["PAUSESC"], chunk=20_000)
    bump(p.em); p.em.type(b"s"); p.ended()
    p = title()
    bump(p.em); p.em.type(b"r"); p.wait(lambda: p.var("FRAMES") > 0, chunk=20_000)
    name = p.bytes("GM_NAME", 88).split(b"\0")[0].decode()
    r.append((p.var("GENE") == 1 and name == "dna/small/" + GENE and p.var("GM_LEN") > 0,
              f"the gene its levels were made of comes back with it: {name}"))
    away(p)
    p = title()
    bump(p.em); p.em.type(b"r")
    for _ in range(40): p.em.go(500_000)                             # and no game begins
    r.append((p.var("FRAMES") == 0 and p.var("SCDRAW") == p.at["TITLE"],
              "with nothing put by, R leaves the title screen up"))
    bump(p.em); p.em.type(b"\x1b"); p.ended()
    return r


def t_scores():
    """the scores program reads every table there is"""
    r = []
    p = Run(rig.READY, SCORES, "scores"); p.ended()
    said = p.said()
    r.append((said.count("nothing yet") == 5, f"with no game played, every table is empty: {said.count('nothing yet')}"))
    r.append(("helix\n" in said and "codonfall\n" in said and "arcade-climb\n" in said,
              "scores: every game it knows, one after the other"))
    r.append(p.sane())
    p = Run(rig.READY, SCORES, "scores hand"); p.ended()
    r.append(("hand\n" in p.said() and "900" in p.said(), "scores NAME: a game it was never told about"))
    p = Run(rig.READY, SCORES, "scores clear hand"); p.ended()
    r.append(("is empty now" in p.said() and p.file("hand.hi").count(b"\n") == 1, "scores clear NAME empties it"))
    p = Run(rig.READY, SCORES, "scores clear"); p.ended()
    r.append(("which game?" in p.said(), "and asks which, when it is not told"))
    return r


def t_games():
    """codonfall and the arcade: a game that ends writes its own table"""
    r = []
    g = Run(rig.READY, CODONFALL, "codonfall")
    g.blind().em.blind[g.at["CF_DRAW"]] = 0
    g.frames(2); g.set("CF_HOLD", 1)
    g.em.wr(CF_CELLS + 6, 1, 1)                           # a base in the way where the next one starts
    g.set("SCORE", 240); g.set("CF_LEVEL", 3); g.set("CF_RUN", 21)
    g.em.type(b" "); g.wait(lambda: g.var("MODE") == 2, chunk=800); g.frames(2)   # (and to the end of the tick)
    r.append((g.var("CF_RANK") == 1 and b"  240  level 3, 21 codons\n" in g.file("codonfall.hi"),
              f"codonfall: {g.file('codonfall.hi')!r}"))
    g.em.type(b"\x1b"); g.ended()
    g = Run(rig.READY, ARCADE, "arcade")
    g.blind().em.blind[g.at["DRAW"]] = 0
    g.frames(2); g.set("AR_HOLD", 1)
    n = g.var("AR_KEYN"); g.set("AR_UPTO", 0)
    g.em.type(b"1"); g.wait(lambda: g.var("AR_KEYN") > n, chunk=800)
    g.set("SCORE", 310); g.set("LIVES", 1); g.set("LEVEL", 2)
    g.set("WA_WAIT", 0); g.set("WA_BY", 194 * 256); g.set("WA_VY", 400)   # the ball is past the paddle
    g.set("AR_UPTO", g.var("TICKN") + 1); g.wait(lambda: g.var("MODE") == 3, chunk=800); g.frames(2)
    r.append((g.var("AR_RANK") == 1 and b"  310  level 2" in g.file("arcade-wall.hi"),
              f"arcade, the wall: {g.file('arcade-wall.hi')!r}"))
    r.append((g.var("AR_BEST") == 310, "and the menu knows what it stands at"))
    g.em.type(b"\x1b"); g.em.type(b"\x1b"); g.ended()
    return r


def t_twins():
    """the same include lies in both folders, because a program's includes go beside it"""
    a, b = open(INC, "rb").read(), open(GINC, "rb").read()
    return [(a == b, f"examples/apps/hiscore.inc and examples/apps/games/hiscore.inc are the same {len(a)} bytes")]


def t_asm(): return rig.builds(rig.READY, "scores")


HAND = (b"# a table written by hand\n"
        b"   900   the best, by hand\n"
        b"300\n"
        b"\t250 x\n  200 x\nnonsense, no number at all\n  150 x\n  120 x\n  100 x\n"
        b"  90  x\n  80  x\n  70  x\n")


def boot():
    d = tempfile.mkdtemp(prefix="scoretest")
    shutil.copy(INC, d)
    global PROG_FILE, SAVE_FILE
    PROG_FILE = os.path.join(d, "hsprog.aa")
    with open(PROG_FILE, "w") as f: f.write(PROG)
    SAVE_FILE = os.path.join(d, "savprog.aa")
    with open(SAVE_FILE, "w") as f: f.write(SAVEPROG)
    files = {"hand.hi": HAND, "dna/small/" + GENE: open(os.path.join(SMALL, GENE), "rb").read()}
    rig.READY = rig.ready([PROG_FILE, SAVE_FILE, HELIX, SCORES, CODONFALL, ARCADE], files,
                          video=(160, 128), sources=("scores.aa", "hiscore.inc"))


SAVEPROG = '''  MAIN B
.include "hiscore.inc"
:MAIN
  &"sv" HS_GAME C
  "has " HS_HAS C PUTN
  " / put " &"CATGSAVE" K 32 HS_PUT C PUTN
  " has " HS_HAS C PUTN
  " / got " SVB K 32 HS_GET C PUTN " " SVB PUTS
  HS_DROP C
  " / dropped has " HS_HAS C PUTN CR R
.align 8
:SVB .zero 64
'''

if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
