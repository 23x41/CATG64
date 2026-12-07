# games.inc -- what the games in this folder share: the screen, a line of
# input, and the small bits of formatting every one of them wanted.
# A game jumps over it at its start:   MAIN B  .include "games.inc"  :MAIN
# (first, because the OS's own assembler needs a .const defined before it is
# used, and this file defines some).
#
#   G_CLS     (--)              clear the screen, cursor home
#   G_ATXY    (col row --)      move the cursor, 1-based, as the terminal counts
#   G_BAR     (byte n --)       n copies of one character
#   G_PADN    (n width --)      a number, right-aligned in width columns (n >= 0)
#   G_DIGITS  (n -- count)      how many digits it takes to print (n >= 0)
#   G_ASK     (prompt --)       print it, read a line into G_BUF, ready to scan
#   G_NEXTN   (-- n | -1)       the next number on that line, in order
#   G_WORD    (-- addr | 0)     the next word on that line, nul-terminated
#   G_YES     (prompt -- flag)  wait for y or n
#   G_PAUSE   (--)              "press a key", and wait for one
#   G_PICK    (n -- 0..n-1)     RAND, but never the same twice in a row
#   G_QUIT    (-- flag)         does the line just read start with a q?
#   G_ONEQ    (addr -- flag)    is that word just "q"?
#   G_DRAIN   (--)              throw away every event waiting
#   G_WAITKEY (--)              ignore what was typed, then wait for a key
#
# G_DRAIN and G_WAITKEY are for the games that draw on the screen and read
# EVENT; the turn-based ones use G_ASK and GETC and never need them.
#
# Everything here is named G_... so a game can call its own routines whatever
# it likes; single letters are all taken by the opcodes and macros anyway.
.const G_MAX 96                    # the longest line G_ASK will read

:G_CLS
  "\e[2J\e[H" R

:G_ATXY                            # (col row --)
  G_ROW T G_COL T
  K 27 PUTC "[" G_ROW F PUTN ";" G_COL F PUTN "H" R

:G_BAR                             # (byte n --)
  D K 1 LT GB_END *
  K 1 S
  U PUTC
  G_BAR B
:GB_END
  ! ! R

:G_DIGITS                          # (n -- count)
  D K 10 LT GD_ONE *
  K 10 V G_DIGITS C K 1 A R
:GD_ONE
  ! K 1 R

:G_PADN                            # (n width --)
  U G_DIGITS C S
  K 32 Z G_BAR C
  PUTN R

# ---------------------------------------------------------------------
# a line of input, and reading numbers and words out of it
# ---------------------------------------------------------------------
:G_ASK                             # (prompt --)
  PUTS
  G_BUF G_MAX READLINE !
  G_BUF G_CP T R

:G_QUIT                            # (-- flag)  q, Q or quit: the player is done
  G_SKIPSP C
  G_CP F FETCH8 K 32 O K 113 E R

:G_ONEQ                            # (addr -- flag)  a lone q, for the quizzes,
  D FETCH8 K 32 O K 113 E          # where a longer answer may well start with
  Z STRLEN K 1 E P R               # one (Gln is Q)

:G_SKIPSP                          # (--)  past the spaces and tabs
  G_CP F FETCH8 D K 32 E GS_ON *
  K 9 E N GS_R *
:GS_ON
  ! G_CP F K 1 A G_CP T G_SKIPSP B
:GS_R
  ! R

:G_NEXTN                           # (-- n | -1)
  G_SKIPSP C
  G_CP F FETCH8 K 45 E GN_NEG *
  K 0 GN_D B
:GN_NEG
  G_CP F K 1 A G_CP T
  K 1
:GN_D                              # ( negative )
  G_CP F FETCH8 K 48 S K 10 ULT N GN_NONE *
  K 0                             # ( negative acc )
:GN_L
  G_CP F FETCH8 K 48 S
  D K 10 ULT N GN_END *
  Z K 10 M A
  G_CP F K 1 A G_CP T GN_L B
:GN_END
  !                               # ( negative acc )
  Z GN_SIGN *
  R
:GN_SIGN
  ~ R
:GN_NONE
  ! K -1 R

:G_WORD                            # (-- addr | 0)
  G_SKIPSP C
  G_CP F FETCH8 N GW_NONE *
  G_CP F                          # ( start )
:GW_L
  G_CP F FETCH8 D N GW_CUT *
  D K 32 E GW_CUT2 *
  K 9 E GW_CUT3 *
  G_CP F K 1 A G_CP T GW_L B
:GW_CUT2
  !
:GW_CUT3
  K 0 G_CP F STORE8                # end the word where the space was
  G_CP F K 1 A G_CP T R
:GW_CUT
  ! R
:GW_NONE
  K 0 R

# ---------------------------------------------------------------------
# asking, waiting, and dice that do not repeat themselves
# ---------------------------------------------------------------------
:G_YES                             # (prompt -- flag)
  PUTS
:GY_L
  GETC K 32 O
  D K 121 E GY_Y *
  D K 110 E GY_N *
  ! GY_L B
:GY_Y
  ! "y\n" K 1 R
:GY_N
  ! "n\n" K 0 R

:G_PAUSE
  "\n[press a key]" GETC ! CR R

:G_PICK                            # (n -- 0..n-1)  not the number before it
  D K 2 LT GP_ANY *
:GP_L
  D RAND                          # ( n r )
  D G_LAST F E GP_L2 *
  D G_LAST T                      # keep it, drop n
  Z ! R
:GP_L2
  ! GP_L B
:GP_ANY
  RAND R

:G_DRAIN                           # (--)
  EVENT K -1 NE G_DRAIN *
  R

:G_WAITKEY                         # (--)  a key, but not one already typed
  __TICKS F K 30 A G_WKT T
:GW_P
  G_DRAIN C
  __TICKS F G_WKT F GE GW_W *
  WAIT GW_P B
:GW_W
  EVENT K -1 NE GW_R *
  WAIT GW_W B
:GW_R
  R

.align 8
:G_WKT  .quad 0
:G_COL  .quad 0
:G_ROW  .quad 0
:G_CP   .quad 0
:G_LAST .quad -1
:G_BUF  .zero 104
