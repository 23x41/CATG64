# spr.inc -- the small sprite library the arcade games are built on: a playing
# field measured in field pixels, little pictures drawn into it, boxes, lines,
# and the few sums a game of this kind needs.  A program jumps over it at its
# start:   MAIN B  .include "ui.inc"  .include "spr.inc"  :MAIN
#
# The field is the game's own graph paper: a game says how big it is once and
# then works in field pixels, whatever size the screen or the window is.  One
# field pixel becomes SP_SC screen dots, so the picture is the same game on a
# 640 x 480 screen and on a 1920 x 1080 one.  Places inside a game are usually
# kept finer than a field pixel: SP_FINE (256) of them make one, which is how a
# ball can move at a third of a pixel a tick without drifting.
#
#   SP_FIELD (w h --)      the field is w x h field pixels.  It works out SP_SC, how many
#                          screen dots one field pixel is, and SP_X0 SP_Y0, where its corner
#                          sits.  Call it again whenever UI_FIT is called
#   SP_CLS   (rgb --)      the whole field, filled
#   SP_BOX   (x y w h rgb --)    a box in field pixels, cut to the field
#   SP_LINE  (x y x2 y2 rgb --)  a line between two field pixels (nothing, if either end is
#                          outside the field)
#   SP_PUT   (sprite x y flip --)   a sprite, its top left corner at x y; flip 1 draws it
#                          mirrored.  A sprite is .byte w h and then w * h colours, a row
#                          after the other: 0 lets what is behind show through, 1 to 15 are
#                          SP_COLS.  SP_PW and SP_PH are its size, for a game that asks
#   SP_TINT  (variable)    0: a sprite in its own colours; anything else: every dot of it in
#                          that colour, which is how one shape serves four bases
#   SP_SETC  (rgb i --)    SP_COLS[i], the palette a sprite's bytes point into
#   SP_HIT   (x y w h x2 y2 w2 h2 -- flag)   do the two boxes meet?
#   SP_SIN   (a -- s)      1024 steps to a turn, and 1024 is one;  SP_COS (a -- s).  Angle 0
#                          points up the screen, and it grows clockwise
#   SP_WRAP  (v n -- v)    v brought back into 0 .. n-1, however far outside it is

.const SP_FINE 256                  # of these to a field pixel, for a game's own sums

:SP_FIELD                           # (w h --)
  SP_FH T SP_FW T
  UI_TS F K 18 M SP_TOP T
  UI_W F SP_FW F V
  UI_AH F SP_TOP F S SP_FH F V
  MIN K 1 MAX SP_SC T
  UI_W F SP_FW F SP_SC F M S K 2 V K 0 MAX SP_X0 T
  UI_AH F SP_TOP F S SP_FH F SP_SC F M S K 2 V K 0 MAX SP_TOP F A SP_Y0 T R

:SP_CLS                             # (rgb --)
  SP_BC T
  K 0 K 0 SP_FW F SP_FH F SP_BC F SP_BOX B

:SP_BOX                             # (x y w h rgb --)
  SP_BC T SP_BH T SP_BW T SP_BY T SP_BX T
  SP_BX F K 0 L SP_BO_X *
  SP_BO_X2 B
:SP_BO_X
  SP_BW F SP_BX F A SP_BW T  K 0 SP_BX T
:SP_BO_X2
  SP_BY F K 0 L SP_BO_Y *
  SP_BO_Y2 B
:SP_BO_Y
  SP_BH F SP_BY F A SP_BH T  K 0 SP_BY T
:SP_BO_Y2
  SP_BX F SP_FW F GE SP_BO_N *
  SP_BY F SP_FH F GE SP_BO_N *
  SP_BW F SP_FW F SP_BX F S MIN SP_BW T
  SP_BH F SP_FH F SP_BY F S MIN SP_BH T
  SP_BW F K 1 L SP_BO_N *
  SP_BH F K 1 L SP_BO_N *
  SP_BX F SP_SC F M SP_X0 F A
  SP_BY F SP_SC F M SP_Y0 F A
  SP_BW F SP_SC F M
  SP_BH F SP_SC F M
  SP_BC F FILLRECT R
:SP_BO_N
  R

:SP_LINE                            # (x y x2 y2 rgb --)
  SP_BC T SP_BH T SP_BW T SP_BY T SP_BX T
  SP_BX F SP_BY F SP_IN C N SP_BO_N *
  SP_BW F SP_BH F SP_IN C N SP_BO_N *
  SP_BX F SP_SC F M SP_X0 F A  SP_BY F SP_SC F M SP_Y0 F A
  SP_BW F SP_SC F M SP_X0 F A  SP_BH F SP_SC F M SP_Y0 F A
  SP_BC F DRAWLINE R

:SP_IN                              # (x y -- flag)  is that field pixel on the field?
  SP_IY T SP_IX T
  SP_IX F K 0 L SP_IN_N *
  SP_IX F SP_FW F GE SP_IN_N *
  SP_IY F K 0 L SP_IN_N *
  SP_IY F SP_FH F GE SP_IN_N *
  K 1 R
:SP_IN_N
  K 0 R

:SP_PUT                             # (sprite x y flip --)
  SP_FL T SP_PY T SP_PX T SP_SP T
  SP_SP F FETCH8 SP_PW T
  SP_SP F K 1 A FETCH8 SP_PH T
  K 0 SP_RY T
:SP_PU_R
  SP_RY F SP_PH F GE SP_PU_E *
  K 0 SP_RX T
:SP_PU_C
  SP_RX F SP_PW F GE SP_PU_RN *
  SP_SP F K 2 A  SP_RY F SP_PW F M A  SP_RX F A  FETCH8 SP_PV T
  SP_PV F N SP_PU_CN *
  SP_FL F N SP_PU_F *
  SP_PW F K 1 S SP_RX F S SP_PU_X B
:SP_PU_F
  SP_RX F
:SP_PU_X                            # ( dx )
  SP_PX F A  SP_PY F SP_RY F A  K 1 K 1  SP_PV F SP_COLOUR C  SP_BOX C
:SP_PU_CN
  SP_RX F K 1 A SP_RX T SP_PU_C B
:SP_PU_RN
  SP_RY F K 1 A SP_RY T SP_PU_R B
:SP_PU_E
  R

:SP_COLOUR                          # (v -- rgb)
  SP_TINT F D SP_CO_T *
  ! K 3 < SP_COLS A F R
:SP_CO_T
  Z ! R

:SP_SETC                            # (rgb i --)
  K 3 < SP_COLS A T R

:SP_HIT                             # (x y w h x2 y2 w2 h2 -- flag)
  SP_HH T SP_HW T SP_HY T SP_HX T SP_BH T SP_BW T SP_BY T SP_BX T
  SP_BX F SP_HX F SP_HW F A GE SP_HI_N *
  SP_HX F SP_BX F SP_BW F A GE SP_HI_N *
  SP_BY F SP_HY F SP_HH F A GE SP_HI_N *
  SP_HY F SP_BY F SP_BH F A GE SP_HI_N *
  K 1 R
:SP_HI_N
  K 0 R

:SP_SIN                             # (a -- s)
  K 1023 P
  D K 512 GE SP_SI_B *
  D K 256 G SP_SI_D *
  K 2 < SP_SINT A FETCH32 R
:SP_SI_D
  K 512 Z S K 2 < SP_SINT A FETCH32 R
:SP_SI_B
  K 512 S SP_SIN C ~ R

:SP_COS                             # (a -- s)
  K 256 A SP_SIN B

:SP_WRAP                            # (v n -- v)
  SP_WN T SP_WV T
  SP_WV F SP_WN F % D K 0 L SP_WR_N *
  R
:SP_WR_N
  SP_WN F A R

.align 8
# the sixteen colours a sprite's bytes point into; a game sets the ones it wants
:SP_COLS .quad 0 0xF0F6FF 0xA9B8D0 0x55607A 0x4FC3F7 0xFFD54F 0x66BB6A 0xEF5350
.quad 0x39FF14 0xFFE45E 0xFF2BD6 0x5A8AA8 0x2B3350 0xFF8A3D 0x8E7CFF 0x0E1024
.align 8
:SP_TINT .quad 0
:SP_FW   .quad 320
:SP_FH   .quad 192
:SP_SC   .quad 1
:SP_X0   .quad 0
:SP_Y0   .quad 0
:SP_TOP  .quad 0
:SP_BX   .quad 0
:SP_BY   .quad 0
:SP_BW   .quad 0
:SP_BH   .quad 0
:SP_BC   .quad 0
:SP_HX   .quad 0
:SP_HY   .quad 0
:SP_HW   .quad 0
:SP_HH   .quad 0
:SP_SP   .quad 0
:SP_PX   .quad 0
:SP_PY   .quad 0
:SP_PW   .quad 0
:SP_PH   .quad 0
:SP_PV   .quad 0
:SP_FL   .quad 0
:SP_RX   .quad 0
:SP_RY   .quad 0
:SP_IX   .quad 0
:SP_IY   .quad 0
:SP_WV   .quad 0
:SP_WN   .quad 0
.align 8
# a quarter turn of the sine, 1024 = one: SP_SINT[a] is sin(a), a from 0 to 256
:SP_SINT
.dword 0 6 13 19 25 31 38 44 50 57 63 69 75 82 88 94
.dword 100 107 113 119 125 132 138 144 150 156 163 169 175 181 187 194
.dword 200 206 212 218 224 230 237 243 249 255 261 267 273 279 285 291
.dword 297 303 309 315 321 327 333 339 345 351 357 363 369 374 380 386
.dword 392 398 403 409 415 421 426 432 438 443 449 455 460 466 472 477
.dword 483 488 494 499 505 510 516 521 526 532 537 543 548 553 558 564
.dword 569 574 579 584 590 595 600 605 610 615 620 625 630 635 640 645
.dword 650 654 659 664 669 674 678 683 688 692 697 702 706 711 715 720
.dword 724 729 733 737 742 746 750 755 759 763 767 771 775 779 784 788
.dword 792 796 799 803 807 811 815 819 822 826 830 834 837 841 844 848
.dword 851 855 858 862 865 868 872 875 878 882 885 888 891 894 897 900
.dword 903 906 909 912 915 917 920 923 926 928 931 934 936 939 941 944
.dword 946 948 951 953 955 958 960 962 964 966 968 970 972 974 976 978
.dword 980 982 983 985 987 989 990 992 993 995 996 998 999 1000 1002 1003
.dword 1004 1006 1007 1008 1009 1010 1011 1012 1013 1014 1015 1016 1016 1017 1018 1018
.dword 1019 1020 1020 1021 1021 1022 1022 1022 1023 1023 1023 1024 1024 1024 1024 1024
.dword 1024
