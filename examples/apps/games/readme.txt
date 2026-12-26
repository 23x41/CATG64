Games on the CATG64 disk
========================
Type a name to play, or cd games first.  q stops any of them
(hangman wants the whole word "quit": a single letter is a guess).

Board games, and something to play against
  tictactoe          3x3.  It searches the whole game, so it cannot be
                     beaten; the best you can get is a draw.
  reversi            the 1883 game of flipping discs, 8x8.  It looks
                     three moves ahead and knows a corner is worth
                     having.  A good player beats it.
  nim                three heaps, take any number from one.  It plays
                     the nim-sum, so it never misses a win.

This machine's own biology
  codon              ten questions on the 64 codons the opcodes are
  protein            read DNA back as protein, one letter a codon
  mutate             change one base to land on the amino acid named;
                     round one is the sickle-cell mutation

On the clock, on the screen
  snake              arrows or WASD, p pauses, q leaves
  maze               a fresh maze every time; find the way out
  mandel             the Mandelbrot set in fixed point: arrows pan,
                     +/- zoom, m/l change the iteration limit

In three dimensions (needs a graphics screen, better with sound)
  helix              you are an immune cell inside an infected cell.
                     W S or up/down walk, A D step sideways, left/right
                     turn, space shoots, E opens a door, M map, P pause.
                     A C G and T open the purple door to the nucleus.
                     Three levels; "helix 2" starts on the second
  helix FILE         three levels made of a gene: its length sets the
                     size, G+C the walls, stop codons the doors
  helix easy|normal|hard   how hard it is (or press 1, 2 or 3 on the
                     title screen).  It sets the health and antibodies
                     you begin with, how fast and how hard a virus is,
                     how many hits it takes, and what the game counts
                     for: easy once, normal twice, hard four times.
                     S on the pause screen puts the game on the disk
                     and stops; R on the title screen takes it up
                     again.  The best scores are kept too: see the
                     scores program, or read /helix.hi yourself

Words and numbers
  hangman            a word out of this machine and its biology
  bulls              bulls and cows: four different digits, ten guesses
  dice               push your luck to 100; a 1 loses the turn

What they share
---------------
  games.inc          the screen, a line of input, numbers and words
                     read out of it, and the small formatting bits
  hiscore.inc        the best scores as a text file on the disk, and
                     one game put by to finish later.  A game says its
                     name and gets /NAME.hi and /NAME.sav.  The same
                     file lies in examples/apps, because a program's
                     includes are copied to the disk from its own
                     folder (tests/scoretest.py keeps the two equal)
  bio.inc            the standard genetic code: codon -> amino acid,
                     its letter and its three-letter name
  ops.inc            this machine's 64 codons and their opcode names

An .inc file is included at the top, behind a jump, because the OS's
own assembler needs a .const defined before it is used:

    MAIN B
  .include "games.inc"
  :MAIN

What a game needs from the kernel, and where it comes from (API_TABLE,
the table of kernel routines lib/disk.aa publishes for programs):

  EVENT            one key or mouse event, or -1 if none is waiting.
                   GETC and POLLC are no good for a game: they read
                   __KBHOOK, which the terminal fills with characters
                   only, so an arrow key never arrives.  EVENT is the
                   terminal's own queue - arrows are 1001 up, 1002
                   down, 1003 right, 1004 left, and the mouse is 2000
                   and up, with the column and row packed above the
                   code.
  COLS ROWS        the screen in characters, so a board can fit it
  __TICKS __HZ     the timer counter the kernel keeps, 100 a second:
                   the clock a game moves on.  WAIT (hlt) between
                   steps hands the CPU back until the next tick.
  RAND             the hardware counter, for the dice and the mazes
  KEYDOWN          (scancode -- flag) is a key held down right now?  EVENT
                   only says that it was pressed.  helix walks for as long
                   as W is down.  0 KEYDOWN asks whether this window is in
                   front; helix waits while it is not.  Over a serial line
                   no key is ever down: there helix takes a short step

The screen is an xterm (lib/term.aa): the alternate screen (\e[?1049h)
keeps the shell's text safe while you play, \e[?25l hides the cursor,
and \e[48;5;Nm picks one of 256 background colours.  Put all three
back when you leave.

There is no floating point here - 64 opcodes and not one of them
touches an FPU - so mandel scales every number by 2^24 and shifts a
product back down with SAR.  That is the whole of its arithmetic.

tests/scoretest.py gives hiscore.inc hundreds of scores and checks
the table against the same rules in Python, reads a table written by
hand, and puts a game of helix by on the disk and takes it up again.

tests/helixtest.py checks helix's walls against a raycaster in Python
and has a bot play its levels to the end.  genemap.inc makes a level
of a gene; the test makes the same one in Python and compares.

tests/gametest.py plays the others in the emulator and checks what
they do against an answer worked out in Python: the nim-sum, a
negamax, the genetic code, the rules of reversi, and a flood fill of
the maze to prove it is a maze.
