#!/usr/bin/env python3
"""Tests phage (examples/apps/phage.aa): its drops, flying, landing, injecting,
bursting, antibodies and CRISPR against the same rules in Python, the picture,
and a bot that clears all three drops with nothing but the keys.

    python3 tests/phagetest.py            (all of it, side by side)
"""
import math, os, sys
import rig
from rig import APPS, C, Run

PHAGE = os.path.join(APPS, "phage.aa")
ONE = 65536
LEFT, RIGHT, UP, DOWN, FAST, BACK = range(6)
FREE, GREEN, PURPLE, SICK, GONE = range(5)


class Game(Run):
    def __init__(self, line="phage", blind=True, begin=True):
        super().__init__(rig.READY, PHAGE, line)
        if blind: self.blind().em.blind[self.at["DRAW"]] = 0          # and works out no picture
        self.frames(2)
        if begin: self.kernel("__TICKS", self.kernel("__TICKS") + 60); self.key("x", 1); assert self.var("MODE") == 0
    def until(self, f): self.wait(f, chunk=800); self.frames(1)           # (and to the end of that tick)
    def quit(self): self.em.type(b"\x1b"); self.ended()
    def cells(self): return [[self.var("CELLS", 12 * i + k) for k in range(9)] for i in range(9)]
    def cell(self, i, k, v): self.set("CELLS", v, 12 * i + k)
    def bodies(self): return [[self.var("BODIES", 8 * i + k) for k in range(7)] for i in range(12)]
    def calm(self):
        for i in range(12): self.set("BODIES", 0, 8 * i)          # no antibodies
    def alone(self, n=1):
        """the first n cells only, and calm"""
        self.calm()
        for i in range(n, 9): self.cell(i, 0, 0)
    def pos(self): return [self.var(n) / ONE for n in ("PX", "PY", "PZ")]
    def put(self, p):
        for n, v in zip(("PX", "PY", "PZ"), p): self.set(n, round(v * ONE))
    def look(self, d):
        """turned toward d, as near as whole steps go"""
        yaw = round(math.atan2(d[0], d[2]) * 512 / math.pi) % 1024; pitch = round(math.asin(max(-1, min(1, d[1] / norm(d)))) * 512 / math.pi)
        self.set("YAW", yaw); self.set("PITCH", max(-220, min(220, pitch)))
    def hold(self, *ways):
        for w in range(6): self.set("HOLD", 1000 if w in ways else 0, w)
    def ticks(self, n):
        """n ticks of the game"""
        end = self.var("TICKN") + n
        self.wait(lambda: self.var("TICKN") >= end or self.var("MODE"), chunk=800)      # (the clock stops when it is over)
        f = self.var("FRAMES"); self.wait(lambda: self.var("FRAMES") > f, chunk=25)      # and stop between two ticks: one is counted before it moves anything
    def text(self): return self.bytes("MSG", 127).split(b"\0")[0].decode()
    def land(self, i=0, speed=1500):
        """in front of cell i's middle, across its axis, and straight in"""
        c = self.cells()[i]; axis = [v / ONE for v in c[4:7]]; mid = [v / ONE for v in c[1:4]]
        d = cross(axis, (0, 1, 0)); d = [v / norm(d) for v in d]
        self.put([m + 2.4 * v for m, v in zip(mid, d)]); self.look([-v for v in d]); self.set("SPEED", speed); self.set("LANDED", 0)
        self.until(lambda: self.var("LANDED") or self.var("SPEED") != speed)


def norm(v): return math.sqrt(sum(x * x for x in v))
def cross(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
def gap(cell, p):
    """from p to the middle line of the cell"""
    q = [a - b / ONE for a, b in zip(p, cell[1:4])]; ax = [v / ONE for v in cell[4:7]]; t = max(-1.5, min(1.5, sum(a * b for a, b in zip(q, ax))))
    return norm([a - t * b for a, b in zip(q, ax)])


def t_drops():
    r = []
    for level in (1, 2, 3):
        g = Game(f"phage {level}"); cs = [c for c in g.cells() if c[0]]; left, foes = g.var("LEFT"), sum(b[0] == 1 for b in g.bodies()); g.quit(); again = [c for c in Game(f"phage {level}").cells() if c[0]]
        r.append(([c[0] for c in cs] == [GREEN] * (level + 2) + [PURPLE] * level and left == level + 2, f"drop {level}: {level + 2} green cells and {level} purple"))
        mids = [[v / ONE for v in c[1:4]] for c in cs] + [[0, 0, -14]]
        r.append((min(norm([a - b for a, b in zip(p, q)]) for i, p in enumerate(mids) for q in mids[:i]) >= 4.99 and all(abs(v) <= 13 for m in mids[:-1] for v in m), "5 apart, and inside"))
        r.append((all(abs(norm(c[4:7]) - ONE) < 40 for c in cs), "axes of length 1")); r.append((foes == 3 * level, f"{3 * level} antibodies"))
        r.append((cs == again, "the same the next time")); g.quit()
    return r


def t_fly():
    g, r = Game(), []; g.alone(0); g.put((0, 0, 0)); worst = 0
    for yaw, pitch in ((0, 0), (100, 50), (300, -200), (512, 220), (800, -10), (1023, 128)):
        g.put((1, -2, 3)); g.set("YAW", yaw); g.set("PITCH", pitch); g.set("SPEED", 2000); g.ticks(1); t0 = g.var("TICKN"); p = g.pos(); g.ticks(100); n = g.var("TICKN") - t0; a, b = yaw * math.pi / 512, pitch * math.pi / 512
        want = [x + n * 2000 / ONE * d for x, d in zip(p, (math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b)))]; worst = max(worst, norm([x - y for x, y in zip(g.pos(), want)]))
    r.append((worst < .01, f"straight on, six ways: {worst:.4f} off after a second"))
    g.set("SPEED", 0); g.hold(FAST); g.ticks(100); r.append((g.var("SPEED") == 4200, "W: up to 4200 a tick")); g.hold(); g.ticks(50); r.append((g.var("SPEED") == 4200, "and it keeps its speed"))
    g.hold(BACK); g.ticks(30); r.append((0 < g.var("SPEED") < 2000 or g.var("SPEED") <= 0, "S brakes")); g.ticks(60); r.append((g.var("SPEED") == -1600, "and goes back")); g.hold(); g.ticks(70); r.append((g.var("SPEED") == 0, "which stops by itself"))
    g.set("YAW", 0); g.hold(RIGHT); g.ticks(60); y = g.var("YAW"); g.hold(LEFT); g.ticks(200); r.append((90 < y < 150 and g.var("YAW") > 512, f"right and left: {y}, {g.var('YAW')}"))
    g.hold(UP); g.ticks(250); u = g.var("PITCH"); g.hold(DOWN); g.ticks(500); r.append(((u, g.var("PITCH")) == (220, -220), "up and down stop before the top"))
    g.hold(); g.put((15.9, 0, 0)); g.look((1, 0, 0)); g.set("SPEED", 4200); g.ticks(40); r.append((g.pos()[0] == 16, "the drop ends at 16"))
    g.key("a", 1); g.key("\x1b[C", 1); r.append((0 < g.var("HOLD", RIGHT) <= 15, "a key from a serial line counts for a short while")); return r


def t_land():
    g, r = Game(), []; g.alone()
    g.land(speed=2300); c = g.cells()[0]; r.append((g.var("LANDED") == g.at["CELLS"] and g.var("HP") == 100 and abs(gap(c, g.pos()) - 1 - 58000 / ONE) < .002, f"slowly: it sits, {gap(c, g.pos()) - 1:.3f} from the skin")); r.append(("Landed" in g.text(), g.text()))
    g.hold(BACK); g.ticks(3); r.append((not g.var("LANDED"), "S takes off")); g.ticks(40); g.hold(); r.append((gap(c, g.pos()) > 1.95, "and gets away"))
    g.land(speed=2400); r.append((not g.var("LANDED") and g.var("HP") == 91 and "Too fast" in g.text(), f"faster: {g.text()}"))
    axis = [v / ONE for v in c[4:7]]; d = cross(axis, (0, 1, 0)); d = [v / norm(d) for v in d]; mid = [v / ONE for v in c[1:4]]
    g.set("SPEED", 0); g.put([m + 1.87 * v - 1.4 * a for m, v, a in zip(mid, d, axis)]); g.look([a - .1 * v for a, v in zip(axis, d)]); g.set("SPEED", 2000); near = 9
    for _ in range(12): g.ticks(8); near = min(near, gap(c, g.pos()))
    r.append((not g.var("LANDED") and near > 1.86 and g.var("HP") == 91, f"along it: it slides, never nearer than {near - 1:.3f}")); return r


def t_inject():
    g, r = Game(), []; g.alone(5); g.land(); g.key(" ", 1); r.append((g.var("INJ") > 0 and g.cells()[0][0] == GREEN, g.text())); g.hold(BACK); g.ticks(5); g.hold()
    r.append((not g.var("INJ") and g.cells()[0][0] == GREEN and "torn" in g.text(), g.text()))
    g.land(); g.key(" ", 1); t = g.var("TICKN") - g.var("INJ"); g.until(lambda: g.cells()[0][0] == SICK); n = g.var("TICKN") - t; r.append((299 <= n <= 312, f"infected after {n} ticks")); r.append((g.var("LEFT") == 2 and g.var("HP") == 100, "two green ones left"))
    g.key(" ", 1); r.append(("already" in g.text(), g.text())); i = next(i for i, c in enumerate(g.cells()) if c[0] == PURPLE)
    g.set("LANDED", 0); g.land(i); g.key(" ", 1); g.until(lambda: not g.var("INJ")); r.append((g.cells()[i][0] == PURPLE and g.cells()[i][8] == 1 and g.var("HP") == 66, g.text())); return r


def t_burst():
    g, r = Game(), []; g.alone(5); cs = g.cells()
    for i, (at, st) in enumerate((((0, 0, 0), SICK), ((5, 0, 0), GREEN), ((0, 0, 9), GREEN), ((-5, 0, 0), PURPLE), ((0, 12, 0), GREEN))):
        for k, v in enumerate((st, *(round(x * ONE) for x in at), 0, ONE, 0, 0)): g.cell(i, k, v)
    for far in (12, 3, 2.4):
        g.cell(0, 0, SICK); g.cell(0, 7, 880); g.cell(1, 0, GREEN); g.set("HP", 80); g.put((0, 0, -far)); g.set("SPEED", 0); score = g.var("SCORE"); g.em.calls = []; g.until(lambda: g.cells()[0][0] == GONE)
        made = g.var("SCORE") - score; d = far - 1; want = 100 - (((5.5 - d) * 14 // 1) + 4 if d < 5.5 else 0); r.append((100 <= made <= 200 and abs(g.var("HP") - want) <= 1, f"from {far} away: {made} new phages, capsid {g.var('HP')}")); r.append(([c[0] for c in g.cells()[1:5]] == [SICK, GREEN, PURPLE, GREEN], "the green one 5 away is infected, no other"))
        r.append((g.text() == f"Burst: {made} new phages" if d > 5.5 else "too near" in g.text(), g.text()))
    r.append((g.var("LEFT") == 2, "left: two")); return r


def t_bodies():
    g, r = Game(), []; g.alone(0); g.cell(0, 0, GREEN); g.cell(0, 1, 12 * ONE); g.set("LEFT", 1); g.put((0, 0, 0)); g.look((0, 0, 1)); g.set("SPEED", 0)
    def body(p, v=(0, 0, 0)):
        for k, x in enumerate((1, *(round(q * ONE) for q in p), *v)): g.set("BODIES", x, k)
    body((0, 0, 6)); g.key(" ", 1); r.append((sum(g.var("DARTS", 8 * i) > 0 for i in range(8)) == 1, "space shoots a dart")); g.until(lambda: g.var("BODIES") < 1); r.append((g.var("SCORE") == 1 and -200 <= g.var("BODIES") < 0, "it hits the antibody ahead"))
    g.until(lambda: g.var("BODIES") == 1); b = g.bodies()[0]; r.append((abs(math.hypot(b[1], b[3]) / ONE - 14) < .3, "another one comes from the edge"))
    body((5, 3, 0)); t = g.var("TICKN"); g.until(lambda: g.var("BODIES") != 1); r.append((g.var("HP") == 92 and g.var("TICKN") - t < 700, f"one from the side finds you after {g.var('TICKN') - t} ticks: capsid 92"))
    body((0, 0, 12), (0, 0, 300)); g.look((1, 0, 0)); g.ticks(100); r.append((abs(g.bodies()[0][3] / ONE - 12.46) < .1, "far away it drifts")); body((0, 0, 15.99), (0, 0, 300)); g.ticks(60); r.append((g.bodies()[0][6] == -400, "and turns round at the edge")); return r


def t_modes():
    g, r = Game(begin=False), []; r.append((g.var("MODE") == 1, "the title")); g.key("x", 1); r.append((g.var("MODE") in (0, 1), "a key begins")); g.quit(); g = Game()
    g.key("p", 2); t = g.var("TICKN"); g.frames(20); r.append((g.var("PAUSED") == 1 and g.var("TICKN") == t, "P pauses")); g.key("p", 2); g.ticks(5); r.append((g.var("TICKN") > t, "and goes on"))
    def later(): g.kernel("__TICKS", g.kernel("__TICKS") + 60); g.key("x", 1)
    g.set("HP", 0); g.frames(2); r.append((g.var("MODE") == 2, "capsid 0: over")); later(); r.append((g.var("MODE") == 0 and g.var("HP") == 100 and g.var("LEVEL") == 1 and g.var("LEFT") == 3, "the same drop again"))
    for level in (2, 3, 1):
        for i in range(9): g.cell(i, 0, 0)
        g.set("LEFT", 0); g.frames(2); m = g.var("MODE"); later(); r.append((m == 3 and g.var("LEVEL") == level and g.var("LEFT") == level + 2, f"all gone: drop {level} is next"))
    g.em.type(b"q"); g.ended(); r.append(("phage: drop 1, " in g.said(), g.said().strip().split("\n")[-1])); return r


def t_picture():
    r = []; g = Game(blind=False); g.alone(); g.cell(0, 1, 0); g.cell(0, 2, round(-.5 * ONE)); g.cell(0, 3, 0); g.put((0, -2, -6)); g.set("YAW", 0); g.set("PITCH", 0); g.set("SPEED", 0); g.frames(2)
    w, h, v = (g.var(n) for n in ("G3_W", "G3_H", "G3_VIEW")); dot = lambda x, y: g.em.rd(v + 4 * (int(y) * w + int(x)), 4)
    def see(p):                                       # where the camera has it: 3.5 behind you, 1.0986 above
        q = p[0], p[1] - (-2 + 72000 / ONE), p[2] - (-6 - 3.5); f = w * .8; return w / 2 + q[0] * f / q[2], h / 2 - q[1] * f / q[2]
    green = lambda c: (c >> 8 & 255) > (c >> 16 & 255) + 20 and (c >> 8 & 255) > (c & 255)
    x, y = see((0, -.5, 0)); r.append((green(dot(x, y)), f"the cell is green where it should be: {dot(x, y):06X} at {x:.0f} {y:.0f}")); g.cell(0, 0, PURPLE); g.frames(2); c = dot(x, y); r.append(((c >> 16 & 255) > (c >> 8 & 255) < (c & 255), f"and purple: {c:06X}"))
    sx, sy = w - w // 8 - 6, w // 16 + 10; c = [0x40FF60, 0xC060FF, 0xFFE020]
    for st in (GREEN, PURPLE, SICK):
        g.cell(0, 0, st); g.cell(0, 7, 0); g.cell(0, 1, 8 * ONE); g.cell(0, 2, -2 * ONE); g.cell(0, 3, 2 * ONE); g.frames(2); x, y = sx + 8 * ONE * (w // 8) // 2 ** 21, sy - 8 * ONE * (w // 8) // 2 ** 22
        r.append((dot(x + 1, y) == c[st - 1], f"on the scanner: {dot(x + 1, y):06X}"))
    return r


def bot(level):
    """clears the drop: it reads where things are, and presses keys"""
    g = Game(f"phage {level}"); start = g.var("TICKN"); deaths = 0; lowest = 100
    while g.var("TICKN") - start < 60000:
        mode = g.var("MODE")
        if mode == 3: break
        if mode == 2: return [(False, f"drop {level}: the bot died after {g.var('TICKN') - start} ticks: {g.text()}")]
        lowest = min(lowest, g.var("HP")); p = g.pos(); cs = g.cells(); speed = g.var("SPEED"); keys = []; sick = [c for c in cs if c[0] == SICK]
        if g.var("LANDED"):
            i = (g.var("LANDED") - g.at["CELLS"]) // 96
            if cs[i][0] == SICK: g.hold(BACK)
            elif not g.var("INJ"): g.hold(); g.em.type(b" ")
            g.ticks(8); continue
        foes = sorted((norm([v / ONE - q for v, q in zip(b[1:4], p)]), b) for b in g.bodies() if b[0] == 1); fire = False
        danger = [c for c in sick if gap(c, p) < 9.5]; want = 4000; green = sorted((gap(c, p), c) for c in cs if c[0] == GREEN and all(norm([(u - v) / ONE for u, v in zip(c[1:4], s[1:4])]) > 11 for s in sick))
        if foes and foes[0][0] < 6: d = [v / ONE - q for v, q in zip(foes[0][1][1:4], p)]; want = 0; fire = True
        elif danger: d = [sum(q - c[1 + k] / ONE for c in danger) - .1 * q for k, q in enumerate(p)]
        elif green:
            far, c = green[0]; d = [v / ONE - q for v, q in zip(c[1:4], p)]; want = 4000 if far > 5 else 1500
        else: d = [-q for q in p]; want = 0
        yaw = (round(math.atan2(d[0], d[2]) * 512 / math.pi) - g.var("YAW") + 512) % 1024 - 512; pitch = max(-220, min(220, round(math.asin(d[1] / max(norm(d), .01)) * 512 / math.pi))) - g.var("PITCH")
        if abs(yaw) > 8: keys.append(RIGHT if yaw > 0 else LEFT)
        if abs(pitch) > 8: keys.append(UP if pitch > 0 else DOWN)
        if abs(yaw) > 100 and not danger: want = min(want, 800)
        if speed < want - 100: keys.append(FAST)
        elif speed > want + 200: keys.append(BACK)
        if fire and abs(yaw) < 25 and abs(pitch) < 25: g.em.type(b" ")
        g.hold(*keys); g.ticks(4)
    return [(g.var("MODE") == 3 and not any(c[0] in (GREEN, SICK) for c in g.cells()), f"drop {level}: the bot clears it in {(g.var('TICKN') - start) // 100} s, {g.var('SCORE')} new phages, capsid never under {lowest}")]


def t_bot1(): return bot(1)
def t_bot2(): return bot(2)
def t_bot3(): return bot(3)
def t_selfhost(): return rig.builds(rig.READY, "phage")


def boot(): rig.READY = rig.ready([PHAGE], sources=("phage.aa", "g3d.inc", "ui.inc"))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
