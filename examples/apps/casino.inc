# casino.inc -- the house at the edge of a gene city.  Five games, all of them
# played with ATP and nothing else, all of them built out of DNA: three bases
# on a reel, amino acids dealt as cards, a wheel of all sixty-four codons, four
# creatures over a field, and the GC of a window of the gene you are playing.
#
# Every game pays at about 94 in the 100 over a long night, and every payout is
# on the screen before you stake anything.  The house takes ATP, which the cell
# makes while you walk, so a bad night costs time and never money.
#
#   CA_START   (--)             a new game
#   CA_HOUSE   (--)             the casino, until you walk out of it
#   CA_PAY     (quarters --)    win bet * quarters / 4, and say so
#   CA_LOSE    (--)             the stake is gone
#
# It needs ui.inc for the screen, play.inc for the dice, rpg.inc for the purse
# and fasta.inc for the sequence the last game reads.

.const CA_MIN    10                 # the smallest stake
.const CA_MAX    200                # and the house limit
.const CA_STEP   10
.const CA_NGAME  5
.const CA_WIN    100                # bases in a window of the GC game
.const CA_HOLD   12                 # cards one hand can hold

:CA_START                           # (--)
  K 0 CA_ON T  K 0 CA_GAME T  CA_MIN CA_BET T
  K 0 CA_WON T  K 0 CA_UP T  K 0 CA_DOWN T  K 0 CA_PLAYED T R

:CA_HERE                            # (-- flag)  a city has a house as well as a school
  IT_SHOPC F K 0 L N R   # (>= 0: the city of gene 0 is a city too)

# ---------------------------------------------------------------------
# the room
# ---------------------------------------------------------------------
:CA_HOUSE                           # (--)
  K 1 CA_ON T  K 0 CA_OUT T  K 1 CA_FRESH T
  K 0 CA_GAME T  K 0 CA_PH T
  K 0 CA_MSG STORE8
  IT_SHOPC F K 0 MAX CA_CITY T
:CA_L
  CA_KEYS C
  CA_OUT F CA_E *
  UI_SIZED C N CA_L0 *
  UI_FIT C K 1 CA_FRESH T
:CA_L0
  CA_FRESH F N CA_L1 *
  K 0 CA_FRESH T CA_PAGE C
  FRAMES F K 1 A FRAMES T
:CA_L1
  K 4 PL_TICKS C !
  CA_L B
:CA_E
  K 0 CA_ON T  K 0 CA_FRESH T
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:CA_SAY                             # (text --)  the line under the game
  CA_MSG UI_NEW C UI_ADD C R

:CA_STAKE                           # (-- ok)  take the stake, if you have it
  RP_ATP F CA_BET F L CA_ST_NO *
  RP_ATP F CA_BET F S RP_ATP T
  CA_BET F CA_DOWN F A CA_DOWN T
  CA_PLAYED F K 1 A CA_PLAYED T
  K 1 R
:CA_ST_NO
  &"you have not the ATP for that stake" CA_SAY C
  K 0 R

:CA_PAY                             # (quarters --)  what the stake comes back as
  CA_BET F M K 4 V D CA_WON T
  D CA_UP F A CA_UP T
  RP_ATP F A RP_ATP T R

:CA_LOSE                            # (--)
  K 0 CA_WON T R

:CA_BETUP                           # (n --)  the stake, between the floor and the house limit
  CA_STEP M CA_BET F A CA_MIN MAX CA_MAX MIN CA_BET T R

# ---------------------------------------------------------------------
# 1  the slots: three bases on three reels
# ---------------------------------------------------------------------
:CA_SPIN                            # (--)
  CA_STAKE C N CA_SP_NO *
  K 4 PL_RND C CA_R0 T
  K 4 PL_RND C CA_R1 T
  K 4 PL_RND C CA_R2 T
  CA_R0 F CA_R1 F E CA_R1 F CA_R2 F E P N CA_SP_1 *
  K 40 CA_PAY C                     # three the same: ten times the stake
  &"three of a kind." CA_SAY C
  K 1 CA_PH T R
:CA_SP_1
  CA_R0 F K 2 E CA_R1 F K 0 E P CA_R2 F K 3 E P N CA_SP_2 *
  K 80 CA_PAY C                     # A T G, the start codon: twenty times
  &"ATG.  The start codon pays twenty." CA_SAY C
  K 1 CA_PH T R
:CA_SP_2
  CA_LOSE C
  &"nothing there.  Enter spins again." CA_SAY C
  K 1 CA_PH T R
:CA_SP_NO
  R

# ---------------------------------------------------------------------
# 2  blackjack, dealt in amino acids
# ---------------------------------------------------------------------
:CA_CARD                            # (-- card)  an amino acid, 0..19
  K 20 PL_RND C R
:CA_VALUE                           # (card -- value)  its mass over fifteen
  K 3 < CA_MASS A F K 15 V R
:CA_HAND                            # (which -- total)  0 you, 1 the house
  D CA_HN C Z CA_HP C               # ( n addr )
  K 0 Z                             # ( n sum addr )
:CA_HA_L
  @ D N CA_HA_E *                   # ( sum addr n )
  K 1 S @ @                         # ( n sum addr )
  D F CA_VALUE C @ A Z              # ( n sum' addr )
  K 8 A
  CA_HA_L B
:CA_HA_E
  ! ! R
:CA_HP                              # (which -- addr)
  N N K 7 < CA_YOU A R
:CA_HN                              # (which -- how many cards)
  N N K 3 < CA_NC A F R
:CA_DEAL1                           # (which --)  one more card to that hand
  D CA_HN C CA_HOLD L N CA_D1_E *
  D D CA_HN C K 3 < Z CA_HP C A     # ( which addr )
  CA_CARD C Z T
  D CA_HN C K 1 A U N N K 3 < CA_NC A T
:CA_D1_E
  ! R

:CA_BJ                              # (--)  a new hand
  CA_STAKE C N CA_BJ_NO *
  K 0 CA_NC T  K 0 CA_NC K 8 A T
  K 0 CA_DEAL1 C  K 1 CA_DEAL1 C  K 0 CA_DEAL1 C  K 1 CA_DEAL1 C
  K 1 CA_PH T
  K 0 CA_HAND C K 21 E N CA_BJ_1 *
  K 10 CA_PAY C                     # twenty-one on two cards: two and a half times the stake
  &"twenty-one, dealt.  Two and a half times the stake." CA_SAY C
  K 3 CA_PH T R
:CA_BJ_1
  &"H for another card, S to stand." CA_SAY C R
:CA_BJ_NO
  R

:CA_HIT                             # (--)
  CA_PH F K 1 E N CA_HI_E *
  K 0 CA_DEAL1 C
  K 0 CA_HAND C K 21 G N CA_HI_1 *
  CA_LOSE C
  &"too much.  The hand is bust." CA_SAY C
  K 3 CA_PH T R
:CA_HI_1
  &"H for another card, S to stand." CA_SAY C R
:CA_HI_E
  R

:CA_STAND                           # (--)
  CA_PH F K 1 E N CA_SD_E *
  K 2 CA_PH T
:CA_SD_L                            # the house draws to seventeen
  K 1 CA_HAND C K 17 L N CA_SD_D *
  K 1 CA_DEAL1 C
  CA_SD_L B
:CA_SD_D
  K 1 CA_HAND C K 21 G CA_SD_WIN *
  K 0 CA_HAND C K 1 CA_HAND C G CA_SD_WIN *
  K 0 CA_HAND C K 1 CA_HAND C E CA_SD_PUSH *
  CA_LOSE C
  &"the house has it." CA_SAY C
  K 3 CA_PH T R
:CA_SD_WIN
  K 8 CA_PAY C
  &"you have it: twice the stake." CA_SAY C
  K 3 CA_PH T R
:CA_SD_PUSH
  K 4 CA_PAY C
  &"a tie.  The stake comes back." CA_SAY C
  K 3 CA_PH T R
:CA_SD_E
  R

# ---------------------------------------------------------------------
# 3  roulette on the sixty-four codons
# ---------------------------------------------------------------------
:CA_NCOD                            # (card -- how many codons make it)
  CA_CARDN T
  K 0 CA_CI T  K 0 CA_CN T
:CA_NC_L
  CA_CI F K 64 L N CA_NC_E *
  CA_CI F SC_AA C SC_AAIX C CA_CARDN F E N CA_NC_1 *
  CA_CN F K 1 A CA_CN T
:CA_NC_1
  CA_CI F K 1 A CA_CI T CA_NC_L B
:CA_NC_E
  CA_CN F R
:CA_ODDS                            # (-- quarters the chosen bet pays)
  CA_KIND F N CA_OD_0 *
  CA_KIND F K 1 E CA_OD_1 *
  K 15 R                            # the first base: 3.75 times
:CA_OD_0
  K 200 R                           # that very codon: 50 times
:CA_OD_1
  CA_PICK F SC_AA C SC_AAIX C CA_NCOD C K 1 MAX
  K 240 Z V R                       # its amino acid: 60 times over how many codons make it

:CA_WHEEL                           # (--)
  CA_STAKE C N CA_WH_NO *
  K 64 PL_RND C CA_BALL T
  K 1 CA_PH T
  CA_KIND F N CA_WH_0 *
  CA_KIND F K 1 E CA_WH_1 *
  CA_BALL F K 16 V CA_PICK F K 16 V E CA_WH_YES *
  CA_WH_NO1 B
:CA_WH_0
  CA_BALL F CA_PICK F E CA_WH_YES *
  CA_WH_NO1 B
:CA_WH_1
  CA_BALL F SC_AA C CA_PICK F SC_AA C E CA_WH_YES *
:CA_WH_NO1
  CA_LOSE C
  &"not this time." CA_SAY C R
:CA_WH_YES
  CA_ODDS C CA_PAY C
  &"it comes up." CA_SAY C R
:CA_WH_NO
  R

# ---------------------------------------------------------------------
# 4  the races: four creatures over a field
# ---------------------------------------------------------------------
:CA_FIELD                           # (--)  four runners, with speeds of their own
  K 0
:CA_FD_L                            # ( i )
  D K 4 L N CA_FD_E *
  D K 3 < CA_SPD A  K 9 PL_RND C K 2 A  Z T
  K 1 A CA_FD_L B
:CA_FD_E
  ! K 0 CA_BALL T R
:CA_TOTSPD                          # (-- sum)
  K 0 K 0
:CA_TS_L                            # ( sum i )
  D K 4 L N CA_TS_E *
  D K 3 < CA_SPD A F @ A Z
  K 1 A CA_TS_L B
:CA_TS_E
  ! R
:CA_RODDS                           # (i -- quarters it pays)
  K 3 < CA_SPD A F K 1 MAX
  CA_TOTSPD C K 376 M Z V R         # four times the field, less the house's six in a hundred

:CA_RUN                             # (--)
  CA_STAKE C N CA_RU_NO *
  CA_TOTSPD C PL_RND C CA_CN T      # a runner is drawn by its speed
  K 0 CA_CI T
:CA_RU_L
  CA_CI F K 3 L N CA_RU_E *         # whatever is left over is the fourth runner's
  CA_CN F CA_CI F K 3 < CA_SPD A F L CA_RU_E *
  CA_CN F CA_CI F K 3 < CA_SPD A F S CA_CN T
  CA_CI F K 1 A CA_CI T
  CA_RU_L B
:CA_RU_E
  CA_CI F CA_BALL T
  K 1 CA_PH T
  CA_BALL F CA_PICK F E N CA_RU_NO1 *
  CA_PICK F CA_RODDS C CA_PAY C
  &"your runner comes home first." CA_SAY C R
:CA_RU_NO1
  CA_LOSE C
  &"another one had it." CA_SAY C R
:CA_RU_NO
  R

# ---------------------------------------------------------------------
# 5  higher or lower, on the GC of a window
# ---------------------------------------------------------------------
:CA_GCAT                            # (-- percent)  the GC of a window of the gene
  FA_LEN F CA_WIN S K 1 MAX PL_RND C CA_AT T
  K 0 CA_GC T
  K 0 CA_I T
:CA_GC_L
  CA_I F CA_WIN L N CA_GC_E *
  FA_SEQ CA_AT F A CA_I F A FETCH8 K 1 P    # C is 1 and G is 3: the low bit is GC
  CA_GC F A CA_GC T
  CA_I F K 1 A CA_I T
  CA_GC_L B
:CA_GC_E
  CA_GC F K 100 M CA_WIN V R

:CA_HILO                            # (which --)  0 higher, 1 lower
  CA_STAKE C N CA_HL_NO *
  CA_GCAT C CA_GC2 T
  K 1 CA_PH T
  CA_GC2 F CA_GC1 F E CA_HL_SAME *
  CA_GC2 F CA_GC1 F G Z E CA_HL_LOSE *   # it went the way you did not say: you lose
  K 15 CA_PAY C
  &"right." CA_SAY C
  CA_GC2 F CA_GC1 T R
:CA_HL_SAME
  ! K 4 CA_PAY C
  &"the same to the percent: the stake comes back." CA_SAY C
  CA_GC2 F CA_GC1 T R
:CA_HL_LOSE
  CA_LOSE C
  &"no." CA_SAY C
  CA_GC2 F CA_GC1 T R
:CA_HL_NO
  ! R

# ---------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------
:CA_KEYS                            # CA_KEYN counts keys that have been handled to the end:
  CA_DID F CA_KEYN F A CA_KEYN T    # whatever came in last time round is finished now, which is
  K 0 CA_DID T                      # what lets a test look at the table between two plays
  UI_KEY C
  D K -1 E CA_K_E *
  K 1 CA_DID T
  D K 27 E CA_K_BACK *
  D K 'Q' E U K 'q' E O CA_K_OUT *
  D K '+' E U K '=' E O CA_K_UP *
  D K '-' E CA_K_DOWN *
  D K 10 E U K 13 E O U K 32 E O CA_K_GO *
  D K 'H' E U K 'h' E O CA_K_H *
  D K 'S' E U K 's' E O CA_K_S *
  D K 'L' E U K 'l' E O CA_K_LOW *
  D K 1001 E CA_K_PREV *  D K 1002 E CA_K_NEXT *
  D K '1' S K 5 ULT CA_K_NUM *
  ! CA_KEYS B
:CA_K_E
  ! R
:CA_K_OUT
  ! K 1 CA_OUT T R
:CA_K_BACK                          # Esc: out of a game, then out of the house
  ! CA_GAME F N CA_K_OUT1 *
  K 0 CA_GAME T  K 0 CA_PH T  K 0 CA_MSG STORE8
  K 1 CA_FRESH T  CA_KEYS B
:CA_K_OUT1
  K 1 CA_OUT T R
:CA_K_UP
  ! K 1 CA_BETUP C K 1 CA_FRESH T CA_KEYS B
:CA_K_DOWN
  ! K -1 CA_BETUP C K 1 CA_FRESH T CA_KEYS B
:CA_K_NUM
  K '1' S                           # ( i )
  CA_GAME F N CA_KN_PICK *
  CA_GAME F K 3 E CA_KN_KIND *
  CA_GAME F K 4 E CA_KN_RUNNER *
  ! CA_KEYS B
:CA_KN_PICK                         # in the hall, a number is a game
  K 1 A CA_GAME T  K 0 CA_PH T
  K 0 CA_MSG STORE8
  CA_GAME F K 3 E CA_KN_P3 *
  CA_GAME F K 4 E CA_KN_P4 *
  CA_GAME F K 5 E CA_KN_P5 *
  CA_KN_E B
:CA_KN_P3
  K 0 CA_KIND T  K 0 CA_PICK T  CA_KN_E B
:CA_KN_P4
  CA_FIELD C  K 0 CA_PICK T  CA_KN_E B
:CA_KN_P5
  CA_GCAT C CA_GC1 T  K 0 CA_GC2 T
:CA_KN_E
  K 1 CA_FRESH T  CA_KEYS B
:CA_KN_KIND                         # at the wheel, a number is the kind of bet
  D K 3 L N CA_KK_E *
  CA_KIND T  K 1 CA_FRESH T  CA_KEYS B
:CA_KK_E
  ! CA_KEYS B
:CA_KN_RUNNER                       # at the races, a number is a runner
  CA_PICK T  K 1 CA_FRESH T  CA_KEYS B
:CA_K_PREV
  ! CA_GAME F K 3 E N CA_KP_E *
  CA_PICK F K 1 S K 63 P CA_PICK T  K 1 CA_FRESH T
:CA_KP_E
  CA_KEYS B
:CA_K_NEXT
  ! CA_GAME F K 3 E N CA_KN_E2 *
  CA_PICK F K 1 A K 63 P CA_PICK T  K 1 CA_FRESH T
:CA_KN_E2
  CA_KEYS B
:CA_K_H                             # blackjack: another card.  High, at the last game
  ! CA_GAME F K 2 E CA_KH_BJ *
  CA_GAME F K 5 E CA_KH_HI *
  CA_KEYS B
:CA_KH_BJ
  CA_HIT C K 1 CA_FRESH T CA_KEYS B
:CA_KH_HI
  K 0 CA_HILO C K 1 CA_FRESH T CA_KEYS B
:CA_K_S
  ! CA_GAME F K 2 E N CA_KS_E *
  CA_STAND C K 1 CA_FRESH T
:CA_KS_E
  CA_KEYS B
:CA_K_LOW
  ! CA_GAME F K 5 E N CA_KL_E *
  K 1 CA_HILO C K 1 CA_FRESH T
:CA_KL_E
  CA_KEYS B
:CA_K_GO                            # Enter: play the game you are in
  !
  CA_GAME F N CA_KG_E *
  CA_GAME F K 1 E CA_KG_1 *
  CA_GAME F K 2 E CA_KG_2 *
  CA_GAME F K 3 E CA_KG_3 *
  CA_GAME F K 4 E CA_KG_4 *
:CA_KG_E
  CA_KEYS B
:CA_KG_1
  CA_SPIN C K 1 CA_FRESH T CA_KEYS B
:CA_KG_2
  CA_PH F D K 1 E Z K 2 E O CA_KG_E *      # a hand is already out
  CA_BJ C K 1 CA_FRESH T CA_KEYS B
:CA_KG_3
  CA_WHEEL C K 1 CA_FRESH T CA_KEYS B
:CA_KG_4
  CA_RUN C K 1 CA_FRESH T CA_KEYS B

# ---------------------------------------------------------------------
# the screen
# ---------------------------------------------------------------------
:CA_PUT                             # (text x y rgb --)
  K -1 CA_TS F GTEXTS R
:CA_LINE                            # (text rgb --)
  CA_PX F CA_PY F @ CA_PUT C
  CA_PY F CA_TS F K 16 M A CA_PY T R
:CA_GAP
  CA_PY F CA_TS F K 8 M A CA_PY T R
:CA_ADDBASE                         # (code --)
  SC_BASE C UI_ADDC C R
:CA_ADDAA                           # (card --)  its three-letter name
  SC_ADDAAIX B

:CA_PAGE
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX CA_TS T
  K 0 K 0 UI_W F UI_H F K 0x080412 FILLRECT
  CA_TS F K 80 M CA_PX T
  &"THE HOUSE" CA_PX F CA_TS F K 14 M K 0xF0F6FF K -1 CA_TS F K 2 M GTEXTS
  CA_NOTE UI_NEW C &"of gene " UI_ADD C CA_CITY F K 1 A UI_ADDN C
    &"      your ATP " UI_ADD C RP_ATP F UI_ADDN C
    &"      stake " UI_ADD C CA_BET F UI_ADDN C &"   + and - change it" UI_ADD C
  CA_NOTE CA_PX F CA_TS F K 40 M K 0xFFE45E CA_PUT C
  CA_PX F CA_TS F K 72 M CA_PY T
  CA_GAME F N CA_PG_HALL *
  CA_GAME F K 1 S K 3 < CA_GNAME A F K 0xFF2BD6 CA_LINE C
  CA_GAME F K 1 S K 3 < CA_GODDS A F K 0x8A93B8 CA_LINE C
  CA_GAP C
  CA_GAME F K 1 E CA_PG_1 *
  CA_GAME F K 2 E CA_PG_2 *
  CA_GAME F K 3 E CA_PG_3 *
  CA_GAME F K 4 E CA_PG_4 *
  CA_PG_5 B

:CA_PG_HALL
  &"Five games, and every one of them pays in ATP alone." K 0xF0F6FF CA_LINE C
  CA_GAP C
  K 0
:CA_PH_L                            # ( i )
  D CA_NGAME L N CA_PH_E *
  CA_NOTE UI_NEW C D K 1 A UI_ADDN C &"   " UI_ADD C
  D K 3 < CA_GNAME A F UI_ADD C
  CA_NOTE K 0xF0F6FF CA_LINE C
  CA_NOTE UI_NEW C &"     " UI_ADD C D K 3 < CA_GODDS A F UI_ADD C
  CA_NOTE K 0x8A93B8 CA_LINE C     # the odds go under the name: a line of 80 holds them both
  K 1 A CA_PH_L B
:CA_PH_E
  !
  CA_GAP C
  CA_NOTE UI_NEW C &"you have staked " UI_ADD C CA_DOWN F UI_ADDN C
    &" ATP in here, and taken " UI_ADD C CA_UP F UI_ADDN C &" back" UI_ADD C
  CA_NOTE K 0x8A93B8 CA_LINE C
  CA_HINT B

:CA_PG_1                            # the slots
  CA_PH F N CA_P1_E *
  CA_NOTE UI_NEW C &"   " UI_ADD C
  CA_R0 F CA_ADDBASE C &"   " UI_ADD C
  CA_R1 F CA_ADDBASE C &"   " UI_ADD C
  CA_R2 F CA_ADDBASE C
  CA_NOTE CA_PX F CA_PY F K 0x39FF8E K -1 CA_TS F K 3 M GTEXTS
  CA_PY F CA_TS F K 40 M A CA_PY T
:CA_P1_E
  CA_MSGLINE B

:CA_PG_2                            # blackjack
  CA_NOTE UI_NEW C &"you   " UI_ADD C K 0 CA_SHOWHAND C
    &"   = " UI_ADD C K 0 CA_HAND C UI_ADDN C
  CA_NOTE K 0xF0F6FF CA_LINE C
  CA_NOTE UI_NEW C &"house " UI_ADD C
  CA_PH F K 1 E CA_P2_HIDE *
  K 1 CA_SHOWHAND C &"   = " UI_ADD C K 1 CA_HAND C UI_ADDN C
  CA_P2_E B
:CA_P2_HIDE
  K 1 CA_HP C F CA_ADDAA C &"  and one face down" UI_ADD C
:CA_P2_E
  CA_NOTE K 0xF0F6FF CA_LINE C
  CA_MSGLINE B
:CA_SHOWHAND                        # (which --)  its cards, into the note
  D CA_HN C CA_CN T
  CA_HP C CA_CP T
  K 0 CA_CI T
:CA_SH_L
  CA_CI F CA_CN F L N CA_SH_E *
  CA_CP F CA_CI F K 3 < A F CA_ADDAA C &" " UI_ADD C
  CA_CI F K 1 A CA_CI T
  CA_SH_L B
:CA_SH_E
  R

:CA_PG_3                            # the wheel
  CA_NOTE UI_NEW C &"your codon  " UI_ADD C CA_PICK F SC_ADDCODON C
    &"  (" UI_ADD C CA_PICK F SC_AA C SC_ADDAA C &")   up and down change it" UI_ADD C
  CA_NOTE K 0xF0F6FF CA_LINE C
  CA_NOTE UI_NEW C &"your bet  " UI_ADD C CA_KIND F K 3 < CA_KINDN A F UI_ADD C
    &"   pays " UI_ADD C CA_ODDS C K 4 V UI_ADDN C &" times   1 2 3 change it" UI_ADD C
  CA_NOTE K 0xFFE45E CA_LINE C
  CA_PH F N CA_P3_E *
  CA_NOTE UI_NEW C &"it came up  " UI_ADD C CA_BALL F SC_ADDCODON C
    &"  (" UI_ADD C CA_BALL F SC_AA C SC_ADDAA C &")" UI_ADD C
  CA_NOTE K 0x39FF8E CA_LINE C
:CA_P3_E
  CA_MSGLINE B

:CA_PG_4                            # the races
  K 0
:CA_P4_L                            # ( i )
  D K 4 L N CA_P4_E *
  CA_NOTE UI_NEW C
  D CA_PICK F E N CA_P4_1 *
  &" > " UI_ADD C CA_P4_2 B
:CA_P4_1
  &"   " UI_ADD C
:CA_P4_2
  D K 1 A UI_ADDN C &"  " UI_ADD C
  D K 3 < CA_RUNN A F UI_ADD C
  &"   speed " UI_ADD C D K 3 < CA_SPD A F UI_ADDN C
  &"   pays " UI_ADD C D CA_RODDS C K 4 V UI_ADDN C &" times the stake" UI_ADD C
  CA_NOTE K 0xF0F6FF CA_LINE C
  K 1 A CA_P4_L B
:CA_P4_E
  !
  CA_PH F N CA_P4_E2 *
  CA_NOTE UI_NEW C &"home first: " UI_ADD C CA_BALL F K 3 < CA_RUNN A F UI_ADD C
  CA_NOTE K 0x39FF8E CA_LINE C
:CA_P4_E2
  CA_MSGLINE B

:CA_PG_5                            # higher or lower
  CA_NOTE UI_NEW C &"this window of the gene is " UI_ADD C CA_GC1 F UI_ADDN C
    &"% GC" UI_ADD C
  CA_NOTE K 0xF0F6FF CA_LINE C
  CA_PH F N CA_P5_E *
  CA_NOTE UI_NEW C &"the next one was " UI_ADD C CA_GC2 F UI_ADDN C &"%" UI_ADD C
  CA_NOTE K 0x39FF8E CA_LINE C
:CA_P5_E
  CA_MSGLINE B

:CA_MSGLINE
  CA_GAP C
  CA_MSG FETCH8 N CA_ML_1 *
  CA_MSG K 0xFFE45E CA_LINE C
  CA_WON F N CA_ML_1 *
  CA_NOTE UI_NEW C &"you take " UI_ADD C CA_WON F UI_ADDN C &" ATP" UI_ADD C
  CA_NOTE K 0x39FF8E CA_LINE C
:CA_ML_1
  CA_HINT B

:CA_HINT
  CA_GAME F N CA_HN_1 *
  CA_GAME F K 1 S K 3 < CA_GKEYS A F
  CA_PX F UI_H F CA_TS F K 16 M S K 0x6A7398 CA_PUT C R
:CA_HN_1
  &"a number picks a game     + -  the stake     Esc  leave the house"
    CA_PX F UI_H F CA_TS F K 16 M S K 0x6A7398 CA_PUT C R

# ---------------------------------------------------------------------
:CA_GNAME .quad CA_GN0 CA_GN1 CA_GN2 CA_GN3 CA_GN4
:CA_GN0 .string "Codon slots"          :CA_GN1 .string "Blackjack, in amino acids"
:CA_GN2 .string "The wheel of 64"      :CA_GN3 .string "The creature races"
:CA_GN4 .string "Higher or lower, on GC"
:CA_GODDS .quad CA_GO0 CA_GO1 CA_GO2 CA_GO3 CA_GO4
:CA_GO0 .string "three the same pays 10, ATG pays 20"
:CA_GO1 .string "a card is an amino acid worth its mass over 15; 21 pays 2.5"
:CA_GO2 .string "a codon pays 50, its amino acid 60 over its codons, a base 3.75"
:CA_GO3 .string "four runners, and the odds are on the screen"
:CA_GO4 .string "say whether the next window has more GC: it pays 3.75"
:CA_GKEYS .quad CA_GK0 CA_GK1 CA_GK2 CA_GK3 CA_GK4
:CA_GK0 .string "Enter  spin        + -  the stake        Esc  back to the hall"
:CA_GK1 .string "Enter  a new hand    H  a card    S  stand    Esc  the hall"
:CA_GK2 .string "up down  the codon   1 2 3  the bet   Enter  spin   Esc  back"
:CA_GK3 .string "1 2 3 4  your runner       Enter  run       Esc  back to the hall"
:CA_GK4 .string "H  the next is higher      L  lower        Esc  back to the hall"
:CA_KINDN .quad CA_KN0 CA_KN1 CA_KN2
:CA_KN0 .string "that very codon"   :CA_KN1 .string "its amino acid"
:CA_KN2 .string "its first base"
:CA_RUNN  .quad CA_RN0 CA_RN1 CA_RN2 CA_RN3
:CA_RN0 .string "Helix"   :CA_RN1 .string "Sheet"   :CA_RN2 .string "Loop"   :CA_RN3 .string "Turn"
# the twenty amino acids, by the mass of the residue, in the order SC_LETTERS gives them
:CA_MASS  .quad 71 156 114 115 103 128 129 57 137 113
          .quad 113 128 131 147 97 87 101 186 163 99
:CA_KEYN  .quad 0
:CA_DID   .quad 0
:CA_ON    .quad 0
:CA_OUT   .quad 0
:CA_FRESH .quad 0
:CA_CITY  .quad 0
:CA_GAME  .quad 0
:CA_PH    .quad 0
:CA_BET   .quad 10
:CA_WON   .quad 0
:CA_UP    .quad 0
:CA_DOWN  .quad 0
:CA_PLAYED .quad 0
:CA_R0    .quad 0
:CA_R1    .quad 0
:CA_R2    .quad 0
:CA_PICK  .quad 0
:CA_KIND  .quad 0
:CA_BALL  .quad 0
:CA_GC1   .quad 0
:CA_GC2   .quad 0
:CA_GC    .quad 0
:CA_AT    .quad 0
:CA_I     .quad 0
:CA_TS    .quad 1
:CA_PX    .quad 0
:CA_PY    .quad 0
:CA_NC    .quad 0 0                 # cards in each hand
:CA_CN    .quad 0                   # scratch for the loops above
:CA_CI    .quad 0
:CA_CP    .quad 0
:CA_CARDN .quad 0
:CA_YOU   .zero 128                 # CA_HOLD cards, yours; the hands are 128 apart
:CA_THEM  .zero 128
:CA_SPD   .zero 32
:CA_MSG   .zero 192
:CA_NOTE  .zero 256
