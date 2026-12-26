#!/usr/bin/env python3
"""Tests arcade (examples/apps/arcade.aa) and the sprite library it is built on
(examples/apps/spr.inc): the same three games, by the same rules, in Python.

Every one of the three -- the wall and its ball, the rings that split, the climber on
platforms made out of a gene -- is played here as well as on the emulator, one tick at a
time with the same keys held, and every number is compared after each tick: where the ball
is to the 256th of a field pixel, which brick broke, every ring's place, speed and base,
the tiles, the tokens, the enzymes, the bases read and the score.  The library is checked
on its own too: its quarter of a sine against math.sin, its boxes and its sprites against
the pixels they put on the screen.

    python3 tests/arcadetest.py            (all of it, side by side)
    python3 tests/arcadetest.py wall       (one test)
"""
import math, os, random, sys
import rig
from rig import APPS, Run
import CATG64 as C

ARCADE = os.path.join(APPS, "arcade.aa")
SMALL = os.path.join(rig.E.ROOT, "examples/dna/small")
GENE = "human-insulin.fa"
GENE2 = "jellyfish-gfp.fa"
B = "TCAG"                                    # fasta.inc's base codes: T=0 C=1 A=2 G=3
AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
M64 = 2 ** 64 - 1
FINE, FW, FH = 256, 320, 192
WA_COLS, WA_ROWS, WA_BW, WA_BH, WA_X0, WA_Y0 = 10, 6, 30, 10, 10, 24
WA_PW, WA_PH, WA_PY, WA_BALL = 40, 5, 182, 4
CL_TW, CL_TH, CL_TS, CL_PW, CL_PH = 20, 12, 16, 10, 14
ROCKS, SHOTS = 16, 4
RADS = (0, 5, 9, 16)
SCORES = (0, 100, 50, 20)


def parse(path):
    """the file's bases, as fasta.inc reads them"""
    with open(path) as f:
        return [B.index(c) for ln in f if ln[:1] not in (">", ";")
                for c in ln.upper().replace("U", "T") if c in B]


def idiv(a, b):
    """DIV as the machine does it: towards zero"""
    if b == 0: return 0
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def hit(x, y, w, h, x2, y2, w2, h2):
    """SP_HIT"""
    return not (x >= x2 + w2 or x2 >= x + w or y >= y2 + h2 or y2 >= y + h)


SINT = [round(1024 * math.sin(i * math.pi / 512)) for i in range(257)]
def sin(a):
    a &= 1023
    if a >= 512: return -sin(a - 512)
    return SINT[a] if a <= 256 else SINT[512 - a]
def cos(a): return sin(a + 256)


class Arc:
    """the three games of arcade, by the same rules"""

    def __init__(self, bases=None, seed=1):
        self.bases, self.gi, self.seed = bases, 0, seed
        self.mode = self.game = self.codn = 0
        self.score, self.lives, self.level = 0, 3, 1
        self.rn, self.rbuf, self.cod, self.aa = 0, [0, 0, 0], -1, 32

    # --- what the three share ---
    def rnd(self, n):
        self.seed = (self.seed * 6364136223846793005 + 1442695040888963407) & M64
        return (self.seed >> 33) % n

    def base(self):
        if not self.bases: return self.rnd(4)
        if self.gi >= len(self.bases): self.gi = 0
        b = self.bases[self.gi]; self.gi += 1
        return b

    def read1(self, b):
        self.rbuf[self.rn] = b; self.rn += 1
        if self.rn < 3: return
        self.rn = 0
        self.cod = self.rbuf[0] * 16 + self.rbuf[1] * 4 + self.rbuf[2]
        self.aa = ord(AA[self.cod]); self.codn += 1; self.score += 50

    def lose(self):
        self.lives = max(0, self.lives - 1)
        if self.lives: return 0
        self.mode = 3
        return 1

    def start(self, game):
        self.game, self.score, self.lives, self.level = game, 0, 3, 1
        self.gi = 0
        self.rn, self.codn, self.cod, self.aa = 0, 0, -1, 32
        (self.wa_start, self.rk_start, self.cl_new)[game - 1]()
        self.mode = 1

    def step(self, held):
        (self.wa_step, self.rk_step, self.cl_step)[self.game - 1](held)

    # --- 1 wall ---
    def wa_start(self):
        self.px = (FW - WA_PW) // 2 * FINE
        self.wa_new()

    def wa_new(self):
        self.br = [self.base() + 1 for _ in range(WA_COLS * WA_ROWS)]
        self.left = WA_COLS * WA_ROWS
        self.spd = 384 + (self.level - 1) * 24
        self.wa_serve()

    def wa_serve(self):
        self.wait, self.vx, self.vy = 1, 0, 0
        self.wa_sit()

    def wa_sit(self):
        self.bx = self.px + (WA_PW - WA_BALL) * FINE // 2
        self.by = (WA_PY - WA_BALL) * FINE

    def wa_step(self, held):
        self.wa_pad(held)
        if self.wait:
            self.wa_sit()
            if held[8] or held[2] or held[4]:
                self.wait = 0
                self.vx, self.vy = self.spd * 5 // 8, -self.spd
            return
        self.wa_movex(); self.wa_movey(); self.wa_padhit(); self.wa_gone()
        if self.mode != 1: return
        if not self.left:
            self.level += 1; self.score += 100; self.wa_new()

    def wa_pad(self, held):
        d = int(bool(held[1] or held[7])) - int(bool(held[0] or held[5]))
        self.px = min(max(self.px + d * 768, 0), (FW - WA_PW) * FINE)

    def wa_movex(self):
        self.bx += self.vx
        if self.bx < 0: self.bx = 0; self.vx = -self.vx
        elif self.bx > (FW - WA_BALL) * FINE: self.bx = (FW - WA_BALL) * FINE; self.vx = -self.vx
        if self.wa_brick(): self.bx -= self.vx; self.vx = -self.vx

    def wa_movey(self):
        self.by += self.vy
        if self.by < 0: self.by = 0; self.vy = -self.vy
        if self.wa_brick(): self.by -= self.vy; self.vy = -self.vy

    def wa_brick(self):
        hx, hy = self.bx >> 8, self.by >> 8
        for k in range(WA_COLS * WA_ROWS):
            if not self.br[k]: continue
            if not hit(hx, hy, WA_BALL, WA_BALL, k % WA_COLS * WA_BW + WA_X0,
                       k // WA_COLS * WA_BH + WA_Y0, WA_BW, WA_BH): continue
            b = self.br[k] - 1; self.br[k] = 0; self.left -= 1
            self.score += 10; self.read1(b)
            return 1
        return 0

    def wa_padhit(self):
        if self.vy < 0: return
        if not hit(self.bx >> 8, self.by >> 8, WA_BALL, WA_BALL, self.px >> 8, WA_PY, WA_PW, WA_PH): return
        self.by = (WA_PY - WA_BALL) * FINE
        self.vy = -self.spd
        off = self.bx + WA_BALL * FINE // 2 - (self.px + WA_PW * FINE // 2)
        self.vx = idiv(off * self.spd, WA_PW // 2 * FINE)
        if not self.vx: self.vx = self.spd // 8

    def wa_gone(self):
        if self.by < FH * FINE: return
        if self.lose(): return
        self.wa_serve()

    # --- 2 rocks ---
    def rk_start(self):
        self.x, self.y = [0] * ROCKS, [0] * ROCKS
        self.rvx, self.rvy = [0] * ROCKS, [0] * ROCKS
        self.sz, self.rb = [0] * ROCKS, [0] * ROCKS
        self.ra, self.spin = [0] * ROCKS, [0] * ROCKS
        self.sx, self.sy = [0] * SHOTS, [0] * SHOTS
        self.svx, self.svy, self.sl = [0] * SHOTS, [0] * SHOTS, [0] * SHOTS
        self.rk_mid(); self.wasf = 0; self.rk_wave()

    def rk_mid(self):
        self.ppx, self.ppy = FW * FINE // 2, FH * FINE // 2
        self.pvx = self.pvy = self.pa = 0
        self.safe = 100

    def rk_wave(self):
        for k in range(min(self.level + 2, 8)): self.rk_new(k)

    def rk_new(self, i):
        qx, qy = self.rnd(FW) * FINE, self.rnd(FH) * FINE
        if abs((qx >> 8) - FW // 2) < 56 and abs((qy >> 8) - FH // 2) < 56:
            qx = (qx + FW // 3 * FINE) % (FW * FINE)
        self.x[i], self.y[i] = qx, qy
        vx, vy = self.rnd(257) - 128, self.rnd(257) - 128
        if not vx and not vy: vx = 96
        self.rvx[i], self.rvy[i] = vx, vy
        self.sz[i] = 3
        self.rb[i] = self.base()
        self.ra[i] = self.rnd(1024)
        self.spin[i] = self.rnd(9) - 4

    def rk_step(self, held):
        self.rk_turn(held); self.rk_fly(); self.rk_shots(); self.rk_move()
        self.rk_hits(); self.rk_bump()
        if self.mode != 1: return
        if not sum(1 for s in self.sz if s):
            self.level += 1; self.score += 100; self.rk_wave()

    def rk_turn(self, held):
        d = int(bool(held[1] or held[7])) - int(bool(held[0] or held[5]))
        self.pa = self.pa + d * 16 & 1023
        if held[2] or held[4]:
            self.pvx += idiv(sin(self.pa) * 20, 256)
            self.pvy += -idiv(cos(self.pa) * 20, 256)
        f = int(bool(held[8]))
        fresh = f and not self.wasf
        self.wasf = f
        if fresh: self.rk_fire()

    def rk_fly(self):
        self.pvx = min(max(self.pvx - idiv(self.pvx, 64), -1024), 1024)
        self.pvy = min(max(self.pvy - idiv(self.pvy, 64), -1024), 1024)
        self.ppx = (self.ppx + self.pvx) % (FW * FINE)
        self.ppy = (self.ppy + self.pvy) % (FH * FINE)
        self.safe = max(0, self.safe - 1)

    def rk_fire(self):
        for k in range(SHOTS):
            if self.sl[k]: continue
            self.sx[k], self.sy[k] = self.ppx, self.ppy
            self.svx[k], self.svy[k] = sin(self.pa), -cos(self.pa)
            self.sl[k] = 44
            return

    def rk_shots(self):
        for k in range(SHOTS):
            if not self.sl[k]: continue
            self.sx[k] = (self.sx[k] + self.svx[k]) % (FW * FINE)
            self.sy[k] = (self.sy[k] + self.svy[k]) % (FH * FINE)
            self.sl[k] -= 1

    def rk_move(self):
        for k in range(ROCKS):
            if not self.sz[k]: continue
            self.x[k] = (self.x[k] + self.rvx[k]) % (FW * FINE)
            self.y[k] = (self.y[k] + self.rvy[k]) % (FH * FINE)
            self.ra[k] = self.ra[k] + self.spin[k] & 1023

    def rk_hits(self):
        for k in range(SHOTS):
            if not self.sl[k]: continue
            for j in range(ROCKS):
                if not self.sz[j]: continue
                dx = (self.sx[k] >> 8) - (self.x[j] >> 8)
                dy = (self.sy[k] >> 8) - (self.y[j] >> 8)
                r = RADS[self.sz[j]] + 1
                if dx * dx + dy * dy > r * r: continue
                self.sl[k] = 0; self.rk_split(j)
                break

    def rk_split(self, i):
        s = self.sz[i]
        self.score += SCORES[s]
        self.read1(self.rb[i])
        if s == 1:
            self.sz[i] = 0
            return
        j = next((m for m in range(ROCKS) if not self.sz[m]), -1)
        self.rk_child(i, s)
        if j < 0: return
        self.x[j], self.y[j] = self.x[i], self.y[i]
        self.rk_child(j, s)

    def rk_child(self, i, s):
        self.sz[i] = s - 1
        qa, qr = self.rnd(1024), self.rnd(192) + 128
        self.rvx[i] = idiv(sin(qa) * qr, 1024)
        self.rvy[i] = -idiv(cos(qa) * qr, 1024)
        self.rb[i] = self.base()
        self.ra[i] = self.rnd(1024)
        self.spin[i] = self.rnd(9) - 4

    def rk_bump(self):
        if self.safe: return
        for j in range(ROCKS):
            if not self.sz[j]: continue
            dx = (self.ppx >> 8) - (self.x[j] >> 8)
            dy = (self.ppy >> 8) - (self.y[j] >> 8)
            r = RADS[self.sz[j]] + 5
            if dx * dx + dy * dy > r * r: continue
            if self.lose(): return
            self.rk_mid()
            return

    # --- 3 climb ---
    def cl_new(self):
        self.t = [0] * (CL_TW * CL_TH)
        for r in range(CL_TH):
            if r % 2 and r < CL_TH - 2: self.cl_row(r)
        for c in range(CL_TW): self.t[(CL_TH - 1) * CL_TW + c] = 1
        self.cl_tokens(); self.cl_enzymes(); self.cl_home()

    def cl_row(self, r):
        n = 0
        for c in range(CL_TW):
            b = self.base()
            if b: self.t[r * CL_TW + c] = b + 1; n += 1      # the tile keeps its base
        if n >= 3: return
        for k in range(3): self.t[r * CL_TW + (r * 7 + k * 5) % CL_TW] = 1

    def solid(self, r, c):
        if c < 0 or c >= CL_TW: return 0
        return self.t[r * CL_TW + c]

    def cl_tokens(self):
        self.tt, self.tb, self.tc = [0] * 5, [0] * 5, [0] * 5
        for k in range(5):
            self.tb[k] = self.base()
            r = k * 2 + 1
            b1, b2, b3 = self.base(), self.base(), self.base()
            c = (b1 * 16 + b2 * 4 + b3) % CL_TW
            for _ in range(CL_TW):
                if self.solid(r, c): self.tt[k] = 1; break
                c = (c + 1) % CL_TW
            self.tc[k] = c

    def cl_enzymes(self):
        self.ex, self.ed = [0] * 5, [0] * 5
        for k in range(5):
            c = 0
            if k:
                r = k * 2 + 1
                b1, b2, b3 = self.base(), self.base(), self.base()
                c = (b1 * 16 + b2 * 4 + b3) % CL_TW
                for _ in range(CL_TW):
                    if self.solid(r, c): self.ed[k] = 1; break
                    c = (c + 1) % CL_TW
            self.ex[k] = c * CL_TS * FINE

    def cl_home(self):
        self.cx = CL_TS * FINE
        self.cy = ((CL_TH - 1) * CL_TS - CL_PH) * FINE
        self.cvx = self.cvy = 0
        self.con, self.face, self.wasj = 1, 0, 0

    def cl_step(self, held):
        self.cl_keys(held); self.cl_movex(); self.cl_movey()
        self.cl_take(); self.cl_walk(); self.cl_touch()
        if self.mode != 1: return
        if self.cy + CL_PH * FINE <= CL_TS * FINE:
            self.level += 1; self.score += 200; self.cl_new()

    def cl_keys(self, held):
        d = int(bool(held[1] or held[7])) - int(bool(held[0] or held[5]))
        if d: self.face = d
        self.cvx = d * 512
        j = int(bool(held[8] or held[2] or held[4]))
        fresh = j and not self.wasj
        self.wasj = j
        if fresh and self.con:
            self.cvy, self.con = -960, 0

    def cl_movex(self):
        self.cx = min(max(self.cx + self.cvx, 0), (FW - CL_PW) * FINE)

    def cl_movey(self):
        self.cvy = min(self.cvy + 44, 960)
        ny = self.cy + self.cvy
        if self.cvy > 0:
            for r in range(1, CL_TH):
                top = r * CL_TS * FINE
                if self.cy + CL_PH * FINE <= top <= ny + CL_PH * FINE and self.cl_under(r):
                    self.cy = top - CL_PH * FINE
                    self.cvy, self.con = 0, 1
                    return
            self.cy, self.con = ny, 0
        else:
            self.cy, self.con = max(ny, 0), 0

    def cl_under(self, r):
        c0 = (self.cx >> 8) // CL_TS
        c1 = ((self.cx >> 8) + CL_PW - 1) // CL_TS
        return int(any(self.solid(r, c) for c in range(c0, c1 + 1)))

    def cl_take(self):
        for k in range(5):
            if not self.tt[k]: continue
            if not hit(self.cx >> 8, self.cy >> 8, CL_PW, CL_PH,
                       self.tc[k] * CL_TS + 5, (k * 2 + 1) * CL_TS - 7, 6, 6): continue
            self.tt[k] = 0; self.score += 10; self.read1(self.tb[k])

    def cl_walk(self):
        for k in range(5):
            if not self.ed[k]: continue
            r = k * 2 + 1
            nx = self.ex[k] + self.ed[k] * FINE
            c = ((nx >> 8) + (9 if self.ed[k] > 0 else 0)) // CL_TS
            if nx < 0 or nx > (FW - CL_PW) * FINE or not self.solid(r, c): self.ed[k] = -self.ed[k]
            else: self.ex[k] = nx

    def cl_touch(self):
        for k in range(5):
            if not self.ed[k]: continue
            if not hit(self.cx >> 8, self.cy >> 8, CL_PW, CL_PH,
                       self.ex[k] >> 8, (k * 2 + 1) * CL_TS - 6, 10, 6): continue
            if self.lose(): return
            self.cl_home()
            return


# ---------------------------------------------------------------------
# the program, and the two side by side
# ---------------------------------------------------------------------
SHARED = "MODE GAME SCORE LIVES LEVEL AR_GI AR_RN AR_COD AR_CODN AR_AA".split()
WALL = "WA_PX WA_BX WA_BY WA_VX WA_VY WA_WAIT WA_SPD WA_LEFT".split()
ROCK = "RK_PX RK_PY RK_PVX RK_PVY RK_PA RK_SAFE RK_WASF".split()
CLIMB = "CL_X CL_Y CL_VX CL_VY CL_ON CL_FACE CL_WASJ".split()


def start(line=f"arcade /dna/small/{GENE}", blind=True, hold=True):
    g = Run(rig.READY, ARCADE, line)
    if blind: g.blind().em.blind[g.at["DRAW"]] = 0
    g.frames(2)
    if hold: g.set("AR_HOLD", 1)
    return g


class Pair:
    """arcade and the Python rules of it, always the same"""

    def __init__(self, game, line=None, bases=None, blind=True):
        self.g = start(line or f"arcade /dna/small/{GENE}", blind)
        self.a = Arc(bases if bases is not None else parse(os.path.join(SMALL, GENE)))
        self.bad, self.held = [], [0] * 9
        self.press(str(game))
        self.a.start(game)

    def press(self, k):
        self.g.set("AR_UPTO", 0)                       # a key may start a game, and TICKN with it
        n = self.g.var("AR_KEYN")
        self.g.em.type(k.encode("latin-1"))
        self.g.wait(lambda: not self.g.em.inp.buf)
        self.g.wait(lambda: self.g.var("AR_KEYN") > n, chunk=800)

    def hold(self, *ways):
        self.held = [100000 if w in ways else 0 for w in range(9)]
        for w in range(9): self.g.set("PL_HOLD", self.held[w], w)

    def tick(self, n=1):
        """one tick of the game, here and in Python.  The program counts a tick when it has
        finished it, so TICKN rising means the whole of it is done and can be read"""
        for _ in range(n):
            if self.a.mode != 1: return
            t = self.g.var("TICKN")
            self.g.set("AR_UPTO", t + 1)
            self.g.wait(lambda: self.g.var("TICKN") > t, chunk=800)
            self.a.step([bool(h) for h in self.held])

    def state(self, names):
        return [self.g.var(v) for v in names]

    def check(self, what):
        a = self.a
        got = self.state(SHARED)
        want = [a.mode, a.game, a.score, a.lives, a.level, a.gi, a.rn, a.cod, a.codn, a.aa]
        if a.game == 1:
            got += self.state(WALL) + list(self.g.bytes("WA_BR", WA_COLS * WA_ROWS))
            want += [a.px, a.bx, a.by, a.vx, a.vy, a.wait, a.spd, a.left] + a.br
        elif a.game == 2:
            got += self.state(ROCK)
            want += [a.ppx, a.ppy, a.pvx, a.pvy, a.pa, a.safe, a.wasf]
            for n, v in (("RK_X", a.x), ("RK_Y", a.y), ("RK_VX", a.rvx), ("RK_VY", a.rvy),
                         ("RK_SZ", a.sz), ("RK_B", a.rb), ("RK_A", a.ra), ("RK_SPIN", a.spin)):
                got += [self.g.var(n, k) for k in range(ROCKS)]; want += v
            for n, v in (("RK_SX", a.sx), ("RK_SY", a.sy), ("RK_SVX", a.svx),
                         ("RK_SVY", a.svy), ("RK_SL", a.sl)):
                got += [self.g.var(n, k) for k in range(SHOTS)]; want += v
        else:
            got += self.state(CLIMB) + list(self.g.bytes("CL_T", CL_TW * CL_TH))
            want += [a.cx, a.cy, a.cvx, a.cvy, a.con, a.face, a.wasj] + a.t
            for n, v in (("CL_TC", a.tc), ("CL_TB", a.tb), ("CL_TT", a.tt),
                         ("CL_EX", a.ex), ("CL_ED", a.ed)):
                got += [self.g.var(n, k) for k in range(5)]; want += v
        if got != want:
            where = next(i for i in range(len(got)) if got[i] != want[i])
            self.bad.append((what, where, got[where], want[where]))
        return not self.bad

    def done(self, what):
        self.g.em.type(b"\x1b\x1b"); self.g.ended()
        return [(not self.bad, f"{what} {self.bad[:2] or ''}"), self.g.sane()]


# ---------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------
def t_wall():
    """a game of the wall: the paddle chases the ball, and every tick is compared"""
    p = Pair(1)
    p.check("a new wall")
    R = random.Random(7)
    for n in range(420):
        a = p.a
        if a.wait: p.hold(8)
        else:
            want = a.bx + WA_BALL * FINE // 2 - WA_PW * FINE // 2
            if R.randrange(9) == 0: p.hold()
            elif want > a.px + 300: p.hold(1)
            elif want < a.px - 300: p.hold(0)
            else: p.hold()
        p.tick()
        if not p.check(f"tick {n}"): break
    r = p.done(f"the wall: {p.a.score} scored, {60 - p.a.left} bricks broken, {p.a.codn} codons read")
    r.append((p.a.score > 40 and p.a.codn > 0, f"the bot broke bricks and read a codon ({p.a.score} points)"))
    return r


def t_wallcases():
    """the awkward places: the corners, the paddle's edge, the last brick, a lost ball"""
    p, r = Pair(1), []
    g, a = p.g, p.a
    for k in range(60): g.em.wr(g.at["WA_BR"] + k, 1, 0); a.br[k] = 0
    a.left = 1; g.set("WA_LEFT", 1)
    g.em.wr(g.at["WA_BR"] + 55, 1, 3); a.br[55] = 3     # row 5, column 5: an A
    for bx, by, vx, vy, what in (
            (2 * FINE, 40 * FINE, -400, -300, "the left wall"),
            ((FW - WA_BALL - 1) * FINE, 40 * FINE, 400, -300, "the right wall"),
            (100 * FINE, 1 * FINE, -200, -400, "the ceiling"),
            (150 * FINE, 70 * FINE, 300, 400, "into the brick from below"),
            (170 * FINE, 60 * FINE, -300, 400, "into the brick sideways")):
        for n, v in (("WA_BX", bx), ("WA_BY", by), ("WA_VX", vx), ("WA_VY", vy), ("WA_WAIT", 0)):
            g.set(n, v)
        a.bx, a.by, a.vx, a.vy, a.wait = bx, by, vx, vy, 0
        p.hold()
        for i in range(12):
            p.tick()
            if not p.check(f"{what}, tick {i}"): break
        r.append((not p.bad, f"{what} {p.bad[:1] or ''}"))
        if p.bad: break
        for k in range(60): g.em.wr(g.at["WA_BR"] + k, 1, 0); a.br[k] = 0
        g.em.wr(g.at["WA_BR"] + 55, 1, 3); a.br[55] = 3
        a.left = 1; g.set("WA_LEFT", 1)
    # the ball goes past the paddle: a life, and then the game
    for n, v in (("WA_BX", 20 * FINE), ("WA_BY", (FH - 1) * FINE), ("WA_VX", 100), ("WA_VY", 400), ("WA_WAIT", 0)):
        g.set(n, v)
    a.bx, a.by, a.vx, a.vy, a.wait = 20 * FINE, (FH - 1) * FINE, 100, 400, 0
    p.tick(); p.check("the ball is lost")
    r.append((p.a.lives == 2 and p.g.var("LIVES") == 2 and p.g.var("WA_WAIT") == 1,
              f"a lost ball costs a life and waits to be served again (lives {p.g.var('LIVES')})"))
    for life in (2, 1):
        for n, v in (("WA_BX", 20 * FINE), ("WA_BY", (FH - 1) * FINE), ("WA_VX", 100), ("WA_VY", 400), ("WA_WAIT", 0)):
            g.set(n, v)
        a.bx, a.by, a.vx, a.vy, a.wait = 20 * FINE, (FH - 1) * FINE, 100, 400, 0
        p.tick(); p.check(f"life {life}")
    r.append((p.g.var("MODE") == 3 and p.a.mode == 3, "the third ball ends the game"))
    r += p.done("the awkward places of the wall")
    return r


def t_rocks():
    """a game of rocks: turning, thrust and firing, every ring compared"""
    p = Pair(2)
    p.check("a new wave")
    R = random.Random(11)
    for n in range(220):
        ways = []
        if R.randrange(3): ways.append(R.choice((0, 1)))
        if R.randrange(2): ways.append(2)
        if R.randrange(4) == 0: ways.append(8)
        p.hold(*ways)
        p.tick()
        if not p.check(f"tick {n}"): break
    r = p.done(f"rocks: {p.a.score} scored, {sum(1 for s in p.a.sz if s)} rings still about")
    r.append((p.a.score > 0, f"the bot shot something ({p.a.score} points)"))
    return r


def t_rocksplit():
    """one ring, shot all the way down: three sizes, the score and the bases read"""
    p, r = Pair(2), []
    g, a = p.g, p.a
    for k in range(ROCKS):                             # an empty sky
        g.set("RK_SZ", 0, k); a.sz[k] = 0
    for k in range(SHOTS):
        g.set("RK_SL", 0, k); a.sl[k] = 0
    g.set("RK_SAFE", 1000); a.safe = 1000
    for n, v in (("RK_PX", 160 * FINE), ("RK_PY", 150 * FINE), ("RK_PVX", 0), ("RK_PVY", 0), ("RK_PA", 0)):
        g.set(n, v)
    a.ppx, a.ppy, a.pvx, a.pvy, a.pa = 160 * FINE, 150 * FINE, 0, 0, 0
    for n, v in (("RK_X", 160 * FINE), ("RK_Y", 60 * FINE), ("RK_VX", 0), ("RK_VY", 0),
                 ("RK_SZ", 3), ("RK_B", 2), ("RK_A", 0), ("RK_SPIN", 0)):
        g.set(n, v, 0)
    a.x[0], a.y[0], a.rvx[0], a.rvy[0] = 160 * FINE, 60 * FINE, 0, 0
    a.sz[0], a.rb[0], a.ra[0], a.spin[0] = 3, 2, 0, 0
    score0 = a.score
    p.hold(8); p.tick(); p.hold(); p.tick(3)
    r.append((p.check("the shot is in the air") and p.g.var("RK_SL", 0) > 0, "a shot leaves the ship"))
    for n in range(60):
        p.tick()
        if not p.check(f"tick {n}"): break
        if sum(1 for s in p.a.sz if s) != 1: break
    r.append((not p.bad and sum(1 for s in p.a.sz if s) == 2, f"a big ring breaks in two {p.bad[:1] or ''}"))
    r.append((p.a.score == score0 + 20, f"a big ring is worth 20 ({p.a.score - score0})"))
    r.append((p.a.sz.count(2) == 2, f"both halves are of the middle size ({p.a.sz})"))
    r += p.done("a ring that splits")
    return r


def t_climb():
    """a game of climb: walking, jumping, tokens and enzymes, every tick compared"""
    p = Pair(3)
    p.check("a new map")
    R = random.Random(5)
    for n in range(260):
        ways = []
        if R.randrange(4): ways.append(1 if R.randrange(4) else 0)
        if R.randrange(7) == 0: ways.append(8)
        p.hold(*ways)
        p.tick()
        if not p.check(f"tick {n}"): break
    r = p.done(f"climb: {p.a.score} scored, the climber at row {(p.a.cy >> 8) // CL_TS}")
    r.append((p.a.cy < ((CL_TH - 1) * CL_TS - CL_PH) * FINE or p.a.score > 0,
              "the bot got off the floor or took something"))
    return r


def t_climbcases():
    """standing on a platform, falling through a gap, a jump, and an enzyme caught"""
    p, r = Pair(3), []
    g, a = p.g, p.a
    # a floor of our own: row 9 solid, with a gap at column 5
    for k in range(CL_TW * CL_TH):
        v = 1 if k // CL_TW in (9, 11) else 0
        if k // CL_TW == 9 and 5 <= k % CL_TW <= 8: v = 0        # a gap wide enough to drop through
        g.em.wr(g.at["CL_T"] + k, 1, v); a.t[k] = v
    for k in range(5):
        g.set("CL_ED", 0, k); a.ed[k] = 0
        g.set("CL_TT", 0, k); a.tt[k] = 0
    for n, v in (("CL_X", 2 * CL_TS * FINE), ("CL_Y", (9 * CL_TS - CL_PH) * FINE),
                 ("CL_VX", 0), ("CL_VY", 0), ("CL_ON", 1)):
        g.set(n, v)
    a.cx, a.cy, a.cvx, a.cvy, a.con = 2 * CL_TS * FINE, (9 * CL_TS - CL_PH) * FINE, 0, 0, 1
    p.hold()
    p.tick(5)
    r.append((p.check("standing") and p.a.cy == (9 * CL_TS - CL_PH) * FINE and p.g.var("CL_ON") == 1,
              "the climber stands on the platform"))
    p.hold(1)                                          # walk right, into the gap
    for n in range(60):
        p.tick()
        if not p.check(f"walking {n}"): break
        if p.a.cy > (10 * CL_TS) * FINE: break
    r.append((not p.bad and p.a.cy > 10 * CL_TS * FINE, f"it falls through the gap {p.bad[:1] or ''}"))
    p.hold()
    p.tick(40)
    r.append((p.check("landed") and p.a.con == 1 and p.a.cy == ((CL_TH - 1) * CL_TS - CL_PH) * FINE,
              "and lands on the floor"))
    p.hold(8)                                          # a jump from the floor
    p.tick()
    r.append((p.check("a jump") and p.a.cvy < 0, "space jumps"))
    for n in range(60):
        p.tick()
        if not p.check(f"in the air {n}"): break
        if p.a.con: break
    r.append((not p.bad and p.a.con == 1, f"and it comes down again {p.bad[:1] or ''}"))
    # a base lying on the floor is picked up
    g.set("CL_TT", 1, 4); a.tt[4] = 1
    g.set("CL_TB", 2, 4); a.tb[4] = 2
    g.set("CL_TC", 3, 4); a.tc[4] = 3
    for n, v in (("CL_X", 3 * CL_TS * FINE), ("CL_Y", (9 * CL_TS - CL_PH) * FINE), ("CL_VX", 0), ("CL_VY", 0), ("CL_ON", 1)):
        g.set(n, v)
    a.cx, a.cy, a.cvx, a.cvy, a.con = 3 * CL_TS * FINE, (9 * CL_TS - CL_PH) * FINE, 0, 0, 1
    was = p.a.score
    p.hold(); p.tick()
    r.append((p.check("a token") and p.a.score == was + 10 and p.g.var("AR_RN") > 0,
              f"a base lying on a platform is picked up and read ({p.a.score - was} points)"))
    # an enzyme walks into it
    g.set("CL_ED", 1, 4); a.ed[4] = 1
    g.set("CL_EX", 0, 4); a.ex[4] = 0
    for n, v in (("CL_X", 0), ("CL_Y", (9 * CL_TS - CL_PH) * FINE), ("CL_VX", 0), ("CL_VY", 0), ("CL_ON", 1)):
        g.set(n, v)
    a.cx, a.cy, a.cvx, a.cvy, a.con = 0, (9 * CL_TS - CL_PH) * FINE, 0, 0, 1
    p.hold(); p.tick(2)
    r.append((p.check("the enzyme") and p.g.var("LIVES") == 2, f"an enzyme costs a life (lives {p.g.var('LIVES')})"))
    r += p.done("the awkward places of climb")
    return r


def t_map():
    """the map really is the gene: every tile, token and enzyme, and no row without a footing"""
    bases = parse(os.path.join(SMALL, GENE))
    a = Arc(bases); a.start(3)
    r = [(all(any(a.solid(k * 2 + 1, c) for c in range(CL_TW)) for k in range(5)),
          "every platform row has something to stand on")]
    rows = [[a.solid(k * 2 + 1, c) for c in range(CL_TW)] for k in range(5)]
    solid = sum(1 for row in rows for x in row if x)
    r.append((solid < 5 * CL_TW, f"and gaps as well ({solid} tiles of {5 * CL_TW} stand)"))
    r.append((all(x == 0 or x == bases[k * CL_TW + c] + 1 for k, row in enumerate(rows) for c, x in enumerate(row)),
              "every tile is the base it was made of, and so has its colour"))
    gaps = [c for c in range(CL_TW) if not rows[0][c]]
    want = [c for c in range(CL_TW) if bases[c] == 0]           # the first row is the first 20 bases: T is a gap
    r.append((gaps == want, f"row 1's gaps are its T's: {gaps} against {want}"))
    r.append((all(a.tt[k] == 0 or a.solid(k * 2 + 1, a.tc[k]) for k in range(5)),
              f"every token sits on a tile ({a.tc})"))
    return r


def t_sinetable():
    """the quarter of a sine the library carries, against math.sin"""
    g = start("arcade")
    t = g.bytes("SP_SINT", 257 * 4)
    got = [int.from_bytes(t[4 * i:4 * i + 4], "little") for i in range(257)]
    want = [round(1024 * math.sin(i * math.pi / 512)) for i in range(257)]
    g.em.type(b"\x1b"); g.ended()
    return [(got == want, f"SP_SINT is a quarter turn of the sine, 1024 = 1 ({got[:3]} ... {got[-3:]})"),
            (got[0] == 0 and got[256] == 1024, "and it begins at 0 and ends at one")]


def t_picture():
    """the sprites and the boxes really land where the field says: the dots on the screen"""
    g = Run(rig.READY, ARCADE, f"arcade /dna/small/{GENE}")
    g.frames(2); g.set("AR_HOLD", 1)
    g.em.type(b"1"); g.wait(lambda: not g.em.inp.buf); g.frames(3)
    g.set("AR_STALE", 1); g.frames(3)
    sc, x0, y0 = g.var("SP_SC"), g.var("SP_X0"), g.var("SP_Y0")
    r = [(sc >= 1 and x0 >= 0 and y0 >= 0, f"the field is {sc} dots a field pixel at {x0} {y0}")]
    pic = g.picture()
    # a brick of the wall: its own base's colour
    cols = [g.var("SP_COLS", k) for k in range(16)]
    k = next(i for i in range(60) if g.bytes("WA_BR", 60)[i])
    b = g.bytes("WA_BR", 60)[k] - 1
    bx = k % WA_COLS * WA_BW + WA_X0 + 20
    by = k // WA_COLS * WA_BH + WA_Y0 + 7
    r.append((pic[y0 + by * sc][x0 + bx * sc] == cols[4 + b],
              f"brick {k} is {hex(cols[4 + b])}, the colour of its base"))
    # the ball, a sprite: its corners are clear and its middle is not
    g.set("WA_BX", 100 * FINE); g.set("WA_BY", 100 * FINE); g.set("WA_WAIT", 0)
    g.set("AR_STALE", 1); g.frames(3)
    pic = g.picture()
    at = lambda dx, dy: pic[y0 + (100 + dy) * sc][x0 + (100 + dx) * sc]
    r.append((at(0, 0) == 0x0E1024 and at(1, 0) == cols[1] and at(1, 1) == cols[9] and at(3, 3) == 0x0E1024,
              f"the ball's sprite: a clear corner, a white edge and a yellow middle ({hex(at(1, 0))} {hex(at(1, 1))})"))
    g.em.type(b"\x1b\x1b"); g.ended()
    return r


def t_menu():
    """the menu, pausing, and what it says when it is over"""
    g = start("arcade")
    r = [(g.var("MODE") == 0 and g.var("GAME") == 0, "it opens on the menu")]
    for key, game in (("1", 1), ("2", 2), ("3", 3)):
        n = g.var("AR_KEYN")
        g.em.type(key.encode()); g.wait(lambda: g.var("AR_KEYN") > n, chunk=800)
        r.append((g.var("GAME") == game and g.var("MODE") == 1 and g.var("LIVES") == 3,
                  f"key {key} starts game {game}"))
        n = g.var("AR_KEYN")
        g.em.type(b"P"); g.wait(lambda: g.var("AR_KEYN") > n, chunk=800)
        r.append((g.var("MODE") == 2, "P pauses it"))
        n = g.var("AR_KEYN")
        g.em.type(b"q"); g.wait(lambda: g.var("AR_KEYN") > n, chunk=800)
        r.append((g.var("MODE") == 0 and g.var("GAME") == 0, "Q brings the menu back"))
    g.set("MODE", 1); g.set("GAME", 1); g.set("LIVES", 1); g.set("SCORE", 70)
    g.set("WA_WAIT", 0); g.set("WA_BY", (FH + 2) * FINE); g.set("WA_VY", 400)
    g.set("AR_UPTO", g.var("TICKN") + 1); g.wait(lambda: g.var("MODE") == 3, chunk=800)
    r.append((g.var("LIVES") == 0, "the last ball ends the game"))
    n = g.var("AR_KEYN")
    g.em.type(b" "); g.wait(lambda: g.var("AR_KEYN") > n, chunk=800)
    r.append((g.var("MODE") == 0, "and a key brings the menu back"))
    g.em.type(b"\x1b"); g.ended()
    r.append(("arcade: score 70" in g.said(), f"it says how it went: {g.said().strip()[-60:]!r}"))
    return r


def t_same():
    """the same file plays the same game, and with no file the bases are dice"""
    a = Arc(parse(os.path.join(SMALL, GENE))); a.start(1)
    b = Arc(parse(os.path.join(SMALL, GENE))); b.start(1)
    r = [(a.br == b.br, "the same gene builds the same wall")]
    c = Arc(parse(os.path.join(SMALL, GENE2))); c.start(1)
    r.append((a.br != c.br, "another gene builds another wall"))
    g = start()
    g.em.type(b"1"); g.wait(lambda: g.var("GAME") == 1, chunk=800); g.frames(2)
    r.append((list(g.bytes("WA_BR", 60)) == a.br, "and the program builds the Python one"))
    g.em.type(b"\x1b\x1b"); g.ended()
    g = start("arcade")                                 # no file: dice
    g.em.type(b"1"); g.wait(lambda: g.var("GAME") == 1, chunk=800); g.frames(2)
    d = Arc(None, seed=g.var("PL_SEED")); d.score = 0
    r.append((len(set(g.bytes("WA_BR", 60))) > 1 and g.var("AR_GI") == 0,
              "with no file the bricks are dice and no gene is read"))
    g.em.type(b"\x1b\x1b"); g.ended()
    return r


def t_asm(): return rig.builds(rig.READY, "arcade")


def boot():
    files = {"dna/small/" + n: open(os.path.join(SMALL, n), "rb").read() for n in (GENE, GENE2)}
    rig.READY = rig.ready([ARCADE], files, video=(640, 480),
                          sources=("arcade.aa", "fasta.inc", "ui.inc", "play.inc", "spr.inc", "hiscore.inc"))


if __name__ == "__main__":
    rig.main({k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}, boot)
