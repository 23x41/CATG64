# rpginfo.inc -- the info screen, which Tab opens while the game waits.  It comes after
# rpg.inc and skills.inc.  Fourteen tabs; the ones whose step has not come yet say so.
#
#   RP_INFO  (-- 0 close | 1 quit | 2 other DNA)
#
# Keys: Tab or Esc close it, left and right (or 1 to 9) change the tab, up and down the
# row, Enter does what the row says.  A click does the same.  The tabs are drawn down the
# left, the page to the right of them.
#
# A page that has rows one can choose calls RP_ROWPICK (or RP_OPTROW, RP_STATROW) for each,
# in order; they count the rows in RP_RN and remember where the first one is, so that a
# click lands on the same row the keys do.

.const RP_TABS  14
.const RP_TBAG  2                   # the tabs the code names, so a new one can be put
.const RP_TSKIL 3                   # between them without hunting for numbers
.const RP_TQUEST 4                  # the jobs, the story and the tally
.const RP_TPETS 5                   # the ones that walk with you
.const RP_TCELL 6                   # your cell
.const RP_THOME 7                   # your house, the roads, the water and the wings
.const RP_TOPT  11
.const RP_TGAME 13
.const RP_TABX  12                  # a tab: from there, so wide, so high, and so much lower
.const RP_TABW  148
.const RP_TABH  21
.const RP_TABY  46
.const RP_TABD  24
.const RP_PAGEX 180                 # the page
.const RP_LINE  14                  # a row of text
.const RP_PORTD 245760              # how far the camera is from your creature

:RP_INFO                            # (-- 0 | 1 | 2)
  K 1 RP_OPEN T
  K 0 RP_OUT T  K 1 RP_FRESH T  K 0 RP_GRAB T  K 0 RP_SPIN T
  K 0 RP_NOTE STORE8
  RP_PEEKALL C
:RPF_L
  RP_IKEYS C
  RP_OUT F RPF_E *
  UI_SIZED C N RPF_1 *
  UI_FIT C K 1 RP_FRESH T
:RPF_1
  RP_TAB F N RPF_SPIN *             # the You tab turns, so it is drawn again and again
  RP_FRESH F N RPF_2 *
  RPF_D B
:RPF_SPIN
  RP_SPIN F K 6 A K 1023 P RP_SPIN T
:RPF_D
  K 0 RP_FRESH T RP_PAGE C
:RPF_2
  WAIT RPF_L B
:RPF_E
  K 0 RP_OPEN T
  RP_OUT F K 1 S R

:RP_PEEKALL                         # what the three save slots hold
  K 0
:RPK_L                              # ( slot )
  D K 3 L N RPK_E *
  D K 3 < RP_SLV A K 0 Z T
  D K 6 < RP_SWHO A K 0 Z STORE8
  D RP_PEEK C N RPK_N *
  D RP_PKLV F Z K 3 < RP_SLV A T
  D RP_PKATP F Z K 3 < RP_SATP A T
  D RP_PKWHO Z K 6 < RP_SWHO A K 64 MOVE
:RPK_N
  K 1 A RPK_L B
:RPK_E
  ! R

# ---------------------------------------------------------------------
# keys and clicks
# ---------------------------------------------------------------------
:RP_IKEYS
  UI_KEY C
  D K -1 E RPI_E *
  RP_GRAB F RPI_GRAB *
  K 1 RP_FRESH T
  D K 2000 E RPI_CLICK *
  D K 9 E U K 27 E O RPI_SHUT *
  D K 1004 E RPI_LEFT *  D K 1003 E RPI_RIGHT *
  D K '[' E RPI_PREV *   D K ']' E RPI_NEXT *
  D K 1001 E RPI_UP *    D K 1002 E RPI_DOWN *
  D K 10 E U K 32 E O RPI_GO *
  D K 'S' E U K 's' E O RPI_SELL *
  D K 'B' E U K 'b' E O RPI_BREED *
  D K 'Q' E U K 'q' E O RPI_QUIT *
  D K '1' S K 9 ULT RPI_NUM *
  ! RP_IKEYS B
:RPI_E
  ! R
:RPI_SHUT
  ! K 1 RP_OUT T R
:RPI_LEFT                           # a row with a setting takes it; else it is the tab
  ! RP_HASSET C RPI_LSET *
  RPI_PREV1 C RP_IKEYS B
:RPI_LSET
  K -1 RP_TURN C RP_IKEYS B
:RPI_RIGHT
  ! RP_HASSET C RPI_RSET *
  RPI_NEXT1 C RP_IKEYS B
:RPI_RSET
  K 1 RP_TURN C RP_IKEYS B
:RPI_PREV
  ! RPI_PREV1 C RP_IKEYS B
:RPI_NEXT
  ! RPI_NEXT1 C RP_IKEYS B
:RPI_PREV1
  RP_TAB F N RPI_P1 *
  RP_TAB F K 1 S RP_TAB T K 0 RP_ROW T
:RPI_P1
  R
:RPI_NEXT1
  RP_TAB F RP_TABS K 1 S L N RPI_N2 *
  RP_TAB F K 1 A RP_TAB T K 0 RP_ROW T
:RPI_N2
  R
:RP_HASSET                          # (-- flag)  has the row under the cursor a setting?
  RP_TAB F RP_TBAG E  RP_ROW F N  P RPS_Y *
  RP_TAB F RP_TOPT E  RP_ROW F K 12 L  P RPS_Y *      # (12 is the map key, which Enter
  RP_TAB F RP_TOPT E  RP_ROW F K 13 E  P RPS_Y *      #  takes, and 13 is one life)
  RP_TAB F RP_TGAME E  RP_ROW F K 3 E  P RPS_Y *
  K 0 R
:RPS_Y
  K 1 R
:RPI_UP
  ! RP_ROW F K 1 S K 0 MAX RP_ROW T RP_IKEYS B
:RPI_DOWN
  ! RP_ROW F K 1 A RP_NROWS C K 1 S K 0 MAX MIN RP_ROW T RP_IKEYS B
:RPI_NUM
  K '1' S D RP_TABS L N RPI_N1 *
  RP_TAB T K 0 RP_ROW T RP_IKEYS B
:RPI_N1
  ! RP_IKEYS B
:RPI_GO
  ! RP_DOROW C RP_IKEYS B
:RPI_BREED                          # B: on the Pets tab, two of them leave an egg
  ! RP_TAB F RP_TPETS E N RPI_BR1 *
  PT_BREEDROW C
:RPI_BR1
  RP_IKEYS B
:RPI_SELL
  ! RP_SELLROW C RP_IKEYS B
:RPI_QUIT                           # Q leaves the game from anywhere in here
  ! K 2 RP_OUT T R
:RPI_GRAB                           # a key is being chosen for the map
  D K 27 E RPI_G1 *
  D K 2000 E RPI_G1 *
  RP_AKEY T
  K 0 RP_GRAB T K 1 RP_FRESH T R
:RPI_G1
  ! K 0 RP_GRAB T K 1 RP_FRESH T R
:RPI_CLICK
  !
  K 0
:RPC_L                              # ( tab )  one of the tabs?
  D RP_TABS L N RPC_E *
  D RP_TABAT C UI_IN C RPC_HIT *
  K 1 A RPC_L B
:RPC_HIT
  D RP_TAB F E RPC_SAME *
  RP_TAB T K 0 RP_ROW T RP_IKEYS B
:RPC_SAME
  ! RP_IKEYS B
:RPC_E
  !
  RP_NROWS C N RPC_NONE *
  K 0
:RPC_R                              # ( row )  one of the page's rows?
  D RP_NROWS C L N RPC_RE *
  D RP_ROWAT C UI_IN C RPC_RH *
  K 1 A RPC_R B
:RPC_RH
  D RP_ROW F E RPC_RSAME *
  RP_ROW T RP_IKEYS B
:RPC_RSAME
  RP_ROW T RP_DOROW C RP_IKEYS B
:RPC_RE
  !
:RPC_NONE
  RP_IKEYS B

:RP_TABAT                           # (tab -- x y w h)
  RP_TABX RP_TS F M  Z              # ( x tab )
  RP_TABD M RP_TABY A RP_TS F M     # ( x y )
  RP_TABW RP_TS F M  RP_TABH RP_TS F M R
:RP_ROWAT                           # (row -- x y w h)
  RP_PAGEX RP_TS F M  Z             # ( x row )
  RP_LINE RP_TS F M M RP_ROWY F A   # ( x y )
  UI_W F RP_PAGEX RP_TS F M S K 8 MAX  RP_LINE RP_TS F M R

# ---------------------------------------------------------------------
# how many rows a page has, and what Enter does on one
# ---------------------------------------------------------------------
:RP_NROWS                           # (-- n)
  RP_TAB F N RPW_YOU *
  RP_TAB F RP_TBAG E RPW_BAG *
  RP_TAB F RP_TSKIL E RPW_SKILL *
  RP_TAB F RP_TCELL E RPW_CELL *
  RP_TAB F RP_TQUEST E RPW_QUEST *
  RP_TAB F RP_TPETS E RPW_PETS *
  RP_TAB F RP_THOME E RPW_HOME *
  RP_TAB F RP_TOPT E RPW_OPT *
  RP_TAB F RP_TGAME E RPW_GAME *
  K 0 R
:RPW_BAG
  K 1 IT_SHOPROWS C A IT_NHELD C A IT_NWORNS C A R
:RPW_YOU
  RP_POINTS F N RPW_0 *
  K 5 MU_ROWS C A R                 # a point to spend: five numbers to put it on, and
:RPW_0                              # under them the mutations a level brought, if any
  MU_ROWS C R
:RPW_SKILL
  SK_N R
:RPW_CELL
  CE_ROWS B
:RPW_QUEST
  QU_ROWS B
:RPW_PETS
  PT_ROWS B
:RPW_HOME
  TV_ROWS B
:RPW_OPT
  K 14 R
:RPW_GAME
  K 6 RP_NGROWS C A R

:RP_NGROWS                          # (-- 0|1)  the row for a new game, once it is won
  RP_WONG F K 0 G N N R

:RP_DOROW                           # Enter on the row
  RP_TAB F N RPD_YOU *
  RP_TAB F RP_TBAG E RPD_BAG *
  RP_TAB F RP_TSKIL E RPD_SKILL *
  RP_TAB F RP_TCELL E RPD_CELL *
  RP_TAB F RP_TQUEST E RPD_QUEST *
  RP_TAB F RP_TPETS E RPD_PETS *
  RP_TAB F RP_THOME E RPD_HOME *
  RP_TAB F RP_TOPT E RPD_OPT *
  RP_TAB F RP_TGAME E RPD_GAME *
  R
:RPD_CELL
  CE_DOROW B
:RPD_QUEST
  QU_DOROW B
:RPD_PETS
  PT_DOROW B
:RPD_HOME
  TV_DOROW B
:RPD_BAG
  RP_ROW F N RPD_MAKE *
  RP_ROW F K 1 S RP_BAGROW T        # the rows under the bench, from 0
  RP_BAGROW F IT_SHOPROWS C L RPD_BUY *
  RP_BAGROW F IT_SHOPROWS C S RP_BAGROW T
  RP_BAGROW F D IT_NHELD C L N RPD_TAKEOFF *
  IT_HELDAT C D K 0 L RPD_BR *
  FG_ON F RPD_BFIGHT *              # in a fight the other things work too, and it is your move
  D IT_CLASS C RPD_BWEAR *
  IT_USE C RPD_BSAID B
:RPD_BUY
  RP_BAGROW F IT_BUY C N RPD_BUYNO *
  RP_NOTE UI_NEW C &"bought" UI_ADD C R
:RPD_BUYNO
  RP_NOTE UI_NEW C &"you have not the ATP for that" UI_ADD C R
:RPD_BFIGHT
  IT_BATTLE C N RPD_R *
  K 1 FG_USED T  K 1 RP_OUT T R
:RPD_BWEAR
  IT_WEAR C RPD_BSAID B
:RPD_BSAID
  ! R
:RPD_BR
  ! R
:RPD_MAKE
  IT_MAKEIT C ! R
:RPD_TAKEOFF                        # ( i )  i counts on past what you hold and the shop
  FG_ON F RPD_BR *                  # not in the middle of a fight
  IT_NHELD C S IT_WORNIDX C
  D K 0 L RPD_BR *
  IT_OFF C ! R
:RPD_YOU
  RP_POINTS F N RPD_YMU *           # with no point to spend the rows are the mutations
  RP_ROW F K 5 L N RPD_YMU2 *       # and from the sixth row down they are too
  RP_ROW F RP_SPEND C N RPD_R *
  RP_NOTE UI_NEW C &"a point on " UI_ADD C RP_ROW F K 3 < RP_STATN A F UI_ADD C
:RPD_R
  R
:RPD_YMU2
  RP_ROW F K 5 S MU_DOROW C R
:RPD_YMU
  RP_ROW F MU_DOROW C R
:RPD_SKILL
  RP_ROW F D SK_HAS C RPD_SK1 *
  D SK_LEARN C N RPD_SK0 *
  RP_NOTE UI_NEW C &"you learn " UI_ADD C SK_NAME C UI_ADD C R
:RPD_SK0
  ! RP_NOTE UI_NEW C &"the one above it comes first, and it costs a point" UI_ADD C R
:RPD_SK1
  D SK_MOVE C N RPD_SK2 *
  D SK_PUT C
  RP_NOTE UI_NEW C &"its move is on key " UI_ADD C SK_MOVE C SK_MOVEIS C
  D K 0 L RPD_SK3 *
  K 1 A UI_ADDN C R
:RPD_SK3
  ! RP_NOTE UI_NEW C &"its move is on no key now" UI_ADD C R
:RPD_SK2
  ! RP_NOTE UI_NEW C &"you know that one already" UI_ADD C R
:RPD_OPT
  RP_ROW F K 12 E RPD_KEYS *
  K 1 RP_TURN C R
:RPD_KEYS
  K 1 RP_GRAB T
  RP_NOTE UI_NEW C &"press the key you want for the map, or Esc" UI_ADD C R
:RPD_GAME
  RP_ROW F K 3 L RPD_SAVE *
  RP_ROW F K 3 E RPD_LOAD *
  RP_ROW F K 4 E RPD_DNA *
  RP_ROW F K 5 E RP_NGROWS C P RPD_NEW *
  K 2 RP_OUT T R                    # quit
:RPD_NEW
  AR_NEWPLUS C  K 1 RP_OUT T R      # out of the screen: the island has been made again
:RPD_DNA
  K 3 RP_OUT T R
:RPD_SAVE
  RP_ROW F D RP_SVSLOT T RP_SAVE1 C N RPD_S1 *
  RP_PEEKALL C
  RP_NOTE UI_NEW C &"saved in slot " UI_ADD C RP_SVSLOT F K 1 A UI_ADDN C R
:RPD_S1
  RP_NOTE UI_NEW C &"the save could not be written" UI_ADD C R
:RPD_LOAD
  RP_SVSLOT F RP_LOAD1 C N RPD_L1 *
  RP_NOTE UI_NEW C &"slot " UI_ADD C RP_SVSLOT F K 1 A UI_ADDN C &" is back" UI_ADD C R
:RPD_L1
  RP_NOTE UI_NEW C &"slot " UI_ADD C RP_SVSLOT F K 1 A UI_ADDN C &" has nothing in it" UI_ADD C R

:RP_QUITASK                         # (--)  Q on the island: the Game tab, so nobody loses a hero
  RP_TGAME RP_TAB T  K 0 RP_ROW T
  RP_NOTE UI_NEW C &"save before you go?  Enter on a slot saves it.  Q leaves, Tab stays" UI_ADD C R

:RP_SELLROW                         # S on a thing you hold, while a city's shop is open
  RP_TAB F RP_TBAG E N RPS_R *
  IT_SHOPROWS C N RPS_R *
  RP_ROW F N RPS_R *
  RP_ROW F K 1 S IT_SHOPROWS C S RP_BAGROW T
  RP_BAGROW F K 0 L RPS_R *
  RP_BAGROW F IT_NHELD C L N RPS_R *
  RP_BAGROW F IT_HELDAT C D K 0 L RPS_R2 *
  D IT_SELL C N RPS_NO *
  RP_NOTE UI_NEW C &"sold a " UI_ADD C IT_NAME C UI_ADD C R
:RPS_NO
  ! RP_NOTE UI_NEW C &"you have none of those" UI_ADD C R
:RPS_R2
  ! R
:RPS_R
  R

:RP_TURN                            # (-1|1 --)  left or right on a row that has a setting
  RP_TAB F RP_TBAG E RPT_BAG *
  RP_TAB F RP_TOPT E RPT_OPT *
  RP_TAB F RP_TGAME E RPT_GAME *
  ! R
:RPT_BAG                            # left and right walk the codon you would make
  RP_ROW F N RPT_B1 *
  ! R
:RPT_B1
  IT_MAKE F A K 64 A K 64 % IT_MAKE T R
:RPT_GAME
  RP_ROW F K 3 E N RPT_G1 *
  RP_SVSLOT F A K 3 A K 3 % RP_SVSLOT T R
:RPT_G1
  ! R
:RPT_OPT
  RP_ROW F N RPT_SND *       RP_ROW F K 1 E RPT_MUS *
  RP_ROW F K 2 E RPT_DIF *   RP_ROW F K 3 E RPT_PEA *
  RP_ROW F K 4 E RPT_SPD *   RP_ROW F K 5 E RPT_TXT *
  RP_ROW F K 6 E RPT_CAM *   RP_ROW F K 7 E RPT_TRN *
  RP_ROW F K 8 E RPT_PLA *   RP_ROW F K 9 E RPT_MAP *
  RP_ROW F K 10 E RPT_COL *  RP_ROW F K 11 E RPT_QUI *
  RP_ROW F K 13 E RPT_ONE *
  ! R
:RPT_ONE
  ! RP_OONE F N RP_OONE T R
:RPT_SND
  RP_OSND F A K 0 MAX K 10 MIN RP_OSND T  RP_OSND F K 25 M SNDVOL R
:RPT_MUS
  RP_OMUS F A K 0 MAX K 10 MIN RP_OMUS T R
:RPT_DIF
  RP_ODIFF F A K 0 MAX K 2 MIN RP_ODIFF T R
:RPT_PEA
  ! RP_OPEACE F N RP_OPEACE T R
:RPT_SPD
  RP_OSPEED F A K 0 MAX K 2 MIN RP_OSPEED T R
:RPT_TXT
  RP_OTEXT F A K 0 MAX K 2 MIN RP_OTEXT T  K 1 RP_FRESH T R
:RPT_CAM
  K 20000 M RP_OCAM F A K 45000 MAX K 330000 MIN D RP_OCAM T DIST T R
:RPT_TRN
  K 10 M RP_OTURN F A K 40 MAX K 200 MIN RP_OTURN T R
:RPT_PLA
  K 20000 M RP_OPLANT F A K 80000 MAX K 327680 MIN D RP_OPLANT T NEARBY T R
:RPT_MAP
  RP_OMAP F A K 0 MAX K 2 MIN D RP_OMAP T K 0 G MAPON T R
:RPT_COL
  RP_OCOL F A K 0 MAX K 3 MIN RP_OCOL T R
:RPT_QUI
  ! RP_QUIET F N RP_QUIET T R

# ---------------------------------------------------------------------
# drawing the screen
# ---------------------------------------------------------------------
:RP_PAGE
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX RP_TS T
  K 0 K 0 UI_W F UI_H F K 0x080412 FILLRECT
  &"INFO" RP_TABX RP_TS F M  RP_TS F K 14 M  K 0xF0F6FF  K -1  RP_TS F K 2 M GTEXTS
  &"Tab or Esc  the island     [ ]  the tab     up down  a row     left right  change it     Enter  do it"
    RP_TS F K 80 M  RP_TS F K 18 M  K 0x6A7398 RP_PUT C
  K 0
:RPP_T                              # ( tab )
  D RP_TABS L N RPP_TE *
  D RP_TAB F E D K 3 < RP_TSHAD A F RP_TC T  K 3 < RP_TINK A F RP_TI T
  D RP_TABAT C RP_TH T RP_TW T RP_TBY T RP_TBX T
  RP_TBX F RP_TBY F RP_TW F RP_TH F RP_TC F FILLRECT
  D K 3 < RP_TABN A F  RP_TBX F RP_TS F K 6 M A  RP_TBY F RP_TS F K 6 M A  RP_TI F RP_PUT C
  K 1 A RPP_T B
:RPP_TE
  !
  K 0 RP_RN T
  RP_PAGEX RP_TS F M RP_PX T  RP_TS F RP_TABY M D RP_PY T RP_ROWY T
  RP_TAB F K 3 < RP_PAGES A F C
  RP_NOTE FETCH8 N RPP_N *
  RP_NOTE  RP_TABX RP_TS F M  UI_H F RP_TS F K 16 M S  K 0xFFE45E RP_PUT C
:RPP_N
  R

:RP_PUT                             # (text x y rgb --)  in the page's own size
  K -1 RP_TS F GTEXTS R
:RP_OUTL                            # (text rgb --)  a row of the page, and the next is lower
  RP_PX F RP_PY F @ RP_PUT C
  RP_PY F RP_TS F RP_LINE M A RP_PY T R
:RP_GAP
  RP_PY F RP_TS F K 7 M A RP_PY T R
:RP_HEAD                            # (text --)
  K 0xFF2BD6 RP_OUTL C RP_GAP B
:RP_PAIR                            # (label text --)
  Z RP_PX F RP_PY F K 0x8A93B8 RP_PUT C
  RP_PX F RP_TS F K 150 M A RP_PY F K 0xF0F6FF RP_PUT C
  RP_PY F RP_TS F RP_LINE M A RP_PY T R
:RP_PAIRN                           # (label n --)
  UI_NUM C RP_PAIR B
:RP_ROWHERE                         # the row about to be drawn is the first: the clicks line up
  RP_RN F N RPM_1 *
  R
:RPM_1
  RP_PY F RP_ROWY T R
:RP_ROWINK                          # (-- rgb)  is RP_RN the chosen row?
  RP_RN F RP_ROW F E K 3 < RP_SHAD2 A F R

# ---------------------------------------------------------------------
# the pages
# ---------------------------------------------------------------------
:RP_PSKILL
  &"Skills" RP_HEAD C
  &"points to spend" SK_PT F RP_PAIRN C
  RP_NOTE3 UI_NEW C &"Enter learns the one under the cursor.  The one above it comes first."
  UI_ADD C RP_NOTE3 K 0x8A93B8 RP_OUTL C
  K 0 RP_RN T
  K 0 RP_SKB T
:RPSK_B                             # ( )  the three branches, one under the other
  RP_SKB F SK_BRS L N RPSK_BE *
  RP_GAP C
  RP_SKB F SK_BRNAME C K 0xFFE45E RP_OUTL C
  K 0 RP_SKI T
:RPSK_L
  RP_SKI F SK_PER L N RPSK_LE *
  RP_ROWHERE C
  RP_SKB F SK_PER M RP_SKI F A RP_SKILLINE C
  RP_RN F K 1 A RP_RN T
  RP_SKI F K 1 A RP_SKI T
  RPSK_L B
:RPSK_LE
  RP_SKB F K 1 A RP_SKB T
  RPSK_B B
:RPSK_BE
  R

:RP_SKILLINE                        # (i --)  one skill, as it stands
  D SK_HAS C RPSL_ON *
  RP_NOTE2 UI_NEW C &"  -  " UI_ADD C
  D SK_NAME C UI_ADD C &" -- " UI_ADD C SK_WHAT C UI_ADD C
  RP_NOTE2 RP_ROWINK C RP_OUTL C R
:RPSL_ON
  RP_NOTE2 UI_NEW C &"  +  " UI_ADD C
  D SK_NAME C UI_ADD C &" -- " UI_ADD C D SK_WHAT C UI_ADD C
  SK_MOVE C D N RPSL_NM *
  SK_MOVEIS C D K 0 L RPSL_OFF *
  &"   (key " UI_ADD C K 1 A UI_ADDN C &")" UI_ADD C
  RP_NOTE2 RP_ROWINK C RP_OUTL C R
:RPSL_OFF
  ! &"   (on no key)" UI_ADD C
  RP_NOTE2 RP_ROWINK C RP_OUTL C R
:RPSL_NM
  ! RP_NOTE2 RP_ROWINK C RP_OUTL C R

:RP_PYOU
  &"You" RP_HEAD C
  AN_PI F AN_I_NAME A K 0xFFE45E RP_OUTL C
  TITLES K 0xF0F6FF RP_OUTL C
  RP_GAP C
  &"level" RP_LEVEL F RP_PAIRN C
  RP_LEVEL F RP_MAXLV L N RPY_1 *
  RP_NOTE2 UI_NEW C RP_XP F UI_ADDN C &" of " UI_ADD C RP_LEVEL F RP_NEED C UI_ADDN C
  &"experience" RP_NOTE2 RP_PAIR C RPY_2 B
:RPY_1
  &"experience" &"as high as it goes" RP_PAIR C
:RPY_2
  &"ATP" RP_ATP F RP_PAIRN C
  &"type" RP_TYPE F RP_TYPENAME C RP_PAIR C
  &"amino acids" RP_AA F RP_PAIRN C
  RP_GAP C
  K 0
:RPY_L                              # ( which )  the five numbers, and where each comes from
  D K 5 L N RPY_E *
  D RP_STATROW C
  K 1 A RPY_L B
:RPY_E
  !
  RP_POINTS F N RPY_3 *
  RP_GAP C
  &"a point to spend: choose a row and press Enter" K 0xFFE45E RP_OUTL C
:RPY_3
  MU_ON F N RPY_4 *
  RP_GAP C
  &"the level copied your gene badly: choose a change and press Enter"
    K 0x39FF8E RP_OUTL C
  K 0
:RPY_ML
  D K 3 L N RPY_ME *
  RP_ROWHERE C
  D MU_LINE C RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  K 1 A RPY_ML B
:RPY_ME
  !
:RPY_4
  UI_W F RP_TS F K 146 M S  RP_TS F RP_TABY M  RP_PORTRAIT C R

:RP_STATROW                         # (which --)
  RP_POINTS F N RPR_1 *
  RP_ROWHERE C
  RP_ROWINK C RP_TI T
  RPR_2 B
:RPR_1
  K 0x8A93B8 RP_TI T
:RPR_2
  D K 3 < RP_STATN A F  RP_PX F RP_PY F  RP_TI F RP_PUT C
  D RP_STATV C UI_NUM C  RP_PX F RP_TS F K 100 M A RP_PY F K 0xFFE45E RP_PUT C
  D K 3 < RP_STATW A F  RP_PX F RP_TS F K 150 M A RP_PY F K 0x6A7398 RP_PUT C
  D K 3 < RP_ADD A F D N RPR_4 *    # ( which n )  and the points spent on it, if any
  RP_NOTE3 UI_NEW C &"+" UI_ADD C UI_ADDN C &" spent" UI_ADD C
  RP_NOTE3 RP_PX F RP_TS F K 470 M A RP_PY F K 0x39FF8E RP_PUT C
  ! RPR_5 B
:RPR_4
  ! !
:RPR_5
  RP_PY F RP_TS F RP_LINE M A RP_PY T
  RP_POINTS F N RPR_3 *
  RP_RN F K 1 A RP_RN T
:RPR_3
  R
:RP_STATV                           # (which -- value)
  D N RPV_HP *
  D K 1 E RPV_AR *
  D K 2 E RPV_PO *
  D K 3 E RPV_SP *
  ! RP_STING F R
:RPV_HP  ! RP_MAXHP F R
:RPV_AR  ! RP_ARM F R
:RPV_PO  ! RP_POW F R
:RPV_SP  ! RP_SPD F R

:RP_PDNA
  &"DNA" RP_HEAD C
  &"gene" AN_PI F AN_I_NAME A RP_PAIR C
  &"amino acids" RP_AA F RP_PAIRN C
  &"codons, with the stop" AN_PI F AN_I_NC A F RP_PAIRN C
  &"glycine, alanine, serine" RP_PGAS F RP_PCT C
  &"charged, D E K R" RP_PCHG F RP_PCT C
  &"ringed, F W Y" RP_PFWY F RP_PCT C
  RP_GAP C
  &"its bases, and the protein they spell:" K 0x8A93B8 RP_OUTL C
  K 0 RP_BROW T
:RPN_L1
  RP_BROW F K 6 L N RPN_E1 *
  RP_BASEROW C
  RP_BROW F K 1 A RP_BROW T RPN_L1 B
:RPN_E1
  RP_GAP C
  &"what the gene is in life stands in its title above, and /dna holds the file"
    K 0x6A7398 RP_OUTL C R
:RP_PCT                             # (label percent --)
  RP_NOTE3 UI_NEW C UI_ADDN C &" %" UI_ADD C RP_NOTE3 RP_PAIR B
:RP_BASEROW                         # one row of 20 codons, and the amino acids under it
  RP_NOTE2 UI_NEW C
  K 0
:RPB_L                              # ( i )
  D K 20 L N RPB_E *
  D RP_BROW F K 20 M A D AN_PI F AN_I_NC A F L N RPB_E1 *
  AN_CODN C RP_CODONT C
  K 1 A RPB_L B
:RPB_E1
  !
:RPB_E
  !
  RP_NOTE2 K 0x58D878 RP_OUTL C
  RP_NOTE2 UI_NEW C
  K 0
:RPB_A                              # ( i )
  D K 20 L N RPB_AE *
  D RP_BROW F K 20 M A D AN_PI F AN_I_NC A F L N RPB_AE1 *
  AN_CODN C FA_CODE A FETCH8 UI_ADDC C &"  " UI_ADD C
  K 1 A RPB_A B
:RPB_AE1
  !
:RPB_AE
  !
  RP_NOTE2 K 0xFFE45E RP_OUTL C R
:RP_CODONT                          # (codon --)  its three letters onto the text
  D K 4 > K 3 P RP_BASEC C
  D K 2 > K 3 P RP_BASEC C
  K 3 P RP_BASEC B
:RP_BASEC                           # (0..3 --)
  &"TCAG" A FETCH8 UI_ADDC B

:RP_PMAP
  &"Map" RP_HEAD C
  IS_SIDE F N RPM_NONE *
  &"the island, north up.  The white dot is you." K 0x8A93B8 RP_OUTL C
  RP_GAP C
  RP_CHART C R
:RPM_NONE
  &"there is no island yet" K 0x8A93B8 RP_OUTL C R
:RP_CHART                           # the island as little squares, from RP_PY down
  RP_PY F RP_MY T
  UI_H F RP_MY F S RP_TS F K 20 M S  UI_W F RP_PX F S RP_TS F K 20 M S  MIN
  IS_SIDE F K 1 MAX V K 1 MAX RP_MD T
  K 0
:RPH_L1                             # ( place )
  D IS_CELLS F L N RPH_E1 *
  D IS_CHART IS_OF C RP_TC T
  D IS_SIDE F % RP_MD F M RP_PX F A RP_MX T
  D IS_SIDE F V IS_SIDE F K 1 S Z S RP_MD F M RP_MY F A RP_MY2 T
  RP_MX F RP_MY2 F RP_MD F RP_MD F RP_TC F FILLRECT
  K 1 A RPH_L1 B
:RPH_E1
  !
  WALKERS F K 32768 A K 16 SAR IS_SIDE F K 1 > A K 0 MAX IS_SIDE F K 1 S MIN
  RP_MD F M RP_PX F A RP_MX T
  WALKERS W_Z A F K 32768 A K 16 SAR IS_SIDE F K 1 > A K 0 MAX IS_SIDE F K 1 S MIN
  IS_SIDE F K 1 S Z S RP_MD F M RP_MY F A RP_MY2 T
  RP_MX F RP_MY2 F RP_MD F K 2 M K 1 A D K 0xFFFFFF FILLRECT R

:RP_PRECS
  &"Records" RP_HEAD C
  &"places walked" RP_STEPS F RP_PAIRN C
  &"fights won" RP_WON F RP_PAIRN C
  &"fights lost" RP_LOST F RP_PAIRN C
  &"times you ran" RP_RAN F RP_PAIRN C
  &"quiz answers right" RP_QUIZ F RP_PAIRN C
  &"quiz answers asked" RP_QUIZN F RP_PAIRN C
  &"ticks played, at 100 a second" RP_PLAYED F RP_PAIRN C
  &"pictures drawn" FRAMES F RP_PAIRN C
  RP_GAP C
  RP_NOTE2 UI_NEW C &"jobs done " UI_ADD C QU_DONE F UI_ADDN C
    &"      achievements " UI_ADD C QU_ACHN F UI_ADDN C &" of " UI_ADD C QU_HOWMANY C UI_ADDN C
    &"      tamed " UI_ADD C PT_NTAME F UI_ADDN C &"      hatched " UI_ADD C PT_NBORN F UI_ADDN C
  RP_NOTE2 K 0x6A7398 RP_OUTL C
  RP_NOTE2 UI_NEW C &"the island: day " UI_ADD C SY_DAYN C K 1 A UI_ADDN C &"  " UI_ADD C
    SY_LINE C UI_ADD C &"      fruit picked " UI_ADD C SY_PICKED F UI_ADDN C
  RP_NOTE2 K 0x8ADCFF RP_OUTL C
  RP_NOTE2 UI_NEW C &"fish landed " UI_ADD C TV_CAUGHT F UI_ADDN C
    &"      biggest " UI_ADD C TV_BIG F UI_ADDN C &" bases" UI_ADD C
    &"      fields sown " UI_ADD C TV_SOWS F UI_ADDN C
    &"      nights in your own bed " UI_ADD C TV_SLEPT F UI_ADDN C
    &"      roads taken " UI_ADD C TV_TRAVN F UI_ADDN C
    &"      crossings " UI_ADD C TV_SAILS F UI_ADDN C
  RP_NOTE2 K 0x39FF8E RP_OUTL C
  CV_RECLINE C K 0xFF2BD6 RP_OUTL C
  AR_RECLINE C K 0xFFC94D RP_OUTL C R

:RP_POPTS
  &"Options" RP_HEAD C
  K 0
:RPO_L                              # ( row )
  D K 14 L N RPO_E *
  D RP_OPTROW C
  K 1 A RPO_L B
:RPO_E
  ! R
:RP_OPTROW                          # (row --)
  RP_ROWHERE C
  RP_ROWINK C RP_TI T
  D K 3 < RP_OPTN A F  RP_PX F RP_PY F  RP_TI F RP_PUT C
  D RP_OPTV C  RP_PX F RP_TS F K 150 M A RP_PY F K 0xFFE45E RP_PUT C
  K 3 < RP_OPTH A F  RP_PX F RP_TS F K 250 M A RP_PY F K 0x6A7398 RP_PUT C
  RP_PY F RP_TS F RP_LINE M A RP_PY T
  RP_RN F K 1 A RP_RN T R
:RP_OPTV                            # (row -- text)
  D N RPQ_SND *     D K 1 E RPQ_MUS *
  D K 2 E RPQ_DIF *  D K 3 E RPQ_PEA *
  D K 4 E RPQ_SPD *  D K 5 E RPQ_TXT *
  D K 6 E RPQ_CAM *  D K 7 E RPQ_TRN *
  D K 8 E RPQ_PLA *  D K 9 E RPQ_MAP *
  D K 10 E RPQ_COL * D K 11 E RPQ_QUI *
  D K 13 E RPQ_ONE *
  ! RP_AKEY F RP_KEYT B
:RPQ_ONE ! RP_OONE F K 3 < RP_YESNO A F R
:RPQ_SND ! RP_OSND F UI_NUM C R
:RPQ_MUS ! RP_OMUS F UI_NUM C R
:RPQ_DIF ! RP_ODIFF F K 3 < RP_DIFFN A F R
:RPQ_PEA ! RP_OPEACE F K 3 < RP_YESNO A F R
:RPQ_SPD ! RP_OSPEED F K 3 < RP_SPEEDN A F R
:RPQ_TXT ! RP_OTEXT F K 3 < RP_TEXTN A F R
:RPQ_CAM ! RP_OCAM F K 10000 V UI_NUM C R
:RPQ_TRN ! RP_OTURN F UI_NUM C R
:RPQ_PLA ! RP_OPLANT F K 10000 V UI_NUM C R
:RPQ_MAP ! RP_OMAP F K 3 < RP_MAPN A F R
:RPQ_COL ! RP_OCOL F K 3 < RP_COLN A F R
:RPQ_QUI ! RP_QUIET F K 3 < RP_YESNO A F R
:RP_KEYT                            # (key -- text)
  RP_NOTE3 UI_NEW C
  D K 9 E RPY_TAB *
  UI_ADDC C RP_NOTE3 R
:RPY_TAB
  ! &"Tab" UI_ADD C RP_NOTE3 R

:RP_PHELP
  &"Help" RP_HEAD C
  K 0
:RPL_L1                             # ( i )
  D K 3 < RP_HELPT A F D N RPL_E1 *
  K 0xF0F6FF RP_OUTL C
  K 1 A RPL_L1 B
:RPL_E1
  ! !
  RP_GAP C
  &"the map key can be changed at the bottom of Options" K 0x6A7398 RP_OUTL C R

:RP_PGAME
  &"Game" RP_HEAD C
  K 0
:RPG_L1                             # ( slot )
  D K 3 L N RPG_E1 *
  D RP_SLOTROW C
  K 1 A RPG_L1 B
:RPG_E1
  !
  RP_NOTE2 UI_NEW C &"load slot " UI_ADD C RP_SVSLOT F K 1 A UI_ADDN C
  RP_NOTE2 &"left and right pick the slot" RP_ROWPICK C
  &"other DNA" &"back to the three menus" RP_ROWPICK C
  RP_NGROWS C N RPG_E2 *
  AR_WONLINE C &"and the island is made again" RP_ROWPICK C
:RPG_E2
  &"quit" &"leave the island" RP_ROWPICK C
  RP_GAP C
  &"a save keeps your level, money, points and records; the island is made again"
    K 0x6A7398 RP_OUTL C
  &"from the same files of DNA, so the same save needs the same three files"
    K 0x6A7398 RP_OUTL C R
:RP_SLOTROW                         # (slot --)
  RP_NOTE2 UI_NEW C &"save in slot " UI_ADD C D K 1 A UI_ADDN C
  D K 3 < RP_SLV A F D N RPS_EMPTY *
  RP_NOTE3 UI_NEW C &"level " UI_ADD C UI_ADDN C &",  " UI_ADD C
  K 6 < RP_SWHO A UI_ADD C
  RP_NOTE2 RP_NOTE3 RP_ROWPICK B
:RPS_EMPTY
  ! ! RP_NOTE2 &"empty" RP_ROWPICK B
:RP_ROWPICK                         # (label text --)
  RP_ROWHERE C
  RP_ROWINK C RP_TI T
  Z RP_PX F RP_PY F RP_TI F RP_PUT C
  RP_PX F RP_TS F K 200 M A RP_PY F K 0xA0A8C8 RP_PUT C
  RP_PY F RP_TS F RP_LINE M A RP_PY T
  RP_RN F K 1 A RP_RN T R

:RP_PBAG
  &"Bag" RP_HEAD C
  &"bases" IT_BASES C RP_PAIRN C
  RP_NOTE3 UI_NEW C
  K 0 RP_BASEHOW C K 1 RP_BASEHOW C K 2 RP_BASEHOW C K 3 RP_BASEHOW C
  &"  T C A G" RP_NOTE3 RP_PAIR C
  &"ATP" RP_ATP F RP_PAIRN C
  RP_GAP C
  K 0 RP_RN T                       # the first row: make a thing out of three bases
  RP_ROWHERE C
  RP_NOTE2 UI_NEW C &"make " UI_ADD C IT_MAKENAME C UI_ADD C &" = " UI_ADD C
  IT_MAKELET C UI_ADDC C &"  " UI_ADD C IT_MAKEWHAT C UI_ADD C
  RP_NOTE2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  IT_SHOPROWS C N RPB_NOSHOP *
  RP_GAP C
  RP_NOTE3 UI_NEW C &"the shop of gene " UI_ADD C IT_SHOPC F K 1 A UI_ADDN C
  &"  (S sells what you hold)" UI_ADD C
  RP_NOTE3 K 0x8A93B8 RP_OUTL C
  K 0 RP_BI T
:RPB_SHOP
  RP_BI F IT_SHOPROWS C L N RPB_SE *
  RP_ROWHERE C
  RP_BI F RP_SHOPLINE C
  RP_RN F K 1 A RP_RN T
  RP_BI F K 1 A RP_BI T
  RPB_SHOP B
:RPB_SE
  RP_GAP C
:RPB_NOSHOP
  K 0 RP_BI T
:RPB_HELD                           # what you carry
  RP_BI F IT_NHELD C L N RPB_HE *
  RP_ROWHERE C
  RP_BI F IT_HELDAT C RP_BAGLINE C
  RP_RN F K 1 A RP_RN T
  RP_BI F K 1 A RP_BI T
  RPB_HELD B
:RPB_HE
  IT_NWORNS C N RPB_NONE *
  RP_GAP C
  &"worn" K 0x8A93B8 RP_OUTL C
  K 0 RP_BI T
:RPB_WORN
  RP_BI F IT_NWORNS C L N RPB_WE *
  RP_ROWHERE C
  RP_BI F IT_WORNIDX C RP_WORNLINE C
  RP_RN F K 1 A RP_RN T
  RP_BI F K 1 A RP_BI T
  RPB_WORN B
:RPB_WE
  R
:RPB_NONE
  RP_GAP C
  &"nothing worn yet" K 0x6A7398 RP_OUTL C R
:RP_SHOPLINE                        # (i --)  one thing the shop keeps, as a row
  IT_SHOPTYPE C
  RP_NOTE2 UI_NEW C
  D IT_PRICE C UI_ADDN C &" ATP  " UI_ADD C
  D IT_NAME C UI_ADD C &"   " UI_ADD C
  IT_WHAT C UI_ADD C
  RP_NOTE2 RP_ROWINK C RP_OUTL B
:RP_BASEHOW                         # (base --)  one base and how many of it
  D IT_BASEN A FETCH8 UI_ADDC C
  IT_BASEHAS C UI_ADDN C &" " UI_ADD B
:RP_BAGLINE                         # (type --)  one thing you carry, as a row
  RP_NOTE2 UI_NEW C
  D IT_HAS C UI_ADDN C &" x " UI_ADD C
  D IT_NAME C UI_ADD C &"   " UI_ADD C
  D IT_WHAT C UI_ADD C
  D IT_CLASS C N RPB_L1 *
  &"  " UI_ADD C IT_AMOUNT C UI_ADDN C RPB_L2 B
:RPB_L1
  !
:RPB_L2
  RP_NOTE2 RP_ROWINK C RP_OUTL B
:RP_WORNLINE                        # (slot --)  one thing you wear, as a row
  RP_NOTE2 UI_NEW C
  D IT_SLOTNAME C UI_ADD C &": " UI_ADD C
  IT_WORNAT C D K 0 L RPW_L1 *
  D IT_NAME C UI_ADD C &"  +" UI_ADD C IT_AMOUNT C UI_ADDN C RPW_L2 B
:RPW_L1
  ! &"nothing" UI_ADD C
:RPW_L2
  RP_NOTE2 RP_ROWINK C RP_OUTL B

:RP_PSOON
  RP_TAB F K 3 < RP_TABN A F RP_HEAD C
  RP_TAB F K 3 < RP_SOON A F K 0x8A93B8 RP_OUTL C
  RP_GAP C
  &"it comes with its own step of the game" K 0x6A7398 RP_OUTL C R

# ---------------------------------------------------------------------
# your creature, turning
# ---------------------------------------------------------------------
:RP_PORTRAIT                        # (x y --)
  K 0 AN_HERE C
  AN_PI F AN_I_NC A F N RPO_R2 *
  RP_PTY T RP_PTX T
  G3_W F { G3_H F { G3_PIT F { G3_CX F { G3_CY F {
  RP_TS F K 132 M G3_W T  RP_TS F K 148 M G3_H T
  G3_W F K 2 < G3_PIT T  G3_W F K 1 > G3_CX T  G3_H F K 1 > G3_CY T
  K 0 K 0 K 0 G3_FOG C
  K 1 G3_BOTH T
  G3_BEGIN C
  K 0  K 104858 RP_PORTD K 13107 G3_MUL C A  RP_PORTD ~  K 0 K -22 K 0 G3_CAMERA C
  K 0 AN_SHAPE C
  K 0 K 0 K 0  RP_SPIN F ~  K 0 K 0 K 65536 G3_PLACE C
  AN_DRAW C
  G3_WORLD C
  K 0 G3_BOTH T
  G3_DONE C G3_VIEW F RP_PTX F RP_PTY F G3_W F G3_H F BLIT
  } G3_CY T } G3_CX T } G3_PIT T } G3_H T } G3_W T
  IS_SKY C
  R
:RPO_R2
  ! ! R

.align 8
:RP_PAGES .quad RP_PYOU RP_PDNA RP_PBAG RP_PSKILL QU_PAGE PT_PAGE
          .quad CE_PAGE TV_PAGE RP_PMAP RP_PSOON RP_PRECS RP_POPTS RP_PHELP RP_PGAME
:RP_TABN  .quad RP_TN0 RP_TN1 RP_TN2 RP_TNS RP_TN3 RP_TN4
          .quad RP_TN5 RP_TNH RP_TN6 RP_TN7 RP_TN8 RP_TN9 RP_TN10 RP_TN11
:RP_SOON  .quad RP_SO0 RP_SO0 RP_SO2 RP_SO0 RP_SO3 RP_SO4
          .quad RP_SO5 RP_SOH RP_SO0 RP_SO7 RP_SO0 RP_SO0 RP_SO0 RP_SO0
:RP_TSHAD .quad 0x140E28 0x4A2A6E
:RP_SHAD2 .quad 0x8A93B8 0xFF2BD6
:RP_TINK  .quad 0xA0A8C8 0xF0F6FF
:RP_STATN .quad RP_SN0 RP_SN1 RP_SN2 RP_SN3 RP_SN4
:RP_STATW .quad RP_SW0 RP_SW1 RP_SW2 RP_SW3 RP_SW4
:RP_OPTN  .quad RP_ON0 RP_ON1 RP_ON2 RP_ON3 RP_ON4 RP_ON5 RP_ON6
          .quad RP_ON7 RP_ON8 RP_ON9 RP_ON10 RP_ON11 RP_ON12 RP_ON13
:RP_OPTH  .quad RP_OH0 RP_OH1 RP_OH2 RP_OH3 RP_OH4 RP_OH5 RP_OH6
          .quad RP_OH7 RP_OH8 RP_OH9 RP_OH10 RP_OH11 RP_OH12 RP_OH13
:RP_YESNO .quad RP_NO1 RP_YES1
:RP_DIFFN .quad RP_DF0 RP_DF1 RP_DF2
:RP_SPEEDN .quad RP_SP0 RP_SP1 RP_SP2
:RP_TEXTN .quad RP_TX0 RP_TX1 RP_TXL
:RP_MAPN  .quad RP_MP0 RP_MP1 RP_MP2
:RP_COLN  .quad RP_CL0 RP_CL1 RP_CL2 RP_CL3
:RP_HELPT .quad RP_HP0 RP_HP1 RP_HP2 RP_HP3 RP_HP4
          .quad RP_HP5 RP_HP6 RP_HP7 RP_HP8 RP_HP9
          .quad RP_HP10 RP_HP11 RP_HP12 RP_HP13 RP_HP14 0
:RP_AKEY  .quad 77                  # the key for the map, which Options can change
:RP_OUT   .quad 0
:RP_OPEN  .quad 0                  # 1 while the info screen is up
:RP_FRESH .quad 0
:RP_GRAB  .quad 0
:RP_SPIN  .quad 0
:RP_RN    .quad 0
:RP_PX    .quad 0
:RP_PY    .quad 0
:RP_ROWY  .quad 0
:RP_PTX   .quad 0
:RP_PTY   .quad 0
:RP_TC    .quad 0
:RP_TI    .quad 0
:RP_TW    .quad 0
:RP_TH    .quad 0
:RP_TBX   .quad 0
:RP_TBY   .quad 0
:RP_MX    .quad 0
:RP_MY    .quad 0
:RP_MY2   .quad 0
:RP_MD    .quad 1
:RP_BROW  .quad 0
:RP_SKB   .quad 0
:RP_SKI   .quad 0
:RP_BAGROW .quad 0
:RP_BI    .quad 0
:RP_SLV   .zero 24
:RP_SATP  .zero 24
:RP_SWHO  .zero 192
:RP_NOTE2 .zero 200
:RP_NOTE3 .zero 120
:RP_TN0 .string "You"
:RP_TN1 .string "DNA"
:RP_TN2 .string "Bag"
:RP_TN3 .string "Quests"
:RP_TN4 .string "Pets"
:RP_TN5 .string "Cell"
:RP_TNH .string "Home"
:RP_TN6 .string "Map"
:RP_TN7 .string "Book"
:RP_TN8 .string "Records"
:RP_TN9 .string "Options"
:RP_TN10 .string "Help"
:RP_TN11 .string "Game"
:RP_TNS .string "Skills"
:RP_SO0 .string "nothing here yet"
:RP_SO2 .string "what you carry: it begins with the things there are to find"
:RP_SO3 .string "what the creatures of the cities ask of you"
:RP_SO4 .string "the animals that walk with you"
:RP_SO5 .string "the cell that makes ATP while you walk"
:RP_SO7 .string "every creature, plant and thing you have met"
:RP_SOH .string "your own house, and the roads between the cities"
:RP_SN0 .string "health"
:RP_SN1 .string "armour"
:RP_SN2 .string "power"
:RP_SN3 .string "speed"
:RP_SN4 .string "sting"
:RP_SW0 .string "60, and 1 for every 10 amino acids"
:RP_SW1 .string "glycine, alanine and serine over 15 %"
:RP_SW2 .string "10, and half the charged ones"
:RP_SW3 .string "50, less its length, plus F W Y"
:RP_SW4 .string "the cysteine in it; 4 or more stings"
:RP_ON0 .string "sound"
:RP_ON1 .string "music"
:RP_ON2 .string "difficulty"
:RP_ON3 .string "peaceful"
:RP_ON4 .string "battle speed"
:RP_ON5 .string "text size"
:RP_ON6 .string "camera"
:RP_ON7 .string "turning"
:RP_ON8 .string "plants"
:RP_ON9 .string "map"
:RP_ON10 .string "colours"
:RP_ON11 .string "rows hidden"
:RP_ON12 .string "the map key"
:RP_ON13 .string "one life"
:RP_OH0 .string "0 to 10"
:RP_OH1 .string "0 to 10"
:RP_OH2 .string "how hard the fights are"
:RP_OH3 .string "nothing attacks you"
:RP_OH4 .string "how long a turn is shown"
:RP_OH5 .string "of all the writing"
:RP_OH6 .string "how far behind you it is"
:RP_OH7 .string "percent"
:RP_OH8 .string "how far they are drawn in full"
:RP_OH9 .string "in the corner while you walk"
:RP_OH10 .string "for colour-blind players"
:RP_OH11 .string "no life or ATP over the picture"
:RP_OH12 .string "Enter, then the key you want"
:RP_OH13 .string "a fight you lose ends the game"
:RP_NO1 .string "no"
:RP_YES1 .string "yes"
:RP_DF0 .string "gentle"
:RP_DF1 .string "even"
:RP_DF2 .string "hard"
:RP_SP0 .string "slow"
:RP_SP1 .string "even"
:RP_SP2 .string "quick"
:RP_TX0 .string "small"
:RP_TX1 .string "even"
:RP_TXL .string "large"
:RP_MP0 .string "off"
:RP_MP1 .string "small"
:RP_MP2 .string "large"
:RP_CL0 .string "the usual"
:RP_CL1 .string "red-green"
:RP_CL2 .string "green-red"
:RP_CL3 .string "blue-yellow"
:RP_HP0 .string "up down (W S)   walk, and back"
:RP_HP1 .string "left right (A D)   turn"
:RP_HP2 .string "Shift   run,  R   always run"
:RP_HP3 .string "+ -   the camera nearer and farther"
:RP_HP4 .string "M   the map in the corner"
:RP_HP5 .string "N   the island's clock three hours on,  P  pick the field you stand in"
:RP_HP6 .string "H   hide the rows over the picture"
:RP_HP7 .string "Tab   this screen,  [ ]  its tabs"
:RP_HP8 .string "F   fight what you stand by"
:RP_HP9 .string "in a fight: 1-4 a move,  I  a thing,  R  run"
:RP_HP10 .string "in the Bag: S sells, in a city"
:RP_HP11 .string "E   wade into the water,  J  glide, if your gene has wings"
:RP_HP12 .string "K   cast a line into the water,  O  sow the field you stand in"
:RP_HP13 .string "C   down into the cave under the city,  B  into its arena"
:RP_HP14 .string "Q or Esc   quit"
