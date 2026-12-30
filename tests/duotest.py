#!/usr/bin/env python3
"""duo (lib/duo.aa): two computers talk and play.

    python3 tests/duotest.py

One of them is the OS's `duo` on the emulator, over lib/net.aa's real TCP; the
other is written here, with rules of its own for the three games.  After every
move both boards have to be the same.
"""
import os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wire import Machine  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


class Game:
    """0 empty 1 X 2 O, 8 to a row, like the OS's"""
    H, W = {1: 3, 2: 6, 3: 8}, {1: 3, 2: 7, 3: 8}

    def __init__(s, kind):
        s.kind, s.b, s.turn, s.over = kind, [0] * 64, 1, 0
        if kind == 3: s.b[27] = s.b[36] = 2; s.b[28] = s.b[35] = 1

    def turned(s, cell, who):
        out = []
        if s.b[cell]: return out
        for dy, dx in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
            y, x, run = cell // 8 + dy, cell % 8 + dx, []
            while 0 <= y < 8 and 0 <= x < 8 and s.b[y * 8 + x] == 3 - who: run.append(y * 8 + x); y += dy; x += dx
            if 0 <= y < 8 and 0 <= x < 8 and s.b[y * 8 + x] == who: out += run
        return out

    def moves(s, who=None):
        who = who or s.turn
        if s.kind == 1: return [i for i in range(9) if not s.b[i // 3 * 8 + i % 3]]
        if s.kind == 2: return [c for c in range(7) if not s.b[c]]
        return [c for c in range(64) if s.turned(c, who)]

    def play(s, mv):
        who = s.turn
        if s.kind == 3:
            for c in s.turned(mv, who) + [mv]: s.b[c] = who
            if s.moves(3 - who): s.turn = 3 - who
            elif not s.moves(who): x, o = s.b.count(1), s.b.count(2); s.over = 3 if x == o else 1 if x > o else 2
            return
        s.b[mv // 3 * 8 + mv % 3 if s.kind == 1 else max(r for r in range(6) if not s.b[r * 8 + mv]) * 8 + mv] = who
        n = s.kind + 2; at = lambda y, x: s.b[y * 8 + x] if 0 <= y < 8 and 0 <= x < 8 else 0
        if any(all(at(y + i * dy, x + i * dx) == who for i in range(n)) for y in range(8) for x in range(8) for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1))): s.over = who
        elif not s.moves(): s.over = 3
        else: s.turn = 3 - who

    def typed(s, mv): return chr(97 + mv % 8) + str(mv // 8 + 1) if s.kind == 3 else str(mv + 1)


def board(): a = m.at["__DU_B"]; return list(m.em.mem[a:a + 64])
def lines(): return c["got"].decode().split("\n")[:-1]
def say(t): m.web.say(c, t.encode() + b"\n")
def settle(n=100_000):                                          # until all that was sent has come and is dealt with
    e = m.steps + n; m.run(lambda: m.steps >= e and (m.q("__TQ_RCV") - c["nxt"]) & 0xFFFFFFFF == 0 and not (m.q("__TQ_RXN") or m.q("__DU_NEW")))
def typed(t): m.keys += t.encode(); m.run(lambda: not m.keys and m.q("KEYS") == 0); settle()
def chat(): a = m.at["__DU_CHAT"]; return "|".join(bytes(m.em.mem[a + i * 46 + 1:a + i * 46 + 46]).split(b"\0")[0].decode() for i in range(18)).strip("|")


rnd = random.Random(64)
print("the one that waits")
m = Machine('HOST K 0 __DUO C', data=':HOST .string ""\n')
ok(m.run(lambda: b"waiting for the other computer" in m.out() and m.q("__TQ_ST") == 7), "it says what to type on the other one")
c = m.web.ask(b"H1 Rosalind\n", 6464)
ok(m.run(lambda: m.q("__DU_HI") == 1 and len(lines()) > 0) and lines()[0] == "H1 Adenine" and m.text("__DU_YOU") == "Rosalind", "both say hello")
typed("Hello there!\n"); ok(lines()[-1] == "C Hello there!", "what is typed goes over")
typed("helo\b\bllo\n"); ok(lines()[-1] == "C hello", "Backspace")
say("C and hello to you"); settle(); ok("and hello to you" in chat(), "and what they say comes")
shown = len(m.out()); say("C \x1b[2J\x07red\x9b"); settle(); ok("?[2J?red" in chat() and b"\x07" not in m.out()[shown:], "a code for the screen is shown as ?, not obeyed")
say("C " + "ab cd " * 60); settle(); ok(chat().count("ab cd") > 20 and m.q("__DU_BYE") == 0, "a line that is too long is cut")
say("N " + "x" * 50); settle(); ok(m.text("__DU_YOU") == "x" * 12, "so is a name")
typed("/name Barbara\n"); ok(lines()[-1] == "N Barbara", "/name")
n = len(lines()); typed("/dance\n"); ok(len(lines()) == n and "/reversi" in chat(), "a command that is none: the list of them")

serial, played, wins = 0, 0, [0, 0]
def match(kind, ours):
    """a whole game, moves at random; ours: the OS begins it"""
    global serial, played
    mv = -1
    serial += 1; g = Game(kind); me = 1 if ours else 2; same = True
    if ours: typed({1: "/ttt", 2: "/four", 3: "/reversi"}[kind] + "\n"); same = lines()[-1] == f"G {kind} {serial}"
    else: say(f"G {kind} {serial}"); settle()
    same &= board() == g.b
    while not g.over and same:
        mv = rnd.choice(g.moves())
        if g.turn == me:
            typed(g.typed(mv) + "\n"); same = lines()[-1] == f"M {serial} {mv}"
        else: say(f"M {serial} {mv}"); settle()
        g.play(mv); played += 1
        same &= board() == g.b and m.q("__DU_OVER") == g.over and (g.over > 0 or m.q("__DU_TURN") == g.turn)
    if not same: print(f"        kind {kind}, ours {ours}: {mv} {lines()[-1]} {board() == g.b}")
    if g.over in (1, 2): wins[g.over != me] += 1
    return same and [m.q("__DU_W1"), m.q("__DU_W2")] == wins


ok(all([match(1, i % 2 == 0) for i in range(6)]), "tic-tac-toe, six games")
ok(all([match(2, i % 2 == 0) for i in range(3)]), "four in a row, three games")
ok(all([match(3, i % 2 == 0) for i in range(2)]), "reversi, two games, turns that are passed too")
print(f"        {played} moves, {wins[0]} : {wins[1]}")

typed("/ttt\n"); serial += 1; was = board()
say(f"M {serial} 4"); settle(); ok(board() == was, "a move when it isn't their turn changes nothing")
typed("5\n"); was = board()
for t in (f"M {serial} 4", f"M {serial} 9", f"M {serial} 9999", f"M {serial - 1} 0", "M", "M x y", "Z", "G 7 99", ""): say(t); settle()
ok(board() == was and m.q("__DU_KIND") == 1 and m.q("__DU_BYE") == 0, "a taken square, one that isn't there, an old game, nonsense: nothing either")
n = len(lines()); typed("6\n"); ok(len(lines()) == n and "it is not your turn" in chat(), "nor may we, out of turn")
say(f"M {serial} 0"); settle(); typed("5\n"); ok(board()[9] == 1 and "you can't move there" in chat() and len(lines()) == n, "or on a square that is taken")
typed("nice move\n"); ok(lines()[-1] == "C nice move", "one can talk during a game")
typed("/four\n"); serial += 1; say(f"G 1 {serial}"); settle()
ok(m.q("__DU_KIND") == 2 and m.q("__DU_MINE") == 1, "both begin a game at once: the one that waited has the say")
say("Q "); ok(m.run(lambda: m.halted) and b"has gone" in m.out(), "they leave: it says so, and ends")
ok(m.left() == 0 and m.web.bad == 0, f"the data stack is as it was, and every checksum right ({m.left()}, {m.web.bad})")

print("the one that joins")
m = Machine('HOST K 7000 __DUO C', data=':HOST .string "10.0.3.2"\n'); m.web.listens = (7000,)
ok(m.run(lambda: 7000 in m.web.con and m.web.con[7000]["got"].endswith(b"\n")), "it calls the port it was told")
c = m.web.con[7000]; say("H1 Adenine"); settle(); ok(lines() == ["H1 Thymine"] and m.q("__DU_HI") == 1, "and says hello")
typed("/ttt\n"); say("G 2 1"); settle(); ok(m.q("__DU_KIND") == 2 and m.q("__DU_MINE") == 2, "both begin at once: here the other one has the say")
typed("/quit\n"); ok(m.run(lambda: m.halted) and lines()[-1].strip() == "Q" and c["state"] == "done", "/quit says goodbye")

m = Machine('HOST K 0 __DUO C', data=':HOST .string ""\n'); m.run(lambda: m.q("__TQ_ST") == 7)
c = m.web.ask(b"GET / HTTP/1.1\r\n\r\n", 6464); ok(m.run(lambda: m.halted) and b"not a duo" in m.out(), "a web browser that calls is shown the door")
m = Machine('HOST K 0 __DUO C', data=':HOST .string ""\n'); m.run(lambda: m.q("__TQ_ST") == 7); m.keys = b"\x1b"
ok(m.run(lambda: m.halted) and b"nobody came" in m.out(), "Esc while it waits")
print("failures:", bad)
sys.exit(1 if bad else 0)
