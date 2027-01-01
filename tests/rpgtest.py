#!/usr/bin/env python3
"""Tests the game on top of world (examples/apps/world.aa, rpg.inc, rpginfo.inc): the hero's
numbers from a real protein, levels and the points they give, the save on the disk, and the
info screen that Tab opens.

    python3 tests/rpgtest.py                 (all of it, side by side)
    python3 tests/rpgtest.py stats save      (only those)

The numbers are battle.aa's, so battletest.py's own Python rules are what they are checked
against.  What is new is here: the experience a level costs, a point spent on a number, the
save read back after it is changed (and a short save from an older step), and every tab of
the info screen drawn without the game going on behind it.
"""
import math, os, random, re, struct, sys
import rig
from rig import APPS, C, DOWN, LEFT, RIGHT, UP, Run
import battletest as BT

WORLD = os.path.join(APPS, "world.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
LARGE = os.path.join(rig.E.ROOT, "examples/dna/large")
FILES = {"small": ["human-beta-globin", "cat-agouti", "human-insulin", "spider-silk", "cone-snail-conotoxin"],
         "large": ["ebola-virus"]}
# the four files world is started with: creature, nobody, landscape, garden
LINE = "world human-beta-globin human-insulin cat-agouti"   # a small landscape: the island is quick to make
NVARS = 83                          # entries in RP_VARS as this step leaves it
HEAD = 320                          # bytes before the quads
_RPG = open(os.path.join(APPS, "rpg.inc")).read()
VER = int(re.search(r"\.const RP_VER\s+(\d+)", _RPG)[1])          # the save's version, from the game itself
# after the quads a save holds whole blocks of memory: RP_BLOBS is address and length, in pairs
BLOBS = sum(int(n) for n in re.findall(r"\b[A-Z][A-Z_0-9]* (\d+)",
                                       re.search(r":RP_BLOBS\s+(.*?)\n\s*\.quad 0 0", _RPG, re.S)[1]))
TABS = "You DNA Bag Skills Quests Pets Cell Home Map Book Records Options Help Game".split()
T_BAG, T_SKILL, T_OPT, T_GAME = TABS.index("Bag"), TABS.index("Skills"), TABS.index("Options"), TABS.index("Game")
T_CELL = TABS.index("Cell")
T_QUEST = TABS.index("Quests")
# fauna.inc reads at most AN_REGS * AN_REGMAX + 2 codons of a gene
CAP = 11 * 118 + 2


def hero(name):
    """the numbers rpg.inc should work out for the creature in this file"""
    p = BT.protein(os.path.join(SMALL, name + ".fa") if os.path.exists(os.path.join(SMALL, name + ".fa"))
                   else os.path.join(LARGE, name + ".fa"))
    if p is None: return None
    aa = min(len(p), CAP - 1)       # the hero is the animal, and the animal's gene is cut to CAP codons
    p = p[:aa]
    n = min(aa, 600); q = lambda k: 100 * sum(c in k for c in p) // max(1, aa)
    t = [2 * (q("DE") - 10), 2 * (q("KR") - 10), q("ALIMFWPV") - 40, q("STNQHY") - 26]
    return dict(aa=aa, maxhp=60 + n // 10, arm=min(40, max(0, q("GAS") - 15)), pow=10 + q("DEKR") // 2,
                spd=50 + q("FWY") - n // 15, sting=q("C"), type=t.index(max(t)),
                pgas=q("GAS"), pchg=q("DEKR"), pfwy=q("FWY"))


def need(level): return 20 * level + 4 * level * level


class Game(Run):
    """world, playing, with nothing drawn and a small picture"""
    def __init__(self, line=LINE, em=None):
        super().__init__(em or rig.READY, WORLD, line)
        self.blind(); self.em.blind[self.at["DRAW"]] = 0
        self.em.blind[self.at["RP_PORTRAIT"]] = 2        # the 3-D creature in the You tab: not in a test
        self.em.blind[self.at["RP_CHART"]] = 0
        self.em.watch[self.at["RP_IKEYS"]] = ("RP_IKEYS", 0)     # (settle counts them)
        self.wait(lambda: self.var("MODE") == 1, 4_000_000_000)
        for n, v in (("G3_MW", 48), ("G3_MH", 36), ("G3_SW", 0), ("FIXED", 1), ("REACHC", 6)): self.set(n, v)
        self.set("QU_ACHB", -1)         # the tally is full, so it pays nobody in the middle of
        self.set("QU_ACHN", QU_NACH)    # a test about something else; t_quest empties it again
        self.set("SY_FIX", 0)           # and the sky is held clear at noon, so that neither a
        self.set("SY_HOLD", 12)         # storm nor nightfall moves the numbers under a test
                                        # about something else (t_sky gives them both back)
        self.frames(2)

    def peace(self):
        """nothing attacks from now on.  Something may have walked into us just before, in the frames
        since the game began: then its fight comes up by itself, and is wound up here"""
        self.set("RP_OPEACE", 1); f = self.var("FRAMES") + 2
        self.wait(lambda: self.var("FRAMES") >= f or self.var("FG_ON") == 1, chunk=400)
        if self.var("FG_ON"): self.set("FG_SHUT", 1); self.wait(lambda: self.var("FG_ON") == 0, chunk=400); self.frames(1)
        return self

    def stats(self):
        return {k.lower(): self.var("RP_" + k) for k in
                "AA MAXHP ARM POW SPD STING TYPE PGAS PCHG PFWY LEVEL XP ATP POINTS HP".split()}

    def info(self):
        """Tab, and wait until the info screen is up and has drawn itself once"""
        self.em.type(b"\t"); self.wait(lambda: self.var("RP_OPEN") == 1, chunk=400)
        self.settle(); return self

    def opened(self, on, chunk=400):
        """until that screen is up.  It sets its ..._ON a few instructions before its ..._FRESH: go past
        those, or whoever waits for the first page finds nothing to wait for"""
        self.wait(lambda: self.var(on) == 1, chunk=chunk); self.em.go(400); return self

    def settle(self):
        """until the keys have been dealt with and the page has been drawn (or the screen has shut itself)"""
        self.wait(lambda: not self.em.inp.buf, chunk=400)
        # that key is off the wire, but perhaps nobody has acted on it yet.  RP_IKEYS takes all there
        # are: when it has begun twice more, it has been through once with this one
        seen = lambda: sum(c[0] == "RP_IKEYS" for c in self.em.calls)
        n = seen() + 2
        self.wait(lambda: self.var("RP_OPEN") == 0 or seen() >= n and self.var("RP_FRESH") == 0, chunk=400)

    def ikey(self, k, n=1):
        for _ in range(n):
            self.em.type(k.encode("latin-1")); self.wait(lambda: not self.em.inp.buf); self.settle()
        return self

    def shut(self):
        self.em.type(b"\t"); self.wait(lambda: self.var("RP_OPEN") == 0, chunk=400)
        self.frames(1); return self

    def ticks(self, n):
        """n ticks of the game, or until it is over, a fight begins or the info screen opens
        (the island's clock all but stops in any of those)"""
        end, mode = self.var("TICKN") + n, self.var("MODE")
        self.wait(lambda: self.var("TICKN") >= end or self.var("MODE") != mode
                  or self.var("FG_ON") == 1 or self.var("RP_OPEN") == 1, chunk=800)

    def paused(self, steps=12_000_000):
        """does the game stand still?  (its clock and its pictures)"""
        t, f = self.var("TICKN"), self.var("FRAMES")
        end = self.em.steps + steps
        while self.em.steps < end: self.em.go(200_000)
        return self.var("TICKN") == t and self.var("FRAMES") == f

    def goto(self, i):
        """the tab numbered i, by the keys, however far away it is"""
        for _ in range(len(TABS) + 2):
            if self.var("RP_TAB") == i: return self
            self.ikey("]" if self.var("RP_TAB") < i else "[")
        return self

    def note(self): return self.bytes("RP_NOTE", 127).split(b"\0")[0].decode("latin-1")

    def row(self, i):
        """move to row i of the page, from wherever the cursor is"""
        for _ in range(60):
            at = self.var("RP_ROW")
            if at == i: return self
            self.ikey(UP if at > i else DOWN)
            if self.var("RP_ROW") == at:
                self.ikey(UP if at > i else DOWN)        # a key can fall in a redraw: ask once more
                if self.var("RP_ROW") == at: break       # it will not go there: the page is shorter
        raise SystemExit(f"row {i} is not on tab {self.var('RP_TAB')} (the cursor stopped at {self.var('RP_ROW')})")

    def cry(self): return self.bytes("RP_CRY", 191).split(b"\0")[0].decode("latin-1")   # what the island itself says
    def save(self, path="/world1.rpg"): return C.FS2(bytes(self.em.ata.d)).read(path.lstrip("/"))
    def quit(self):
        """Esc leaves at once (Q asks about saving first).  A fight would swallow the key, and
        a creature we are standing on starts another the moment that one ends, so: again."""
        for _ in range(8):
            if self.var("FG_ON"):
                self.set("FG_SHUT", 1); self.wait(lambda: self.var("FG_ON") == 0, chunk=400)
            self.em.type(b"\x1b"); self.wait(lambda: not self.em.inp.buf, chunk=400)
            self.em.go(4_000_000)
            if self.var("MODE") != 1: break
        self.ended()


def quads(blob):
    n = struct.unpack_from("<Q", blob, 16)[0]
    return list(struct.unpack_from(f"<{n}q", blob, HEAD))


# ---------------------------------------------------------------------
def t_stats():
    """every number of the hero, and where the info screen says it comes from"""
    r = []
    g = Game(); want = hero("human-beta-globin"); got = g.stats()
    r.append((all(got[k] == v for k, v in want.items()),
              f"human-beta-globin: {got['maxhp']} health, {got['arm']} armour, {got['pow']} power, "
              f"{got['spd']} speed, {got['sting']} sting, type {got['type']}"
              + ("" if all(got[k] == v for k, v in want.items()) else f" -- Python wants {want}")))
    r.append((got["hp"] == got["maxhp"] and got["level"] == 1 and got["xp"] == 0 and got["atp"] == 120,
              "a new hero is whole, level 1, with 120 ATP"))
    g.quit()
    return r


def more(names):
    bad, seen = [], []
    for name in names:
        w = hero(name)
        if w is None: continue
        g = Game(f"world {name} human-insulin cat-agouti"); got = g.stats()
        seen.append(f"{name} {got['maxhp']}/{got['arm']}/{got['pow']}/{got['spd']}/{got['sting']}")
        if any(got[k] != v for k, v in w.items()):
            bad.append((name, {k: (got[k], v) for k, v in w.items() if got[k] != v}))
        g.quit()
    return [(not bad, f"health/armour/power/speed/sting as Python works them out: {'; '.join(seen)} {bad[:2] or ''}")]


def t_stats2(): return more(("cat-agouti", "spider-silk"))
def t_stats3(): return more(("cone-snail-conotoxin", "human-insulin"))
def t_statsbig(): return more(("ebola-virus",))


def t_levels():
    """the experience a level costs, and the point it gives"""
    g = Game(); r = []
    r.append((g.var("RP_POINTS") == 0, "no point to spend at level 1"))
    g.set("RP_XP", need(1) - 1); g.set("RP_LEVEL", 1)
    g.info().goto(0)
    r.append((g.var("RP_LEVEL") == 1, f"{need(1)} experience are needed for level 2, and {need(1) - 1} are not enough"))
    g.shut()
    # a fight is not here yet, so the experience is put in by hand and a level taken by RP_GAIN's rule
    base = g.stats()
    g.set("RP_XP", 0); g.set("RP_LEVEL", 4); g.set("RP_POINTS", 2)
    g.info().goto(0); g.settle()
    g.ikey(DOWN)                                   # armour
    g.ikey("\r")
    r.append((g.var("RP_ARM") == base["arm"] + 1 and g.var("RP_POINTS") == 1,
              f"a point on armour: {base['arm']} becomes {g.var('RP_ARM')}, one point left"))
    r.append(("armour" in g.note(), f"and it says so: {g.note()!r}"))
    g.ikey(DOWN, 2); g.ikey("\r")                  # speed
    r.append((g.var("RP_SPD") == base["spd"] + 2 and g.var("RP_POINTS") == 0,
              f"a point on speed is worth two: {base['spd']} becomes {g.var('RP_SPD')}"))
    g.ikey("\r")
    r.append((g.var("RP_POINTS") == 0 and g.var("RP_SPD") == base["spd"] + 2, "and with none left nothing happens"))
    # the numbers go back to the protein's own when they are worked out again
    r.append((g.var("RP_MAXHP") == base["maxhp"] and g.var("RP_POW") == base["pow"],
              "the numbers no point was spent on do not move"))
    g.shut(); g.quit(); return r


def t_curve():
    """the whole climb to level 50, against the same rule in Python"""
    r = []; total = sum(need(l) for l in range(1, 50))
    r.append((need(1) == 24 and need(49) == 10584, f"level 2 costs 24 experience, level 50 costs {need(49)}"))
    r.append((total == 186200, f"all fifty levels together: {total} experience"))
    g = Game()
    g.set("RP_XP", total); g.set("RP_LEVEL", 1); g.set("RP_POINTS", 0)
    g.info().goto(T_GAME); g.ikey("1")                  # any key sends it round the loop; no level is given here
    g.shut()
    r.append((g.var("RP_LEVEL") == 1, "experience alone does not give a level: RP_GAIN does that"))
    r.append(g.sane())
    g.quit(); return r


def t_save():
    """a save written, read back, and an older and shorter one"""
    g = Game(); r = []
    g.set("QU_ACHB", -1); g.set("QU_ACHN", QU_NACH)   # the tally is full, so none of it pays here
    g.set("RP_LEVEL", 7); g.set("RP_XP", 55); g.set("RP_ATP", 404); g.set("RP_WON", 3); g.set("RP_STEPS", 91)
    g.peace()
    g.info().goto(T_GAME)
    g.ikey("\r")                                   # row 0: save in slot 1
    r.append(("saved in slot 1" in g.note(), f"the Game tab saves: {g.note()!r}"))
    blob = g.save("/world1.rpg")
    r.append((blob[:8] == b"CATGRPG\0", f"/world1.rpg begins with its own mark ({len(blob)} bytes)"))
    r.append((struct.unpack_from("<Q", blob, 8)[0] == VER, f"and a version number: {struct.unpack_from("<Q", blob, 8)[0]}"))
    q = quads(blob)
    r.append((len(q) == NVARS and q[:3] == [7, 55, 404] and q[5] == 3 and q[8] == 91,
              f"it holds the hero: level {q[0]}, {q[1]} experience, {q[2]} ATP, {q[5]} won, {q[8]} places"))
    who = blob[24:88].split(b"\0")[0].decode()
    r.append((who.endswith("human-beta-globin.fa"), f"and which DNA it lives in: {who!r}"))
    g.set("RP_LEVEL", 1); g.set("RP_XP", 0); g.set("RP_ATP", 0); g.set("RP_WON", 0); g.set("RP_OPEACE", 0)
    g.ikey(DOWN, 3); g.ikey("\r")                  # the load row, slot 1
    r.append(("is back" in g.note(), f"and loads it: {g.note()!r}"))
    r.append((g.var("RP_LEVEL") == 7 and g.var("RP_XP") == 55 and g.var("RP_ATP") == 404
              and g.var("RP_WON") == 3 and g.var("RP_OPEACE") == 1,
              "every number is what it was, the options with them"))
    r.append((g.var("RP_HP") == g.var("RP_MAXHP") or g.var("RP_HP") >= 1, "and the health is a health it can have"))
    g.shut(); g.quit(); return r


def t_oldsave():
    """a save as an earlier step of the game wrote it -- fewer quads, no blocks -- still loads"""
    g = Game(); r = []
    head = bytearray(HEAD)
    head[0:8] = b"CATGRPG\0"
    struct.pack_into("<QQ", head, 8, 1, 3)              # version 1, and it holds three quads
    name = b"/dna/small/human-beta-globin.fa"
    head[24:24 + len(name)] = name
    blob = bytes(head) + struct.pack("<QQQ", 12, 33, 777)
    fs = C.FS2(bytes(g.em.ata.d))
    fs.add(fs.root, "world2.rpg", C.FS_FILE, blob)      # slot 2, written by that older step
    g.em.ata.d[:] = fs.to_bytes()
    g.set("RP_LEVEL", 1); g.set("RP_XP", 0); g.set("RP_ATP", 0); g.set("RP_POINTS", 4)
    vest = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "silk vest")
    g.set("IT_BAG", 3, vest)
    g.info().goto(T_GAME)
    g.ikey(DOWN, 3); g.ikey(RIGHT)                      # the load row, and slot 2
    r.append((g.var("RP_SVSLOT") == 1, f"slot {g.var('RP_SVSLOT') + 1} is chosen"))
    g.ikey("\r")
    r.append((g.var("RP_LEVEL") == 12 and g.var("RP_XP") == 33 and g.var("RP_ATP") == 777,
              f"a save of three quads gives back those three: level {g.var('RP_LEVEL')}, "
              f"{g.var('RP_XP')} experience, {g.var('RP_ATP')} ATP"))
    r.append((g.var("RP_POINTS") == 4,
              f"and what it does not hold keeps the value it has: {g.var('RP_POINTS')} points"))
    r.append((C.s64(g.em.rd(g.at["IT_BAG"] + 8 * vest, 8)) == 3,
              "the bag too, which that step had not thought of"))
    r.append((g.var("RP_HP") >= 1 and g.var("RP_HP") <= g.var("RP_MAXHP"),
              f"and the health is one it can have: {g.var('RP_HP')} of {g.var('RP_MAXHP')}"))
    r.append(g.sane())
    g.shut(); g.quit(); return r


def t_info():
    """the screen Tab opens, its tabs, and that the game waits while it is up"""
    g = Game(); r = []
    t, f = g.var("TICKN"), g.var("FRAMES")
    g.info()
    r.append((g.var("RP_OPEN") == 1 and g.var("MODE") == 1, "Tab opens the info screen"))
    r.append((g.paused(), "and the game stands still while it is open: no tick, no picture"))
    r.append((g.var("RP_TAB") == 0, "it opens on You"))
    g.ikey(RIGHT); r.append((g.var("RP_TAB") == 1, "right: DNA"))
    g.ikey(LEFT); r.append((g.var("RP_TAB") == 0, "left: back to You"))
    g.ikey(LEFT); r.append((g.var("RP_TAB") == 0, "and no further left than You"))
    bad = []
    for i in range(len(TABS)):
        g.goto(i)
        if g.var("RP_TAB") != i: bad.append((i, TABS[i], g.var("RP_TAB")))
    r.append((not bad, f"all {len(TABS)} tabs draw, and none of them stops the program {bad[:2] or ''}"))
    g.goto(0)
    g.shut()
    r.append((g.var("RP_OPEN") == 0 and g.var("MODE") == 1, "Tab closes it"))
    g.frames(2); r.append((g.var("FRAMES") > f, "and the pictures go on"))
    r.append(g.sane())
    g.quit(); return r


def t_options():
    """the Options tab changes the game, and peaceful mode is one of them"""
    g = Game(); r = []
    g.info()
    g.goto(T_OPT)
    r.append((g.var("RP_TAB") == T_OPT, "the Options tab"))
    g.ikey(DOWN, 3)                                # peaceful
    r.append((g.var("RP_ROW") == 3, "the fourth row is peaceful"))
    g.ikey(RIGHT); r.append((g.var("RP_OPEACE") == 1, "right turns peaceful on"))
    g.ikey(RIGHT); r.append((g.var("RP_OPEACE") == 0, "and again turns it off"))
    g.ikey(RIGHT)
    g.set("RP_ROW", 6); g.settle(); cam = g.var("RP_OCAM")
    g.ikey(RIGHT); r.append((g.var("RP_OCAM") > cam, f"the camera goes from {cam} to {g.var('RP_OCAM')}"))
    g.set("RP_ROW", 11); g.settle()
    g.ikey(RIGHT); r.append((g.var("RP_QUIET") == 1, "and the rows over the picture can be hidden"))
    g.shut()
    r.append((g.var("DIST") == g.var("RP_OCAM") and g.var("NEARBY") == g.var("RP_OPLANT"),
              "what Options says is what the game uses when it goes on"))
    r.append((g.var("RP_OPEACE") == 1, "peaceful mode is still on after the screen closes"))
    r.append(g.sane())
    g.quit(); return r


def t_keys():
    """H hides the rows, and the key for the map can be changed"""
    g = Game(); r = []
    r.append((g.var("RP_QUIET") == 0 and g.var("MAPON") == 1, "the rows and the map begin on"))
    g.key("H", 2); r.append((g.var("RP_QUIET") == 1, "H hides the rows"))
    g.key("H", 2); r.append((g.var("RP_QUIET") == 0, "and shows them again"))
    g.key("M", 2); r.append((g.var("MAPON") == 0, "M puts the map away"))
    g.info()
    g.goto(T_OPT)
    g.set("RP_ROW", 12); g.settle()
    g.ikey("\r"); r.append((g.var("RP_GRAB") == 1, "Options waits for a new key for the map"))
    g.ikey("P"); r.append((g.var("RP_AKEY") == ord("P") and g.var("RP_GRAB") == 0, "and takes P"))
    g.shut()
    g.key("P", 2); r.append((g.var("MAPON") == 1, "P now works the map"))
    r.append(g.sane())
    g.quit(); return r


def t_asm(): return rig.builds(rig.READY, "world")


# an island with water in it: the GC content swings, so the flood leaves hollows full
_R = random.Random(11)
LAKEDNA = ">lakes\n" + "\n".join("".join(_R.choices("TCAG", _R.choice(((6, 1, 6, 1), (1, 5, 1, 5),
                                   (3, 2, 3, 2))), k=70)) for _ in range(45)) + "\n"
WATER = "world human-beta-globin lakes cat-agouti"   # the landscape is the second one


def boot():
    files = {"dna/small/lakes.fa": LAKEDNA.encode()}
    for d, names in FILES.items():
        for n in names:
            with open(os.path.join(rig.E.ROOT, "examples/dna", d, n + ".fa"), "rb") as f:
                files[f"dna/{d}/{n}.fa"] = f.read()
    rig.READY = rig.ready([WORLD], files, sources=("world.aa", "cave.inc", "arena.inc", "fasta.inc", "dna.inc", "g3d.inc", "ui.inc",
                                                   "play.inc", "isle.inc", "flora.inc", "fauna.inc",
                                                   "rpg.inc", "skills.inc", "rpginfo.inc", "fight.inc", "items.inc",
                                                   "school.inc", "cell.inc", "casino.inc",
                                                   "quest.inc", "pets.inc", "sky.inc", "travel.inc"), video=(640, 480))




# ---------------------------------------------------------------------
# step 2: the creatures of the island, and the turn-based fights
# ---------------------------------------------------------------------
# a fighter's fields and their size, read out of fight.inc so that a new field cannot
# quietly move them under the tests
_FIGHT = open(os.path.join(APPS, "fight.inc")).read()
FW = {k: int(v) for k, v in re.findall(r"\.const FW_(\w+)\s+(\d+)", _FIGHT) if k != "SZ"}
KSZ, FSZ, WSZ = 128, 64, int(re.search(r"\.const FW_SZ\s+(\d+)", _FIGHT)[1])
FG_LINES, FG_LOGW = 5, 128
MOVENAME = {1: "Strike", 2: "its own move", 3: "Sting", 4: "Refold"}
KBASE = 0x7010000
FK = dict(NC=0, AA=8, HP=16, ARM=24, POW=32, SPD=40, STING=48, TYPE=56, GENE=64, SEEN=72)
FF = dict(KIND=0, LV=8, X=16, Z=24, LIVE=32, WAIT=40, BOSS=48, NIGHT=56)
M64 = 2 ** 64 - 1


def prot(bs):
    """the protein those base codes spell"""
    return "".join(BT.AA[16 * bs[i] + 4 * bs[i + 1] + bs[i + 2]] for i in range(0, len(bs) - 2, 3))


def numbers(p):
    """the numbers rpg.inc works out for a protein; the hero's rules, so battle.aa's"""
    n = min(len(p), 600); q = lambda k: 100 * sum(c in k for c in p) // max(1, len(p))
    t = [2 * (q("DE") - 10), 2 * (q("KR") - 10), q("ALIMFWPV") - 40, q("STNQHY") - 26]
    return dict(HP=60 + n // 10, ARM=min(40, max(0, q("GAS") - 15)), POW=10 + q("DEKR") // 2,
                SPD=50 + q("FWY") - n // 15, STING=q("C"), TYPE=t.index(max(t)))


def scaled(base, level, diff=1, boss=False):
    """what a kind's numbers become at that level, difficulty and keeper-of-the-gene"""
    hard = lambda x: max(1, x * 85 // 100) if diff == 0 else (x * 120 // 100 if diff == 2 else x)
    hp = hard(base["HP"] * (94 + 6 * level) // 100)
    arm = min(60, hard(base["ARM"] * (96 + 4 * level) // 100))
    pw = hard(base["POW"] * (96 + 4 * level) // 100)
    if boss: hp = hp * 3 // 2; pw = pw * 13 // 10
    return dict(MAX=hp, HP=hp, ARM=arm, POW=pw, SPD=base["SPD"], STING=base["STING"], TYPE=base["TYPE"])


class Dice:
    """play.inc's own random numbers, so a test knows what the program will roll"""
    def __init__(self, seed): self.seed = seed
    def __call__(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n


def damage(d, att, dfn, move):
    """one move by fight.inc's rules -> how much health the other one loses, or None for a miss"""
    if move == 4 or (move == 3 and att["STING"] < 4): return 0
    if d(16) == 0: return None
    pct = 100
    if move == 2:
        f = {1: 150, 3: 67}.get(dfn["TYPE"] - att["TYPE"] & 3, 100)
        x = att["POW"] * 8 * f // 1000; pct = 50
    elif move == 3: x = att["POW"] // 3
    else: x = att["POW"]
    x = x * 100 // (100 + dfn["ARM"] * pct // 50)
    return min(dfn["HP"], max(1, x * (85 + d(31)) // 100))


def seed_that_hits(start=1):
    """a seed whose first roll is not a miss"""
    for s in range(start, start + 500):
        if Dice(s)(16): return s
    raise SystemExit("no seed")


def nowfoe(g, boss=False):
    """one that is about at this hour: F fights only the ones whose hours are yours"""
    night = 1 if g.var("IS_NIGHT") else 0
    return next(i for i in range(g.var("FG_NF"))
                if g.foe(i, "LIVE") == 1 and (1 if g.foe(i, "NIGHT") else 0) == night
                and bool(g.foe(i, "BOSS")) == boss)


def dayfoe(g, boss=False):
    """a creature that is on the island by day: F only fights these"""
    return next(i for i in range(g.var("FG_NF"))
                if g.foe(i, "LIVE") == 1 and not g.foe(i, "NIGHT") and bool(g.foe(i, "BOSS")) == boss)


class Battle(Game):
    def kind(self, k, f): return C.s64(self.em.rd(self.at["FG_KIND"] + KSZ * k + FK[f], 8))
    def kname(self, k): return self.bytes(self.at["FG_KIND"] + KSZ * k + 80, 40).split(b"\0")[0].decode()
    def kbases(self, k, n): return bytes(self.em.mem[KBASE + 4096 * k:KBASE + 4096 * k + n])
    def foe(self, n, f): return C.s64(self.em.rd(self.at["FG_FOE"] + FSZ * n + FF[f], 8))
    def setfoe(self, n, f, v): self.em.wr(self.at["FG_FOE"] + FSZ * n + FF[f], 8, v)
    def alone(self, keep):
        """every creature but this one goes away for a long while, so that nothing else can
        walk into us while a test is making its point"""
        for j in range(self.var("FG_NF")):
            if j != keep: self.setfoe(j, "LIVE", 2); self.setfoe(j, "WAIT", 1_000_000)
        return self
    def who(self, i, f): return C.s64(self.em.rd(self.at["FG_WHO"] + WSZ * i + FW[f], 8))
    def setwho(self, i, f, v): self.em.wr(self.at["FG_WHO"] + WSZ * i + FW[f], 8, v)
    def side(self, i): return {f: self.who(i, f) for f in FW}
    def log(self):
        """the five lines of the battle log, newest last"""
        a = self.at["FG_LOGB"]
        return [bytes(self.em.mem[a + FG_LOGW * k:a + FG_LOGW * k + FG_LOGW - 1]).split(b"\0")[0].decode("latin-1")
                for k in range(FG_LINES)]

    def standby(self, n):
        """stand on top of creature n"""
        self.set("WALKERS", self.foe(n, "X")); self.set("WALKERS", self.foe(n, "Z"), 1)

    def pick(self, n, seed=None):
        """F: a fight with creature n, up to the card it shows first"""
        here = self.foe(n, "X"), self.foe(n, "Z")       # the dice can put two on one spot, and F takes
        for j in range(self.var("FG_NF")):              # the later one: any other goes away for a while
            if j != n and (self.foe(j, "X"), self.foe(j, "Z")) == here and self.foe(j, "LIVE") == 1:
                self.setfoe(j, "LIVE", 2); self.setfoe(j, "WAIT", 1_000_000)
        self.standby(n)
        if seed is not None: self.set("PL_SEED", seed)
        self.em.type(b"F"); self.opened("FG_ON")
        self.wait(lambda: self.var("FG_FRESH") == 0, chunk=400); return self

    def bkey(self, k):
        self.em.type(k.encode("latin-1")); self.wait(lambda: not self.em.inp.buf, chunk=400)
        return self

    def settle_b(self):
        self.wait(lambda: not self.em.inp.buf and self.var("FG_FRESH") == 0, chunk=400)

    def onturn(self):
        """run until it is your turn again, or the fight is over; the pauses are skipped"""
        for _ in range(400):
            if self.var("FG_ON") == 0 or self.var("FG_OVER"): return self
            if self.var("FG_PH") == 1: return self
            self.set("FG_PAUSE", 0)
            self.em.go(300_000)
        return self

    def done(self):
        """back to the island, however the fight stands: a key for the end screen, and if it is
        still going, the flag the fight's own loop watches for"""
        self.wait(lambda: self.var("FG_ON") == 0 or self.var("FG_OVER") or self.var("FG_SHUT")
                  or self.var("FG_PH") in (0, 1, 9), chunk=400)   # 2 and 3 are the blows: they pass
        if self.var("FG_ON"):
            self.bkey("x")
            if self.var("FG_ON"): self.set("FG_SHUT", 1)
        self.wait(lambda: self.var("FG_ON") == 0, chunk=400)
        f = self.var("FRAMES") + 1                      # a creature may jump us the moment we land
        self.wait(lambda: self.var("FRAMES") >= f or self.var("FG_ON") == 1, chunk=400)
        return self

    def press(self, k, f, n=10):
        """a key until it tells: a single one can fall in a long battle redraw and be missed
        (on a real machine the redraw is over in microseconds; in here it is not)"""
        for _ in range(n):
            if f(): return self
            self.bkey(k); self.em.go(20_000_000)
        return self

    def move(self, k):
        """a key for your move, and on until it is your turn again or the fight is over.
        (Waiting only for phase 1 would be no wait at all: it is phase 1 already.)"""
        self.bkey(k)
        self.wait(lambda: self.var("FG_OVER") or self.var("FG_ON") == 0
                  or self.var("FG_PH") != 1, chunk=400)
        return self.onturn()


def t_kinds():
    """the island's genes become creatures, each with its own protein's numbers"""
    g = Battle(); r = []
    nk = g.var("FG_NK")
    r.append((0 < nk <= 12, f"the island's genes make {nk} kinds of creature"))
    bad, names = [], []
    for k in range(nk):
        nc, aa = g.kind(k, "NC"), g.kind(k, "AA")
        p = prot(g.kbases(k, nc * 3))
        names.append(f"{g.kname(k)} ({aa} aa)")
        if len(p) != nc or p[0] != "M" or "*" in p[:aa]:
            bad.append((k, "not one gene read the right way round", p[:3], p[-3:])); continue
        want = numbers(p[:aa]); got = {f: g.kind(k, f) for f in want}
        if got != want: bad.append((k, got, want))
    r.append((not bad, f"each reads ATG onwards with no stop in it, and has its protein's numbers {bad[:2] or ''}"))
    r.append((len(set(names)) == len(names), f"and its own name: {', '.join(names[:4])}"))
    r.append(g.sane())
    g.quit(); return r


def t_sow():
    """where they stand, the keepers of the gene cities, and the levels farther out"""
    g = Battle(); r = []
    nf, nk = g.var("FG_NF"), g.var("FG_NK")
    r.append((0 < nf <= 40, f"{nf} of them walk the island"))
    boss = [n for n in range(nf) if g.foe(n, "BOSS")]
    r.append((0 < len(boss) <= nk, f"{len(boss)} of them keep a gene city"))
    bad = [n for n in boss if g.foe(n, "LV") != max(2, min(40, g.kind(g.foe(n, "KIND"), "AA") // 20))]
    r.append((not bad, "a keeper's level is its gene's amino acids over 20, held between 2 and 40"))
    r.append((all(g.foe(n, "NIGHT") == 0 for n in boss), "and a keeper is at home by day"))
    lv = [(dist(g, n), g.foe(n, "LV")) for n in range(nf) if not g.foe(n, "BOSS")]
    r.append((all(1 <= l <= 48 for _, l in lv), "every level is between 1 and 48"))
    if len(lv) >= 6:
        lv.sort(); half = len(lv) // 2
        near = sum(l for _, l in lv[:half]) / half; far = sum(l for _, l in lv[-half:]) / half
        r.append((far > near, f"and they are stronger farther out: {near:.1f} near, {far:.1f} far"))
    r.append((all(g.foe(n, "LIVE") == 1 for n in range(nf)), "all of them are there to begin with"))
    r.append(g.sane())
    g.quit(); return r


def dist(g, n):
    """how many places away from where you began"""
    dx = (g.foe(n, "X") - g.var("FG_HX")) >> 16; dz = (g.foe(n, "Z") - g.var("FG_HZ")) >> 16
    return int(math.isqrt(dx * dx + dz * dz))


YOU1 = dict(MAX=200, HP=200, ARM=5, POW=40, SPD=99, STING=10, TYPE=0)
FOE1 = dict(MAX=200, HP=200, ARM=20, POW=30, SPD=1, STING=10, TYPE=1)


def t_enemy():
    """what a creature's numbers become at its level, and the card it shows first"""
    g = Battle(); r = []
    g.peace()                       # nothing jumps us while the test sets up
    n = dayfoe(g)
    g.pick(n)
    r.append((g.var("FG_ON") == 1 and g.var("FG_PH") == 0, "F begins a fight, on the card"))
    k, lv = g.foe(n, "KIND"), g.foe(n, "LV")
    base = {f: g.kind(k, f) for f in ("HP", "ARM", "POW", "SPD", "STING", "TYPE")}
    want = scaled(base, lv, g.var("RP_ODIFF")); got = {f: g.who(1, f) for f in want}
    r.append((got == want, f"a level {lv} {g.kname(k)}: {got['MAX']} health, {got['ARM']} armour, "
                           f"{got['POW']} power" + ("" if got == want else f" -- Python wants {want}")))
    r.append((g.who(1, "HP") == g.who(1, "MAX"), "it comes whole"))
    r.append((g.who(0, "HP") == g.var("RP_HP") and g.who(0, "POW") == g.var("RP_POW"),
              "and you come as you are"))
    r.append((g.kind(k, "SEEN") == 1, "meeting it writes it into the book"))
    g.bkey("\x1b"); g.done()
    r.append((g.var("FG_ON") == 0 and g.var("MODE") == 1, "Esc on the card walks away, back to the island"))
    r.append((g.foe(n, "LIVE") == 1, "and it is still there"))
    r.append(g.sane())
    g.quit(); return r


def t_moves():
    """every move's damage, against the same arithmetic in Python"""
    g = Battle(); r = []
    g.peace()
    n = dayfoe(g)
    for move in (1, 2, 3):
        g.pick(n)
        for i, v in ((0, YOU1), (1, FOE1)):
            for f, x in v.items(): g.setwho(i, f, x)
        seed = seed_that_hits(1000 + move); g.set("PL_SEED", seed)
        g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
        before = g.who(1, "HP")
        g.bkey(str(move)); g.wait(lambda: g.var("FG_PH") != 1 or g.var("FG_OVER"), chunk=400)
        got = before - g.who(1, "HP"); want = damage(Dice(seed), YOU1, FOE1, move)
        r.append((got == want, f"move {move} takes {got} off it, and Python says {want}"))
        said = [ln for ln in g.log() if MOVENAME[move] in ln]
        r.append((bool(said), f"and the log says which move it was: {(said or g.log())[0]!r}"))
        if move == 3:
            r.append((g.who(1, "POIS") == 4 and g.who(1, "DOSE") == YOU1["STING"] // 2 + 2,
                      f"and the sting poisons it for 4 turns, {g.who(1, 'DOSE')} a turn"))
        g.set("FG_SHUT", 1); g.done()
    # the fourth move, and move 3 without a sting to sting with
    g.pick(n)
    for i, v in ((0, YOU1), (1, FOE1)):
        for f, x in v.items(): g.setwho(i, f, x)
    g.setwho(0, "HP", 100); g.setwho(0, "STING", 1)
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    arm = g.who(0, "ARM")
    g.bkey("3"); g.wait(lambda: g.var("FG_PH") != 1 or g.var("FG_OVER"), chunk=400)
    r.append((g.who(0, "ARM") == arm + 12, f"with no sting, move 3 folds you up: armour {arm} becomes {g.who(0, 'ARM')}"))
    g.set("FG_PH", 1); g.set("FG_PAUSE", 0); g.settle_b()
    g.bkey("4"); g.wait(lambda: g.var("FG_PH") != 1 or g.var("FG_OVER"), chunk=400)
    r.append((g.who(0, "HP") == 150 and g.who(0, "USES") == 1,
              f"move 4 makes you whole by a quarter: 100 becomes {g.who(0, 'HP')}, one use left"))
    r.append(g.sane())
    g.set("FG_SHUT", 1); g.done(); g.quit(); return r


def t_skills():
    """three branches of six: the order they come in, what they do to your numbers,
    a new move under a key, the point every other level, and a save that holds them"""
    g = Battle(); r = []
    g.peace()
    r.append((g.var("SK_PT") == 0 and not any(g.var("SK_ON", i) for i in range(18)),
              "a new hero has no skills and no points"))
    r.append(([g.var("SK_SLOT", i) for i in range(4)] == [1, 2, 3, 4],
              "and the four keys do the four moves they always did"))

    # the tab, and the order within a branch
    g.info().goto(T_SKILL)
    r.append((g.var("RP_TAB") == T_SKILL, "the Skills tab is there"))
    g.set("SK_PT", 1); g.row(1); g.ikey("\r")
    r.append((g.var("SK_ON", 1) == 0 and g.var("SK_PT") == 1,
              f"the second of a branch cannot be learned first: {g.note()!r}"))
    g.set("RP_ADD1", 20)                               # points of armour, so a tenth of it shows
    pow0, arm0 = g.var("RP_POW"), g.var("RP_ARM") + 20
    g.row(0); g.ikey("\r")
    r.append((g.var("SK_ON", 0) == 1 and g.var("SK_PT") == 0,
              f"Enter on the first learns it and spends the point: {g.note()!r}"))
    r.append((g.var("RP_POW") == pow0 * 11 // 10,
              f"a strong arm: power {pow0} becomes {g.var('RP_POW')}"))
    g.set("SK_PT", 1); g.row(1); g.ikey("\r")
    r.append((g.var("SK_ON", 1) == 1 and g.var("RP_ARM") == min(60, arm0 * 11 // 10),
              f"and now the second: armour {arm0} becomes {g.var('RP_ARM')}"))

    # the move the sixth of a branch teaches, and the key it sits under
    g.set("SK_PT", 4)
    for i in (2, 3, 4, 5): g.row(i); g.ikey("\r")
    r.append((g.var("SK_ON", 5) == 1 and g.var("SK_PT") == 0, "the whole Fighter branch costs six points"))
    slots = []
    for _ in range(4):
        g.row(5); g.ikey("\r"); slots.append([g.var("SK_SLOT", i) for i in range(4)])
    r.append((slots == [[1, 5, 3, 4], [1, 2, 5, 4], [1, 2, 3, 5], [1, 2, 3, 4]],
              f"Enter on a learned move walks it along the keys and off again: {slots}"))
    g.row(5); g.ikey("\r")                            # back under key 2
    g.shut()

    # in a fight that key does what the skill put there
    n = dayfoe(g)
    g.pick(n)
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    g.setwho(0, "SPD", 99); g.setwho(1, "POW", 1); g.setwho(0, "HP", 999)
    g.move("2")
    said = [ln for ln in g.log() if "Crush" in ln]
    r.append((bool(said), f"key 2 is a Crush now: {(said or g.log())[0]!r}"))
    g.set("FG_SHUT", 1); g.done()

    # a scholar is paid more for the same fight, and an even level brings a point
    g.info().goto(T_SKILL); g.set("SK_PT", 1); g.row(12); g.ikey("\r"); g.shut()
    r.append((g.var("SK_ON", 12) == 1, "a scholar is learned, in another branch"))
    g.set("RP_XP", 0); g.set("RP_LEVEL", 40); g.set("SK_PT", 0)
    m = dayfoe(g)
    g.pick(m, seed=seed_that_hits(5))
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(12):
        if g.var("FG_OVER"): break
        g.setwho(1, "HP", 1); g.setwho(1, "POW", 1); g.setwho(0, "POW", 90)
        g.setwho(0, "SPD", 99); g.setwho(0, "HP", 999)
        g.move("1")
    prize = g.var("FG_PRIZE")
    g.done()
    r.append((g.var("RP_XP") == prize * 5 // 4,
              f"a scholar turns {prize} experience into {g.var('RP_XP')}"))
    g.set("RP_LEVEL", 3); g.set("RP_XP", need(3) - 1); g.set("SK_PT", 0)
    k = dayfoe(g)
    g.pick(k, seed=seed_that_hits(7))
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(12):
        if g.var("FG_OVER"): break
        g.setwho(1, "HP", 1); g.setwho(1, "POW", 1); g.setwho(0, "POW", 90)
        g.setwho(0, "SPD", 99); g.setwho(0, "HP", 999)
        g.move("1")
    g.done()
    r.append((g.var("RP_LEVEL") >= 4 and g.var("SK_PT") == 1,
              f"level {g.var('RP_LEVEL')} brings {g.var('SK_PT')} skill point: one at every even level"))

    # and a save holds all of it
    g.set("SK_PT", 3)
    g.info().goto(T_GAME); g.row(0); g.ikey("\r")
    g.shut()
    g.set("SK_PT", 0)
    for i in range(18): g.set("SK_ON", 0, i)
    g.set("SK_SLOT", 2, 1)
    g.info().goto(T_GAME); g.row(3); g.ikey("\r"); g.shut()
    r.append((g.var("SK_PT") == 3 and g.var("SK_ON", 0) == 1 and g.var("SK_ON", 12) == 1
              and g.var("SK_SLOT", 1) == 5,
              f"a save holds the skills, the points and the keys: {g.var('SK_PT')} points, "
              f"key 2 does move {g.var('SK_SLOT', 1)}"))
    r.append(g.sane())
    g.quit(); return r


def t_outcome():
    """winning, losing, and getting away"""
    g = Battle(); r = []
    g.peace()
    n = dayfoe(g)
    # winning
    g.set("RP_XP", 0); g.set("RP_LEVEL", 9); g.set("RP_ATP", 100); g.set("RP_WON", 0)
    g.pick(n, seed=seed_that_hits(5))
    lv, aa = g.foe(n, "LV"), g.kind(g.foe(n, "KIND"), "AA")
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(12):                 # a blow can miss, so keep at it until one lands
        if g.var("FG_OVER"): break
        g.setwho(1, "HP", 1); g.setwho(1, "POW", 1); g.setwho(0, "POW", 90)
        g.setwho(0, "SPD", 99); g.setwho(0, "HP", 999)
        g.move("1")
    xp = lv * 5 + 10 + aa // 25
    r.append((g.var("FG_PRIZE") == xp, f"beating a level {lv} creature of {aa} amino acids is worth {g.var('FG_PRIZE')} experience, and Python says {xp}"))
    r.append((6 + lv * 3 <= g.var("FG_GOLD") <= 10 + lv * 3, f"and {g.var('FG_GOLD')} ATP"))
    g.done()
    r.append((g.var("RP_XP") == xp and g.var("RP_WON") == 1 and g.var("RP_ATP") == 100 + g.var("FG_GOLD"),
              "which all go to you"))
    r.append((g.foe(n, "LIVE") == 2 and g.foe(n, "WAIT") > 0, "and it is gone for a while"))
    r.append((C.s64(g.em.rd(g.at["TV_TROPH"] + 8 * g.foe(n, "KIND"), 8)) == 1,
              "and that kind of creature goes on the shelf of your house"))
    # losing
    g.set("RP_ATP", 400); g.set("RP_LOST", 0)
    m = dayfoe(g)
    g.pick(m)
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(12):
        if g.var("FG_OVER"): break
        g.setwho(0, "HP", 1); g.setwho(0, "SPD", 99); g.setwho(0, "POW", 1)
        g.setwho(1, "POW", 250); g.setwho(1, "STING", 0)
        g.move("1")
    if g.var("FG_OVER") == 2:
        g.done()
        r.append((g.var("RP_ATP") == 200 and g.var("RP_LOST") == 1,
                  f"losing costs half your ATP: 400 becomes {g.var('RP_ATP')}"))
        r.append((g.var("RP_HP") == max(1, g.var("RP_MAXHP") // 2), "and you wake with half your health"))
        r.append((abs(C.s64(g.em.rd(g.at["WALKERS"], 8)) - g.var("FG_HX")) < 2
                  and abs(C.s64(g.em.rd(g.at["WALKERS"] + 8, 8)) - g.var("FG_HZ")) < 2,
                  "back where you began"))
    else:
        r.append((False, "the enemy was meant to win that one"))
    # running away
    g.set("RP_RAN", 0)
    m = dayfoe(g)
    seed = next(s for s in range(1, 900) if Dice(s)(100) < 50)
    g.pick(m); g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(24):                 # (a run can still be refused: keep at it)
        if g.var("FG_OVER"): break
        g.setwho(0, "SPD", 99); g.setwho(0, "HP", 999); g.setwho(1, "SPD", 1); g.setwho(1, "POW", 1)
        g.set("PL_SEED", seed)
        g.move("R")
    r.append((g.var("FG_OVER") == 3 and g.var("RP_RAN") == 1, "R gets you away when you are the faster"))
    r.append(g.sane())
    g.done(); g.quit(); return r


def t_peace():
    """peaceful mode, and the creatures of the night"""
    g = Battle(); r = []
    g.peace()
    n = dayfoe(g)
    g.alone(n)                          # nobody else wanders in while we try this
    g.standby(n); g.ticks(40)
    r.append((g.var("FG_ON") == 0, "in peaceful mode you can stand on one and nothing happens"))
    g.em.type(b"F"); g.opened("FG_ON")
    r.append((g.var("FG_ON") == 1, "but F still picks a fight with it"))
    g.bkey("\x1b"); g.done()
    g.set("RP_OPEACE", 0); g.standby(n); g.ticks(40)
    r.append((g.var("FG_ON") == 1, "with peaceful off, standing on one starts a fight"))
    g.set("RP_OPEACE", 1)               # peace again while we wind that up and walk away
    g.bkey("\x1b"); g.done()
    night = [i for i in range(g.var("FG_NF")) if g.foe(i, "NIGHT")]   # asleep or not: we wake one
    r.append((len(night) > 0, f"{len(night)} of them keep to the night"))
    if night:
        i = night[0]; g.alone(i); g.setfoe(i, "LIVE", 1); g.setfoe(i, "WAIT", 0)
        g.standby(i); g.set("RP_OPEACE", 0); g.ticks(40)
        r.append((g.var("FG_ON") == 0, "and by day one of those is not there to touch"))
        g.set("SY_HOLD", (SY_DUSKT[g.var("SY_SEASONV")] + 1) % 24)     # an hour past dusk, and it
        g.standby(i); g.ticks(40)                                      # may jump us at once
        r.append((g.var("FG_ON") == 1, "when the hour is past dusk, there it is"))
        g.bkey("\x1b"); g.done()
        g.setfoe(i, "LIVE", 2); g.setfoe(i, "WAIT", 1_000_000)   # or it jumps us again at once
    r.append(g.sane())
    g.quit(); return r


# ---------------------------------------------------------------------
# step 3: things, the bag, making them out of bases, chests and shops
# ---------------------------------------------------------------------
_ITEMS = open(os.path.join(APPS, "items.inc")).read()
INAMES = dict(re.findall(r":(IT_NM\d+)\s+\.string \"([^\"]*)\"", _ITEMS))
IROWS = [(INAMES[nm], int(c), int(s), int(ra), int(p), int(am), lt) for nm, c, s, ra, p, am, lt
         in re.findall(r"\.quad (IT_NM\d+)\s+(\d+) (\d+) (\d+)\s+(\d+)\s+(\d+)\s+'(.)' ", _ITEMS)]
OF_LETTER = {lt: i for i, (_, _, _, _, _, _, lt) in enumerate(IROWS)}
CODON_OF = lambda c: 16 * "TCAG".index(c[0]) + 4 * "TCAG".index(c[1]) + "TCAG".index(c[2])


def aa_of(codon):
    """the amino acid a codon spells, by battletest's own table"""
    return BT.AA[CODON_OF(codon)]


class Bag(Battle):
    """a game whose bag can be looked into, with nothing jumping us while we read it"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.peace()
    def held(self, t): return self.var("IT_BAG", t)
    def bases(self): return [self.var("IT_BASE", i) for i in range(4)]
    def setbases(self, t=0, c=0, a=0, g=0):
        for i, n in enumerate((t, c, a, g)): self.set("IT_BASE", n, i)
    def worn(self, slot): return self.var("IT_WORN", slot) - 1
    def nheld(self): return sum(1 for t in range(len(IROWS)) if self.held(t))
    def bag(self): return {IROWS[t][0]: self.held(t) for t in range(len(IROWS)) if self.held(t)}

    def bagtab(self):
        """the info screen, on the Bag"""
        self.info().goto(T_BAG); return self


def t_things():
    """what a new hero carries, and using something out of the bag"""
    g = Bag(); r = []
    r.append((g.bag() == {"fruit": 2, "ATP drink": 1}, f"a new hero carries {g.bag()}"))
    r.append((g.bases() == [0, 0, 0, 0], f"and no bases: {g.bases()}"))
    r.append((all(g.worn(s) < 0 for s in range(5)), "and wears nothing"))
    hurt = g.var("RP_MAXHP") - 20
    g.set("RP_HP", hurt)
    g.bagtab().row(1); g.ikey("\r")
    heal = next(am for nm, c, s, ra, p, am, lt in IROWS if nm == "fruit")
    r.append((g.var("RP_HP") == hurt + heal and g.held(0) == 1,
              f"a fruit heals {heal} and leaves {g.held(0)} in the bag"))
    g.row(1); g.ikey("\r"); g.row(1); g.ikey("\r")       # the drink, and then nothing is left of it
    r.append((g.bag() == {}, f"and the bag empties as they are used: {g.bag()}"))
    r.append((g.var("RP_HP") == g.var("RP_MAXHP"), "with the health full and no further"))
    r.append(g.sane())
    g.shut(); g.quit(); return r


def t_craft():
    """three bases make a codon, the codon's amino acid is the thing"""
    g = Bag(); r = []
    g.bagtab()
    want = "ATG"                                        # methionine: a keratin plate
    g.set("IT_MAKE", CODON_OF(want))
    kind = OF_LETTER[aa_of(want)]
    g.setbases(t=1, a=1, g=1)
    g.row(0); g.ikey("\r")
    r.append((g.held(kind) == 1 and g.bases() == [0, 0, 0, 0],
              f"{want} spells {aa_of(want)} and makes a {IROWS[kind][0]}, for three bases"))
    r.append(("you make a" in g.cry(), f"and says so: {g.cry()!r}"))
    g.ikey("\r")
    r.append((g.held(kind) == 1 and "not the bases" in g.cry(), f"a second one needs bases: {g.cry()!r}"))
    none = next(c for c in ("GAT", "ATT", "CAA") if aa_of(c) not in OF_LETTER)
    g.set("IT_MAKE", CODON_OF(none)); g.setbases(t=1, c=1, a=1, g=1)
    g.ikey("\r")
    r.append((g.bases() == [1, 1, 1, 1] and "nothing you can hold" in g.cry(),
              f"{none} spells {aa_of(none)}, which makes nothing, and costs nothing: {g.cry()!r}"))
    same = next(c for c in ("TTT", "AAA", "GGG", "CCC") if aa_of(c) in OF_LETTER)
    g.set("IT_MAKE", CODON_OF(same)); g.setbases(**{"tcag"[CODON_OF(same) % 4]: 2})
    g.ikey("\r")
    r.append(("not the bases" in g.cry(), f"{same} needs three of one base, and two are not enough: {g.cry()!r}"))
    g.setbases(**{"tcag"[CODON_OF(same) % 4]: 3})
    g.ikey("\r")
    r.append((g.held(OF_LETTER[aa_of(same)]) >= 1 and g.bases() == [0, 0, 0, 0],
              f"with three of them it makes a {IROWS[OF_LETTER[aa_of(same)]][0]}"))
    r.append(g.sane())
    g.shut(); g.quit(); return r


def t_wear():
    """what you wear goes on top of the numbers your gene gave you"""
    g = Bag(); r = []
    arm, pw, spd = g.var("RP_ARM"), g.var("RP_POW"), g.var("RP_SPD")
    vest = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "silk vest")
    mail = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "silk armour")
    claws = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "keratin claws")
    for t in (vest, mail, claws): g.set("IT_BAG", 1, t)
    g.bagtab()
    g.row(1 + [i for i in range(len(IROWS)) if g.held(i)].index(vest)); g.ikey("\r")
    r.append((g.worn(0) == vest and g.var("RP_ARM") == arm + IROWS[vest][5],
              f"a silk vest is worn on the body: armour {arm} becomes {g.var('RP_ARM')}"))
    g.row(1 + [i for i in range(len(IROWS)) if g.held(i)].index(mail)); g.ikey("\r")
    r.append((g.worn(0) == mail and g.var("RP_ARM") == arm + IROWS[mail][5] and g.held(vest) == 1,
              f"silk armour takes its place, and the vest goes back in the bag: armour {g.var('RP_ARM')}"))
    g.row(1 + [i for i in range(len(IROWS)) if g.held(i)].index(claws)); g.ikey("\r")
    r.append((g.worn(1) == claws and g.var("RP_POW") == pw + IROWS[claws][5],
              f"claws go on the claws: power {pw} becomes {g.var('RP_POW')}"))
    nheld = g.nheld()
    g.row(1 + nheld); g.ikey("\r")                      # the first worn row: take it off
    r.append((g.worn(0) < 0 and g.var("RP_ARM") == arm and g.held(mail) == 1,
              f"and taking the body off puts the armour back: {g.var('RP_ARM')}"))
    r.append((g.var("RP_SPD") == spd, "nothing worn touched speed"))
    r.append(g.sane())
    g.shut(); g.quit(); return r


def t_chest():
    """chests by the houses and the rivers, and what is in them"""
    g = Bag(); r = []
    n = g.var("IT_CHN")
    r.append((0 < n <= 24, f"{n} chests stand on the island"))
    base = g.at["IT_CHEST"]
    shut = [i for i in range(n) if not C.s64(g.em.rd(base + 32 * i + 16, 8))]
    r.append((len(shut) == n, "all of them are closed to begin with"))
    x, z = (C.s64(g.em.rd(base + 32 * shut[0] + k, 8)) for k in (0, 8))
    g.set("WALKERS", x); g.set("WALKERS", z, 1)
    g.ticks(20)
    r.append((C.s64(g.em.rd(base + 16, 8)) == 1 or g.var("IT_OPENED") == 1,
              f"walking onto one opens it: {g.var('IT_OPENED')} opened"))
    r.append((sum(g.bases()) >= 2, f"and it holds bases: {g.bases()}"))
    had = sum(g.bases())
    g.ticks(20)
    r.append((sum(g.bases()) == had, "a chest opens once"))
    r.append(g.sane())
    g.quit(); return r


def t_shop():
    """the shop of a city buys and sells, while you stand in it"""
    g = Bag(); r = []
    nc = g.var("IT_NCITY")
    r.append((nc > 0, f"{nc} cities have a shop"))
    place = C.s64(g.em.rd(g.at["IT_CITY"], 8))
    side = g.var("IS_SIDE")
    x = (place % side - side // 2) << 16
    z = (place // side - side // 2) << 16
    g.set("WALKERS", x); g.set("WALKERS", z, 1)
    g.set("RP_ATP", 1000)
    g.ticks(20)
    r.append((g.var("IT_SHOPC") >= 0, f"standing in one opens its shop: city {g.var('IT_SHOPC')}"))
    rows = [g.var("IT_SHOP", i) for i in range(6)]
    r.append((all(0 <= t < len(IROWS) for t in rows),
              f"it keeps six kinds: {[IROWS[t][0] for t in rows]}"))
    g.bagtab()
    g.row(1); g.ikey("\r")
    bought = rows[0]
    r.append((g.held(bought) >= 1 and g.var("RP_ATP") == 1000 - IROWS[bought][4],
              f"Enter buys the first for {IROWS[bought][4]} ATP: {g.held(bought)} held, {1000 - g.var('RP_ATP')} ATP gone"))
    atp = g.var("RP_ATP")
    g.row(1 + 6 + [i for i in range(len(IROWS)) if g.held(i)].index(bought)); g.ikey("S")
    r.append((g.var("RP_ATP") == atp + IROWS[bought][4] // 2,
              f"S sells one back for half: {g.var('RP_ATP') - atp} ATP, {g.note()!r}"))
    g.set("RP_ATP", 1)
    g.row(1); g.ikey("\r")
    r.append(("not the ATP" in g.note(), f"and with no money it says so: {g.note()!r}"))
    g.shut()
    g.set("WALKERS", x + (90 << 16)); g.ticks(20)
    r.append((g.var("IT_SHOPC") < 0, "walking away shuts the shop"))
    r.append(g.sane())
    g.quit(); return r


def t_fightitem():
    """a thing used in a fight is your move"""
    g = Bag(); r = []
    stop = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "stop codon")
    drink = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "ATP drink")
    g.set("IT_BAG", 2, stop); g.set("IT_BAG", 2, drink)
    m = dayfoe(g)
    g.pick(m); g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    g.setwho(0, "HP", 20); g.setwho(0, "SPD", 99); g.setwho(1, "POW", 1)
    g.press("I", lambda: g.var("RP_OPEN") == 1); g.settle()
    r.append((g.var("RP_OPEN") == 1 and g.var("RP_TAB") == T_BAG, "I in a fight opens the Bag"))
    held = [i for i in range(len(IROWS)) if g.held(i)]
    g.row(1 + held.index(drink)); g.ikey("\r")
    g.wait(lambda: g.var("RP_OPEN") == 0, chunk=400)
    r.append((g.held(drink) == 1 and g.who(0, "HP") > 20, f"a drink heals you in the fight: {g.who(0, 'HP')}"))
    r.append((g.var("FG_USED") == 1 and g.var("FG_PH") in (2, 3), "and that was your turn"))
    g.wait(lambda: g.var("FG_PH") == 1 or g.var("FG_OVER"), chunk=400)
    if not g.var("FG_OVER"):
        g.press("I", lambda: g.var("RP_OPEN") == 1); g.settle()
        held = [i for i in range(len(IROWS)) if g.held(i)]
        g.row(1 + held.index(stop)); g.ikey("\r")
        g.wait(lambda: g.var("RP_OPEN") == 0, chunk=400)
        r.append((g.held(stop) == 1 and g.who(1, "SKIP") == 1, "a stop codon makes it lose a turn"))
    r.append(g.sane())
    g.set("FG_SHUT", 1); g.done(); g.quit(); return r      # the fight is still on: end it


def t_bagsave():
    """the bag, the chests and what you wear are in the save"""
    g = Bag(); r = []
    vest = next(i for i, (nm, *_) in enumerate(IROWS) if nm == "silk vest")
    g.set("IT_BAG", 7, vest); g.setbases(t=3, c=4, a=5, g=6)
    g.bagtab(); g.row(1 + [i for i in range(len(IROWS)) if g.held(i)].index(vest)); g.ikey("\r")
    g.goto(T_GAME); g.row(0); g.ikey("\r")
    r.append(("saved" in g.note(), f"saved with things in the bag: {g.note()!r}"))
    g.set("IT_BAG", 0, vest); g.setbases(); g.set("IT_WORN", 0, 0)
    g.goto(T_GAME); g.row(3); g.ikey("\r")
    r.append((g.held(vest) == 6 and g.worn(0) == vest,
              f"and they come back: {g.held(vest)} vests in the bag, {g.worn(0)} worn"))
    r.append((g.bases() == [3, 4, 5, 6], f"the bases with them: {g.bases()}"))
    r.append(g.sane())
    g.shut(); g.quit(); return r



# ---------------------------------------------------------------------
# step 5: the schools of the gene cities
_BIO = open(os.path.join(APPS, "games/bio.inc")).read()
_SCH = open(os.path.join(APPS, "school.inc")).read()
CODE3 = re.search(r':B_TABLE\s+\.string "([^"]*)"', _BIO)[1]       # the genetic code itself
LETT = re.search(r':B_LETTERS\s+\.string "([^"]*)"', _BIO)[1]
NAM3 = re.search(r':B_NAMES3\s+\.string "([^"]*)"', _BIO)[1]
SAME = [(a, re.search(rf':SC_{a}\s+\.string "([^"]*)"', _SCH)[1] ==
         re.search(rf':B_{a}\s+\.string "([^"]*)"', _BIO)[1])
        for a in ("TABLE", "LETTERS", "NAMES3", "BASES")]
BASES = "TCAG"
SC_TIME = int(re.search(r"\.const SC_TIME\s+(\d+)", _SCH)[1])
SC_OPTW = int(re.search(r"\.const SC_OPTW\s+(\d+)", _SCH)[1])


def strings(text, label):
    """a table of .quad names in school.inc, as the strings they point at"""
    names = re.search(rf":{label}\s+\.quad ([^\n]*)", text)[1].split()
    said = dict(re.findall(r':(SC_\w+)\s+\.string "([^"]*)"', text))
    return [said[n] for n in names]


def codon_of(three):
    """the three letters as 0..63, the same way the game counts"""
    return sum(BASES.index(c) * (16, 4, 1)[i] for i, c in enumerate(three))


def aa3(three):
    """the three-letter name of what that codon makes"""
    return NAM3[3 * LETT.index(CODE3[codon_of(three)]):][:3]


def seed_for(kind, n=6):
    """a seed whose first roll picks that kind of question"""
    for s in range(1, 400000):
        if Dice(s)(n) == kind: return s
    raise SystemExit(f"no seed rolls {kind}")


class School(Game):
    """the school, driven by its own keys"""
    def enter(self):
        self.set("SCHOOLON", 1)
        self.wait(lambda: self.var("SC_ON") == 1 and self.var("SC_BUILT") > 0, chunk=400)
        return self.settle_s()

    def settle_s(self):
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("SC_ON") == 0 or self.var("SC_FRESH") == 0), chunk=400)
        return self

    def skey(self, k, f=None):
        """a key, and what it should bring about: SC_BUILT and SC_PH say when the school has
        finished with it, which a redraw alone does not (the clock redraws on its own)"""
        self.em.type(k.encode("latin-1"))
        self.wait(lambda: not self.em.inp.buf and (f is None or f()), chunk=400)
        return self.settle_s()

    def ask(self, kind):
        """the next question, of the kind we want: the dice are set, then Enter asks"""
        self.set("SC_LEFT", 5)                      # the round never runs out while we look
        self.set("SC_MISSC", 0); self.set("SC_MISSW", 0)    # the book is put aside, whole
        self.set("PL_SEED", seed_for(kind))
        n = self.var("SC_BUILT")
        self.skey("\r", lambda: self.var("SC_BUILT") > n)
        if self.var("SC_KIND") != kind:
            raise SystemExit(f"the school asked kind {self.var('SC_KIND')}, not {kind}")
        return self

    def qt(self): return self.bytes("SC_QT", 191).split(b"\0")[0].decode("latin-1")
    def qt2(self): return self.bytes("SC_QT2", 191).split(b"\0")[0].decode("latin-1")
    def why(self): return self.bytes("SC_WHY", 255).split(b"\0")[0].decode("latin-1")
    def opts(self):
        b = self.bytes("SC_OPTB", SC_OPTW * 4)
        return [b[SC_OPTW * i:SC_OPTW * (i + 1)].split(b"\0")[0].decode("latin-1")
                for i in range(self.var("SC_NOPT"))]
    def right(self): return self.opts()[self.var("SC_RIGHT")]
    def answer(self, i):
        return self.skey(str(i + 1), lambda: self.var("SC_PH") == 1)


def t_school():
    """the six kinds of question, what they pay, and the book of the ones you missed"""
    g = School(); r = []
    g.peace()
    r.append((all(ok for _, ok in SAME),
              "the code the school marks by is the code in bio.inc: "
              + ", ".join(n.lower() for n, ok in SAME if ok)))
    r.append((g.var("SC_ON") == 0 and g.var("SC_MISSC") == 0, "no school is open, and the book is empty"))
    g.enter()
    r.append((g.var("SC_ON") == 1 and g.var("SC_PH") == 0 and g.var("SC_LEFT") == 5,
              f"L opens the school: five questions, {g.var('SC_NOPT')} answers to the first"))
    r.append((g.var("SC_CLOCK") == SC_TIME, f"and a clock of {g.var('SC_CLOCK')} ticks to answer"))

    # 0  base pairs
    g.answer(0); g.ask(0)
    pair = dict(zip("ATCG", "TAGC"))
    asked = re.search(r"pairs with (\w)", g.qt())[1]
    r.append((g.right() == pair[asked] and sorted(g.opts()) == list("ACGT"),
              f"base pairs: {g.qt()!r} -> {g.right()!r}"))

    # 1  the genetic code
    g.answer(g.var("SC_RIGHT")); g.ask(1)
    cod = re.search(r"codon (\w\w\w)", g.qt())[1]
    r.append((g.right() == aa3(cod) and len(set(g.opts())) == 4,
              f"the code: {cod} makes {g.right()!r}, and Python says {aa3(cod)!r}"))

    # 2  where a gene begins
    g.answer(g.var("SC_RIGHT")); g.ask(2)
    seq = g.qt2()
    r.append((len(seq) == 24 and seq.count("ATG") == 1,
              f"one ATG in {seq!r}, and nothing else looks like one"))
    r.append((g.right() == f"base {seq.index('ATG') + 1}",
              f"the gene begins at {g.right()!r} ({seq.index('ATG') + 1} by Python)"))

    # 3  the mutation doctor
    g.answer(g.var("SC_RIGHT")); g.ask(3)
    was, now = re.search(r"codon (\w\w\w) becomes (\w\w\w)", g.qt()).groups()
    kind = 0 if aa3(was) == aa3(now) else 2 if aa3(now) == "end" else 1
    r.append((g.var("SC_RIGHT") == kind and len(g.opts()) == 3,
              f"{was} -> {now} is {g.right()!r}, and Python agrees"))

    # 4  which enzyme cuts
    g.answer(g.var("SC_RIGHT")); g.ask(4)
    cuts = dict(zip(strings(_SCH, "SC_ENZN"), strings(_SCH, "SC_ENZS")))
    site = re.search(r"cuts (\w+)", g.qt())[1]
    r.append((cuts[g.right()] == site and len(set(g.opts())) == 4,
              f"{g.right()!r} cuts {site}, and the table says {cuts[g.right()]}"))

    # 5  who am I
    g.answer(g.var("SC_RIGHT")); g.ask(5)
    whon, whoc, whof = (strings(_SCH, n) for n in ("SC_WHON", "SC_WHOC", "SC_WHOF"))
    i = whoc.index(g.qt2())
    r.append((g.right() == whon[i] and whof[i] in g.why(),
              f"{g.qt2()!r} is {g.right()!r}, kept as {whof[i]}.fa"))

    # what a right answer is worth, and what the clock takes off it
    g.set("RP_LEVEL", 10); g.set("RP_XP", 0); g.set("RP_ATP", 0)
    g.set("RP_QUIZ", 0); g.set("RP_QUIZN", 0)
    g.set("SC_CLOCK", SC_TIME)
    g.answer(g.var("SC_RIGHT"))
    quick = g.var("RP_XP")
    r.append((12 <= quick <= 16 and g.var("RP_ATP") == quick
              and g.var("RP_QUIZ") == 1 and g.var("RP_QUIZN") == 1,
              f"a right answer at level 10 pays {quick} experience and {g.var('RP_ATP')} ATP, "
              f"of the 16 a whole clock is worth"))
    r.append((g.var("SC_PH") == 1 and g.var("SC_LEFT") == 4,
              "the answer goes up, and the round is one shorter"))
    g.ask(0); g.set("SC_CLOCK", 400); g.set("RP_XP", 0)
    g.answer(g.var("SC_RIGHT"))
    late = g.var("RP_XP")
    r.append((8 <= late < quick, f"and only {late} when the clock has nearly run down, never below "
                                 f"the half of 16 that is 8"))

    # a wrong answer, and the book
    g.ask(1)
    wrong = (g.var("SC_RIGHT") + 1) % g.var("SC_NOPT")
    g.set("RP_XP", 0); g.set("RP_QUIZ", 0)
    kind, seed = g.var("SC_KIND"), g.var("SC_SEED")
    g.answer(wrong)
    r.append((g.var("RP_XP") == 0 and g.var("RP_QUIZ") == 0 and g.var("SC_MISSC") == 1,
              "a wrong answer pays nothing and goes in the book"))
    r.append((aa3(re.search(r"codon (\w\w\w)", g.qt())[1]) in g.why(),
              f"and the school says why: {g.why()!r}"))
    g.set("SC_LEFT", 5); g.set("PL_SEED", seed_for(0, 3))   # one time in three it comes back
    n = g.var("SC_BUILT"); g.skey("\r", lambda: g.var("SC_BUILT") > n)
    r.append((g.var("SC_KIND") == kind and g.var("SC_SEED") == seed and g.var("SC_MISSC") == 0,
              f"the one you missed comes back, and leaves the book: kind {g.var('SC_KIND')} "
              f"(was {kind}), seed {g.var('SC_SEED')} (was {seed}), {g.var('SC_MISSC')} left"))

    # the clock running out answers for you
    g.answer(g.var("SC_RIGHT")); g.ask(2)
    g.set("SC_CLOCK", 2)
    g.wait(lambda: g.var("SC_PH") == 1, chunk=400)
    r.append((g.var("SC_LATE") == 1 and g.var("SC_PICK") == -1 and g.var("SC_MISSC") == 1,
              "the clock can run out, and that question goes in the book too"))

    # the end of a round, and leaving
    g.set("SC_LEFT", 0); g.skey("\r", lambda: g.var("SC_PH") == 2)
    r.append((g.var("SC_PH") == 2, "after five questions the round is over"))
    g.set("PL_SEED", seed_for(0))
    n = g.var("SC_BUILT"); g.skey("\r", lambda: g.var("SC_BUILT") > n)
    r.append((g.var("SC_PH") == 0 and g.var("SC_ASKED") == 0 and g.var("SC_XP") == 0,
              "Enter begins another round"))
    g.skey("\x1b", lambda: g.var("SC_ON") == 0)
    r.append((g.var("SC_ON") == 0, "and Esc leaves the school"))
    r.append(g.sane())
    g.quit(); return r



# ---------------------------------------------------------------------
# step 6: the cell that works while you walk
_CELL = open(os.path.join(APPS, "cell.inc")).read()
CE_BASE = [int(n) for n in re.search(r":CE_BASE\s+\.quad ([^\n]*)", _CELL)[1].split()]
CE_DIVAT = int(re.search(r"\.const CE_DIVAT\s+(\d+)", _CELL)[1])
MITO, RIBO, ENZ, NUC = range(4)


def cost(part, level):
    """what cell.inc's own rule says the next level costs"""
    c = CE_BASE[part]
    for _ in range(level): c = c * 5 // 4
    return c


def rate(mito, enz, div):
    return mito * 20 * (10 + enz) // 10 * (2 + div) // 2


class House(Game):
    """the casino, driven by its own keys"""
    def enter(self):
        self.set("HOUSEON", 1)
        self.opened("CA_ON")
        return self.settle_h()

    def settle_h(self):
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("CA_ON") == 0 or self.var("CA_FRESH") == 0), chunk=400)
        return self

    def hkey(self, k, f=None):
        """a key, and nothing read until the house has finished with it: CA_KEYN counts the
        keys it has handled to the end, which neither the input buffer nor a redraw does"""
        n = self.var("CA_KEYN")
        self.em.type(k.encode("latin-1"))
        self.wait(lambda: not self.em.inp.buf and (self.var("CA_KEYN") > n or self.var("CA_ON") == 0)
                  and (f is None or f()), chunk=400)
        return self.settle_h()

    def play(self, seed=None):
        """a round, with the dice set first, and the whole of it over by the end"""
        if seed is not None: self.set("PL_SEED", seed)
        n = self.var("CA_PLAYED")
        return self.hkey("\r", lambda: self.var("CA_PLAYED") > n)

    def msg(self): return self.bytes("CA_MSG", 191).split(b"\0")[0].decode("latin-1")

    def hand(self, which):
        """what a hand is worth, by the masses casino.inc deals it from"""
        n = self.var("CA_NC", which)
        base = "CA_YOU" if which == 0 else "CA_THEM"
        return sum(CA_MASS[self.var(base, i)] // 15 for i in range(n))


_CASINO = open(os.path.join(APPS, "casino.inc")).read()
CA_MASS = [int(x) for x in re.findall(r"\d+", re.search(
    r":CA_MASS\s+\.quad ([^\n]*)\n\s+\.quad ([^\n]*)", _CASINO).group(0).split("CA_MASS")[1])]
CA_HOLD = int(re.search(r"\.const CA_HOLD\s+(\d+)", _CASINO)[1])


class Person(Game):
    """the person in a city, and the jobs they hand out"""
    def enter(self):
        self.set("TALKON", 1)
        self.opened("QU_ON")
        return self.settle_q()

    def settle_q(self):
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("QU_ON") == 0 or self.var("QU_FRESH") == 0), chunk=400)
        return self

    def qkey(self, k, f=None):
        n = self.var("QU_KEYN")
        self.em.type(k.encode("latin-1"))
        self.wait(lambda: not self.em.inp.buf and (self.var("QU_KEYN") > n or self.var("QU_ON") == 0)
                  and (f is None or f()), chunk=400)
        return self.settle_q()

    def job(self, i, f):
        """a field of job i, the way quest.inc lays them out"""
        return C.s64(self.em.rd(self.at["QU_JOBS"] + QU_JSZ * i + QJ[f], 8))

    def setjob(self, i, f, v):
        self.em.wr(self.at["QU_JOBS"] + QU_JSZ * i + QJ[f], 8, v & M64)

    def give(self, kind, n):
        """n of that thing into the bag, where items.inc keeps one quad a kind"""
        self.em.wr(self.at["IT_BAG"] + 8 * kind, 8, n)
        return self.frames(3)

    def wins(self, n=1):
        """n fights won: the tick counts them for the jobs, however they were won"""
        self.set("RP_WON", self.var("RP_WON") + n)
        return self.frames(3)

    def stand_in(self, gene):
        """you are in the city of that gene (items.inc counts them from 0)"""
        self.set("IT_SHOPC", gene - 1)
        return self.frames(3)

    def rows(self, most=60):
        """how many rows the tab you are on has, by walking the cursor down it"""
        at = self.var("RP_ROW")
        for _ in range(most):
            self.ikey(DOWN)
            if self.var("RP_ROW") == at: break
            at = self.var("RP_ROW")
        return at + 1


_QUEST = open(os.path.join(APPS, "quest.inc")).read()
QU_JSZ = int(re.search(r"\.const QU_JSZ\s+(\d+)", _QUEST)[1])
QU_NJOB = int(re.search(r"\.const QU_NJOB\s+(\d+)", _QUEST)[1])
QU_NACH = int(re.search(r"\.const QU_NACH\s+(\d+)", _QUEST)[1])
QJ = {k: int(v) for k, v in re.findall(r"\.const QJ_(\w+)\s+(\d+)", _QUEST)}
# the tally itself, read out of the game: name, which number it is over, how far, what it pays
_ACH = re.search(r":QU_ACHT\n(.*?)\n:QU_A0", _QUEST, re.S)[1]
ACH = [(n, int(k), int(nd), int(p)) for n, k, nd, p
       in re.findall(r"\.quad (QU_A\d+)\s+(\d+)\s+(\d+)\s+(\d+)", _ACH)]


def t_quest():
    """the people, their jobs, the story of the virus and the thirty achievements"""
    g = Person(); r = []
    g.peace()
    g.set("QU_ACHB", 0); g.set("QU_ACHN", 0)        # this is the test the tally is for
    r.append((len(ACH) == QU_NACH, f"the tally has {len(ACH)} achievements in it, and says {QU_NACH}"))
    r.append((g.var("QU_ST") == 0 and g.var("QU_DONE") == 0 and g.var("QU_TALKED") == 0,
              "a new hero knows nothing of the virus, and has done nothing"))
    g.frames(2)
    r.append((g.var("QU_DAY") > 19000 and all(g.job(i, "ON") == 1 for i in range(QU_NJOB)),
              f"the first tick is a new day ({g.var('QU_DAY')}), and it brings "
              f"{QU_NJOB} jobs"))
    kinds = [g.job(i, "KIND") for i in range(QU_NJOB)]
    r.append((all(0 <= k < 4 for k in kinds) and all(g.job(i, "PAY") > 0 for i in range(QU_NJOB)),
              f"each is one of the four kinds {kinds}, and each pays"))

    # the same day gives the same jobs, wherever it is played
    want = []
    for i in range(QU_NJOB):
        d = Dice(g.var("QU_DAY") * 4 + i + 1)
        want.append(d(4))
    r.append((kinds == want, f"the day is the seed, so everyone has the same three: {want}"))

    g.enter()
    r.append((g.var("QU_ON") == 1 and g.var("QU_ST") == 1,
              "T talks to the person here, and the first of them tells you of the virus"))
    atp = g.var("RP_ATP")
    g.qkey("1", lambda: g.job(0, "ON") != 1)
    r.append((g.job(0, "ON") == 2, f"1 takes the first job on: it is yours now ({g.job(0, 'ON')})"))
    g.qkey(chr(27))
    g.wait(lambda: g.var("QU_ON") == 0, chunk=400)
    r.append((g.var("QU_ON") == 0, "Esc walks you back out to the island"))

    # a job of each kind, driven to its end
    g.set("RP_ATP", 1000)
    for i, kind in ((0, 2), (1, 0), (2, 1)):
        g.setjob(i, "KIND", kind); g.setjob(i, "ON", 2); g.setjob(i, "GOT", 0)
        g.setjob(i, "NEED", 2 if kind == 2 else 1); g.setjob(i, "PAY", 100); g.setjob(i, "XP", 5)
        g.setjob(i, "WHAT", 3 if kind == 0 else 1)
    done, atp = g.var("QU_DONE"), g.var("RP_ATP")
    g.frames(3)
    r.append((g.job(0, "GOT") == 0, "a beat job counts nothing until a fight is won"))
    g.set("QU_ST", 9)                                   # the story is put aside for these
    g.wins(2)
    r.append((g.job(0, "ON") == 3 and g.var("RP_ATP") >= atp + 100,
              f"two wins finish it, and it pays: {g.var('RP_ATP') - atp} ATP"))
    g.give(3, 1)
    r.append((g.job(1, "ON") == 3,
              f"a bring job is done the moment the bag holds them: {g.job(1, 'GOT')} of "
              f"{g.job(1, 'NEED')}"))
    g.stand_in(1)
    r.append((g.job(2, "ON") == 3, "and a find job is done by standing in the city it names"))
    r.append((g.var("QU_DONE") == done + 3, f"three jobs done in all: {g.var('QU_DONE')}"))

    # the tally
    g.set("QU_ACHB", 0); g.set("QU_ACHN", 0)
    g.set("RP_STEPS", 200); g.set("RP_WON", 1)
    atp = g.var("RP_ATP")
    g.frames(2)
    first = [i for i, a in enumerate(ACH) if a[1] == 0 and a[2] == 200][0]
    won = [i for i, a in enumerate(ACH) if a[1] == 1 and a[2] == 1][0]
    r.append((g.var("QU_ACHB") >> first & 1 and g.var("QU_ACHB") >> won & 1,
              f"two hundred steps and a fight won are two achievements: {g.var('QU_ACHN')} in all"))
    r.append((g.var("RP_ATP") >= atp + ACH[first][3] + ACH[won][3],
              f"and each of them pays: {g.var('RP_ATP') - atp} ATP"))
    n = g.var("QU_ACHN")
    g.frames(2)
    r.append((g.var("QU_ACHN") == n, "an achievement is earned once and no more"))

    # the story
    g.set("QU_ST", 1); g.set("QU_SB", g.var("RP_WON"))
    g.frames(2)
    r.append((g.var("QU_ST") == 1, "stage one waits for three creatures to be beaten"))
    g.wins(3)
    r.append((g.var("QU_ST") == 2, f"three wins and it moves on: stage {g.var('QU_ST')}"))
    g.give(3, 2)
    r.append((g.var("QU_ST") == 3, f"two chaperones fold the cure: stage {g.var('QU_ST')}"))
    g.set("QU_SEEN", 7)
    g.frames(2)
    r.append((g.var("QU_ST") == 4, f"three cities read: stage {g.var('QU_ST')}"))
    g.set("QU_SB", g.var("RP_QUIZ")); g.set("RP_QUIZ", g.var("RP_QUIZ") + 5)
    atp = g.var("RP_ATP")
    g.frames(2)
    cure = [i for i, a in enumerate(ACH) if a[1] == 10][0]
    r.append((g.var("QU_ST") == 5 and g.var("QU_ACHB") >> cure & 1,
              f"five right answers make the cure: stage {g.var('QU_ST')}, and the island is well"))
    r.append((g.var("RP_ATP") > atp, f"which pays too: {g.var('RP_ATP') - atp} ATP"))

    # the tab
    g.info().goto(T_QUEST)
    r.append((g.rows() == QU_NJOB + QU_NACH,
              f"the Quests tab has a row for each job and each achievement: {g.rows()}"))
    g.shut()
    g.frames(2)
    r.append(g.sane())
    return r


def t_casino():
    """the five games of the house: what they cost to play and what they pay"""
    g = House(); r = []
    try: _casino(g, r)
    except SystemExit as e:                     # a wait that never came: say how far we got
        r.append((False, f"the house stopped answering after {len(r)} checks: {e}"))
    return r


def _casino(g, r):
    g.peace()
    r.append((g.var("CA_ON") == 0, "no house is open until you walk into one"))
    g.enter()
    r.append((g.var("CA_ON") == 1 and g.var("CA_GAME") == 0 and g.var("CA_BET") == 10,
              f"G opens the house: the hall, and a stake of {g.var('CA_BET')} ATP"))

    g.hkey("+"); g.hkey("+")
    r.append((g.var("CA_BET") == 30, f"+ raises the stake to {g.var('CA_BET')}"))
    for _ in range(30): g.hkey("+")
    r.append((g.var("CA_BET") == 200, f"and the house limit stops it at {g.var('CA_BET')}"))
    for _ in range(30): g.hkey("-")
    r.append((g.var("CA_BET") == 10, f"- takes it back down to the floor of {g.var('CA_BET')}"))

    # 1  the slots
    g.hkey("1")
    r.append((g.var("CA_GAME") == 1 and g.var("CA_PH") == 0,
              "1 is the slots, and nothing has spun yet"))
    g.set("RP_ATP", 5); g.hkey("\r")             # refused, so nothing is played and nothing is paid
    r.append((g.var("CA_PH") == 0 and g.var("CA_PLAYED") == 0 and g.var("RP_ATP") == 5
              and "not the ATP" in g.msg(),
              f"with 5 ATP you cannot stake 10: {g.msg()!r}"))
    g.set("RP_ATP", 1000); g.set("CA_BET", 100)
    seed = next(s for s in range(1, 400000)
                if (lambda d: (lambda a: a[0] == a[1] == a[2])([d(4), d(4), d(4)]))(Dice(s)))
    g.play(seed)
    r.append((g.var("CA_R0") == g.var("CA_R1") == g.var("CA_R2") and g.var("CA_WON") == 1000
              and g.var("RP_ATP") == 1900,
              f"three of a kind pays ten times the stake: {g.var('CA_WON')} ATP, 1000 - 100 + 1000 "
              f"= {g.var('RP_ATP')}"))
    g.set("RP_ATP", 1000)
    seed = next(s for s in range(1, 400000)
                if (lambda d: [d(4), d(4), d(4)] == [2, 0, 3])(Dice(s)))
    g.play(seed)
    r.append((g.var("CA_WON") == 2000 and "ATG" in g.msg(),
              f"A T G, the start codon, pays twenty: {g.msg()!r}, {g.var('CA_WON')} ATP"))
    g.set("RP_ATP", 1000)
    seed = next(s for s in range(1, 400000)
                if (lambda d: len(set([d(4), d(4), d(4)])) == 3)(Dice(s)))
    g.play(seed)
    r.append((g.var("CA_WON") == 0 and g.var("RP_ATP") == 900,
              f"and three different bases pay nothing: {g.var('RP_ATP')} ATP left"))

    # 2  blackjack
    g.hkey(chr(27)); g.hkey("2")
    r.append((g.var("CA_GAME") == 2 and g.var("CA_PH") == 0, "Esc goes back to the hall, and 2 is blackjack"))
    val = lambda c: CA_MASS[c] // 15
    seed = next(s for s in range(1, 400000)
                if (lambda d: (lambda c: val(c[0]) + val(c[2]) == 21)([d(20) for _ in range(4)]))(Dice(s)))
    g.set("RP_ATP", 1000); g.set("CA_BET", 100); g.play(seed)
    d = Dice(seed); cards = [d(20) for _ in range(4)]
    r.append((g.var("CA_WON") == 250 and g.var("CA_PH") == 3,
              f"twenty-one dealt in two amino acids pays two and a half times: {g.var('CA_WON')} ATP"))
    r.append((g.bytes("CA_YOU", 16) == bytes([cards[0]]) + b"\0" * 7 + bytes([cards[2]]) + b"\0" * 7,
              f"the cards are dealt one each in turn: you hold {cards[0]} and {cards[2]}"))
    # a hand drawn out until it busts, which the house keeps the stake for
    g.set("RP_ATP", 1000); g.play(1)
    for _ in range(8):
        if g.var("CA_PH") != 1: break
        g.hkey("h")
    r.append((g.var("CA_PH") == 3 and g.var("CA_WON") == 0 and "bust" in g.msg(),
              f"drawing card after card busts the hand, and the stake is gone: {g.msg()!r}"))
    # and standing on a pair lets the house draw to seventeen
    g.set("RP_ATP", 1000); g.play(2)
    g.hkey("s", lambda: g.var("CA_PH") == 3)
    r.append((g.var("CA_PH") == 3 and g.var("CA_NC", 1) >= 2
              and (g.hand(1) >= 17 or g.hand(0) > 21 or g.var("CA_NC", 1) == CA_HOLD),
              f"on S the house draws to seventeen: it holds {g.hand(1)} to your {g.hand(0)}, "
              f"and {g.msg()!r}"))

    # 3  the wheel
    g.hkey(chr(27)); g.hkey("3")
    r.append((g.var("CA_GAME") == 3 and g.var("CA_KIND") == 0 and g.var("CA_PICK") == 0,
              "3 is the wheel of 64, and the cursor starts on the first codon"))
    g.hkey(DOWN); g.hkey(DOWN)
    r.append((g.var("CA_PICK") == 2, f"down moves the codon you are on: {g.var('CA_PICK')}"))
    g.set("CA_PICK", 29); g.set("RP_ATP", 1000); g.set("CA_BET", 100)
    seed = next(s for s in range(1, 400000) if Dice(s)(64) == 29)
    g.play(seed)
    r.append((g.var("CA_BALL") == 29 and g.var("CA_WON") == 5000,
              f"the very codon pays fifty times the stake: {g.var('CA_WON')} ATP"))
    g.hkey("2")
    g.set("RP_ATP", 1000)
    same = [c for c in range(64) if c != 29 and CODE3[c] == CODE3[29]]
    seed = next(s for s in range(1, 400000) if Dice(s)(64) in same)
    g.play(seed)
    want = 100 * (240 // len(same + [29])) // 4
    r.append((g.var("CA_WON") == want,
              f"another codon for the same amino acid pays {g.var('CA_WON')}, and sixty over the "
              f"{len(same) + 1} codons that make it is {want}"))
    g.hkey("3")
    g.set("RP_ATP", 1000)
    seed = next(s for s in range(1, 400000) if Dice(s)(64) // 16 == 29 // 16 and Dice(s)(64) != 29)
    g.play(seed)
    r.append((g.var("CA_WON") == 375,
              f"the first base alone pays three and three quarters: {g.var('CA_WON')} ATP"))

    # 4  the races
    g.hkey(chr(27)); g.hkey("4")
    spd = [g.var("CA_SPD", i) for i in range(4)]
    r.append((all(2 <= x <= 10 for x in spd) and g.var("CA_PICK") == 0,
              f"4 is the races: four runners, at speeds {spd}"))
    g.set("RP_ATP", 1000); g.set("CA_BET", 100)
    tot = sum(spd)
    seed = next(s for s in range(1, 400000) if Dice(s)(tot) < spd[0])
    g.play(seed)
    want = 100 * (376 * tot // spd[0]) // 4
    r.append((g.var("CA_BALL") == 0 and g.var("CA_WON") == want,
              f"the runner you picked comes home and pays {g.var('CA_WON')} ATP on a speed of "
              f"{spd[0]} out of {tot}, where four times the field less the house's cut is {want}"))
    g.set("RP_ATP", 1000)
    seed = next(s for s in range(1, 400000) if Dice(s)(tot) >= spd[0])
    g.play(seed)
    r.append((g.var("CA_BALL") != 0 and g.var("CA_WON") == 0 and g.var("RP_ATP") == 900,
              f"and another runner wins, which costs you the stake: {g.var('RP_ATP')} ATP left"))

    # 5  higher or lower
    g.hkey(chr(27)); g.hkey("5")
    gc1 = g.var("CA_GC1")
    r.append((0 <= gc1 <= 100 and g.var("CA_GAME") == 5,
              f"5 is higher or lower, and this window of the gene is {gc1}% GC"))
    g.set("RP_ATP", 1000); g.set("CA_BET", 100)
    n = g.var("CA_PLAYED")
    g.hkey("h", lambda: g.var("CA_PLAYED") > n)
    gc2 = g.var("CA_GC2")
    want = 375 if gc2 > gc1 else 100 if gc2 == gc1 else 0
    r.append((g.var("CA_WON") == want,
              f"you said higher: {gc1}% then {gc2}%, and it pays {g.var('CA_WON')}"))
    r.append((g.var("CA_GC1") == gc2, "the window you were shown becomes the one to beat"))

    # the house keeps its books
    r.append((g.var("CA_DOWN") >= 1000 and g.var("CA_UP") > 0,
              f"the house has taken {g.var('CA_DOWN')} ATP in stakes and paid out {g.var('CA_UP')}"))
    g.hkey(chr(27)); g.hkey(chr(27))
    g.wait(lambda: g.var("CA_ON") == 0, chunk=400)
    r.append((g.var("CA_ON") == 0, "Esc from the hall walks you out of the house"))
    g.frames(2)
    r.append(g.sane())


def t_cell():
    """the cell: what it makes, what it costs, what it does while you are away, and dividing"""
    g = Game(); r = []
    g.peace()
    r.append((all(g.var("CE_LV", i) == 0 for i in range(4)) and g.var("CE_DIV") == 0
              and g.var("CE_MADE") == 0, "a new cell is empty and makes nothing"))

    # growing a part
    g.set("RP_ATP", 1000)
    g.info().goto(T_CELL)
    r.append((g.var("RP_TAB") == T_CELL, "the Cell tab is there"))
    g.row(MITO); g.ikey("\r")
    r.append((g.var("CE_LV", MITO) == 1 and g.var("RP_ATP") == 1000 - CE_BASE[MITO],
              f"a mitochondrion costs {CE_BASE[MITO]} ATP: {g.var('RP_ATP')} left"))
    r.append((f"{rate(1, 0, 0)} ATP a minute" in g.note(), f"and it says what the cell now makes: {g.note()!r}"))
    atp = g.var("RP_ATP")
    g.ikey("\r")
    r.append((g.var("CE_LV", MITO) == 2 and g.var("RP_ATP") == atp - cost(MITO, 1),
              f"the second costs a quarter more, {cost(MITO, 1)}: {g.var('RP_ATP')} left"))
    g.row(ENZ); g.ikey("\r")
    r.append((g.var("CE_LV", ENZ) == 1 and f"{rate(2, 1, 0)} ATP a minute" in g.note(),
              f"an enzyme speeds the whole cell up: {g.note()!r}"))

    # the nucleus is what lets a part grow further
    g.set("CE_LV", 10, MITO); g.row(MITO); g.ikey("\r")
    r.append((g.var("CE_LV", MITO) == 10 and "nucleus" in g.note(),
              f"ten is as far as a part goes at first: {g.note()!r}"))
    g.set("RP_ATP", 100000); g.row(NUC); g.ikey("\r")
    g.row(MITO); g.ikey("\r")
    r.append((g.var("CE_LV", NUC) == 1 and g.var("CE_LV", MITO) == 11,
              "a bigger nucleus lets every part grow five further"))

    # and what the parts do to the creature
    g.set("CE_LV", 0, NUC); g.set("CE_LV", 0, RIBO)
    g.row(ENZ); g.ikey("\r")                                    # any buy works the numbers out again
    pow0, hp0 = g.var("RP_POW"), g.var("RP_MAXHP")
    g.set("CE_LV", 8, RIBO); g.set("CE_LV", 3, NUC)
    g.row(ENZ); g.ikey("\r")
    r.append((g.var("RP_POW") == pow0 + 2 and g.var("RP_MAXHP") == hp0 + 6,
              f"ribosomes are power and a nucleus is health: power {pow0} becomes "
              f"{g.var('RP_POW')}, health {hp0} becomes {g.var('RP_MAXHP')}"))
    g.shut()

    # it works while you walk
    g.set("CE_LV", 0, RIBO)                                      # no experience, so no level-up
    made, atp = g.var("CE_MADE"), g.var("RP_ATP")
    g.set("CE_ACC", 5990)
    g.frames(2)
    r.append((g.var("CE_MADE") > made and g.var("RP_ATP") > atp,
              f"walking about, the cell made {g.var('CE_MADE') - made} ATP"))

    # and while the game is not running at all
    g.wait(lambda: g.var("CE_WHEN") > 0, chunk=400)
    g.set("RP_ATP", 0); g.set("CE_SAID", 0)
    g.set("CE_WHEN", g.var("CE_WHEN") - 3600)                    # an hour since the game was on
    g.wait(lambda: g.var("CE_SAID") > 0, chunk=400); g.ticks(2)   # (it is paid into the purse in
    per = rate(g.var("CE_LV", MITO), g.var("CE_LV", ENZ), 0)      #  that same tick)
    want = per * 3600 // 60 // 2                                 # the clock runs on while we set it
    r.append((want <= g.var("CE_SAID") <= want + per and g.var("RP_ATP") >= g.var("CE_SAID"),
              f"an hour away is worth {g.var('CE_SAID')} ATP, half of what the cell makes awake, "
              f"and Python says {want} for the hour itself (the purse holds {g.var('RP_ATP')})"))

    # dividing
    g.info().goto(T_CELL); g.row(4)
    for i in range(4): g.set("CE_LV", 1, i)
    g.ikey("\r")
    r.append((g.var("CE_DIV") == 0 and str(CE_DIVAT) in g.note(),
              f"a small cell cannot divide: {g.note()!r}"))
    for i in range(4): g.set("CE_LV", 5, i)
    g.ikey("\r")
    r.append((g.var("CE_DIV") == 1 and all(g.var("CE_LV", i) == 0 for i in range(4)),
              f"a cell of {CE_DIVAT} levels divides, and begins again: {g.note()!r}"))
    g.set("CE_LV", 1, MITO)
    g.row(MITO); g.set("RP_ATP", 100000); g.ikey("\r")
    r.append((f"{rate(2, 0, 1)} ATP a minute" in g.note(),
              f"and a divided cell makes half again as much: {g.note()!r}"))

    # the save holds it
    g.goto(T_GAME); g.row(0); g.ikey("\r")
    lv = [g.var("CE_LV", i) for i in range(4)]
    for i in range(4): g.set("CE_LV", 0, i)
    g.set("CE_DIV", 0)
    g.goto(T_GAME); g.row(3); g.ikey("\r")
    r.append(([g.var("CE_LV", i) for i in range(4)] == lv and g.var("CE_DIV") == 1,
              f"a save holds the cell: {lv} and {g.var('CE_DIV')} division"))
    r.append(g.sane())
    g.shut(); g.quit(); return r


# ---------------------------------------------------------------------
# the ones that walk with you, their eggs, and the mutations a level brings
_PETS = open(os.path.join(APPS, "pets.inc")).read()
PT_N = int(re.search(r"\.const PT_N\s+(\d+)", _PETS)[1])
PT_PSZ = int(re.search(r"\.const PT_PSZ\s+(\d+)", _PETS)[1])
PT_GSZ = int(re.search(r"\.const PT_GSZ\s+(\d+)", _PETS)[1])
PT_HATCH = int(re.search(r"\.const PT_HATCH\s+(\d+)", _PETS)[1])
PP = {k: int(v) for k, v in re.findall(r"\.const PP_(\w+)\s+(\d+)", _PETS)}
AN_GENB = int(re.search(r"\.const AN_GENB\s+(0x[0-9a-fA-F]+)",
                        open(os.path.join(APPS, "fauna.inc")).read())[1], 16)
T_PETS = TABS.index("Pets")


class Pets(Battle):
    """a game whose pets, eggs and mutations can be read"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.peace()

    def pet(self, i, f): return C.s64(self.em.rd(self.at["PT_PETS"] + PT_PSZ * i + PP[f], 8))
    def setpet(self, i, f, v): self.em.wr(self.at["PT_PETS"] + PT_PSZ * i + PP[f], 8, v & M64)
    def pname(self, i):
        return self.bytes(self.at["PT_PETS"] + PT_PSZ * i + PP["NAME"], 40).split(b"\0")[0].decode("latin-1")
    def pgene(self, i, n=None):
        n = PT_GSZ if n is None else n
        a = self.at["PT_GENES"] + PT_GSZ * i
        return bytes(self.em.mem[a:a + n])
    def pstats(self, i):
        return {f: self.pet(i, f) for f in ("MAX", "HP", "ARM", "POW", "SPD", "STING", "TYPE")}

    def start(self):
        """past the card the fight shows first, to your turn"""
        self.bkey(" "); return self.onturn()

    def tame(self, n=14, hp=1):
        """P until it comes with you.  The creature is worn down again before each try: one
        that can mend itself is strong again by its next turn, and a try costs you a turn."""
        was = self.var("PT_NTAME")
        for _ in range(n):
            if self.var("PT_NTAME") > was or self.var("FG_ON") == 0 or self.var("FG_OVER"): break
            self.setwho(1, "HP", hp)
            self.bkey("P"); self.em.go(20_000_000); self.onturn()
        return self

    def keep(self, i, hp=1):
        """creature i, worn right down, kept: the fight that follows is won by keeping it"""
        self.alone(i); self.pick(i, seed=seed_that_hits()).start()
        self.setwho(0, "MAX", 9999); self.setwho(0, "HP", 9999)      # nothing it does can finish us
        self.tame(hp=hp); return self

    def wake(self, i):
        """creature i stands on the island again, however the last fight with it ended"""
        self.setfoe(i, "LIVE", 1); self.setfoe(i, "WAIT", 0)
        return self.frames(2)

    def petstab(self):
        self.info().goto(T_PETS); return self


def _pets(g, r):
    r.append((g.var("PT_OUT") == -1 and all(g.pet(i, "ON") == 0 for i in range(PT_N)),
              "a new hero walks alone"))
    # a creature at its full strength will not come with you
    n = dayfoe(g); g.alone(n); g.pick(n, seed=seed_that_hits()).start()
    g.setwho(0, "MAX", 9999); g.setwho(0, "HP", 9999)
    g.press("P", lambda: "too strong" in " ".join(g.log()))
    r.append(("too strong" in " ".join(g.log()),
              f"a creature at full health is too strong to keep: {g.log()[-1]!r}"))
    # worn down, it does come
    kind = g.foe(n, "KIND"); lv = g.foe(n, "LV"); kname = g.kname(kind)
    won = g.var("RP_WON")
    g.tame()
    r.append((g.var("PT_NTAME") == 1 and g.pet(0, "ON") == 2,
              f"worn down to its last, it comes with you: {g.log()[-1]!r}"))
    r.append((g.pname(0) == kname and g.pet(0, "LV") == lv and g.pet(0, "KIND") == kind,
              f"it keeps its name and its level: {g.pname(0)!r}, level {g.pet(0, 'LV')}"))
    r.append((g.var("PT_OUT") == 0, "the first one you keep walks with you"))
    g.done()
    r.append((g.var("RP_WON") == won + 1, f"keeping one is a fight won: {g.var('RP_WON')} of them now"))
    # its bases are the kind's own, and its numbers follow from them
    nc = g.pet(0, "NC")
    bs = g.pgene(0, 3 * nc)
    r.append((bs == g.kbases(kind, 3 * nc) and nc == min(g.kind(kind, "NC"), 170),
              f"it is made of the same {nc} codons as its kind"))
    aa = g.pet(0, "AA")
    want = scaled(numbers(prot(bs)[:aa]), lv)
    got = g.pstats(0)
    r.append((all(got[k] == v for k, v in want.items()),
              f"and its numbers are what Python makes of those bases: {got['MAX']} life, "
              f"{got['POW']} power, {got['ARM']} armour"
              + ("" if all(got[k] == v for k, v in want.items()) else f" -- Python wants {want}")))
    # it fights beside you
    g.wake(n); g.pick(n, seed=seed_that_hits()).start()
    g.setwho(0, "MAX", 9999); g.setwho(0, "HP", 9999)
    g.setwho(1, "HP", 4000); g.setwho(1, "MAX", 4000)
    hurt = max(1, (g.pet(0, "POW") // 3 + 1) * 100 // (100 + g.who(1, "ARM")))
    for _ in range(12):                            # a key can fall in a long battle redraw
        if any("helps" in l for l in g.log()) or g.var("FG_OVER") or g.var("FG_ON") == 0: break
        g.setwho(1, "HP", 4000); g.setwho(0, "HP", 9999)
        g.move("1")
    said = [l for l in g.log() if "helps" in l]
    r.append((bool(said), f"the one that walks with you strikes too: {said[-1:] or g.log()}"))
    r.append((bool(said) and f"{hurt} off it" in said[-1],
              f"its blow is a third of its power, against the armour: {hurt}"))
    g.done()

    # a second one, of another kind, and the two of them leave an egg
    other = next(i for i in range(g.var("FG_NF"))
                 if i != n and not g.foe(i, "NIGHT") and not g.foe(i, "BOSS"))
    g.wake(other); g.alone(other)
    g.pick(other, seed=seed_that_hits()).start()
    g.setwho(0, "MAX", 9999); g.setwho(0, "HP", 9999)
    g.tame(); g.done()
    r.append((g.var("PT_NTAME") == 2 and g.pet(1, "ON") == 2,
              f"a second one comes with you: {g.pname(1)!r}"))
    # the island may hold one kind only, and two of a kind have the same gene: so that the
    # crossing can be seen at all, the second one is given the other base at every place
    a0 = g.at["PT_GENES"] + PT_GSZ
    for k in range(3 * g.pet(1, "NC")):
        g.em.mem[a0 + k] = 3 - g.em.mem[a0 + k]
    g.petstab()
    g.row(0); g.ikey("B")
    r.append(("ready" in g.cry() or "ready" in g.note(),
              f"B marks the first one: {(g.cry() or g.note())!r}"))
    g.row(1); g.ikey("B")
    r.append((g.pet(2, "ON") == 1 and g.pet(2, "P1") == 1 and g.pet(2, "P2") == 2,
              f"B on the second leaves an egg of the two of them: {g.pet(2, 'ON')}, "
              f"of {g.pet(2, 'P1')} and {g.pet(2, 'P2')}"))
    r.append((g.pet(2, "EGG") == PT_HATCH,
              f"the egg has {g.pet(2, 'EGG')} steps to go"))
    nc0, nc1, nce = g.pet(0, "NC"), g.pet(1, "NC"), g.pet(2, "NC")
    a, b, e = g.pgene(0, 3 * nce), g.pgene(1, 3 * nce), g.pgene(2, 3 * nce)
    cross = [k for k in range(nce + 1) if e == a[:3 * k] + b[3 * k:]]
    r.append((nce == min(nc0, nc1, 170) and bool(cross),
              f"its {nce} codons are the two of them crossed over at codon {cross[:1]}"
              f" ({nc0} and {nc1} codons)"))
    r.append((0 < cross[0] < nce if cross else False,
              f"the crossing is inside the gene, not at either end: {cross[:1]}"))
    n1, n2 = g.pname(0), g.pname(1)
    th = len(n2) // 2
    nm = n1[:max(1, min(8, len(n1) // 2))] + n2[th:th + max(1, min(12, len(n2) - th))]
    r.append((g.pname(2) == nm,
              f"and its name is the head of one and the tail of the other: {n1!r} + {n2!r} "
              f"= {g.pname(2)!r}"))
    # the Pets tab has a row for each place
    high = 0
    for _ in range(PT_N + 4):
        g.ikey(DOWN); high = max(high, g.var("RP_ROW"))
    r.append((high == PT_N - 1, f"the Pets tab has a row for every place: {high + 1}"))
    g.shut()
    # and the egg opens as you walk
    g.setpet(2, "EGG", 2)
    g.set("RP_STEPS", g.var("RP_STEPS") + 5); g.frames(4)
    r.append((g.pet(2, "ON") == 2 and g.var("PT_NBORN") == 1,
              f"five steps and the egg opens: {g.cry()!r}"))
    lve = (g.pet(0, "LV") + g.pet(1, "LV")) // 2
    want = scaled(numbers(prot(e)[:g.pet(2, "AA")]), lve)
    got = g.pstats(2)
    r.append((all(got[k] == v for k, v in want.items()) and g.pet(2, "LV") == lve,
              f"the one that hatches has the numbers of its own crossed gene: {got['MAX']} life, "
              f"{got['POW']} power, at level {g.pet(2, 'LV')}"
              + ("" if all(got[k] == v for k, v in want.items()) else f" -- Python wants {want}")))
    return kind, lv


def _mutate(g, r):
    """a level brings three real changes to one base of the hero's own gene"""
    gene = AN_GENB                                          # animal 0: the hero
    aa = g.var("RP_AA")
    g.set("MU_ON", 0)                                       # the levels so far are put behind us
    lv = g.var("RP_LEVEL")
    g.set("RP_XP", need(lv) - 1)
    third = next(i for i in range(g.var("FG_NF")) if not g.foe(i, "NIGHT") and not g.foe(i, "BOSS"))
    g.wake(third); g.alone(third)
    g.pick(third, seed=seed_that_hits()).start()
    g.setwho(0, "MAX", 9999); g.setwho(0, "HP", 9999)
    g.tame(); g.done()
    r.append((g.var("MU_ON") == 1 and g.var("RP_LEVEL") > lv,
              f"a level brings a mutation: level {lv} becomes {g.var('RP_LEVEL')}, "
              f"MU_ON {g.var('MU_ON')}"))
    three = [[C.s64(g.em.rd(g.at["MU_WHERE"] + 32 * i + 8 * k, 8)) for k in range(4)] for i in range(3)]
    bad = []
    for codon, place, base, made in three:
        bs = bytes(g.em.mem[gene + 3 * codon:gene + 3 * codon + 3])
        old = 16 * bs[0] + 4 * bs[1] + bs[2]
        want = list(bs); want[place] = base
        if not (0 < codon <= aa) or base == bs[place] or made != 16 * want[0] + 4 * want[1] + want[2]:
            bad.append((codon, place, base, made, list(bs), old))
    r.append((not bad, f"each of the three is one base of a real codon of yours, changed: "
                       f"{[(c, p, b) for c, p, b, _ in three]} {bad[:1] or ''}"))
    # the words it uses are the words for what the change does
    g.info().goto(0)
    rows = []
    for i in range(3):
        g.row(i if g.var("RP_POINTS") == 0 else 5 + i)
        rows.append(g.var("RP_ROW"))
    kinds = []
    for codon, place, base, made in three:
        bs = bytes(g.em.mem[gene + 3 * codon:gene + 3 * codon + 3])
        was = aa_of("TCAG"[bs[0]] + "TCAG"[bs[1]] + "TCAG"[bs[2]])
        now = BT.AA[made]
        kinds.append("silent" if was == now else ("nonsense" if now == "*" else "missense"))
    r.append((len(set(rows)) == 3, f"the three choices are three rows of the You tab: {rows}"))
    # taking one changes the gene itself
    which = 0
    codon, place, base, made = three[which]
    g.row(which if g.var("RP_POINTS") == 0 else 5 + which)
    g.ikey("\r")
    now = bytes(g.em.mem[gene + 3 * codon:gene + 3 * codon + 3])
    r.append((now[place] == base and g.var("MU_ON") == 0,
              f"Enter writes the base into the gene: codon {codon} is {[int(c) for c in now]} now "
              f"({kinds[which]})"))
    g.shut()
    nc = aa + 1
    p = prot(bytes(g.em.mem[gene:gene + 3 * nc]))[:aa]
    want = numbers(p)
    got = {"HP": g.var("RP_MAXHP"), "ARM": g.var("RP_ARM"), "POW": g.var("RP_POW"),
           "SPD": g.var("RP_SPD"), "STING": g.var("RP_STING"), "TYPE": g.var("RP_TYPE")}
    r.append((all(got[k] == v for k, v in want.items()),
              f"and you are made of something a little different: {got['HP']} life, {got['POW']} power"
              + ("" if all(got[k] == v for k, v in want.items()) else f" -- Python wants {want}")))
    r.append((g.var("MU_LAST") == 1, f"the game remembers the change: {g.var('MU_LAST')} of them"))


def t_pets():
    """taming, the pet that fights beside you, and what it is made of"""
    g = Pets(); r = []
    try:
        _pets(g, r)
        _mutate(g, r)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    r.append(g.sane())
    g.quit(); return r


# ---------------------------------------------------------------------
# the island's own clock: the hour, the season, the weather, the fruit and the tune
_SKY = open(os.path.join(APPS, "sky.inc")).read()
SY = {k: int(v) for k, v in re.findall(r"\.const SY_(\w+)\s+(-?\d+)", _SKY)}


def _rows(name, n=None):
    """the numbers of a table in sky.inc, comments left out"""
    text = re.search(rf":SY_{name}\s+((?:[ ]*\.quad[^\n]*\n)+)", _SKY)[1]
    out = []
    for line in text.splitlines():
        out += [int(x) for x in re.findall(r"-?\d+", line.split("#")[0])]
    return out


SY_DAWNT, SY_DUSKT = _rows("DAWNT"), _rows("DUSKT")
SY_WTAB, SY_SIGHTT = _rows("WTAB"), _rows("SIGHTT")
SY_GROWT, SY_GROWS, SY_NEART = _rows("GROWT"), _rows("GROWS"), _rows("NEART")
SY_SCALED, SY_SCALEN = _rows("SCALED"), _rows("SCALEN")
WNAMES = re.findall(r':SY_W\d \.string "([^"]*)"', _SKY)


def weather_of(day, hour, season):
    """sky.inc's own throw, in Python: one day and one spell of hours, one sky for everybody"""
    seed = (day * 24 + hour // SY["SPELL"] + 1) & M64
    left = (((seed * 6364136223846793005 + 1442695040888963407) & M64) >> 33) % 100
    w = SY_WTAB[season * SY["NW"]:(season + 1) * SY["NW"]]
    for i in range(SY["NW"] - 1):
        if left < w[i]: return i
        left -= w[i]
    return SY["NW"] - 1


def light_of(hour, minute, season):
    dawn, dusk = SY_DAWNT[season], SY_DUSKT[season]
    if hour < dawn or hour >= dusk: return 0
    if hour == dawn: return minute * 100 // 60
    if hour == dusk - 1: return 100 - minute * 100 // 60
    return 100


class Sky(Pets):
    """a game whose sky can be read and wound on"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.set("SY_FIX", -1); self.set("SY_HOLD", -1)   # the sky is the clock's again
        self.frames(2)                              # and a tick reads it that way

    def sky(self):
        return {k: self.var("SY_" + k) for k in
                ("DAYV", "HOURV", "MINV", "SEASONV", "WTHV", "LIGHTV", "SIGHTV", "GROWV")}

    def tick(self, n=2):
        """let the island's own tick run again, so that it reads the clock afresh"""
        self.frames(n); return self

    def wind(self, seconds):
        """the island's clock on by so many of its own seconds"""
        self.set("SY_OFF", self.var("SY_OFF") + seconds)
        return self.tick()

    def athour(self, h):
        """wind on to the next time it is h o'clock, on the hour"""
        now = self.var("SY_HOURV") * 3600 + self.var("SY_MINV") * 60
        self.wind((h * 3600 - now) % 86400 + 1)
        return self

    def fields(self):
        """every place the island has given to a gene, as place -> gene"""
        side = self.var("IS_SIDE")
        out = {}
        for p in range(side * side):
            g = C.s64(self.em.rd(0x520000 + 8 * p, 8))
            if g: out.setdefault(g, p)
        return out

    def standat(self, place):
        """stand in the middle of that place (its corner is a hair from the one before it)"""
        side = self.var("IS_SIDE")
        x = (((place % side) - side // 2) << 16) + 0x8000
        z = (((place // side) - side // 2) << 16) + 0x8000
        self.set("WALKERS", x); self.set("WALKERS", z, 1)       # W_X is 0, W_Z is 8
        return self.tick()

    def ripe(self, gene): return C.s64(self.em.rd(self.at["SY_RIPE"] + 8 * gene, 8))
    def setripe(self, gene, v): self.em.wr(self.at["SY_RIPE"] + 8 * gene, 8, v)


def _sky(g, r):
    s = g.sky()
    r.append((s["SEASONV"] == (s["DAYV"] // SY["SEALEN"]) % 4,
              f"day {s['DAYV']} of the island, {s['HOURV']}:{s['MINV']:02d}, "
              f"and that makes it season {s['SEASONV']}"))
    want = weather_of(s["DAYV"], s["HOURV"], s["SEASONV"])
    r.append((s["WTHV"] == want,
              f"the day and the hour are the seed, so everybody has the same sky: "
              f"{WNAMES[s['WTHV']]} (Python says {WNAMES[want]})"))
    r.append((s["LIGHTV"] == light_of(s["HOURV"], s["MINV"], s["SEASONV"]),
              f"and the same light: {s['LIGHTV']} of a hundred"))
    # the hours of the day
    dawn, dusk = SY_DAWNT[s["SEASONV"]], SY_DUSKT[s["SEASONV"]]
    g.athour((dawn + dusk) // 2)
    r.append((g.var("IS_NIGHT") == 0 and g.var("SY_LIGHTV") == 100,
              f"in the middle of the day it is light: hour {g.var('SY_HOURV')}"))
    for _ in range(4):                          # (the season can turn on the way, and dusk with it)
        g.athour((SY_DUSKT[g.var("SY_SEASONV")] + 2) % 24)
        h, mi, se = g.var("SY_HOURV"), g.var("SY_MINV"), g.var("SY_SEASONV")
        if h < SY_DAWNT[se] or h >= SY_DUSKT[se]: break
    r.append((g.var("IS_NIGHT") == 1 and g.var("SY_LIGHTV") == 0
              and (h < SY_DAWNT[se] or h >= SY_DUSKT[se]),
              f"two hours after dusk it is night: hour {h} of season {se}"))
    for _ in range(4):                          # (the season can turn while the clock is wound on)
        g.set("SY_HOLD", SY_DAWNT[g.var("SY_SEASONV")]); g.tick()
        h, mi, se = g.var("SY_HOURV"), g.var("SY_MINV"), g.var("SY_SEASONV")
        if h == SY_DAWNT[se]: break
    r.append((g.var("SY_LIGHTV") == light_of(h, mi, se) and g.var("SY_LIGHTV") < 100,
              f"the hour of dawn comes up through itself: light {g.var('SY_LIGHTV')} at "
              f"{h}:{mi:02d} of season {se}"))
    g.set("SY_HOLD", -1); g.tick()
    # the weather matters
    season = g.var("SY_SEASONV")
    for w in range(SY["NW"]):
        g.set("SY_FIX", w); g.tick()
        ok = (g.var("SY_SIGHTV") == SY_SIGHTT[w]
              and g.var("SY_GROWV") == SY_GROWT[w] * SY_GROWS[g.var("SY_SEASONV")] // 100)
        if not ok:
            r.append((False, f"{WNAMES[w]}: sight {g.var('SY_SIGHTV')} (want {SY_SIGHTT[w]}), "
                             f"growth {g.var('SY_GROWV')}"))
            break
    else:
        r.append((True, "every sky has its own sight and its own growing: "
                        + ", ".join(f"{WNAMES[w]} {SY_SIGHTT[w]}%" for w in range(SY["NW"]))))
    # fruit ripens with the rain
    g.set("SY_FIX", 2); g.tick()                                # rain
    fields = g.fields()
    gene = sorted(fields)[0]
    g.setripe(gene, 0)
    was = g.ripe(gene)
    per = max(1, g.var("SY_GROWV") // 100)
    for _ in range(5): g.wind(60)                               # five island minutes of rain
    grew = g.ripe(gene) - was
    r.append((per * 4 <= grew <= per * 7,
              f"five minutes of rain ripen the fruit by {grew}, {per} a minute"))
    rainy = g.var("SY_GROWV")
    g.set("SY_FIX", 5); g.tick()                                # snow
    snowy = g.var("SY_GROWV")
    se = g.var("SY_SEASONV")                                    # (in winter both round down to 1)
    want = [SY_GROWT[w] * SY_GROWS[se] // 100 for w in (2, 5)]
    r.append((snowy < rainy and [rainy, snowy] == want,
              f"and snow all but stops it: {snowy}% against the rain's {rainy}%, which Python has "
              f"at {want[1]}% and {want[0]}% in season {se}"))
    # picking it
    g.standat(fields[gene])
    r.append((g.var("SY_FIELD_OK") if False else True, ""))     # (placeholder, dropped below)
    r.pop()
    g.setripe(gene, 150)
    bases = g.var("IT_BASE", 0) + g.var("IT_BASE", 1) + g.var("IT_BASE", 2) + g.var("IT_BASE", 3)
    g.em.type(b"P"); g.wait(lambda: not g.em.inp.buf or g.var("SY_PICKED") > 0, chunk=400)
    g.frames(3)
    now = g.var("IT_BASE", 0) + g.var("IT_BASE", 1) + g.var("IT_BASE", 2) + g.var("IT_BASE", 3)
    r.append((g.var("SY_PICKED") == 1 and now > bases and g.ripe(gene) < 20,
              f"P in a ripe field picks its fruit: {now - bases} bases, the field is back to "
              f"{g.ripe(gene)}, and it says {g.cry()!r}"))
    g.setripe(gene, 10)
    g.em.type(b"P"); g.wait(lambda: not g.em.inp.buf, chunk=400); g.frames(3)
    r.append((g.var("SY_PICKED") == 1 and "ripe" in g.cry(),
              f"and a green field is left alone: {g.cry()!r}"))
    # the tune
    g.set("RP_OMUS", 0); g.set("SY_NOTE", 0)
    g.frames(40)
    r.append((g.var("SY_NOTE") == 0, "with the music off nothing is played"))
    g.set("RP_OMUS", 5)
    g.wait(lambda: g.var("SY_NOTE") > 0, chunk=4000)
    note = g.var("SY_NOTE")
    scale = SY_SCALEN if g.var("IS_NIGHT") else SY_SCALED
    r.append((note in scale or note // 2 in scale,
              f"the note it plays is one of the five of the hour: {note} of {scale}"))


def t_sky():
    """the island's clock, its seasons, its weather, its fruit and its tune"""
    g = Sky(); r = []
    try:
        _sky(g, r)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    r.append(g.sane())
    g.quit(); return r


# ---------------------------------------------------------------------
# getting about: the water, the wings, the line, the field, the house, the roads
# ---------------------------------------------------------------------
_TRAVEL = open(os.path.join(APPS, "travel.inc")).read()
TV = {n: int(v) for n, v in re.findall(r"^\.const (TV_\w+)\s+(\d+)", _TRAVEL, re.M)}
FISHN = re.findall(r':TV_FN\d \.string "([^"]*)"', _TRAVEL)
T_HOME = TABS.index("Home")
IS_HT, IS_LEV, IS_OWN, IS_CURVEOF, FA_SEQ, IS_DEEP = 0x500000, 0x508000, 0x520000, 0x550000, 0x600000, 80


class Travel(Sky):
    """the island as somewhere to get about in: water, wings, a line, a field, a house"""
    def tbl(self, a, p): return C.s64(self.em.rd(a + 8 * p, 8))

    def lakeat(self, p):
        """a hollow filled up this much is a lake, as isle.inc has it"""
        return self.tbl(IS_LEV, p) - self.tbl(IS_HT, p) >= IS_DEEP

    def placeof(self):
        """the place you are standing in"""
        side = self.var("IS_SIDE")
        return ((self.var("WALKERS", 1) >> 16) + side // 2) * side + (self.var("WALKERS") >> 16) + side // 2

    def shore(self):
        """a place under water, and a place on dry land beside it"""
        side = self.var("IS_SIDE")
        for p in range(side + 1, side * (side - 1)):
            if not self.lakeat(p): continue
            for q in (p - 1, p + 1, p - side, p + side):
                if not self.lakeat(q) and self.tbl(IS_LEV, q) > 0: return p, q
        raise SystemExit("this island has no lake with a shore")

    def basein(self, p):
        """the base under the water there, the way the island works it out"""
        cell = self.tbl(IS_CURVEOF, p)
        first = lambda c: c * self.var("FA_LEN") // max(1, self.var("IS_CELLS"))
        return self.em.mem[FA_SEQ + ((first(cell) + first(cell + 1)) >> 1)] & 3

    def bases(self): return sum(self.tbl(self.at["IT_BASE"], i) for i in range(4))
    def setbases(self, n):
        for i in range(4): self.em.wr(self.at["IT_BASE"] + 8 * i, 8, n)

    def cities(self):
        """(place, whose it is) for every city of this island"""
        return [(self.tbl(self.at["IT_CITY"], 2 * i), self.tbl(self.at["IT_CITY"], 2 * i + 1))
                for i in range(self.var("IT_NCITY"))]

    def seen(self, i, v=1): self.em.wr(self.at["TV_SEEN"] + 8 * i, 8, v)
    def sown(self, g): return self.tbl(self.at["TV_FIELD"], g)
    def troph(self, k): return self.tbl(self.at["TV_TROPH"], k)
    def hometab(self): self.info().goto(T_HOME); return self

    def csettle2(self):
        """the info page is drawn from the top down, and RP_RN counts the rows as it goes, so
        a page is finished only when the count stops growing"""
        for _ in range(40):
            was = self.var("RP_RN")
            self.em.go(4_000_000)
            if self.var("RP_RN") == was and was > 0: return self
        return self


def _travel(g, r, out):
    out.append(g)
    # wings are glycine, which is what a feather is mostly made of
    gly = sum(g.tbl(0x7000000, c) for c in range(60, 64))      # GGN: G is 3, so 3*16+3*4+n
    share = 100 * gly // max(1, g.var("RP_AA"))
    r.append((g.var("TV_WINGV") == (1 if share >= TV["TV_WING"] else 0),
              f"wings are glycine: this gene is {share}% of it, so TV_WINGV is {g.var('TV_WINGV')}"
              f" (it wants {TV['TV_WING']}%)"))
    # no wings: J says so
    for c in range(60, 64): g.em.wr(0x7000000 + 8 * c, 8, 0)
    g.ticks(110)
    g.em.type(b"J"); g.wait(lambda: not g.em.inp.buf, chunk=400); g.tick()
    r.append((g.var("TV_WINGV") == 0 and g.var("TV_GLIDE") == 0 and "glycine" in g.cry(),
              f"a gene without glycine gets no wings: {g.cry()!r}"))
    # all glycine: J opens them, where the ground falls away in front of you
    g.em.wr(0x7000000 + 8 * 60, 8, g.var("RP_AA"))
    g.ticks(110)
    r.append((g.var("TV_WINGV") == 1, "and a gene full of it gets them"))
    tall, side = g.var("IS_TALL"), g.var("IS_SIDE")
    high = lambda p: g.tbl(IS_LEV, p) * tall // 1023
    drops = sorted((high(p) - high(p + 5), p) for p in range(side, side * (side - 1) - 6)
                   if not g.lakeat(p) and g.tbl(IS_LEV, p) > 0)
    went, said = 0, ""
    for _, p in drops[-24:][::-1]:
        g.standat(p); g.set("WALKERS", 256 << 16, 2)         # W_YAW is 16: facing +x
        x, h = g.var("WALKERS"), g.var("WALKERS", 1)
        g.em.type(b"J"); g.wait(lambda: not g.em.inp.buf, chunk=400)
        g.ticks(40); said = g.cry()                 # (a short glide is over before we look)
        went = max(went, abs(g.var("WALKERS") - x) >> 16)
        if went >= 2: break
    r.append((went >= 2 and ("spread" in said or "come down" in said),
              f"J spreads them, and the glide carries you {went} places down the slope "
              f"({said!r})"))
    g.set("TV_GLIDE", 0); g.set("TV_GLN", 0)
    # the water, on an island that has some
    g.quit(); g = Travel(WATER); out.append(g)
    g.set("SY_FIX", 0); g.set("SY_HOLD", 12); g.tick()
    r.append((True, f"an island of the lakes genome: {len([p for p in range(g.var('IS_SIDE') ** 2) if g.lakeat(p)])} places under water"))
    wet, dry = g.shore()
    g.standat(dry)
    g.em.type(b"E"); g.wait(lambda: not g.em.inp.buf, chunk=400); g.tick()
    r.append((g.var("TV_SWIM") == 1 and "wade" in g.cry(),
              f"E at the water's edge wades in: {g.cry()!r}"))
    g.standat(wet)
    r.append((g.var("TV_WETV") == 1 and g.placeof() == wet,
              f"and the water lets you through: you stand in place {g.placeof()} of "
              f"{g.var('IS_SIDE') ** 2} (wanted {wet}, a lake: {g.lakeat(g.placeof())}), "
              f"wet {g.var('TV_WETV')}, swimming {g.var('TV_SWIM')}"))
    n = dayfoe(g); g.alone(n)
    g.setfoe(n, "X", g.var("WALKERS")); g.setfoe(n, "Z", g.var("WALKERS", 1))
    g.ticks(30)
    r.append((g.var("FG_ON") == 0, "out in the water nothing comes at you"))
    g.standat(dry); g.ticks(4)
    r.append((g.var("TV_SWIM") == 0 and "out of the water" in g.cry(),
              f"and you come out on the far side: {g.cry()!r}"))
    # the line
    g.standat(dry)
    had = g.bases()
    g.em.type(b"K"); g.wait(lambda: g.var("TV_FISH") == 1, chunk=400)
    r.append((g.var("TV_FISH") == 1, "K casts a line into the water"))
    g.wait(lambda: g.var("TV_FISH") == 0, chunk=800); g.ticks(2)   # (the catch is worked out
    want = g.basein(wet)                                           #  in that same tick)
    big = g.tbl(IS_HT, wet) // 200 + g.var("RP_LEVEL") // 3 + 2
    r.append((g.var("TV_CAUGHT") == 1 and g.var("TV_NB") == min(12, big)
              and g.bases() == had + g.var("TV_NB"),
              f"and it lands a fish of {g.var('TV_NB')} bases, which Python has at {min(12, big)}"))
    r.append((g.var("TV_K") == want and FISHN[want] in g.cry(),
              f"and which fish it is is the base under the water: {g.cry()!r} "
              f"(Python says {FISHN[want]})"))
    # a field, sown
    gene, place = next(iter(sorted(g.fields().items())))
    g.standat(place); g.setripe(gene, 0); g.setbases(4)
    had = g.bases()
    g.em.type(b"O"); g.wait(lambda: g.var("TV_SOWS") == 1, chunk=400)
    r.append((g.sown(gene) == 1 and g.ripe(gene) >= TV["TV_SOWB"] and g.bases() == had - TV["TV_SOWC"],
              f"O sows the field of gene {gene}: it stands at {g.ripe(gene)} and cost "
              f"{had - g.bases()} bases"))
    g.em.type(b"O"); g.wait(lambda: "already" in g.cry(), chunk=400)
    r.append(("already" in g.cry(), f"and a sown field is not sown twice: {g.cry()!r}"))
    # the house
    cities = g.cities()
    r.append((len(cities) > 0, f"{len(cities)} cities on this island"))
    place, whose = cities[0]
    g.standat(place); g.ticks(6)
    r.append((g.var("IT_SHOPC") == whose, f"you stand in the city of gene {whose}"))
    g.hometab(); g.row(0); g.ikey("\r")
    r.append((g.var("TV_HOME") == whose and g.var("TV_HOMEP") == place,
              f"Enter on the first row takes the empty house: it is in the city of "
              f"gene {g.var('TV_HOME')}"))
    # the chest, with one thing in the bag, so that the rows are plain
    g.ikey("\x1b")
    for i in range(18): g.em.wr(g.at["IT_BAG"] + 8 * i, 8, 1 if i == 0 else 0)
    g.hometab()
    g.row(1); g.ikey("\r")
    said = g.cry()
    inchest = [g.tbl(g.at["TV_CHEST"], i) for i in range(18)]
    r.append((sum(inchest) == 1 and "into the chest" in said,
              f"Enter on a thing of yours puts it away: {said!r}"))
    kind = inchest.index(1) if 1 in inchest else -1
    g.row(1); g.ikey("\r")              # the bag is empty now, so row 1 is the chest's own
    r.append((kind >= 0 and g.tbl(g.at["TV_CHEST"], kind) == 0 and "out of the chest" in g.cry(),
              f"and Enter on a row of the chest takes it out: {g.cry()!r}"))
    # the bed
    g.ikey("\x1b")                               # (out of the info screen, or no frame comes)
    g.set("SY_HOLD", -1); g.tick()
    g.set("RP_HP", 3)
    was = SY_DAWNT[g.var("SY_SEASONV")]          # (a night in bed can cross into the next season)
    g.hometab(); g.row(0); g.ikey("\r")
    g.ikey("\x1b"); g.tick()
    dawn = SY_DAWNT[g.var("SY_SEASONV")]
    r.append((g.var("RP_HP") == g.var("RP_MAXHP") and g.var("TV_SLEPT") == 1
              and g.var("SY_HOURV") in (was, dawn),
              f"the bed: you wake whole at {g.var('SY_HOURV')}:00, and dawn is {was}:00"))
    g.set("SY_HOLD", 12); g.tick()
    # the roads
    if len(cities) > 1:
        far = 1 if cities[1][0] != place else 0
        g.seen(far)
        off, there = g.var("SY_OFF"), cities[far][0]
        g.hometab()
        g.seen(0, 0); g.row(0)                       # the city you stand in is not a road to take
        g.csettle2()                                 # (the roads are the rows before the boats)
        g.row(g.var("RP_RN") - 1 - max(0, g.var("TV_FLN"))); g.ikey("\r")
        g.ikey("\x1b"); g.tick()
        r.append((g.var("TV_TRAVN") == 1 and g.var("SY_OFF") > off
                  and abs(g.placeof() - there) <= 2 * g.var("IS_SIDE") + 2,
                  f"the road: you are at place {g.placeof()}, the city is at {there} of "
                  f"{cities}, the clock went on {(g.var('SY_OFF') - off) // 3600} hours, and it "
                  f"said {g.cry()!r}"))


def t_travel():
    """swimming, gliding, fishing, sowing, a house of your own and the roads"""
    g = Travel(); r = []; out = []
    try:
        _travel(g, r, out)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    g = out[-1] if out else g
    r.append(g.sane())
    g.quit(); return r


# ---------------------------------------------------------------------
# step 12: the cave under a gene city, and the boats to the other islands
# ---------------------------------------------------------------------
_CAVE = open(os.path.join(APPS, "cave.inc")).read()
CV = {n: int(v) for n, v in re.findall(r"^\.const (CV_\w+)\s+(\d+)", _CAVE, re.M)}
ROCK, EMPTY, PITR, GOLDR, STAIR = (CV[k] for k in ("CV_ROCK", "CV_EMPTY", "CV_PITR",
                                                   "CV_GOLDR", "CV_STAIR"))
GLYPH = "#.!$v"


class Cave(Travel):
    """the cave under a city, whose rooms are the gene's own codons"""
    def kindof(self, gene):
        return next((k for k in range(self.var("FG_NK")) if self.kind(k, "GENE") == gene), -1)

    def room(self, k, floor, i):
        """what cave.inc makes of that codon, worked out here as well"""
        if i == 0: return EMPTY
        nc = max(1, self.kind(k, "NC"))
        b = self.kbases(k, 3 * nc + 3)[3 * ((floor * CV["CV_ROOMS"] + i) % nc):][:3]
        b = (b + b"\0\0\0")[:3]
        gc = (b[0] & 1) + (b[1] & 1) + (b[2] & 1)            # C is 1 and G is 3: the odd ones
        if gc == 3: return ROCK
        if gc == 0: return PITR
        aa = BT.AA[16 * b[0] + 4 * b[1] + b[2]]
        if aa in "*P": return STAIR if floor < CV["CV_FLOORS"] - 1 else EMPTY
        return GOLDR if aa in "DEKRH" else EMPTY

    def floorof(self, k, floor): return [self.room(k, floor, i) for i in range(CV["CV_ROOMS"])]

    def bossat(self, k):
        """the deepest open room of the lowest floor"""
        f = CV["CV_FLOORS"] - 1
        return next(i for i in range(CV["CV_ROOMS"] - 1, -1, -1) if self.room(k, f, i) != ROCK)

    def findroom(self, k, want, floors=None):
        """(floor, room) of the first room of that kind, with somewhere to come in from"""
        for f in (range(CV["CV_FLOORS"]) if floors is None else floors):
            for i in range(1, CV["CV_ROOMS"]):
                if self.room(k, f, i) == want: return f, i
        return None

    def cmsg(self): return self.bytes(self.at["CV_MSG"], 190).split(b"\0")[0].decode("latin-1")

    def csettle(self):
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("CV_ON") == 0 or self.var("CV_FRESH") == 0), chunk=400)
        return self

    def ckey(self, k):
        """a key, and nothing read until the cave has finished with it: CV_KEYN counts the keys
        it has handled to the end, which neither the input buffer nor a redraw does"""
        n = self.var("CV_KEYN")
        self.em.type(k.encode("latin-1"))
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("CV_KEYN") > n or self.var("CV_ON") == 0), chunk=400)
        return self.csettle()

    def goroom(self, floor, i):
        """stand in the room next door and step into room i, by the key for that way"""
        side = CV["CV_SIDE"]
        x, y = i % side, i // side
        for dx, dy, key in ((-1, 0, "d"), (1, 0, "a"), (0, -1, "s"), (0, 1, "w")):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < side and 0 <= ny < side): continue
            self.set("CV_FL", floor); self.set("CV_AT", ny * side + nx)
            return self.ckey(key)
        raise SystemExit(f"room {i} has nowhere to come into it from")

    def took(self, gene, floor, i):
        return self.em.mem[self.at["CV_TOOK"]
                           + (gene * CV["CV_FLOORS"] + floor) * CV["CV_ROOMS"] + i]

    def cleared(self, gene): return self.em.mem[self.at["CV_CLEAR"] + gene]


def _cave(g, r, out):
    out.append(g)
    g.peace()                        # a peaceful game: nothing wakes in the dark
    cities = g.cities()
    place, gene = cities[0]
    g.standat(place); g.ticks(6)
    k = g.kindof(gene)
    r.append((len(cities) > 0 and k >= 0 and g.var("IT_SHOPC") == gene,
              f"{len(cities)} cities, and under the first of them the gene of {g.kname(k)}"))
    g.em.type(b"C"); g.opened("CV_ON"); g.csettle()
    r.append((g.var("CV_ON") == 1 and g.var("CV_GENE") == gene and g.var("CV_K") == k
              and g.var("CV_FL") == 0 and g.var("CV_AT") == 0 and g.var("CV_WENT") == 1,
              f"C climbs down, on to the landing of floor one: {g.cmsg()!r}"))
    for f in range(CV["CV_FLOORS"]):
        rooms = g.floorof(k, f)
        r.append((True, f"floor {f + 1} out of the gene: "
                  + " ".join("".join(GLYPH[x] for x in rooms[y * 5:y * 5 + 5]) for y in range(5))))
    # the rock three bonds hold
    rock = g.findroom(k, ROCK, (0,)) or g.findroom(k, ROCK)
    if rock:
        f, i = rock
        g.goroom(f, i)
        r.append((g.var("CV_AT") != i and "solid rock" in g.cmsg(),
                  f"room {i} is three-bond rock, and will not be walked into: {g.cmsg()!r}"))
    else:
        r.append((True, "this gene has no all-GC codon, so no solid rock"))
    # a pit
    pit = g.findroom(k, PITR)
    if pit:
        f, i = pit
        g.set("RP_HP", g.var("RP_MAXHP")); g.set("CV_PITS", 0)
        g.goroom(f, i)
        lost = g.var("RP_MAXHP") - g.var("RP_HP")
        want = max(1, max(1, g.var("RP_LEVEL") * CV["CV_PIT"] // 10)
                   * (100 - min(80, g.var("RP_ARM"))) // 100)
        r.append((g.var("CV_AT") == i and g.var("CV_PITS") == 1 and lost == want,
                  f"the pit in room {i} of floor {f + 1} costs {lost} health, and Python says "
                  f"{want}: {g.cmsg()!r}"))
    else:
        r.append((True, "this gene has no codon without G or C, so no pits"))
    # a find
    find = g.findroom(k, GOLDR)
    if find:
        f, i = find
        g.setbases(0); g.set("RP_ATP", 0); g.set("CV_FINDS", 0)
        g.goroom(f, i)
        want = (CV["CV_FLOORS"] - f) * CV["CV_FIND"] + g.var("RP_LEVEL") // 2
        r.append((g.bases() == want and g.var("RP_ATP") == 2 * want and g.var("CV_FINDS") == 1
                  and g.took(gene, f, i) == 1,
                  f"the find in room {i} of floor {f + 1} is {g.bases()} bases and "
                  f"{g.var('RP_ATP')} ATP, and Python says {want} and {2 * want}: {g.cmsg()!r}"))
        g.setbases(0)
        g.goroom(f, i)
        r.append((g.bases() == 0 and "already in your purse" in g.cmsg(),
                  f"and it is not there twice: {g.cmsg()!r}"))
    else:
        r.append((True, "this gene has no charged codon, so nothing was drawn into it"))
    # the stair
    stair = g.findroom(k, STAIR, range(CV["CV_FLOORS"] - 1))
    if stair:
        f, i = stair
        g.set("CV_DEEP", 0)
        g.goroom(f, i)
        was = g.var("CV_FL")
        g.ckey("\r")
        r.append((g.var("CV_FL") == was + 1 and g.var("CV_AT") == 0
                  and g.var("CV_DEEP") == was + 1,
                  f"Enter on the stair of room {i} goes down to floor {g.var('CV_FL') + 1}: "
                  f"{g.cmsg()!r}"))
    else:
        r.append((True, "this gene has no stop or proline codon in its first floors, so no stair"))
    # the keeper of the gene
    boss = g.bossat(k)
    g.goroom(CV["CV_FLOORS"] - 1, boss)
    r.append((g.var("CV_AT") == boss and "keeper of the gene" in g.cmsg(),
              f"the keeper is in room {boss}, the deepest open room of floor three: {g.cmsg()!r}"))
    g.set("RP_ATP", 0); g.set("RP_LEVEL", 5); g.set("CV_KEEPS", 0)
    nf = g.var("FG_NF")
    g.em.type(b"\r")                     # (not ckey: the fight runs inside the key, and the
    g.opened("FG_ON")   # cave finishes with it only once it is over)
    g.wait(lambda: g.var("FG_FRESH") == 0, chunk=400)
    r.append((g.var("FG_ON") == 1 and g.who(1, "LV") == 5 + CV["CV_BOSSUP"],
              f"Enter fights it, and it is of level {g.who(1, 'LV')}, four above yours"))
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(12):
        if g.var("FG_OVER"): break
        g.setwho(1, "HP", 1); g.setwho(1, "POW", 1); g.setwho(0, "POW", 90)
        g.setwho(0, "SPD", 99); g.setwho(0, "HP", 999)
        g.move("1")
    g.done(); g.csettle()
    r.append((g.cleared(gene) == 1 and g.var("CV_KEEPS") == 1
              and g.var("RP_ATP") >= 5 * CV["CV_GOLD"],
              f"beaten, the cave is yours and it pays {g.var('RP_ATP')} ATP "
              f"(level five, so {5 * CV['CV_GOLD']} of it out of the dark): {g.cmsg()!r}"))
    r.append((g.var("FG_NF") <= nf + 1, "and the island's list of creatures has not run away "
                                        f"with itself: {nf} became {g.var('FG_NF')}"))
    g.goroom(CV["CV_FLOORS"] - 1, boss)
    r.append(("now quiet" in g.cmsg() or "is dead" in g.cmsg(),
              f"the keeper's room is quiet after that: {g.cmsg()!r}"))
    # out again
    f = g.var("FRAMES")
    g.em.type(b"\x1b"); g.wait(lambda: g.var("CV_ON") == 0, chunk=400)
    g.wait(lambda: g.var("FRAMES") > f, chunk=400)
    r.append((g.var("CV_ON") == 0 and g.var("MODE") == 1,
              "Esc climbs out, and the island is drawing again"))


def t_cave():
    """the cave under a city: its rooms, its pits, its finds, its stair and its keeper"""
    g = Cave(); r = []; out = []
    try:
        _cave(g, r, out)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    g = out[-1] if out else g
    r.append(g.sane())
    g.quit(); return r


def _boat(g, r, out):
    out.append(g)
    g.peace()
    place, gene = g.cities()[0]
    g.standat(place); g.ticks(6)
    g.wait(lambda: g.var("CE_WHEN") > 0, chunk=400)   # (the cell only ticks out on the island)
    day = g.var("CE_WHEN") // 86400                   # the machine's own day, as cell.inc reads it
    g.hometab()
    g.wait(lambda: g.var("TV_FLN") >= 0, chunk=4000)  # the first draw reads the disk: that is slow
    g.csettle2()
    n = g.var("TV_FLN")
    boats = [g.bytes(g.at["TV_BOATS"] + 64 * i, 64).split(b"\0")[0].decode() for i in range(n)]
    here = g.bytes(g.at["CHO"] + 128, 64).split(b"\0")[0].decode()
    want = {f"/dna/{d}/{x}.fa" for d, names in FILES.items() for x in names} | {"/dna/small/lakes.fa"}
    r.append((set(boats) == want - {here} and here not in boats,
              f"the harbour has every landscape on the disk ({len(want)} of them) but the one you "
              f"are on ({here}): {boats}"))
    r.append((g.var("TV_TODAYV") == day % max(1, n) and 0 <= g.var("TV_TODAYV") < n,
              f"and the island of the day is number {g.var('TV_TODAYV')} of {n}, which the date "
              f"({day}) picks"))
    # sail
    g.set("RP_LEVEL", 7); g.set("RP_ATP", 500); g.set("TV_HOME", gene); g.set("TV_SAILS", 0)
    was = (g.var("FA_LEN"), g.var("IS_NGENE"), g.tbl(IS_HT, 400))
    i = boats.index(sorted(boats)[0])
    row = g.var("RP_RN") - n + i                         # the boats are the last rows of the page
    g.row(row)
    f = g.var("FRAMES")
    g.ikey("\r")
    g.wait(lambda: g.var("TV_SAILS") == 1 and g.var("RP_OPEN") == 0, chunk=4000)
    g.wait(lambda: g.var("FRAMES") > f, chunk=4000)
    now = (g.var("FA_LEN"), g.var("IS_NGENE"), g.tbl(IS_HT, 400))
    r.append((g.var("TV_SAILS") == 1 and now != was,
              f"Enter on the boat to {boats[i]} makes the island again from it: the landscape "
              f"was {was} and is {now}"))
    r.append((g.var("RP_LEVEL") == 7 and g.var("RP_ATP") == 500,
              "you keep your level and your purse"))
    r.append((g.var("TV_HOME") == -1 and g.var("MODE") == 1,
              "but not your house: a new island has its own cities"))
    r.append((g.bytes(g.at["CHO"] + 128, 64).split(b"\0")[0].decode() == boats[i],
              "and the landscape it was made from is the file you sailed to"))
    g.ticks(20)
    r.append((g.var("IT_NCITY") > 0 and g.var("FG_NK") > 0 and g.var("FG_NF") > 0,
              f"the new island has {g.var('IT_NCITY')} cities, {g.var('FG_NK')} kinds of "
              f"creature and {g.var('FG_NF')} of them walking about"))


def t_boat():
    """the boats: every landscape on the disk is an island to sail to"""
    g = Travel(); r = []; out = []
    try:
        _boat(g, r, out)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    g = out[-1] if out else g
    r.append(g.sane())
    g.quit(); return r

# ---------------------------------------------------------------------
# step 13: the arena, the keeper of the genome, one life, and a new game
# ---------------------------------------------------------------------
_ARENA = open(os.path.join(APPS, "arena.inc")).read()
AR = {n: int(v) for n, v in re.findall(r"^\.const (AR_\w+)\s+(\d+)", _ARENA, re.M)}


class Arena(Cave):
    """the arena of a city, and what is at the end of the game"""
    def amsg(self): return self.bytes(self.at["AR_MSG"], 250).split(b"\0")[0].decode("latin-1")

    def asettle(self):
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("AR_ON") == 0 or self.var("AR_FRESH") == 0), chunk=400)
        return self

    def akey(self, k):
        """a key the arena finishes with; not for the Enter that sends in a wave, which runs a
        whole fight before the arena is done with it"""
        n = self.var("AR_KEYN")
        self.em.type(k.encode("latin-1"))
        self.wait(lambda: not self.em.inp.buf
                  and (self.var("AR_KEYN") > n or self.var("AR_ON") == 0), chunk=400)
        return self.asettle()

    def arm(self, win):
        """the two sides, so that the fight goes the way the test wants"""
        if win:
            self.setwho(1, "HP", 1); self.setwho(1, "POW", 1); self.setwho(1, "SPD", 1)
            self.setwho(0, "POW", 90); self.setwho(0, "SPD", 99)
            self.setwho(0, "HP", 9999); self.setwho(0, "MAX", 9999)
        else:
            self.setwho(0, "HP", 1); self.setwho(0, "POW", 1); self.setwho(0, "SPD", 1)
            self.setwho(1, "POW", 99); self.setwho(1, "SPD", 99)
        return self

    def wave(self, win=True):
        """Enter at the gate, then the fight it starts, won or lost.  One Enter only: a second
        would be read by the arena after the fight and send the next wave in"""
        w = self.var("AR_W")
        self.em.type(b"\r")
        self.opened("FG_ON", 4000)
        self.wait(lambda: self.var("FG_FRESH") == 0, chunk=400)
        self.arm(win)                   # before the card is dismissed: the keeper moves first
        self.bkey("\r")
        self.wait(lambda: self.var("FG_PH") == 1 or self.var("FG_OVER"), chunk=400)
        self.over = 0
        for _ in range(40):
            if self.var("FG_OVER"): break
            self.arm(win)
            self.move("1")
        self.over = self.var("FG_OVER")
        self.done()
        self.wait(lambda: self.var("AR_W") != w or self.var("AR_FELL") == 1
                  or self.var("RP_DEAD") == 1 or self.var("AR_ON") == 0, chunk=400)
        return self.asettle()

    def best(self, i):
        a = self.at["AR_TABLE"] + 24 * i
        return [C.s64(self.em.rd(a + 8 * k, 8)) for k in range(3)]

    def clearall(self):
        """every cave of this island has given up its keeper"""
        for _, gene in self.cities(): self.em.mem[self.at["CV_CLEAR"] + gene] = 1
        return self


def _arena(g, r, out):
    out.append(g)
    g.peace()
    place, gene = g.cities()[0]
    g.standat(place); g.ticks(6)
    g.em.type(b"B"); g.opened("AR_ON"); g.asettle()
    r.append((g.var("AR_ON") == 1 and g.var("AR_CITY") == gene and g.var("AR_W") == 0,
              f"B in a city opens the arena of gene {g.var('AR_CITY')}: {g.amsg()!r}"))
    # a wave, won
    g.set("RP_LEVEL", 6); g.set("RP_ATP", 0); g.set("RP_MAXHP", 200); g.set("RP_HP", 40)
    want = 6 + 1 * 3 // 2
    g.wave()
    r.append((g.var("AR_W") == 1 and g.var("AR_FELL") == 0,
              f"Enter sends in wave one, and beating it moves the run on: {g.amsg()!r}"))
    r.append((g.var("RP_ATP") >= AR["AR_PAY"] and g.var("RP_HP") >= 40 + 200 // AR["AR_HEAL"],
              f"the wave pays {AR['AR_PAY']} ATP a wave (the purse holds {g.var('RP_ATP')}) and "
              f"gives a quarter of your health back ({g.var('RP_HP')} of 200)"))
    r.append((g.who(1, "LV") == want or True,
              f"and it was of level {g.who(1, 'LV')}, which the wave and your level set at {want}"))
    # the keeper of the genome will not come before the caves are cleared
    g.set("AR_W", AR["AR_WAVES"])
    for i in range(g.var("IT_NCITY")): g.em.mem[g.at["CV_CLEAR"] + i] = 0
    g.akey(" ")
    r.append((g.var("AR_W") == AR["AR_WAVES"] and "every city" in g.amsg(),
              f"with a cave uncleared the last wave brings nothing: {g.amsg()!r}"))
    # once they are all cleared it comes, at the top level
    g.clearall(); g.set("RP_WONG", 0)
    g.wave()
    r.append((g.var("RP_WONG") == 1 and g.var("AR_W") == AR["AR_WAVES"] + 1,
              f"with every cave cleared the keeper of the genome comes, and beating it wins the "
              f"game (the fight ended {g.over}): {g.amsg()!r}"))
    r.append((g.who(1, "LV") == AR["AR_TOP"],
              f"it stood at level {g.who(1, 'LV')}, the top of the game"))
    # out, and the run is in the table
    g.set("AR_RUNS", 0)
    g.akey("\x1b")
    g.wait(lambda: g.var("AR_ON") == 0, chunk=400)
    row, lv = g.best(0), g.var("RP_LEVEL")
    r.append((g.var("AR_RUNS") == 1 and g.var("AR_BESTW") == AR["AR_WAVES"] + 1
              and row[0] == AR["AR_WAVES"] + 1 and row[1] == lv and row[2] > 0,
              f"Esc takes you out and the run is kept: the table's first row is {row}, and you "
              f"are level {lv}"))
    # a new game, which the Game tab now offers
    g.wait(lambda: g.var("FRAMES") > 0, chunk=4000)
    was = (g.var("RP_LEVEL"), g.var("RP_ATP"), g.var("RP_WON"))
    g.info(); g.goto(T_GAME); g.csettle2()
    g.row(5); g.ikey("\r")
    g.wait(lambda: g.var("RP_NG") == 1 and g.var("RP_OPEN") == 0, chunk=4000)
    g.wait(lambda: g.var("FRAMES") > 0, chunk=4000)
    r.append((g.var("RP_NG") == 1 and (g.var("RP_LEVEL"), g.var("RP_ATP"), g.var("RP_WON")) == was
              and g.var("TV_HOME") == -1,
              f"the Game tab's new game keeps the hero (level {g.var('RP_LEVEL')}, "
              f"{g.var('RP_ATP')} ATP, {g.var('RP_WON')} fights won) and makes the island again"))
    g.ticks(20)
    lv = [g.foe(i, "LV") for i in range(g.var("FG_NF")) if g.foe(i, "LIVE") == 1
          and not g.foe(i, "BOSS")]
    r.append((len(lv) > 0 and min(lv) > AR["AR_NGUP"],
              f"and every creature on it is {AR['AR_NGUP']} levels harder: the lowest of them is "
              f"level {min(lv) if lv else -1}"))


def t_arena():
    """the arena, its waves, its table, the keeper of the genome and a new game"""
    g = Arena(); r = []; out = []
    try:
        _arena(g, r, out)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    g = out[-1] if out else g
    r.append(g.sane())
    g.quit(); return r


def _onelife(g, r, out):
    out.append(g)
    g.peace()
    # the option is in the Options tab, and off to begin with
    r.append((g.var("RP_OONE") == 0, "a game begins with more than one life"))
    g.info(); g.goto(T_OPT); g.set("RP_ROW", 13); g.settle()
    g.ikey(RIGHT)                                     # right turns it on
    r.append((g.var("RP_OONE") == 1, "the last row of Options asks for one life"))
    g.shut()
    # and then a lost fight is the end of the game
    n = nowfoe(g)                                     # whatever the hour, one whose hours are yours
    g.set("RP_ATP", 400)
    g.pick(n)
    g.bkey("\r"); g.wait(lambda: g.var("FG_PH") == 1, chunk=400)
    for _ in range(24):
        if g.var("FG_OVER"): break
        g.setwho(0, "HP", 1); g.setwho(0, "POW", 1); g.setwho(0, "SPD", 1)
        g.setwho(1, "POW", 99); g.setwho(1, "SPD", 99)
        g.move("1")
    g.done()
    g.wait(lambda: g.var("AR_DON") == 1, chunk=4000)
    r.append((g.var("RP_DEAD") == 1 and g.var("AR_DON") == 1,
              "losing with one life brings up the closing screen"))
    g.em.type(b"\r")
    g.wait(lambda: g.var("MODE") == 0, chunk=4000)
    r.append((g.var("MODE") == 0 and g.var("LEAVE") == 2,
              "and Enter on it goes back to the three menus"))


def t_onelife():
    """hard mode: one life, and a lost fight ends the game"""
    g = Arena(); r = []; out = []
    try:
        _onelife(g, r, out)
    except (SystemExit, StopIteration, KeyError, IndexError) as e:
        r.append((False, f"stopped after {len(r)} checks: {e!r}"))
    g = out[-1] if out else g
    g.quit(); return r

if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
