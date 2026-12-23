# vis.inc -- pictures of whatever is playing (SNDHEARD): bars and a scope, for wav and scope
#   after ui.inc:  .include "vis.inc"
#
#   VIS_DRAW (x y w h mode --)   0 bars, 1 scope, 2 both, one above the other
#   VIS_LISTEN (--)              the latest 1024 samples to VF_S (VIS_DRAW does it)
#   VIS_FFT  (--)                their spectrum: VF_RE and VF_IM, 1024 cells each
#   VIS_BANDS (--)               the loudest of each of 32 bands to VF_BAND, 0 to 3071:
#                                256 is twice as loud (6 dB), and the top is a full sine
#
# The bars: 1024 samples (21 ms) under a Hann window, a Fourier transform with whole
# numbers, and 32 bands from 47 Hz to 21 kHz, each a little wider than the one before.

.const VF_S  0xDE0000               # app memory: 1024 samples, 2 bytes each (2048 for the scope)
.const VF_RE 0xDE2000
.const VF_IM 0xDE4000

:VIS_LISTEN  VF_S K 2048 SNDHEARD R

:VF_COS  K 256 A                    # (angle -- cos x 32767)  1024 to a circle
:VF_SINE
  K 1023 P
  D K 512 L VF_S1 *
  K 512 S VF_S1 C ~ R
:VF_S1
  D K 256 G N VF_S2 *
  K 512 Z S
:VF_S2
  K 1 < VF_SIN A FETCH16 R
:VF_SEXT  K 48 < K 48 SAR R         # (16 bits -- number)

:VIS_FFT
  K 0
:VF_I                               # ( i )  the samples in, each at its place read backwards
  D K 1024 L N VF_ID *
  D K 1 < VF_S K 2048 A A FETCH16 VF_SEXT C          # (the later half of the 2048)
  U VF_COS C K 32767 Z S M K 32768 A K 16 SAR               # the window
  U VF_REV C K 3 < D { VF_RE A T } VF_IM A K 0 Z T
  K 1 A VF_I B
:VF_ID
  ! K 1 VF_H T
:VF_P                               # passes: VF_H is half the length, 1 to 512
  VF_H F K 1024 L N VF_E *
  K 0 VF_J T
:VF_JL
  VF_J F VF_H F L N VF_PN *
  VF_J F K 512 M VF_H F V D VF_COS C VF_WR T  VF_SINE C ~ VF_WI T
  VF_J F
:VF_K                               # ( a )  a and a + half
  D K 1024 L N VF_KE *
  D K 3 < VF_RE A VF_PA T  D K 3 < VF_IM A VF_QA T
  D VF_H F A K 3 < D VF_RE A VF_PB T  VF_IM A VF_QB T
  VF_PB F F VF_WR F M  VF_QB F F VF_WI F M  S K 16384 A K 15 SAR       # ( a tr )
  VF_PB F F VF_WI F M  VF_QB F F VF_WR F M  A K 16384 A K 15 SAR            # ( a tr ti )
  VF_QA F F U S VF_QB F T  VF_QA F F A VF_QA F T
  VF_PA F F U S VF_PB F T  VF_PA F F A VF_PA F T
  VF_H F K 1 < A VF_K B
:VF_KE
  ! VF_J F K 1 A VF_J T VF_JL B
:VF_PN
  VF_H F K 1 < VF_H T VF_P B
:VF_E
  R
:VF_REV                             # (i -- its ten bits backwards)
  K 0 K 10
:VF_RL                              # ( i r left )
  { K 1 < U K 1 P O Z K 1 > Z } K 1 S
  D VF_RL *
  ! Z ! R

:VIS_BANDS
  VIS_FFT C K 0
:VB_L                               # ( band )
  D K 32 L N VF_ER *
  K 0 VF_MX T
  D K 1 < VF_EDGE A D FETCH16 Z K 2 A FETCH16        # ( band bin to )
:VB_B
  U U L N VB_E *
  U K 3 < D VF_RE A F D M Z VF_IM A F D M A VF_MX F MAX VF_MX T
  { K 1 A } VB_B B
:VB_E
  ! !
  VF_MX F VF_LOG C K 1 > K 2816 S K 0 MAX K 3071 MIN U K 3 < VF_BAND A T
  K 1 A VB_L B
:VF_ER
  ! R
:VF_LOG                             # (n -- 256 x log2 n)  the part after the point is a straight line
  K 1 MAX K 0
:VL_L                               # ( n k )
  U K 512 L VL_E *
  Z K 1 > Z K 1 A VL_L B
:VL_E
  K 8 < A K 1792 A R                # n is 256 to 511:  256 (k + 8) + (n - 256)

:VIS_DRAW
  VF_MODE T VF_HH T VF_W T VF_Y T VF_X T
  VIS_LISTEN C
  VF_MODE F K 2 E N VD_1 *
  VF_HH F K 2 V D VF_HH T
  VIS_SCOPE C
  D VF_Y F A VF_Y T !
  VIS_BARS B
:VD_1
  VF_MODE F VIS_SCOPE *

:VIS_BARS
  VF_X F VF_Y F VF_W F VF_HH F UI_BACK F FILLRECT
  VIS_BANDS C K 0
:VA_L
  D K 32 L N VF_ER *
  D K 3 < VF_BAND A F  U K 3 < VF_PEAK A             # ( i v peak-address )  it falls slowly
  D F K 24 S K 2 ' MAX D @ T                         # ( i v peak )
  VF_HH F K 4 S M K 3072 V VF_Y F VF_HH F A Z S K 3 S VF_T T
  VF_HH F K 4 S M K 3072 V VF_B T                    # ( i )  height of the bar
  D VF_W F M K 5 > VF_X F A                          # ( i x )
  D VF_T F VF_W F K 5 > K 2 S K 1 MAX K 2 UI_TS F M K 0xFFE45E FILLRECT
  VF_Y F VF_HH F A VF_B F S VF_W F K 5 > K 2 S K 1 MAX VF_B F
  K 0x00F0FF K 0xFF2BD6 K 6 ' K 3 < UI_MIX C FILLRECT
  K 1 A VA_L B

:VIS_SCOPE
  VF_X F VF_Y F VF_W F VF_HH F UI_BACK F FILLRECT
  VF_X F VF_Y F VF_HH F K 1 > A VF_W F UI_TS F K 0x2A2048 FILLRECT
  K 1                               # it begins where the wave goes up through 0, so it stands still
:VC_F
  D K 1023 L N VC_0 *
  D VF_AT C K 0 L N  U K 1 S VF_AT C K 0 L  P VC_G *
  K 1 A VC_F B
:VC_0
  ! K 0
:VC_G                               # ( first )  1024 samples across
  VF_T T K 0  VF_T F VC_Y C VF_B T
:VC_L                               # ( column )
  D VF_W F L N VF_ER *
  D K 1024 M VF_W F V VF_T F A VC_Y C                # ( column y )
  D VF_B F MIN  U VF_B F S ABS UI_TS F K 1 < A       # ( column y top height )
  { { U VF_X F A } UI_TS F } K 0x39FF14 FILLRECT
  VF_B T
  UI_TS F A VC_L B
:VC_Y                               # (i -- y)
  VF_AT C VF_HH F M K 16 SAR VF_Y F VF_HH F K 1 > A Z S R
:VF_AT  K 1 < VF_S A FETCH16 VF_SEXT B              # (i -- sample)

.align 8
:VF_BAND .zero 256
:VF_PEAK .zero 256
:VF_H    .quad 0
:VF_J    .quad 0
:VF_WR   .quad 0
:VF_WI   .quad 0
:VF_PA   .quad 0
:VF_PB   .quad 0
:VF_QA   .quad 0
:VF_QB   .quad 0
:VF_MX   .quad 0
:VF_MODE .quad 0
:VF_X    .quad 0
:VF_Y    .quad 0
:VF_W    .quad 0
:VF_HH   .quad 0
:VF_T    .quad 0
:VF_B    .quad 0
# a quarter of a sine, x 32767
:VF_SIN .word 0 201 402 603 804 1005 1206 1407 1608 1809 2009 2210 2410 2611 2811 3012
.word 3212 3412 3612 3811 4011 4210 4410 4609 4808 5007 5205 5404 5602 5800 5998 6195
.word 6393 6590 6786 6983 7179 7375 7571 7767 7962 8157 8351 8545 8739 8933 9126 9319
.word 9512 9704 9896 10087 10278 10469 10659 10849 11039 11228 11417 11605 11793 11980 12167 12353
.word 12539 12725 12910 13094 13279 13462 13645 13828 14010 14191 14372 14553 14732 14912 15090 15269
.word 15446 15623 15800 15976 16151 16325 16499 16673 16846 17018 17189 17360 17530 17700 17869 18037
.word 18204 18371 18537 18703 18868 19032 19195 19357 19519 19680 19841 20000 20159 20317 20475 20631
.word 20787 20942 21096 21250 21403 21554 21705 21856 22005 22154 22301 22448 22594 22739 22884 23027
.word 23170 23311 23452 23592 23731 23870 24007 24143 24279 24413 24547 24680 24811 24942 25072 25201
.word 25329 25456 25582 25708 25832 25955 26077 26198 26319 26438 26556 26674 26790 26905 27019 27133
.word 27245 27356 27466 27575 27683 27790 27896 28001 28105 28208 28310 28411 28510 28609 28706 28803
.word 28898 28992 29085 29177 29268 29358 29447 29534 29621 29706 29791 29874 29956 30037 30117 30195
.word 30273 30349 30424 30498 30571 30643 30714 30783 30852 30919 30985 31050 31113 31176 31237 31297
.word 31356 31414 31470 31526 31580 31633 31685 31736 31785 31833 31880 31926 31971 32014 32057 32098
.word 32137 32176 32213 32250 32285 32318 32351 32382 32412 32441 32469 32495 32521 32545 32567 32589
.word 32609 32628 32646 32663 32678 32692 32705 32717 32728 32737 32745 32752 32757 32761 32765 32766
.word 32767
:VF_EDGE .word 1 2 3 4 5 6 7 8 10 12 14 16 19 22 26 31 36 42 50 58 68 80 94 110 128 150 175 205 240 281 328 384 448
