# fight.inc -- the creatures of the island and the turn-based fights with them.  It comes
# after rpg.inc and rpginfo.inc.
#
#   FG_LEARN  (--)        after IS_ISLAND, while the landscape's bases are still loaded: every
#                         gene of the island becomes a kind of creature, with the numbers
#                         rpg.inc works out for its protein
#   FG_SOW    (--)        scatter them over the island, and a boss into every gene city
#   FG_TICK   (--)        once a tick: the beaten ones come back, and one you touch starts a fight
#   FG_SHOW   (--)        draw the ones near you, in the picture G3_WORLD is drawing
#   FG_ON     a battle is going on; FG_FIGHT runs it until it is over
#   FG_CARD   what an enemy is, before you fight it
#
# The creatures are the island's own genes, so each island has its own, and a gene's
# creature is as strong as that gene's protein (battle.aa's rules, as the hero's are).
# A fight is turn-based: the faster one moves first, and the moves are battle.aa's four.
# Farther from where you began, the creatures are of a higher level; at night the genes of
# the other strand come out instead.

.const FG_MAXK  12                  # kinds: this many of the island's genes, the longest first
.const FG_MAXF  40                  # how many walk about
.const FG_KBASE 0x7010000           # a kind's codons, 4096 bytes each
.const FG_KSZ   128                 # a kind's numbers
.const FG_FSZ   64                  # one of them on the island
.const FG_NEAR  26000               # how near it has to be to meet you
.const FG_BACK  3000                # ticks before a beaten one is there again
.const FG_LINES 5                   # rows of the log
.const FG_LOGW  128
# a kind
.const FK_NC    0
.const FK_AA    8
.const FK_HP    16
.const FK_ARM   24
.const FK_POW   32
.const FK_SPD   40
.const FK_STING 48
.const FK_TYPE  56
.const FK_GENE  64
.const FK_SEEN  72                  # 1 once you have met one: the Book
.const FK_NAME  80                  # 40 letters
# one on the island
.const FF_KIND  0
.const FF_LV    8
.const FF_X     16
.const FF_Z     24
.const FF_LIVE  32                  # 0 none, 1 there, 2 beaten and waiting
.const FF_WAIT  40
.const FF_BOSS  48
.const FF_NIGHT 56                  # 1: only at night
# a fighter in a battle: 0 is you, 1 the enemy
.const FW_MAX   0
.const FW_HP    8
.const FW_ARM   16
.const FW_POW   24
.const FW_SPD   32
.const FW_STING 40
.const FW_TYPE  48
.const FW_POIS  56
.const FW_DOSE  64
.const FW_BLIND 72
.const FW_SKIP  80
.const FW_USES  88
.const FW_AA    96
.const FW_LV    104
.const FW_NAME  112
.const FW_GUARD 120                 # turns of a Dodge left
.const FW_CHARGE 128                # 1: the next blow counts double
.const FW_SZ    144

# ---------------------------------------------------------------------
# the island's genes become the creatures that live on it
# ---------------------------------------------------------------------
:FG_LEARN                           # the longest genes of the island become the kinds of creature
  K 0 FG_NK T
  IS_NGENE F N FG_LE_R *
  FG_TAKEN IS_MAXGENE K 0 FILL
:FG_LE_L
  FG_NK F FG_MAXK L N FG_LE_R *
  FG_LONGEST C D K 0 L FG_LE_NO *   # ( gene )
  D FG_TAKEN A K 1 Z STORE8          # it is one of them now
  FG_ONEKIND C
  FG_LE_L B
:FG_LE_NO
  !
:FG_LE_R
  R

:FG_LONGEST                         # (-- gene | -1)  the longest gene no kind has taken
  K -1 FG_BG T  K -1 FG_BA T
  K 0
:FG_LO_L                            # ( i )
  D IS_NGENE F L N FG_LO_E *
  D FG_TAKEN A FETCH8 FG_LO_N *
  D K 6 < IS_GENET A F              # ( i aa )
  D FG_BA F G N FG_LO_N1 *
  D FG_BA T  U FG_BG T
:FG_LO_N1
  !
:FG_LO_N
  K 1 A FG_LO_L B
:FG_LO_E
  ! FG_BG F R

:FG_ONEKIND                         # (gene --)
  D K 6 < IS_GENET A FG_REC T
  FG_NK F D FG_KSZ M FG_KIND A FG_KP T
  K 12 < FG_KBASE A FG_KB T               # 4096 bytes a kind
  FG_REC F F K 1 A K 1300 MIN FG_KCN T    # codons, with the stop
  FG_REC F K 8 A F FG_SGN T
  FG_GENEAT C FG_SRC T                    # where its bases are, to read forwards
  FG_KCN F K 3 M  FA_LEN F FG_OFF F S  MIN  K 0 MAX  FG_NB T
  FG_SRC F FG_KB F FG_NB F MOVE
  FG_KCN F FG_KP F FK_NC A T
  FG_KCN F K 1 S K 0 MAX FG_KP F FK_AA A T
  FG_KB F FG_KP F FK_AA A F FG_COUNT C
  FG_TALLY FG_KP F FK_AA A F RP_FIGURE C
  RP_FHP F FG_KP F FK_HP A T
  RP_FARM F FG_KP F FK_ARM A T
  RP_FPOW F FG_KP F FK_POW A T
  RP_FSPD F FG_KP F FK_SPD A T
  RP_FSTING F FG_KP F FK_STING A T
  RP_FTYPE F FG_KP F FK_TYPE A T
  D FG_KP F FK_GENE A T
  K 0 FG_KP F FK_SEEN A T
  FG_NK F K 1 A FG_NK T
  FG_NAMEIT B

:FG_GENEAT                          # (-- addr)  where this gene's bases begin, read forwards
  FG_SGN F K 0 G N FG_GA_M *
  FG_REC F K 16 A F D FG_OFF T FA_SEQ A R           # the file's own strand, from 0 up
:FG_GA_M
  FA_LEN F FG_REC F K 24 A F S D FG_OFF T FA_RC A R # the other one, as FA_GENE reads it

:FG_COUNT                           # (bases n --)  count its amino acids into FG_TALLY
  FG_CN T FG_CB T
  FG_TALLY K 512 K 0 FILL
  K 0
:FG_CO_L                            # ( i )
  D FG_CN F L N FG_CO_E *
  D K 3 M FG_CB F A FA_CODON C K 3 < FG_TALLY A D F K 1 A Z T
  K 1 A FG_CO_L B
:FG_CO_E
  ! R

# A name is the gene's type and a word its codons choose, so the same island always
# has the same creatures and they are told apart at a glance.
:FG_NAMEIT                          # (gene --)
  FG_KP F FK_NAME A UI_NEW C
  FG_KP F FK_TYPE A F RP_TYPENAME C UI_ADD C
  &" " UI_ADD C
  FG_KP F FK_AA A F FG_KP F FK_GENE A F K 7 M A K 12 % K 3 < FG_WORDS A F UI_ADD C
  &" " UI_ADD C  K 1 A UI_ADDN C R

# ---------------------------------------------------------------------
# where they walk
# ---------------------------------------------------------------------
:FG_SOW
  FG_FOE FG_MAXF FG_FSZ M K 0 FILL
  K 0 FG_NF T
  FG_NK F N FG_SO_R *
  WALKERS F FG_HX T  WALKERS W_Z A F FG_HZ T       # you begin here: it is quiet nearby
  K 0
:FG_SO_B                            # ( kind )  a boss in every gene city
  D FG_NK F L N FG_SO_B1 *
  D FG_KSZ M FG_KIND A FK_GENE A F
  FG_CITY C D K 0 L FG_SO_BN *                     # ( kind place )
  U Z K 1 FG_ADD C                                 # ( kind )
  K 1 A FG_SO_B B
:FG_SO_BN
  ! K 1 A FG_SO_B B
:FG_SO_B1
  !
  K 0
:FG_SO_L                            # ( tries )  and the rest anywhere one can stand
  D K 300 L N FG_SO_E *
  FG_NF F FG_MAXF L N FG_SO_E *
  FG_SPOT C D K 0 L FG_SO_N *                      # ( tries place )
  FG_NK F PL_RND C Z K 0 FG_ADD C
  K 1 A FG_SO_L B
:FG_SO_N
  ! K 1 A FG_SO_L B
:FG_SO_E
  !
:FG_SO_R
  R

:FG_CITY                            # (gene -- place | -1)  somewhere in the middle of its field
  K 6 < IS_GENET A D K 32 A F FG_CY1 T  K 40 A F FG_CY2 T
  K 0
:FG_CI_L                            # ( k )  out from the middle, both ways
  D FG_CY2 F FG_CY1 F S K 2 V K 2 A G FG_CI_NO *
  D FG_CITYAT C D K 0 L N FG_CI_Y *
  !
  D ~ FG_CITYAT C D K 0 L N FG_CI_Y *
  !
  K 1 A FG_CI_L B
:FG_CI_Y                            # ( k place )
  Z ! R
:FG_CI_NO
  ! K -1 R
:FG_CITYAT                          # (k -- place | -1)
  FG_CY1 F FG_CY2 F A K 1 > A
  D K 0 L FG_CT_NO *
  D IS_CELLS F L N FG_CT_NO *
  IS_PLACEOF IS_OF C
  D GOODP C N FG_CT_NO *
  R
:FG_CT_NO
  ! K -1 R

:FG_SPOT                            # (-- place | -1)  somewhere one can stand, not next to you
  K 60
:FG_SP_L                            # ( tries )
  D N FG_SP_NO *
  IS_CELLS F PL_RND C                              # ( tries place )
  D GOODP C N FG_SP_N *
  D PLACEX C FG_HX F S D G3_MUL C
  U PLACEZ C FG_HZ F S D G3_MUL C A K 2400000 L N FG_SP_OK *
:FG_SP_N
  ! K 1 S FG_SP_L B
:FG_SP_OK
  Z ! R
:FG_SP_NO
  ! K -1 R

:FG_ADD                             # (kind place boss --)
  FG_BOSS T FG_AP T FG_AK T
  FG_NF F FG_MAXF L N FG_AD_R *
  FG_NF F FG_FSZ M FG_FOE A FG_FP T
  FG_AK F FG_FP F FF_KIND A T
  FG_AP F PLACEX C FG_FP F FF_X A T
  FG_AP F PLACEZ C FG_FP F FF_Z A T
  K 1 FG_FP F FF_LIVE A T
  K 0 FG_FP F FF_WAIT A T
  FG_BOSS F FG_FP F FF_BOSS A T
  FG_BOSS F N FG_AD_1 *
  K 0 FG_FP F FF_NIGHT A T                         # a boss is always at home
  FG_AK F FG_KSZ M FG_KIND A FK_AA A F K 20 V K 2 MAX K 40 MIN FG_FP F FF_LV A T
  FG_AD_2 B
:FG_AD_1
  K 2 PL_RND C FG_FP F FF_NIGHT A T
  FG_AP F FG_LEVELAT C FG_FP F FF_LV A T
:FG_AD_2
  FG_NF F K 1 A FG_NF T
:FG_AD_R
  R

:FG_LEVELAT                         # (place -- level)  farther from the start, stronger
  D PLACEX C FG_HX F S K 16 SAR
  Z PLACEZ C FG_HZ F S K 16 SAR
  D M Z D M A UI_SQRT C                            # places away
  K 4 V K 1 A  K 3 PL_RND C A  AR_HARDER C  K 1 MAX K 48 MIN R   # (and the rounds of
                                                   #  a new game, if any have been taken)

# ---------------------------------------------------------------------
# a tick
# ---------------------------------------------------------------------
:FG_TICK
  FG_NF F N FG_TI_R *
  K 0
:FG_TI_L                            # ( n )
  D FG_NF F L N FG_TI_E *
  D FG_FSZ M FG_FOE A FG_FP T
  FG_FP F FF_LIVE A F K 2 E N FG_TI_1 *
  FG_FP F FF_WAIT A D F K 1 S K 0 MAX Z T
  FG_FP F FF_WAIT A F N FG_TI_BACK *
  FG_TI_N B
:FG_TI_BACK
  K 1 FG_FP F FF_LIVE A T FG_TI_N B
:FG_TI_1
  FG_FP F FF_LIVE A F K 1 E N FG_TI_N *
  FG_FP F FF_NIGHT A F IS_NIGHT F E N FG_TI_N *    # the night ones keep to the night
  RP_OPEACE F FG_TI_N *
  D FG_TOUCH C N FG_TI_N *
  ! FG_TI_R B                                      # a fight: the rest of the tick is for later
:FG_TI_N
  K 1 A FG_TI_L B
:FG_TI_E
  !
:FG_TI_R
  R

:FG_TOUCH                           # (n -- fought)  is it on top of you?
  D FG_FSZ M FG_FOE A FG_FP T
  FG_FP F FF_X A F WALKERS F S D G3_MUL C
  FG_FP F FF_Z A F WALKERS W_Z A F S D G3_MUL C A
  TV_WETV F FG_TO_NO2 *                  # out in the water nothing comes at you
                                        # (the tick works it out: this runs per creature)
  SY_NEARV F D G3_MUL C G N FG_TO_YES *  # fog keeps it off you; a storm makes it bold
                                        # (the tick works it out; this runs per creature)
:FG_TO_NO2
  ! K 0 R
:FG_TO_YES
  FG_FIGHT C K 1 R

:FG_NEARESTF                        # (-- n | -1)  the live one you stand next to
  K -1 FG_BESTN T  K 0x7FFFFFFFFFFF FG_BESTD T  K 0
:FG_NE_L                            # ( n )
  D FG_NF F L N FG_NE_E *
  D FG_FSZ M FG_FOE A FG_FP T
  FG_FP F FF_LIVE A F K 1 E N FG_NE_N *
  FG_FP F FF_NIGHT A F IS_NIGHT F E N FG_NE_N *
  FG_FP F FF_X A F WALKERS F S D G3_MUL C
  FG_FP F FF_Z A F WALKERS W_Z A F S D G3_MUL C A
  D FG_BESTD F G FG_NE_N1 *
  D K 90000 D G3_MUL C G FG_NE_N1 *
  D FG_BESTD T
  K 1 ' FG_BESTN T
  !
  FG_NE_N B
:FG_NE_N1
  !
:FG_NE_N
  K 1 A FG_NE_L B
:FG_NE_E
  ! FG_BESTN F R

# ---------------------------------------------------------------------
# the ones you can see
# ---------------------------------------------------------------------
:FG_SHOW
  FG_NF F N FG_SH_R *
  K 0
:FG_SH_L                            # ( n )
  D FG_NF F L N FG_SH_E *
  D FG_FSZ M FG_FOE A FG_FP T
  FG_FP F FF_LIVE A F K 1 E N FG_SH_N *
  FG_FP F FF_NIGHT A F IS_NIGHT F E N FG_SH_N *
  FG_ONESHOW C
:FG_SH_N
  K 1 A FG_SH_L B
:FG_SH_E
  !
:FG_SH_R
  R
:FG_ONESHOW
  FG_FP F FF_X A F IS_EX F S D G3_MUL C
  FG_FP F FF_Z A F IS_EZ F S D G3_MUL C A
  D K 0x2000000000 G FG_OS_R *                     # too far: 128 places
  !
  FG_FP F FF_X A F FG_FP F FF_Z A F GROUND C FG_FY T
  FG_FP F FF_KIND A F FG_KSZ M FG_KIND A FK_TYPE A F K 3 < FG_INKS A F FG_FC T
  FG_FP F FF_BOSS A F N FG_OS_1 *
  K 0x1000000 FG_FC F O FG_FC T                    # a boss glows
:FG_OS_1
  FG_FP F FF_LV A F K 400 M K 14000 A K 30000 MIN FG_FR T
  FG_FP F FF_X A F  FG_FY F FG_FR F A  FG_FP F FF_Z A F
  FG_FP F FF_X A F  FG_FY F FG_FR F K 3 M A  FG_FP F FF_Z A F
  FG_FR F K 2 V K 1 MAX  FG_FC F G3_ROD C
  FG_FP F FF_X A F  FG_FY F FG_FR F K 4 M A  FG_FP F FF_Z A F
  FG_FR F FG_FC F G3_BALL C R
:FG_OS_R
  ! R

.align 8
:FG_INKS  .quad 0xE05050 0x4878E8 0xE8B04C 0x58C088
:FG_WORDS .quad FG_W0 FG_W1 FG_W2 FG_W3 FG_W4 FG_W5 FG_W6 FG_W7 FG_W8 FG_W9 FG_W10 FG_W11
:FG_W0 .string "crawler"
:FG_W1 .string "biter"
:FG_W2 .string "spinner"
:FG_W3 .string "stalker"
:FG_W4 .string "grubber"
:FG_W5 .string "leaper"
:FG_W6 .string "husk"
:FG_W7 .string "weaver"
:FG_W8 .string "lurker"
:FG_W9 .string "nibbler"
:FG_W10 .string "shambler"
:FG_W11 .string "drifter"
:FG_NK    .quad 0
:FG_NF    .quad 0
:FG_KP    .quad 0
:FG_KB    .quad 0
:FG_KCN   .quad 0
:FG_REC   .quad 0
:FG_SGN   .quad 0
:FG_CB    .quad 0
:FG_CN    .quad 0
:FG_FP    .quad 0
:FG_AK    .quad 0
:FG_AP    .quad 0
:FG_BOSS  .quad 0
:FG_HX    .quad 0
:FG_HZ    .quad 0
:FG_BESTN .quad 0
:FG_BESTD .quad 0
:FG_NB    .quad 0
:FG_SRC   .quad 0
:FG_OFF   .quad 0
:FG_CY1   .quad 0
:FG_CY2   .quad 0
:FG_FY    .quad 0
:FG_FC    .quad 0
:FG_FR    .quad 0
:FG_TALLY .zero 512
:FG_KIND  .zero 1536
:FG_FOE   .zero 2560

# ---------------------------------------------------------------------
# the fight itself: turn by turn, with battle.aa's four moves
# ---------------------------------------------------------------------
# FG_PH 0 is the card that says what the enemy is, 1 your turn, 2 and 3 the
# pauses in which what happened is read, and 9 the end of it.
:FG_FIGHT                           # (n --)
  FG_FSZ M FG_FOE A FG_FP T
  G3_KEEP F FG_KEEP0 T
  K 0 K 0 K 0 G3_FOG C
  FG_SETUP C
  K 1 FG_ON T  K 0 FG_OVER T  K 0 FG_SHUT T  K 0 FG_PH T  K 1 FG_FRESH T
  K 0 FG_PRIZE T  K 0 FG_GOLD T
  FG_NEWLOG C
  FG_W1P F FW_NAME A F D FG_ART C FG_SAY C FG_SAY C  &" blocks your way." FG_SAY C
  FG_WAITN C FG_PAUSE T
:FG_FI_L
  FG_BKEYS C
  FG_SHUT F FG_FI_E *
  FG_PH F D K 2 E Z K 3 E O N FG_FI_1 *
  FG_PAUSE F K 1 S K 0 MAX FG_PAUSE T
  FG_PAUSE F N FG_FI_GO *
:FG_FI_1
  FG_FRESH F N FG_FI_2 *
  K 0 FG_FRESH T FG_SCENE C  FRAMES F K 1 A FRAMES T   # the fight counts its redraws too
:FG_FI_2
  K 2 PL_TICKS C !
  FG_FI_L B
:FG_FI_GO
  FG_AFTER C K 1 FG_FRESH T FG_FI_L B
:FG_FI_E
  K 0 FG_ON T
  FG_FINISH C
  FG_KEEP0 F G3_KEEP T
  IS_SKY C
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:FG_SETUP                           # the two fighters, and the enemy as an animal
  FG_WHO FW_SZ K 2 M K 0 FILL
  FG_WHO FG_W0P T  FG_WHO FW_SZ A FG_W1P T
  RP_MAXHP F FG_W0P F FW_MAX A T   RP_HP F K 1 MAX FG_W0P F FW_HP A T
  RP_ARM F FG_W0P F FW_ARM A T     RP_POW F FG_W0P F FW_POW A T
  RP_SPD F FG_W0P F FW_SPD A T     RP_STING F FG_W0P F FW_STING A T
  RP_TYPE F FG_W0P F FW_TYPE A T   RP_AA F FG_W0P F FW_AA A T
  RP_LEVEL F FG_W0P F FW_LV A T    K 2 FG_W0P F FW_USES A T
  AN_PI F AN_I_NAME A FG_W0P F FW_NAME A T
  FG_FP F FF_KIND A F D FG_EK T FG_KSZ M FG_KIND A FG_KP T
  FG_FP F FF_LV A F FG_LV T
  FG_KP F FK_HP A F FG_LV F K 6 M K 94 A M K 100 V FG_HARD C D FG_W1P F FW_MAX A T FG_W1P F FW_HP A T
  FG_KP F FK_ARM A F FG_LV F K 4 M K 96 A M K 100 V FG_HARD C K 60 MIN FG_W1P F FW_ARM A T
  FG_KP F FK_POW A F FG_LV F K 4 M K 96 A M K 100 V FG_HARD C FG_W1P F FW_POW A T
  FG_KP F FK_SPD A F FG_W1P F FW_SPD A T
  FG_KP F FK_STING A F FG_W1P F FW_STING A T
  FG_KP F FK_TYPE A F FG_W1P F FW_TYPE A T
  FG_KP F FK_AA A F FG_W1P F FW_AA A T
  FG_LV F FG_W1P F FW_LV A T  K 2 FG_W1P F FW_USES A T
  FG_KP F FK_NAME A FG_W1P F FW_NAME A T
  FG_FP F FF_BOSS A F N FG_SU_1 *
  FG_W1P F FW_MAX A F K 3 M K 2 V D FG_W1P F FW_MAX A T FG_W1P F FW_HP A T
  FG_W1P F FW_POW A F K 13 M K 10 V FG_W1P F FW_POW A T
:FG_SU_1
  K 1 FG_KP F FK_SEEN A T
  FG_KB1 C FG_KP F FK_NC A F K 1 AN_RAW C         # the enemy, as an animal of its own
  K 0 AN_HERE C
  R
:FG_HARD                            # (n -- n)  what the difficulty does to it
  RP_ODIFF F N FG_HA_E *
  RP_ODIFF F K 2 E FG_HA_H *
  R
:FG_HA_E
  K 85 M K 100 V K 1 MAX R
:FG_HA_H
  K 120 M K 100 V R
:FG_KB1                             # (-- bases)  where the enemy kind's codons are kept
  FG_EK F K 12 < FG_KBASE A R

# ---------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------
:FG_BKEYS
  UI_KEY C
  D K -1 E FG_BK_E *
  K 1 FG_FRESH T
  FG_OVER F FG_BK_DONE *
  FG_PH F N FG_BK_CARD *
  FG_PH F K 1 E N FG_BK_SKIP *
  D K 9 E FG_BK_INFO *
  D K 'I' E FG_BK_ITEM *
  D K 'P' E U K 'p' E O FG_BK_TAME *
  D K 'R' E U K 27 E O FG_BK_RUN *  # Esc is a way out of a fight too: it tries to run
  D K '1' S K 4 ULT FG_BK_MOVE *
  ! FG_BKEYS B
:FG_BK_E
  ! R
:FG_BK_SKIP
  ! FG_BKEYS B
:FG_BK_DONE
  ! K 1 FG_SHUT T R
:FG_BK_CARD                         # the fight begins, and the faster one moves first
  D K 'R' E U K 27 E O FG_BK_FLEE *
  ! K 1 FG_PH T
  FG_W1P F FW_SPD A F FG_W0P F FW_SPD A F G N FG_BC_R *
  FG_W1P F FG_W0P F FG_ENEMYMOVE C
  FG_W0P F FW_HP A F N FG_BC_LOSE *
  K 3 FG_PH T FG_WAITN C FG_PAUSE T
:FG_BC_R
  R
:FG_BC_LOSE
  K 2 FG_OVER T K 9 FG_PH T R
:FG_BK_FLEE
  ! K 3 FG_OVER T  K 1 FG_SHUT T R
:FG_BK_INFO
  ! RP_INFO C
  D N FG_BK_I1 *
  K 3 FG_OVER T K 1 FG_SHUT T         # quit or other DNA: the fight is let go
  LEAVE T R
:FG_BK_I1
  ! K 1 FG_FRESH T R
:FG_BK_ITEM                         # I: the Bag, and using something there is your move
  ! K 2 RP_TAB T  K 0 RP_ROW T  K 0 FG_USED T
  RP_INFO C
  D N FG_BK_I2 *
  K 3 FG_OVER T K 1 FG_SHUT T
  LEAVE T R
:FG_BK_I2
  ! K 1 FG_FRESH T
  FG_USED F N FG_BK_I3 *
  FG_W1P F FW_HP A F N FG_BK_IWIN *
  K 2 FG_PH T FG_WAITN C FG_PAUSE T R
:FG_BK_IWIN
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R
:FG_BK_I3
  R
:FG_BK_TAME                         # P: try to keep it, and the try is your turn either way
  ! PT_TAME C FG_BT_YES *
  FG_W1P F FW_HP A F N FG_BT_WIN *
  K 2 FG_PH T FG_WAITN C FG_PAUSE T R
:FG_BT_YES                          # it comes with you, which is a fight won
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R
:FG_BT_WIN
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R
:FG_BK_RUN
  ! FG_TRYRUN C R
:FG_BK_MOVE
  K '1' S K 1 A SK_MOVEOF C FG_YOURS C R    # a skill can change what a key does

:FG_TRYRUN
  SK_RUNS C FG_TR_YES *
  K 100 PL_RND C
  FG_W0P F FW_SPD A F FG_W1P F FW_SPD A F S K 40 A K 10 MAX K 90 MIN L FG_TR_YES *
  FG_NEWLOG C &"You try to get away, and cannot." FG_SAY C
  K 3 FG_PH T FG_WAITN C FG_PAUSE T R
:FG_TR_YES
  FG_NEWLOG C &"You get away." FG_SAY C
  K 3 FG_OVER T
  RP_RAN F K 1 A RP_RAN T
  K 9 FG_PH T R

:FG_YOURS                           # (move --)  your turn, then your pet's, then the enemy's
  FG_W0P F FG_W1P F @ FG_ACT C      # (att def move), with the move brought up from under them
  FG_W1P F FW_HP A F N FG_YO_WIN *
  PT_HELP C                         # the one that walks with you strikes too
  FG_OVER F FG_YO_R *               # and it may have been the blow that finished it
  K 2 FG_PH T FG_WAITN C FG_PAUSE T R
:FG_YO_R
  R
:FG_YO_WIN
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R

:FG_AFTER                           # the pause is over
  FG_PH F K 2 E N FG_AF_3 *
  FG_W1P F FW_HP A F N FG_AF_WIN *
  FG_W1P F FG_W0P F FG_ENEMYMOVE C
  FG_W0P F FW_HP A F N FG_AF_LOSE *
  K 3 FG_PH T FG_WAITN C FG_PAUSE T R
:FG_AF_3
  FG_POISON C
  FG_WEAROFF C
  FG_W0P F FW_HP A F N FG_AF_LOSE *
  FG_W1P F FW_HP A F N FG_AF_WIN *
  K 1 FG_PH T R
:FG_AF_WIN
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R
:FG_AF_LOSE
  K 2 FG_OVER T K 9 FG_PH T R

:FG_ENEMYMOVE                       # (att def --)  what it chooses
  FG_CHOOSE C FG_ACT B
:FG_CHOOSE                          # (-- move)  what the enemy does
  FG_W1P F FW_HP A F K 4 M FG_W1P F FW_MAX A F L  FG_W1P F FW_USES A F N N  P FG_CH_4 *
  FG_W1P F FW_STING A F K 3 G  FG_W0P F FW_POIS A F N  P FG_CH_3 *
  FG_W0P F FW_TYPE A F FG_W1P F FW_TYPE A F S K 3 P K 1 E FG_CH_2 *
  K 2 PL_RND C K 1 A R              # else Strike or its own move
:FG_CH_4  K 4 R                     # nearly done for: fold itself up again
:FG_CH_3  K 3 R                     # it stings, and you are not poisoned yet
:FG_CH_2  K 2 R                     # its type beats yours

# ---------------------------------------------------------------------
# a move, by battle.aa's rules
# ---------------------------------------------------------------------
:FG_ACT                             # (att def move --)
  FG_MOVED T FG_DEF T FG_ATT T
  FG_NEWLOG C
  FG_ATT F FW_SKIP A F N FG_AC_1 *
  FG_ATT F FW_SKIP A D F K 1 S Z T
  FG_ATT F FW_NAME A F FG_SAY C &" cannot move." FG_SAY C R
:FG_AC_1
  FG_ATT F FW_NAME A F FG_SAY C &": " FG_SAY C
  FG_MOVED F K 1 S K 3 < FG_MOVEN A F FG_SAY C &".  " FG_SAY C   # moves are 1 to 4, the names 0 to 3
  FG_MOVED F K 3 E FG_ATT F FW_STING A F K 4 L P FG_AC_FOLD *
  FG_MOVED F K 4 E FG_AC_OWN *
  FG_MOVED F K 6 E FG_AC_DODGE *             # a dodge and a catalyst never miss
  FG_MOVED F K 7 E FG_AC_CAT *
  FG_MISSES C FG_AC_MISS *
  FG_MOVED F K 5 E FG_AC_CRUSH *
  FG_MOVED F K 2 E FG_AC_TYPE *
  FG_MOVED F K 3 E FG_AC_STING *
  FG_ATT F FW_POW A F K 100 FG_SOFTEN C FG_HURT C
  K 6 K 30000 K 180 K 120 FG_SOUND C R
:FG_AC_MISS
  &"It misses." FG_SAY C  K 6 K 90000 K 60 K 100 FG_SOUND C R
:FG_AC_TYPE
  FG_ATT F FW_POW A F K 8 M FG_FACTOR C M K 1000 V K 50 FG_SOFTEN C FG_HURT C
  FG_FACTOR C K 100 G N FG_AC_T1 *
  &"  That works well." FG_SAY C
:FG_AC_T1
  FG_FACTOR C K 100 L N FG_AC_T2 *
  &"  That does little." FG_SAY C
:FG_AC_T2
  K 3 K 20000 FG_FACTOR C K 100 M A K 180 K 250 FG_SOUND C R
:FG_AC_STING
  FG_ATT F FW_POW A F K 3 V K 100 FG_SOFTEN C FG_HURT C
  K 4 FG_DEF F FW_POIS A T
  FG_ATT F FW_STING A F K 1 > K 2 A FG_DEF F FW_DOSE A T
  &"  It is poisoned." FG_SAY C
  K 0 K 60000 K 140 K 300 FG_SOUND C R
:FG_AC_CRUSH                        # half the armour counts against it
  FG_ATT F FW_POW A F K 3 M K 2 V K 50 FG_SOFTEN C FG_HURT C
  K 6 K 24000 K 200 K 140 FG_SOUND C R
:FG_AC_DODGE
  K 2 FG_ATT F FW_GUARD A T
  &"Ready for it." FG_SAY C
  K 2 K 45000 K 120 K 200 FG_SOUND C R
:FG_AC_CAT
  K 1 FG_ATT F FW_CHARGE A T
  &"The next blow will count double." FG_SAY C
  K 1 K 40000 K 150 K 260 FG_SOUND C R
:FG_AC_FOLD
  FG_ATT F FW_ARM A D F K 12 A K 60 MIN Z T
  &"Armour " FG_SAY C FG_ATT F FW_ARM A F FG_SAYN C &"." FG_SAY C
  K 5 K 40000 K 140 K 300 FG_SOUND C R
:FG_AC_OWN
  FG_ATT F FW_USES A F FG_AC_O1 *
  &"Nothing is left of it." FG_SAY C R
:FG_AC_O1
  FG_ATT F FW_USES A D F K 1 S Z T
  FG_ATT F FW_MAX A F K 4 V SK_REFOLD C FG_HEAL C
  &"It is whole again by " FG_SAY C FG_DONE F FG_SAYN C &"." FG_SAY C
  K 4 K 50000 K 160 K 400 FG_SOUND C R

:FG_FACTOR                          # (-- percent)  of the attacker's type against the other's
  FG_DEF F FW_TYPE A F FG_ATT F FW_TYPE A F S K 3 P
  D K 1 E FG_FA_GOOD *
  K 3 E FG_FA_POOR *
  K 100 R
:FG_FA_GOOD  ! K 150 R
:FG_FA_POOR  K 67 R
:FG_SOFTEN                          # (damage armour% -- damage)
  FG_DEF F FW_ARM A F M K 50 V K 100 A  Z K 100 M Z V R
:FG_MISSES                          # (-- flag)
  FG_ATT F FW_BLIND A F N FG_MI_1 *
  FG_ATT F FW_BLIND A D F K 1 S Z T
  K 100 PL_RND C K 60 L FG_MI_YES *
:FG_MI_1
  K 16 PL_RND C N R
:FG_MI_YES
  K 1 R
:FG_HURT                            # (damage --)
  FG_ATT F FW_CHARGE A F N FG_HU_1 *
  K 2 M  K 0 FG_ATT F FW_CHARGE A T
:FG_HU_1
  FG_DEF F FW_GUARD A F N FG_HU_2 *
  K 1 A K 2 V
:FG_HU_2
  K 31 PL_RND C K 85 A M K 100 V K 1 MAX
  FG_DEF F FW_HP A F MIN FG_DONE T
  FG_DEF F FW_HP A D F FG_DONE F S Z T
  FG_DEF F FW_NAME A F FG_SAY C &" takes " FG_SAY C FG_DONE F FG_SAYN C &"." FG_SAY C R
:FG_HEAL                            # (n --)
  FG_ATT F FW_MAX A F FG_ATT F FW_HP A F S MIN FG_DONE T
  FG_ATT F FW_HP A D F FG_DONE F A Z T R

:FG_WEAROFF                         # a dodge does not last for ever
  FG_W0P F FW_GUARD A D F K 1 S K 0 MAX Z T
  FG_W1P F FW_GUARD A D F K 1 S K 0 MAX Z T R

:FG_POISON                          # at the end of a turn
  FG_W0P F FG_PO_ONE C
  FG_W1P F FG_PO_ONE B
:FG_PO_ONE                          # (who --)
  D FW_POIS A F N FG_PO_R *
  D FW_POIS A D F K 1 S Z T
  D FW_DOSE A F U FW_HP A F MIN                   # ( who n )
  U FW_HP A D F K 2 ' S Z T
  FG_NEWLOG C
  U FW_NAME A F FG_SAY C &" loses " FG_SAY C D FG_SAYN C &" to the poison." FG_SAY C
  ! !
  R
:FG_PO_R
  ! R

:FG_WAITN                           # (-- ticks)  how long a turn is shown
  RP_OSPEED F K 3 < FG_WAITS A F R
:FG_SOUND                            # (v hz a b --)  only when the sound is on
  RP_OSND F N FG_SO_NO *
  SOUND ! R
:FG_SO_NO
  ! ! ! ! R

# ---------------------------------------------------------------------
# what a fight leaves behind
# ---------------------------------------------------------------------
:FG_FINISH
  RP_HP F FG_W0P F FW_HP A F K 0 MAX RP_MAXHP F MIN RP_HP T  !
  FG_OVER F K 1 E FG_FN_WIN *
  FG_OVER F K 2 E FG_FN_LOSE *
  R
:FG_FN_WIN
  K 2 FG_FP F FF_LIVE A T
  FG_BACK FG_FP F FF_WAIT A T
  RP_WON F K 1 A RP_WON T
  FG_FP F FF_KIND A F TV_WON C      # and that kind goes on the shelf at home
  FG_PRIZE F RP_GAIN C
  FG_GOLD F SK_ATP C RP_PAY C
  R

:FG_WINNINGS                        # (--)  what beating it is worth, known the moment it falls
  FG_XPOF C FG_PRIZE T
  FG_ATPOF C FG_GOLD T R
:FG_FN_LOSE
  RP_LOST F K 1 A RP_LOST T
  RP_OONE F N FG_FL_1 *             # one life, and it is spent: the game ends with this fight
  K 1 RP_DEAD T
:FG_FL_1
  RP_ATP F K 2 V RP_ATP T
  RP_MAXHP F K 2 V K 1 MAX RP_HP T
  FG_HOME C R
:FG_XPOF                            # (-- experience for beating it)
  FG_LV F K 5 M K 10 A  FG_W1P F FW_AA A F K 25 V A
  FG_FP F FF_BOSS A F N FG_XP_1 *
  K 3 M
:FG_XP_1
  R
:FG_ATPOF                           # (-- money for beating it)
  FG_LV F K 3 M K 6 A  K 5 PL_RND C A
  FG_FP F FF_BOSS A F N FG_AT_1 *
  K 4 M
:FG_AT_1
  R
:FG_HOME                            # beaten: back to where you began
  K 0 WHO C
  FG_HX F WP F W_X A T  FG_HZ F WP F W_Z A T
  K 0 WP F W_V A T  K 0 WP F W_TURN A T R

# ---------------------------------------------------------------------
# the log
# ---------------------------------------------------------------------
:FG_NEWLOG
  FG_LOGN F FG_LINES K 1 S L N FG_NL_1 *
  FG_LOGN F K 1 A FG_LOGN T FG_NL_2 B
:FG_NL_1
  FG_LOGB FG_LOGB FG_LOGW A Z FG_LINES K 1 S FG_LOGW M MOVE   # the oldest one falls off
:FG_NL_2
  FG_LOGN F K 1 S FG_LOGW M FG_LOGB A UI_NEW C R
:FG_SAY                             # (text --)
  UI_ADD B
:FG_SAYN                            # (n --)
  UI_ADDN B
:FG_LINEAT                          # (i -- text)
  FG_LOGW M FG_LOGB A R

# ---------------------------------------------------------------------
# the battle on the screen: the two creatures in 3-D, and a panel under them
# ---------------------------------------------------------------------
:FG_SCENE
  GWIDTH K 960 V K 1 MAX FG_TS T
  FG_TS F K 150 M GHEIGHT K 2 V MIN G3_KEEP T
  G3_BEGIN C
  K 0 K 150000 K -330000 K 0 K -14 K 0 G3_CAMERA C
  K 1 G3_BOTH T
  K 0 AN_HERE C  K 0 AN_SHAPE C
  K -85000 K 0 K 0  K 256 K 0 K 0 K 65536 G3_PLACE C
  AN_DRAW C
  K 1 AN_HERE C  K 1 AN_SHAPE C
  K 85000 K 0 K 0  K 768 K 0 K 0 K 65536 G3_PLACE C
  AN_DRAW C
  G3_WORLD C
  K 0 G3_BOTH T
  K 0 AN_HERE C
  G3_SHOW C
  FG_PANEL C R

:FG_PANEL
  GHEIGHT G3_KEEP F S FG_PY T
  K 0 FG_PY F GWIDTH G3_KEEP F K 0x0A0418 FILLRECT
  K 0 FG_PY F GWIDTH FG_TS F K 0xFF2BD6 FILLRECT
  FG_TS F K 8 M FG_LX T
  FG_W0P F FG_LX F FG_PY F FG_TS F K 8 M A K 0 FG_SIDE C
  GWIDTH K 2 V FG_TS F K 8 M A FG_LX T
  FG_W1P F FG_LX F FG_PY F FG_TS F K 8 M A K 1 FG_SIDE C
  FG_PH F N FG_PA_CARD *
  FG_PY F FG_TS F K 52 M A FG_LOGY T                # below the two rows of numbers
  K 0
:FG_PA_L                            # ( i )  the log, oldest first
  D FG_LOGN F L N FG_PA_LE *
  D FG_LINEAT C  FG_TS F K 8 M  FG_LOGY F  K 0xE0E6F8 FG_PUT C
  FG_LOGY F FG_TS F K 12 M A FG_LOGY T
  K 1 A FG_PA_L B
:FG_PA_LE
  !
  FG_OVER F FG_PA_END *
  FG_PH F K 1 E N FG_PA_R *
  FG_MOVES C
:FG_PA_R
  R
:FG_PA_CARD
  FG_CARD B
:FG_PA_END
  FG_ENDING B

:FG_SIDE                            # (who x y which --)  a name, a level and a bar
  FG_WH T FG_SY T FG_SX T FG_SWHO T
  FG_SWHO F FW_NAME A F  FG_SX F FG_SY F  FG_WH F K 3 < FG_SINK A F FG_PUT C
  FG_NOTE UI_NEW C &"level " UI_ADD C FG_SWHO F FW_LV A F UI_ADDN C
  &"   " UI_ADD C FG_SWHO F FW_TYPE A F RP_TYPENAME C UI_ADD C
  FG_SWHO F FW_POIS A F N FG_SI_1 *
  &"   poisoned" UI_ADD C
:FG_SI_1
  FG_NOTE  FG_SX F  FG_SY F FG_TS F K 12 M A  K 0x8A93B8 FG_PUT C
  FG_SWHO F  FG_SX F  FG_SY F FG_TS F K 24 M A  GWIDTH K 2 V FG_TS F K 20 M S K 1 MAX  FG_HPBAR C
  FG_NOTE UI_NEW C FG_SWHO F FW_HP A F UI_ADDN C &"/" UI_ADD C FG_SWHO F FW_MAX A F UI_ADDN C
  &"  armour " UI_ADD C FG_SWHO F FW_ARM A F UI_ADDN C        # half the screen wide, so the
  &"  power " UI_ADD C FG_SWHO F FW_POW A F UI_ADDN C         # two rows do not run together
  &"  speed " UI_ADD C FG_SWHO F FW_SPD A F UI_ADDN C
  FG_NOTE  FG_SX F  FG_SY F FG_TS F K 32 M A  K 0xA0A8C8 FG_PUT C R

:FG_HPBAR                           # (who x y w --)
  FG_BW T FG_BY T FG_BX T FG_BWHO T
  FG_BX F FG_BY F FG_BW F FG_TS F K 6 M K 0x241C44 FILLRECT
  FG_BWHO F FW_HP A F FG_BW F M FG_BWHO F FW_MAX A F K 1 MAX V K 0 MAX
  FG_BX F Z FG_BY F Z FG_TS F K 6 M
  FG_BWHO F FW_HP A F K 3 M FG_BWHO F FW_MAX A F L FG_HB_LOW *
  K 0x58D878 FILLRECT R
:FG_HB_LOW
  K 0xFF6A6A FILLRECT R

:FG_MOVES                           # the four of them, when it is your turn
  GHEIGHT FG_TS F K 26 M S FG_MY T
  K 0
:FG_MO_L                            # ( i )
  D K 4 L N FG_MO_E *
  FG_NOTE UI_NEW C D K 1 A UI_ADDN C &"  " UI_ADD C
  D FG_MYMOVE C UI_ADD C
  FG_NOTE  K 1 ' GWIDTH K 4 V M FG_TS F K 8 M A  FG_MY F  K 0xFFE45E FG_PUT C
  K 1 A FG_MO_L B
:FG_MO_E
  !
  &"a number is a move   I  your bag   R or Esc  run   Tab  the info screen"
    FG_TS F K 8 M  GHEIGHT FG_TS F K 13 M S  K 0x8A93B8 FG_PUT C R
:FG_MYMOVE                          # (i -- text)  what the key i+1 does for you
  K 1 A SK_MOVEOF C
  D K 3 E FG_MM_3 *
  K 1 S K 3 < FG_MOVEN A F R
:FG_MM_3
  ! FG_W0P F FW_STING A F K 4 L FG_MM_FOLD *
  K 2 K 3 < FG_MOVEN A F R
:FG_MM_FOLD
  &"Fold" R

:FG_CARD                            # what the enemy is, before the first blow
  FG_PY F FG_TS F K 52 M A FG_CY T                  # below the two rows of numbers
  FG_NOTE UI_NEW C FG_W1P F FW_NAME A F D FG_ART C UI_ADD C UI_ADD C
  &" of level " UI_ADD C FG_LV F UI_ADDN C
  FG_FP F FF_BOSS A F N FG_CA_1 *
  &",  the keeper of its gene" UI_ADD C
:FG_CA_1
  FG_NOTE FG_TS F K 8 M FG_CY F K 0xF0F6FF FG_PUT C
  FG_NOTE UI_NEW C &"it is " UI_ADD C FG_W1P F FW_TYPE A F RP_TYPENAME C UI_ADD C
  &", and " UI_ADD C FG_W1P F FW_TYPE A F FG_WEAKTO C RP_TYPENAME C UI_ADD C
  &" beats it.  Its protein is " UI_ADD C FG_W1P F FW_AA A F UI_ADDN C &" amino acids long." UI_ADD C
  FG_NOTE FG_TS F K 8 M FG_CY F FG_TS F K 14 M A K 0x8A93B8 FG_PUT C
  &"Enter or a number  fight          R or Esc  walk away"
    FG_TS F K 8 M  FG_CY F FG_TS F K 30 M A  K 0xFFE45E FG_PUT C R
:FG_ART                             # (name -- text)  "a " or "an ", by its first letter
  F K 0xFF P K 32 O
  D K 'a' E Z D K 'e' E Z D K 'i' E Z D K 'o' E Z K 'u' E  O O O O  FG_AR_N *
  &"a " R
:FG_AR_N
  &"an " R

:FG_WEAKTO                          # (type -- the type that beats it)
  K 1 A K 3 P R                     # acid > base > oil > water > acid

:FG_ENDING
  FG_PY F FG_TS F K 100 M A FG_CY T
  FG_OVER F K 1 E FG_EN_WIN *
  FG_OVER F K 2 E FG_EN_LOSE *
  &"You walk away." FG_TS F K 8 M FG_CY F K 0xFFE45E FG_PUT C FG_EN_R B
:FG_EN_WIN
  FG_NOTE UI_NEW C &"You win: " UI_ADD C FG_PRIZE F SK_XP C UI_ADDN C &" experience and " UI_ADD C
  FG_GOLD F SK_ATP C UI_ADDN C &" ATP." UI_ADD C
  FG_NOTE FG_TS F K 8 M FG_CY F K 0x58D878 FG_PUT C FG_EN_R B
:FG_EN_LOSE
  &"You are beaten, and wake where you began with half your ATP."
    FG_TS F K 8 M FG_CY F K 0xFF6A6A FG_PUT C
:FG_EN_R
  &"a key goes back to the island" FG_TS F K 8 M FG_CY F FG_TS F K 16 M A K 0x8A93B8 FG_PUT C R

:FG_PUT                             # (text x y rgb --)
  K -1 FG_TS F GTEXTS R

.align 8
:FG_MOVEN .quad FG_M0 FG_M1 FG_M2 FG_M3 FG_M4 FG_M5 FG_M6
:FG_M0 .string "Strike"
:FG_M1 .string "its own move"
:FG_M2 .string "Sting"
:FG_M3 .string "Refold"
:FG_M4 .string "Crush"
:FG_M5 .string "Dodge"
:FG_M6 .string "Catalyse"
:FG_SINK  .quad 0x40E8FF 0xFF8A5A
:FG_WAITS .quad 180 90 40
:FG_ON    .quad 0
:FG_OVER  .quad 0
:FG_SHUT  .quad 0
:FG_PH    .quad 0
:FG_FRESH .quad 0
:FG_PAUSE .quad 0
:FG_PRIZE .quad 0
:FG_GOLD  .quad 0
:FG_W0P   .quad 0
:FG_W1P   .quad 0
:FG_EK    .quad 0
:FG_LV    .quad 0
:FG_ATT   .quad 0
:FG_DEF   .quad 0
:FG_MOVED .quad 0
:FG_USED   .quad 0                  # a thing was used in the Bag, so the turn is spent
:FG_BG     .quad 0                  # picking the longest genes: the best so far
:FG_BA     .quad 0
:FG_TAKEN  .zero 99                 # IS_MAXGENE: the genes a kind has taken
.align 8
:FG_DONE  .quad 0
:FG_TS    .quad 1
:FG_PY    .quad 0
:FG_LX    .quad 0
:FG_LOGY  .quad 0
:FG_MY    .quad 0
:FG_CY    .quad 0
:FG_SWHO  .quad 0
:FG_SX    .quad 0
:FG_SY    .quad 0
:FG_WH    .quad 0
:FG_BWHO  .quad 0
:FG_BX    .quad 0
:FG_BY    .quad 0
:FG_BW    .quad 0
:FG_LOGN  .quad 0
:FG_KEEP0 .quad 0
:FG_WHO   .zero 288
:FG_NOTE  .zero 200
:FG_LOGB  .zero 640
