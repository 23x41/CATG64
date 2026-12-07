#!/usr/bin/env python3
"""Tests the games in examples/apps/games: boots examples/kernel.aa in the
emulator with a disk holding them, plays each one, and checks what came back
against an answer worked out here in Python.

    python3 tests/gametest.py

The point of every check is that the game is judged by something other than
itself: nim's replies against the nim-sum, tic-tac-toe's against a negamax
written here, bulls and cows' scoring against the secret it reveals when you
stop, the three biology games against the standard genetic code and the
machine's own codon table, reversi's rules and its reply against a reversi
written here, and the maze against a flood fill of what it drew -- a maze is
only a maze if every square can be reached and there is just one way to each.

snake, the first of these games, is tested in tests/apptest.py with calc and
date; the harness both files use is tests/emu.py.
"""
import os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emu as E  # noqa: E402
import CATG64 as C  # noqa: E402

DISK = E.disk_of("examples/apps/games")
ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


# Booting the OS costs far more emulator steps than playing a game does, so
# every game that is played by typing at it goes in one script, in one boot,
# and the transcript is cut up afterwards.  The two that are played on the
# clock need their keys paced, and share a second boot.
TYPED = [
    ("games/nim", "1 3\n2 1\n3 2\n1 1\nq\n"),
    ("games/tictactoe", "5\n1\n9\n7\nq\n"),
    ("games/tictactoe", "1\n2\n3\n4\nq\n"),
    ("games/tictactoe", "2\n4\n6\n8\nq\n"),
    ("games/bulls", "1234\n5678\n1357\n2468\n1928\n3412\nq\n"),
    ("games/dice", "r\nr\nr\nh\nr\nh\nr\nr\nr\nr\nh\nq\n"),
    ("games/hangman", "e\nt\na\no\ni\nn\ns\nh\nr\nd\nl\nu\nc\nm\nquit\n"),
    ("games/codon", "FETCH\nAAA\nq\n"),
    ("games/protein", "MK\nq\n"),
    ("games/mutate", "?\nGTG\nTTT\nq\n"),
    # c5 captures nothing and is turned down; the rest are tried in turn, and
    # whichever is legal in the position by then is the move that gets played
    ("games/reversi", "d3\nc5\nc4\nb3\nf5\ne6\nq\n"),
]
t0 = time.time()
_, ALL = E.boot(DISK, [(0, "".join(c + "\n" + k for c, k in TYPED).encode())])
BLOCKS = {}
for chunk in ALL.split("catg> ")[1:]:
    cmd, _, rest = chunk.partition("\n")
    BLOCKS.setdefault(cmd.strip(), []).append(rest)
print(f"  ({len(TYPED)} games typed at in one boot, {time.time() - t0:.0f}s)")


def played(cmd, nth=0):
    """what one of those games printed"""
    return BLOCKS.get(cmd, [""])[nth]


# the standard genetic code, in this machine's own base order, T C A G
CODE = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
NAME3 = dict(zip("ARNDCQEGHILKMFPSTWYV*",
                 "Ala Arg Asn Asp Cys Gln Glu Gly His Ile Leu Lys Met Phe "
                 "Pro Ser Thr Trp Tyr Val end".split()))


def acid(codon):
    return CODE["TCAG".index(codon[0]) * 16 + "TCAG".index(codon[1]) * 4 + "TCAG".index(codon[2])]


# ---------------------------------------------------------------------
print("games/nim")
# Three heaps; the machine should leave a nim-sum of zero whenever it can,
# which is whenever the position it is handed has one that is not zero.
text = played("games/nim")
heaps, plays = [], []
for line in text.split("\n"):
    m = re.match(r" ([123])  (\|*)\s*$", line)
    if m:
        heaps.append(len(m.group(2)))
    m = re.match(r"(you|I) takes? ?(\d+) from heap ([123])", line.replace("you take", "you takes"))
    if m:
        plays.append((m.group(1), int(m.group(3)) - 1, int(m.group(2))))
check(heaps[:3] == [5, 7, 9], f"it starts 5 7 9 (drew {heaps[:3]})")
mine = [p for p in plays if p[0] == "I"]
check(len(mine) == 4, f"it answered all four moves ({len(mine)})")
# replay the game here, so each reply is judged on the board it was handed
pile, good, judged = [5, 7, 9], 0, 0
for who, which, many in plays:
    if who == "I":
        judged += 1
        before = tuple(pile)
        pile[which] -= many
        # a nim-sum that is not zero can always be made zero, and must be
        good += (pile[0] ^ pile[1] ^ pile[2]) == 0 if (before[0] ^ before[1] ^ before[2]) else 1
    else:
        pile[which] -= many
    if min(pile) < 0:
        good = -99
check(judged and good == judged, f"every reply left a nim-sum of zero ({good} of {judged})")
check("you stopped" in text, "q stops it")

# ---------------------------------------------------------------------
print("games/tictactoe")
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def winner(b):
    for a, c, d in LINES:
        if b[a] and b[a] == b[c] == b[d]:
            return b[a]
    return 0


def best(b, me):
    """(score, the moves that reach it) for the side to play"""
    w = winner(b)
    if w:
        return (-1 if w != me else 1), []
    if all(b):
        return 0, []
    out = {}
    for i in range(9):
        if not b[i]:
            b[i] = me
            out[i] = -best(b, 3 - me)[0]
            b[i] = 0
    top = max(out.values())
    return top, [i for i, v in out.items() if v == top]


for nth, (typed, name) in enumerate([("5 1 9 7", "centre first"), ("1 2 3 4", "a corner first"),
                                     ("2 4 6 8", "an edge first")]):
    text = played("games/tictactoe", nth)
    board = [0] * 9
    turn = 1
    perfect, total = 0, 0
    for m in re.finditer(r"^(?:you take|I take) (\d)$|^you play (\d)$|^I take (\d)$", text, re.M):
        pass
    want_x = [int(c) - 1 for c in typed.split()]
    replies = [int(x) - 1 for x in re.findall(r"I take (\d)", text)]
    for i, mine in enumerate(replies):
        while want_x and board[want_x[0]]:                      # a square already taken: it asked again
            want_x.pop(0)
        if want_x:
            board[want_x.pop(0)] = 1
        if winner(board) or all(board):
            break
        total += 1
        score, bestmoves = best(board[:], 2)
        perfect += mine in bestmoves
        board[mine] = 2
    check(total and perfect == total, f"{name}: every reply was an optimal move ({perfect} of {total})")
    check("you win" not in text, f"{name}: it did not lose")

# ---------------------------------------------------------------------
print("games/bulls")
GUESSES = ["1234", "5678", "1357", "2468", "1928", "3412"]
text = played("games/bulls")
m = re.search(r"it was (\d{4})", text)
check(bool(m), "stopping reveals the secret")
secret = m.group(1) if m else "0000"
check(len(set(secret)) == 4 and "0" not in secret, f"the secret is four different digits 1-9 ({secret})")
said = [(int(a), int(c)) for a, c in re.findall(r"(\d+) bulls?, (\d+) cows?", text)]
check(len(said) == len(GUESSES), f"it scored every guess ({len(said)})")
right = 0
for guess, (b, c) in zip(GUESSES, said):
    bulls = sum(g == s for g, s in zip(guess, secret))
    cows = sum(g in secret for g in guess) - bulls
    right += (b, c) == (bulls, cows)
check(right == len(said), f"every score was right for that secret ({right} of {len(said)})")

# ---------------------------------------------------------------------
print("games/dice")
text = played("games/dice")
rolls = [int(d) for d in re.findall(r"-> (\d)", text)]
check(all(1 <= d <= 6 for d in rolls) and len(rolls) > 5, f"the dice are dice ({rolls})")
check(any("- a 1: the turn is gone" in ln for ln in text.split("\n")) or 1 not in rolls,
      "a 1 you roll loses the turn")
mine = [[int(d) for d in ln.split()] for ln in re.findall(r"my turn:\s+([\d ]+)", text)]
held = [int(h) for h in re.findall(r"my turn:[\d ]+\(held (\d+)\)", text)]
check(all(1 in r or sum(r) >= 20 for r in mine), f"it rolls on until 20 or a 1 ({mine})")
check(all(h >= 20 for h in held), f"what it held was always 20 or more ({held})")
check(all(sum(r) == h for r, h in zip([r for r in mine if 1 not in r], held)),
      "what it held is what it rolled")
you = [int(y) for y in re.findall(r"you\s+(\d+)   me", text)]
check(you == sorted(you), f"your score only goes up ({you})")
check("you stopped at" in text, "q stops it")

# ---------------------------------------------------------------------
print("games/hangman")
ALPHABET = "etaoinshrdlucm"
text = played("games/hangman")
m = re.search(r"the word was (\w+)", text)
check(bool(m), "the word comes out at the end")
word = m.group(1) if m else ""
shown = [ln for ln in text.split("\n") if re.fullmatch(r"[a-z_]( [a-z_])*\s*", ln or " ")]
check(bool(shown) and len(shown[-1].split()) == len(word), f"the blanks are the word's length ({word})")
# it stops at six misses, so only the letters up to that point were taken
taken, misses = [], []
for c in ALPHABET:
    if len(misses) >= 6 or all(w in taken for w in set(word)):
        break
    taken.append(c)
    if c not in word:
        misses.append(c)
want = "".join((c if c in taken else "_") for c in word)
check(shown and "".join(shown[-1].split()) == want,
      f"it revealed just the letters guessed, to the sixth miss ({want})")
said = re.findall(r"wrong: ([a-z ]*)\s+\(", text)
check(said and said[-1].split() == misses, f"the misses are the ones that missed ({said[-1].strip() if said else None})")
check(("out of guesses" in text) == (len(misses) >= 6), "six misses, and the drawing is finished")

# ---------------------------------------------------------------------
print("games/codon")
text = played("games/codon")
answers = re.findall(r"([ACGT]{3}) is ([A-Z0-9_]+)", text)
check(len(answers) >= 2, f"it asked and answered ({len(answers)})")
wrong = [(c, op) for c, op in answers if C.CODON_TO_OP.get(c) != op]
check(not wrong, f"every answer is this machine's own table ({wrong or 'all right'})")
check("you had" in text, "it says the score at the end")

# ---------------------------------------------------------------------
print("games/protein")
text = played("games/protein")
rounds = re.findall(r"round \d+  ([ACGT ]+)\n\s*protein\? ", text)
said = re.findall(r"it says (\S+)  \(([^)]*)\)", text)
check(bool(rounds) and bool(said), f"it set rounds and gave the answers ({len(rounds)}, {len(said)})")
bad = []
for dna, (letters, names) in zip(rounds, said):
    codons = dna.split()
    if letters != "".join(acid(c) for c in codons):
        bad.append((dna, letters))
    if names.split() != [NAME3[acid(c)] for c in codons]:
        bad.append((dna, names))
check(not bad, f"every answer is the genetic code ({bad or 'all right'})")
check(all(len(d.split()) >= 3 for d in rounds), f"the rounds are 3 codons or more ({[len(d.split()) for d in rounds]})")

# ---------------------------------------------------------------------
print("games/mutate")
text = played("games/mutate")
asked = re.findall(r"round \d+  ([ACGT]{3}) makes \w+ \((.)\)\.  One base to make (\w+) \((.)\)", text)
check(len(asked) >= 2, f"it set rounds ({len(asked)})")
bad = []
for frm, have, name, want in asked:
    if acid(frm) != have:
        bad.append(("from", frm, have))
    if NAME3.get(want) != name:
        bad.append(("name", want, name))
    near = [c for c in C.CODON_TO_OP if sum(a != b for a, b in zip(c, frm)) == 1]
    if not any(acid(c) == want for c in near):
        bad.append(("unreachable", frm, want))
check(not bad, f"every round is one base from an answer ({bad or 'all right'})")
given = re.findall(r"the answer was ([ACGT]{3})", text)
for (frm, _, _, want), ans in zip([a for a in asked[1:]], given):
    if sum(a != b for a, b in zip(ans, frm)) != 1 or acid(ans) != want:
        bad.append(("answer", frm, ans, want))
check(not bad, f"the answers it gives are one base away and right ({bad or 'all right'})")
hint = re.findall(r"^    ([ACGT]{3}) -> ", text, re.M)
check(len(hint) == 9 and all(sum(a != b for a, b in zip(h, asked[0][0])) == 1 for h in hint),
      f"? lists the nine codons one base away ({hint})")
check("GAG" == asked[0][0] and "that one is sickle-cell disease" in text,
      "round one is the sickle-cell mutation, and says so")

# ---------------------------------------------------------------------
print("games/maze")
STEP = 100_000
# w first: the top left cell has the border above it, so that key cannot move.
t0 = time.time()
CLOCKED, clocked_text = E.boot(DISK, [
    (0, b"games/maze\n"), (2 * STEP, b"w"), (STEP, b"d"), (STEP, b"s"),
    (STEP, b"d"), (STEP, b"s"), (STEP, b"q"),
    (STEP, b"games/mandel\n"), (30 * STEP, b"+"), (40 * STEP, b"q"), (STEP, b"halt\n"),
], 200_000_000)
cut = CLOCKED.index("games/mandel")
MAZE_RAW, MANDEL_RAW = CLOCKED[:cut], CLOCKED[cut:]
print(f"  (maze and mandel, on the clock, in one boot, {time.time() - t0:.0f}s)")
text = E.typed(clocked_text, "games/maze")
grid = E.screen(MAZE_RAW)
# Square (x, y) of the maze is drawn two columns wide at column 2x+2, row y+3,
# and a wall is colour 238, which screen() renders as a 2.  Nothing else drawn
# there is a wall, so != "2" is open, the player and the way out included.
maze = [r for i, r in enumerate(grid) if "2" in r and i >= 3]
wide = max((len(r) - 2) // 2 for r in maze)
cells = {}
for y, row in enumerate(maze):
    for x in range(wide):
        c = 2 * x + 2
        cells[(x, y)] = c < len(row) and row[c] != "2"
opens = [p for p, free in cells.items() if free]
check(len(cells) > 400, f"it drew a maze ({len(cells)} squares, {len(opens)} of them open)")
seen, stack = set(), opens[:1]
while stack:
    x, y = stack.pop()
    if (x, y) in seen:
        continue
    seen.add((x, y))
    for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if cells.get(n) and n not in seen:
            stack.append(n)
ways = sum(1 for (x, y) in opens if cells.get((x + 1, y))) + \
       sum(1 for (x, y) in opens if cells.get((x, y + 1)))
check(len(seen) == len(opens), f"every open square can be reached ({len(seen)} of {len(opens)})")
check(ways == len(opens) - 1, f"and only one way to each: no loops ({ways} ways between {len(opens)} squares)")
check(len(opens) > 100 and len(opens) < len(cells), f"it is a maze, not a room ({len(opens)} open of {len(cells)})")
m = re.search(r"maze: (\d+) steps in (\d+)s", text)
steps = int(m.group(1)) if m else -1
check(0 <= steps <= 4, f"it counted the keys that moved, and no more ({steps})")
check(steps >= 2, f"the maze is walkable: some of those keys moved ({steps})")
heads = re.findall(r"maze\x1b\[0m   (\d+) steps", MAZE_RAW)
check(heads and heads[0] == "0", f"the first key, into the border, moved nothing ({heads[:3]})")
check("unsolved" in text, "it says you left it unsolved")

# ---------------------------------------------------------------------
print("games/mandel")
text = E.typed(clocked_text, "games/mandel")
grid = E.screen(MANDEL_RAW)
head = [r for r in grid if "mandel" in r]
check(bool(head) and "centre -0.5000 0.0000" in head[0], f"it starts at -0.5 ({head[0][:48] if head else None})")
check(bool(head) and "iterations 60" in head[0], "and at 60 iterations")
body = [r for r in grid if r and "mandel" not in r and len(r) > 40]
check(len(body) > 10, f"it drew a picture ({len(body)} rows)")
mid = len(body) // 2
check(body[mid - 2] == body[mid + 2] and body[mid - 4] == body[mid + 4],
      "the picture is symmetric about the real axis, as the set is")
# the last frame is 2.0 across from -1.5, and the real axis is in the set up to
# 0.25, which is better than three quarters of the way across the row
check(body[mid][1:60] == "0" * 59, f"the real axis is inside the set, as far as 0.25 ({body[mid][:64]})")
check("across 2.0000" in text, f"+ zoomed in, to two thirds of three ({text.strip()[-40:]})")

# ---------------------------------------------------------------------
print("games/reversi")


def flips(board, x, y, me):
    """the squares a move at (x,y) would turn over, by the rules"""
    if board[y * 8 + x]:
        return []
    out = []
    for dx, dy in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)):
        run, cx, cy = [], x + dx, y + dy
        while 0 <= cx < 8 and 0 <= cy < 8 and board[cy * 8 + cx] == 3 - me:
            run.append(cy * 8 + cx)
            cx, cy = cx + dx, cy + dy
        if run and 0 <= cx < 8 and 0 <= cy < 8 and board[cy * 8 + cx] == me:
            out += run
    return out


start = [0] * 64
start[27] = start[36] = 2
start[28] = start[35] = 1
text = played("games/reversi")
boards = []
for block in re.findall(r"    a  b  c  d  e  f  g  h\n((?: \d(?:  ?.){8,}\n){8})", text):
    b = [0] * 64
    for line in block.split("\n")[:8]:
        y = int(line[1]) - 1
        for x in range(8):
            ch = line[3 + x * 3:6 + x * 3]
            b[y * 8 + x] = 1 if "X" in ch else 2 if "O" in ch else 0
    boards.append(b)
check(len(boards) >= 3, f"it drew the board each turn ({len(boards)})")
check(boards and boards[0] == start, "it sets up d4 e5 light, e4 d5 dark, as the game does")
dots = re.findall(r"\(. is a square you can play\)", text)
first = [i for i in range(64) if flips(start, i % 8, i // 8, 1)]
check(sorted(first) == [19, 26, 37, 44], f"the four opening moves are the real ones ({first})")
after = start[:]
for i in flips(after, 3, 2, 1) + [19]:
    after[i] = 1
check(len(boards) > 1 and boards[1] == after, "playing d3 puts the disc down and turns d4 over")
# replay the game here from the moves both sides announced: every one of them
# has to be legal in the position it was actually played in
played_moves = re.findall(r"(you|I) play ([a-h])([1-8])", text)
board, bad = start[:], []
for who, col, row in played_moves:
    me = 1 if who == "you" else 2
    x, y = ord(col) - 97, int(row) - 1
    turned = flips(board, x, y, me)
    if not turned:
        bad.append(who + " " + col + row)
    for i in turned + [y * 8 + x]:
        board[i] = me
check(len(played_moves) >= 5 and not bad,
      f"every move either side played was legal ({len(played_moves)} moves, bad: {bad or 'none'})")
counts = [(int(a), int(b)) for a, b in re.findall(r"you (\d+)   me (\d+)", text)]
off = [(c, (b.count(1), b.count(2))) for c, b in zip(counts, boards) if c != (b.count(1), b.count(2))]
check(counts and not off, f"the discs it counts are the discs on the board ({off or 'all right'})")
check("that square captures nothing" in text, "it turns down a move that captures nothing")


print("ok" if ok else "FAILED")
sys.exit(0 if ok else 1)
