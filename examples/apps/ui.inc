# ui.inc -- a program's screen, keys and texts, shared by gel, tracker, piano ...
#   MAIN B  .include "ui.inc"  :MAIN
#
#   UI_OPEN  (-- ok)         the pixels are yours (GEND gives them back); 0: there are none
#   UI_FIT   (--)            how big things are: UI_W UI_H the screen, UI_TS the size of its
#                            letters (1 up to 1919 dots across), UI_AH the rows above the two
#                            rows of text at the bottom.  It clears the screen to UI_BACK
#   UI_SIZED (-- flag)       is the screen (or the window) another size than it was?
#   UI_BAR   (text --)       clear the two rows at the bottom; text goes in the first one
#   UI_SAY   (text rgb --)   on the second row, and move along      UI_SAYN (n rgb --)
#   UI_PUT   (text x y rgb --)      text anywhere                   UI_PUTN (n x y rgb --)
#   UI_KEY   (-- key | -1)   a key, small letters as capitals (UI_CASE 1 keeps them as
#                            they are, for a program that types text); 2000 when the left
#                            button goes down.  UI_MX UI_MY is the pointer, UI_HELD 1 while it is down
#   UI_IN    (x y w h -- flag)      is the pointer in there?
#   UI_NEW   (buffer --)     begin a text there;  UI_ADD (text --)  UI_ADDN (n --)
#                            UI_ADDC (byte --)  add to it
#   UI_NUM   (n -- text)     a number of 0 or more as text
#   UI_SQRT  (n -- root)     UI_MIX (rgb rgb2 n -- rgb)  n/256 of the way to rgb2

:UI_OPEN
  GWIDTH D N UIO_E *
  GBEGIN UI_FIT C ! K 1
:UIO_E
  R

:UI_FIT
  GWIDTH UI_W T  GHEIGHT UI_H T
  UI_W F K 960 V K 1 MAX UI_TS T
  UI_H F UI_TS F K 40 M S UI_AH T
  K 0 K 0 UI_W F UI_H F UI_BACK F FILLRECT R

:UI_SIZED
  GWIDTH UI_W F E GHEIGHT UI_H F E P N R

:UI_BAR
  K 0 UI_AH F UI_W F UI_TS F K 40 M K 0x080412 FILLRECT
  K 0 UI_AH F UI_W F UI_TS F K 0xFF2BD6 FILLRECT
  UI_TS F K 8 M  UI_AH F UI_TS F K 3 M A  K 0xF0F6FF UI_PUT C
  UI_TS F K 8 M UI_TX T R

:UI_SAY
  U UI_TX F UI_AH F UI_TS F K 21 M A   # ( text rgb text x y )
  K 3 ' UI_PUT C
  ! STRLEN K 3 < UI_TS F M UI_TX F A UI_TX T R
:UI_SAYN
  Z UI_NUM C Z UI_SAY B

:UI_PUT
  K -1 UI_TS F GTEXTS R
:UI_PUTN
  { { { UI_NUM C } } } UI_PUT B

:UI_KEY
  EVENT D K -1 E UIK_M *
  K 0xFFFF P
  D K 2000 E U K 2001 E O UIK_X *      # (the button is looked at below)
  UI_CASE F UIK_R *
  D K 97 L U K 122 G O UIK_R *
  K 32 S
:UIK_R
  R
:UIK_X
  ! UI_KEY B
:UIK_M
  !
  GMOUSE K 1 P  Z UI_MY T  Z UI_MX T   # ( down )
  D UI_HELD F N P  Z UI_HELD T
  UIK_C *
  K -1 R
:UIK_C
  K 2000 R

:UI_IN
  UI_TH T UI_TW T
  UI_MY F Z S UI_TH F ULT
  Z UI_MX F Z S UI_TW F ULT P R

:UI_NEW
  D UI_SP T K 0 Z STORE8 R
:UI_ADD
  D STRLEN                             # ( text n )
  U U K 1 A UI_SP F Z MOVE
  UI_SP F A UI_SP T ! R
:UI_ADDN
  UI_NUM C UI_ADD B
:UI_ADDC
  UI_SP F STORE8  K 0 UI_SP F K 1 A STORE8
  UI_SP F K 1 A UI_SP T R

:UI_NUM
  UI_NB K 23 A K 0 U STORE8            # ( n end )
:UIN_L
  K 1 S Z K 10 UDIVMOD Z K 48 A K 2 ' STORE8       # ( p n/10 )
  D N UIN_E *
  Z UIN_L B
:UIN_E
  ! R

:UI_SQRT                               # bit by bit
  K 0 K 0x40000000                     # ( n root bit )
:UIQ_L
  D N UIQ_E *
  U U A D M K 3 ' G UIQ_N *            # is (root + bit) squared too much?
  D @ A Z
:UIQ_N
  K 1 > UIQ_L B
:UIQ_E
  ! Z ! R

:UI_MIX
  UI_TN T UI_T2 T UI_T1 T
  K 0 K 16
:UIX_L                                 # ( rgb shift )  a colour at a time
  UI_T1 F U > K 255 P  UI_T2 F K 2 ' > K 255 P  U S UI_TN F M K 8 SAR A
  U < @ O Z
  D N UIX_E *
  K 8 S UIX_L B
:UIX_E
  ! R

.align 8
:UI_W    .quad 0
:UI_H    .quad 0
:UI_AH   .quad 0
:UI_TS   .quad 1
:UI_TX   .quad 0
:UI_BACK .quad 0x080412
:UI_MX   .quad 0
:UI_MY   .quad 0
:UI_HELD .quad 0
:UI_CASE .quad 0
:UI_SP   .quad 0
:UI_TW   .quad 0
:UI_TH   .quad 0
:UI_TN   .quad 0
:UI_T1   .quad 0
:UI_T2   .quad 0
:UI_NB   .zero 24
