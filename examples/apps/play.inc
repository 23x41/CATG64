# play.inc -- what every game needs: held keys, a clock, dice
#   MAIN B  .include "ui.inc"  .include "play.inc"  :MAIN
#
#   PL_KEY   (-- key | -1)   as UI_KEY.  At -1 it has also looked which keys are down
#   PL_WAY   (way -- flag)   is it down?  Ways: 0 left 1 right 2 up 3 down 4 W 5 A 6 S 7 D
#                            8 space.  Ask once a tick: over a serial line, which does not
#                            tell when a key is let go, a key counts for PL_TAP ticks
#   PL_CLEAR (--)            no key is down
#   PL_TICKS (most -- n)     wait for the next tick of the 100 Hz clock; how many have gone
#                            by since the last call, at most that many
#   PL_FRONT (-- flag)       has this program the keyboard, or another window?
#   PL_RND   (n -- 0..n-1)   dice; PL_SEED is their state: the same seed, the same dice
#   PL_NEAR  (a b -- a-b)    angles, 1024 to a turn: how far, the short way, -512 to 511

:PL_KEY
  UI_KEY C
  D K -1 E PK_HELD *
  K 0
:PK_L                               # ( key way )  is it one of them?
  D K 9 L N PK_N *
  U U K 2 < PL_KEYS A FETCH32 E PK_IT *
  K 1 A PK_L B
:PK_IT                              # not if the keyboard says itself how long it is down
  D PL_SCAN A FETCH8 KEYDOWN PK_N *
  D K 3 < PL_HOLD A PL_TAP F Z T
:PK_N
  ! R
:PK_HELD
  K 0
:PK_H
  D K 9 L N PK_N *
  D PL_SCAN A FETCH8 KEYDOWN N N U K 3 < PL_HELD A T
  K 1 A PK_H B

:PL_WAY
  K 3 < D PL_HOLD A F D N PW_HELD *
  K 1 S Z PL_HOLD A T K 1 R
:PW_HELD
  ! PL_HELD A F R
:PL_CLEAR
  PL_HOLD K 144 K 0 FILL R

:PL_TICKS
  __TICKS F D PL_LAST F S Z PL_LAST T   # ( most n )
  D PT_E *
  ! WAIT PL_TICKS B
:PT_E
  MIN R
:PL_FRONT
  K 0 KEYDOWN R

:PL_RND
  PL_SEED F K 6364136223846793005 M K 1442695040888963407 A D PL_SEED T K 33 > Z % R
:PL_NEAR
  S K 512 A K 1023 P K 512 S R

.align 8
:PL_KEYS .dword 1004 1003 1001 1002 87 65 83 68 32
:PL_SCAN .byte 0xCB 0xCD 0xC8 0xD0 0x11 0x1E 0x1F 0x20 0x39
.align 8
:PL_TAP  .quad 15
:PL_HOLD .zero 72
:PL_HELD .zero 72
:PL_LAST .quad 0
:PL_SEED .quad 1
