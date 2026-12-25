# rpg.inc -- the hero: numbers from a real protein, levels, money, a save on the disk,
# and the rows of them over the picture.  It comes after fasta.inc, dna.inc, g3d.inc,
# ui.inc, play.inc, isle.inc, flora.inc and fauna.inc.
#
#   RP_START   (--)          a new hero, before the place is walked in
#   RP_STATS   (--)          animal 0's protein becomes its numbers (while its file is loaded)
#   RP_GAIN    (xp --)       experience, and a level with it when there is enough
#   RP_PAY     (atp --)      money in (a negative number takes it out; RP_AFFORD first)
#   RP_AFFORD  (atp -- flag)
#   RP_HURT    (n --)        health off, never below 0;  RP_MEND (n --)  health on
#   RP_SPEND   (which -- ok)  a level's point on number 0 health 1 armour 2 power 3 speed 4 sting
#   RP_HUD     (--)          health, level, money and the experience bar, over the picture
#   RP_SAVE1   (slot -- ok)  write a save;  RP_LOAD1 (slot -- ok)  read one back
#   RP_PEEK    (slot -- ok)  only its heading, into RP_PK*, to show in the Game tab
#
# The numbers are battle.aa's, so a gene makes the same fighter in both programs:
#
#   health   60, and 1 more for every 10 amino acids, 120 at most
#   armour   glycine, alanine and serine over 15 %, 40 at most
#   power    10, and half the percentage of charged ones, D E K R
#   speed    50, less 1 for every 15 amino acids, plus the percentage of F W Y
#   sting    the percentage of cysteine
#   type     acid (D E), base (K R), oil (A L I M F W P V) or water (S T N Q H Y)
#
# A level costs 20L + 4L^2 experience and gives a point to spend on one of them.
# Money is ATP, what a cell pays with.

.const RP_VER    2                  # of the save; a later one still reads this
.const RP_MAXLV  50
.const RP_TALLY  0x7000000          # the hero's codons, 64 quads
.const RP_SVBUF  0x7001000          # a save is built here, and read back here
.const RP_SVMAX  32768
.const RP_SVHEAD 320                # magic, version, how many quads, the four file names

# ---------------------------------------------------------------------
# the hero's numbers
# ---------------------------------------------------------------------
:RP_START                           # a hero who has done nothing yet
  K 1 RP_LEVEL T  K 0 RP_XP T  K 0 RP_POINTS T  K 120 RP_ATP T
  K 0 RP_WON T  K 0 RP_LOST T  K 0 RP_RAN T
  K 0 RP_STEPS T  K 0 RP_QUIZ T  K 0 RP_QUIZN T  K 0 RP_PLAYED T
  RP_ADD K 48 K 0 FILL
  RP_MAXHP F RP_HP T
  K 0 RP_TAB T  K 0 RP_ROW T  K 0 RP_SVSLOT T
  SK_START C
  K 0 RP_NOTE STORE8 R

:RP_STATS                           # (--)  what animal 0 is made of
  K 0 AN_HERE C
  K 0 RP_AA T
  AN_PI F AN_I_NC A F D N RPS_E *
  K 1 S K 0 MAX RP_AA T             # the stop codon is not an amino acid
  RPS_GO B
:RPS_E
  !                                 # (nothing read: RP_AA stays 0)
:RPS_GO
  RP_TALLY RP_AA F RP_TALLYUP C
  RP_TALLY RP_AA F RP_FIGURE C
  RP_FGAS F RP_PGAS T  RP_FCHG F RP_PCHG T
  RP_FFWY F RP_PFWY T  RP_FCYS F RP_PCYS T
  RP_FTYPE F RP_TYPE T
  RP_BASE C RP_APPLY C IT_WEARUP C
  RP_MAXHP F RP_HP T R

:RP_TALLYUP                         # (tally n --)  count the amino acids of animal AN_PI's first n codons
  RP_TCN T RP_TT T
  RP_TT F K 512 K 0 FILL
  K 0
:RPS_L                              # ( codon-number )
  D RP_TCN F L N RPS_E1 *
  D AN_CODN C K 3 < RP_TT F A D F K 1 A Z T
  K 1 A RPS_L B
:RPS_E1
  ! R

# The numbers of any protein, from a count of its codons: the hero's, and every
# creature's.  They land in RP_F*, and whoever asked for them takes them away.
:RP_FIGURE                          # (tally aa --)
  RP_AN T RP_TP T
  &"GAS" RP_SHARE C D RP_FGAS T K 15 S K 0 MAX K 40 MIN RP_FARM T
  &"DEKR" RP_SHARE C D RP_FCHG T K 1 > K 10 A RP_FPOW T
  &"FWY" RP_SHARE C D RP_FFWY T RP_AN F K 600 MIN K 15 V S K 50 A RP_FSPD T
  &"C" RP_SHARE C D RP_FCYS T RP_FSTING T
  RP_AN F K 600 MIN K 10 V K 60 A RP_FHP T
  K 0 RP_FTYPE T K 0 RP_BESTV T
  &"DE" RP_SHARE C K 10 S K 1 < RP_BESTV T
  &"KR" RP_SHARE C K 10 S K 1 < K 1 RP_ISTYPE C
  &"ALIMFWPV" RP_SHARE C K 40 S K 2 RP_ISTYPE C
  &"STNQHY" RP_SHARE C K 26 S K 3 RP_ISTYPE C R

:RP_ISTYPE                          # (more-than-usual type --)
  U RP_BESTV F G N RPI_N *
  RP_FTYPE T RP_BESTV T R
:RPI_N
  ! ! R

:RP_SHARE                           # (letters -- percent of the protein at RP_TP)
  RP_LETT T K 0 K 0
:RPH_L                              # ( sum codon )
  D K 64 L N RPH_E *
  RP_LETT F U FA_CODE A FETCH8 RP_HAS C N RPH_N *
  D K 3 < RP_TP F A F @ A Z
:RPH_N
  K 1 A RPH_L B
:RPH_E
  ! K 100 M RP_AN F K 1 MAX V R
:RP_HAS                             # (text letter -- flag)
  U FETCH8 N RPA_NO *
  U FETCH8 U E RPA_YES *
  Z K 1 A Z RP_HAS B
:RPA_NO
  ! ! K 0 R
:RPA_YES
  ! ! K 1 R

# The points a level gives are kept apart in RP_ADD, so that a load does not have
# to undo them and the You tab can say where every number comes from.
:RP_BASE                            # the protein's own numbers, before the points
  RP_AA F K 600 MIN K 10 V K 60 A RP_MAXHP T
  RP_PGAS F K 15 S K 0 MAX K 40 MIN RP_ARM T
  RP_PCHG F K 1 > K 10 A RP_POW T
  RP_PFWY F RP_AA F K 600 MIN K 15 V S K 50 A RP_SPD T
  RP_PCYS F RP_STING T R
:RP_APPLY                           # and the spent points on top of them
  RP_MAXHP F RP_ADD F K 6 M A K 1 MAX RP_MAXHP T
  RP_ARM F RP_ADD K 8 A F A RP_ARM T
  RP_POW F RP_ADD K 16 A F A RP_POW T
  RP_SPD F RP_ADD K 24 A F K 2 M A RP_SPD T
  RP_STING F RP_ADD K 32 A F A RP_STING T
  SK_APPLY C  CE_APPLY C
  RP_HP F RP_MAXHP F MIN RP_HP T R

:RP_SPEND                           # (which 0..4 -- ok)
  RP_POINTS F N RPP_NO *
  D K 0 L U K 4 G O RPP_NO *
  K 3 < RP_ADD A D F K 1 A Z T
  RP_POINTS F K 1 S RP_POINTS T
  RP_BASE C RP_APPLY C
  K 1 R
:RPP_NO
  ! K 0 R

:RP_NEED                            # (level -- experience for the next one)
  D K 20 M Z D M K 4 M A R

:RP_GAIN                            # (xp --)
  K 0 MAX SK_XP C RP_XP F A RP_XP T
:RPG_L
  RP_LEVEL F RP_MAXLV G RPG_E *
  RP_XP F RP_LEVEL F RP_NEED C L RPG_E *
  RP_XP F RP_LEVEL F RP_NEED C S RP_XP T
  RP_LEVEL F K 1 A RP_LEVEL T
  RP_POINTS F K 1 A RP_POINTS T
  SK_LEVEL C
  MU_LEVEL C                        # and the gene itself may take a mutation
  RP_BASE C RP_APPLY C
  RP_MAXHP F RP_HP T                # a level makes you whole again
  K 1 RP_LEVELED T
  RPG_L B
:RPG_E
  RP_LEVEL F RP_MAXLV L RPG_R *
  K 0 RP_XP T                       # at 50 there is nothing left to earn
:RPG_R
  R

:RP_PAY                             # (atp --)
  RP_ATP F A K 0 MAX RP_ATP T R
:RP_AFFORD                          # (atp -- flag)
  RP_ATP F Z L N R
:RP_HURT                            # (n --)
  RP_HP F Z S K 0 MAX RP_HP T R
:RP_MEND                            # (n --)
  RP_HP F A RP_MAXHP F MIN RP_HP T R

:RP_TYPENAME                        # (type -- text)
  K 3 P K 3 < RP_TYPES A F R

# ---------------------------------------------------------------------
# the save
# ---------------------------------------------------------------------
# RP_VARS is a list of addresses that ends in 0.  A save holds their values in
# that order, so a later step adds to the end of the list and still reads an
# older file: what is not in it keeps the value a new hero has.
:RP_NVARS                           # (-- how many)
  K 0
:RPN_L
  D K 3 < RP_VARS A F N RPN_E *
  K 1 A RPN_L B
:RPN_E
  R

:RP_SAVE1                           # (slot 0..2 -- ok)
  RP_SLOTPATH C
  &"CATGRPG" RP_SVBUF K 8 MOVE     # (src dst n), and not the other way about
  RP_VER RP_SVBUF K 8 A T
  RP_NVARS C D RP_SVBUF K 16 A T RP_NV T
  K 0
:RPV_L                              # ( i )  the four files this hero lives in
  D K 4 L N RPV_E *
  D K 6 < CHO A  U K 6 < RP_SVBUF K 24 A A  K 64 MOVE
  K 1 A RPV_L B
:RPV_E
  !
  K 0
:RPW_L                              # ( i )
  D RP_NV F L N RPW_E *
  D K 3 < RP_VARS A F F  U K 3 < RP_SVBUF RP_SVHEAD A A T
  K 1 A RPW_L B
:RPW_E
  !
  RP_SVBUF RP_SVHEAD A RP_NV F K 3 < A RP_SAVEBLOBS C RP_SVBUF S RP_SVLEN T
  RP_PATH RP_SVBUF RP_SVLEN F K 0 FSSAVE
  N R

# Beyond the quads a save holds whole blocks of memory, listed in RP_BLOBS as address and
# length, nothing at the end.  Add to the list and an older save still loads: it simply has
# fewer of them, and what it does not hold keeps the value it has.
:RP_SAVEBLOBS                       # (dst -- end)
  RP_BD T  RP_BLOBS RP_BP T
:RPS_BL
  RP_BP F F N RPS_BE *
  RP_BP F F  RP_BD F  RP_BP F K 8 A F  MOVE
  RP_BD F RP_BP F K 8 A F A RP_BD T
  RP_BP F K 16 A RP_BP T
  RPS_BL B
:RPS_BE
  RP_BD F R
:RP_LOADBLOBS                       # (src bytes --)  as many of them as the file holds
  RP_BN T RP_BD T  RP_BLOBS RP_BP T
:RPL_BL
  RP_BP F F N RPL_BE *
  RP_BP F K 8 A F RP_BN F G RPL_BE *      # the file stops here: the rest keep what they have
  RP_BD F  RP_BP F F  RP_BP F K 8 A F  MOVE
  RP_BD F RP_BP F K 8 A F A RP_BD T
  RP_BN F RP_BP F K 8 A F S RP_BN T
  RP_BP F K 16 A RP_BP T
  RPL_BL B
:RPL_BE
  R

:RP_READ1                           # (slot -- bytes | 0)  the file into RP_SVBUF
  RP_SLOTPATH C
  RP_PATH FSFIND D N RPR_NO *
  D FSSIZE                          # ( id size )
  D RP_SVMAX G  U RP_SVHEAD L  O RPR_NO2 *
  Z RP_SVBUF FSLOAD N RPR_NO1 *     # ( size )
  RP_SVBUF &"CATGRPG" K 8 RP_SAME C N RPR_NO1 *
  D RP_SVLEN T R
:RPR_NO2
  ! !
:RPR_NO
  ! K 0 R
:RPR_NO1
  ! K 0 R
:RP_SAME                            # (a b n -- flag)
  RP_SN T RP_SB T RP_SA T
  K 0
:RPQ_L                              # ( i )
  D RP_SN F L N RPQ_YES *
  D RP_SA F A FETCH8  U RP_SB F A FETCH8  E N RPQ_NO *
  K 1 A RPQ_L B
:RPQ_YES
  ! K 1 R
:RPQ_NO
  ! K 0 R

:RP_LOAD1                           # (slot -- ok)
  RP_READ1 C D N RPL_NO *
  !
  RP_SVBUF K 16 A F RP_FNV T                   # the quads the file says it holds
  RP_FNV F RP_NVARS C MIN RP_NV T              # of which this build knows these
  K 0
:RPL_L                              # ( i )
  D RP_NV F L N RPL_E *
  D K 3 < RP_SVBUF RP_SVHEAD A A F  U K 3 < RP_VARS A F T
  K 1 A RPL_L B
:RPL_E
  !
  RP_SVBUF RP_SVHEAD A RP_FNV F K 3 < A                  # and then the blocks
  RP_SVLEN F RP_SVHEAD S RP_FNV F K 3 < S K 0 MAX
  RP_LOADBLOBS C
  RP_BASE C RP_APPLY C IT_WEARUP C
  RP_LEVEL F K 1 MAX RP_MAXLV MIN RP_LEVEL T
  RP_HP F K 1 MAX RP_MAXHP F MIN RP_HP T
  K 1 R
:RPL_NO
  ! K 0 R

:RP_PEEK                            # (slot -- ok)  the heading only
  RP_READ1 C N RPE_NO *
  RP_SVBUF K 24 A RP_PKWHO K 64 MOVE
  RP_SVBUF RP_SVHEAD A F RP_PKLV T
  RP_SVBUF RP_SVHEAD A K 8 A F RP_PKXP T
  RP_SVBUF RP_SVHEAD A K 16 A F RP_PKATP T
  K 1 R
:RPE_NO
  K 0 R

:RP_SLOTPATH                        # (slot --)  RP_PATH is its file
  RP_PATH UI_NEW C &"/world" UI_ADD C K 1 A UI_ADDN C &".rpg" UI_ADD C R

# ---------------------------------------------------------------------
# the rows over the picture while you walk
# ---------------------------------------------------------------------
:RP_NOTICE                          # (--)  a line along the bottom, while it lasts
  RP_NOTEN F N RPN_R *
  RP_NOTEN F K 1 S RP_NOTEN T
  GWIDTH K 960 V K 1 MAX RP_TS T
  K 0  GHEIGHT RP_TS F K 22 M S  GWIDTH  RP_TS F K 22 M  K 0x0C0A1EE0 FILLRECT
  RP_CRY   RP_TS F K 8 M  GHEIGHT RP_TS F K 16 M S  K 0xFFE45E  K -1 RP_TS F GTEXTS
:RPN_R
  R
:RP_SAYIT                           # (--)  begin such a line
  RP_CRY UI_NEW B
:RP_ADDIT                           # (text --)
  UI_ADD B
:RP_ADDN                            # (n --)
  UI_ADDN B
:RP_SHOWIT                          # (--)  and leave it up for a few seconds
  K 300 RP_NOTEN T R
:RP_TELL                            # (text --)  all of that at once
  RP_SAYIT C RP_ADDIT C RP_SHOWIT B

:RP_HUD
  RP_NOTICE C
  RP_QUIET F RPU_R *
  GWIDTH K 960 V K 1 MAX RP_TS T
  K 0 K 0 RP_TS F K 230 M RP_TS F K 52 M K 0x0C0A1E FILLRECT
  K 0 K 0 RP_TS F K 230 M RP_TS F K 0xFF2BD6 FILLRECT
  RP_TS F K 6 M RP_HX T  RP_TS F K 5 M RP_HY T
  AN_PI F AN_I_NAME A K 0xF0F6FF RP_SAY C
  &"  L" RP_LAB C RP_LEVEL F RP_VAL C
  RP_TS F K 6 M RP_HX T  RP_TS F K 18 M RP_HY T
  &"life " RP_LAB C RP_HP F RP_VAL C &" / " RP_LAB C RP_MAXHP F RP_VAL C
  RP_TS F K 6 M RP_HX T  RP_TS F K 31 M RP_HY T
  &"ATP " RP_LAB C RP_ATP F RP_VAL C
  RP_POINTS F N RPU_1 *
  &"   +" RP_LAB C RP_POINTS F RP_VAL C &" to spend" RP_LAB C
:RPU_1
  RP_TS F K 6 M  RP_TS F K 44 M  RP_TS F K 218 M  RP_TS F K 4 M  K 0x241C44 FILLRECT
  RP_LEVEL F RP_MAXLV L N RPU_R *
  RP_XP F K 218 M RP_LEVEL F RP_NEED C K 1 MAX V K 218 MIN K 0 MAX RP_TS F M
  RP_TS F K 6 M  Z  RP_TS F K 44 M  Z  RP_TS F K 4 M  K 0x40E8FF FILLRECT
:RPU_R
  R
:RP_LAB
  K 0x8A93B8 RP_SAY B
:RP_VAL
  UI_NUM C K 0xFFE45E
:RP_SAY                             # (text rgb --)  and move along
  U RP_HX F RP_HY F K 3 ' K -1 RP_TS F GTEXTS
  ! STRLEN K 3 < RP_TS F M RP_HX F A RP_HX T R

.align 8
:RP_TYPES .quad RP_TY0 RP_TY1 RP_TY2 RP_TY3
:RP_TY0 .string "acid"
:RP_TY1 .string "base"
:RP_TY2 .string "oil"
:RP_TY3 .string "water"

# ---------------------------------------------------------------------
# what a save holds.  Append to this list only: an older file is read as
# far as it goes, and what is missing keeps a new hero's value.
# ---------------------------------------------------------------------
.align 8
:RP_VARS .quad RP_LEVEL RP_XP RP_ATP RP_POINTS RP_HP
         .quad RP_WON RP_LOST RP_RAN RP_STEPS RP_QUIZ RP_QUIZN RP_PLAYED
         .quad RP_ADD RP_ADD1 RP_ADD2 RP_ADD3 RP_ADD4
         .quad RP_OSND RP_OMUS RP_ODIFF RP_OPEACE RP_OSPEED RP_OTEXT
         .quad RP_OCAM RP_OTURN RP_OPLANT RP_OMAP RP_OCOL RP_QUIET
         .quad IT_CHN IT_OPENED IT_SHOPC
         .quad SK_PT SC_MISSC SC_MISSW
         .quad CE_DIV CE_MADE CE_WHEN
         .quad QU_ST QU_SB QU_SEEN QU_DONE QU_ACHB QU_ACHN QU_TIPS QU_DAY QU_TALKED QU_WB
         .quad PT_OUT PT_PICK PT_NTAME PT_NBORN PT_LAST MU_ON MU_LAST
         .quad SY_OFF SY_FIX SY_HOLD SY_PICKED
         .quad TV_SWIM TV_GLIDE TV_GLN TV_FISH TV_FISHN TV_HOME TV_HOMEP
         .quad TV_CAUGHT TV_BIG TV_BIGK TV_SOWS TV_SLEPT TV_TRAVN TV_SAILS
         .quad CV_WENT CV_PITS CV_FINDS CV_DEEP CV_KEEPS
         .quad AR_RUNS AR_BESTW RP_NG RP_WONG RP_OONE
         .quad 0

:RP_LEVEL  .quad 1
:RP_XP     .quad 0
:RP_ATP    .quad 120
:RP_POINTS .quad 0
:RP_HP     .quad 60
:RP_WON    .quad 0
:RP_LOST   .quad 0
:RP_RAN    .quad 0
:RP_STEPS  .quad 0
:RP_QUIZ   .quad 0
:RP_QUIZN  .quad 0
:RP_PLAYED .quad 0
# the points spent, one number after the other: health armour power speed sting
:RP_ADD    .quad 0
:RP_ADD1   .quad 0
:RP_ADD2   .quad 0
:RP_ADD3   .quad 0
:RP_ADD4   .quad 0
:RP_ADD5   .quad 0
# the options
:RP_OSND   .quad 7                  # sound, 0 to 10
:RP_OMUS   .quad 5                  # music
:RP_ODIFF  .quad 1                  # 0 gentle 1 even 2 hard
:RP_OPEACE .quad 0                  # 1: nothing attacks you
:RP_OSPEED .quad 1                  # battle: 0 slow 1 even 2 quick
:RP_OTEXT  .quad 1                  # 0 small 1 even 2 large
:RP_OCAM   .quad 140000             # how far the camera is
:RP_OTURN  .quad 100                # turning, in percent
:RP_OPLANT .quad 200000             # how far plants are drawn in full
:RP_OMAP   .quad 1                  # 0 off 1 small 2 large
:RP_OCOL   .quad 0                  # 0 the usual colours, 1 2 3 for colour-blind players
:RP_QUIET  .quad 0                  # 1: no rows over the picture
# the protein's own numbers
:RP_MAXHP  .quad 60
:RP_ARM    .quad 0
:RP_POW    .quad 10
:RP_SPD    .quad 50
:RP_STING  .quad 0
:RP_TYPE   .quad 0
:RP_AA     .quad 0
:RP_PGAS   .quad 0
:RP_PCHG   .quad 0
:RP_PFWY   .quad 0
:RP_PCYS   .quad 0
:RP_BESTV  .quad 0
:RP_LETT   .quad 0
:RP_TP     .quad 0
:RP_AN     .quad 0
:RP_TT     .quad 0
:RP_TCN    .quad 0
:RP_FHP    .quad 0
:RP_FARM   .quad 0
:RP_FPOW   .quad 0
:RP_FSPD   .quad 0
:RP_FSTING .quad 0
:RP_FTYPE  .quad 0
:RP_FGAS   .quad 0
:RP_FCHG   .quad 0
:RP_FFWY   .quad 0
:RP_FCYS   .quad 0
:RP_LEVELED .quad 0
:RP_SVLEN   .quad 0
:RP_FNV     .quad 0
:RP_BD      .quad 0
:RP_BP      .quad 0
:RP_BN      .quad 0
:RP_BLOBS   .quad IT_BAG 144  IT_WORN 40  IT_BASE 32  IT_CHEST 768
            .quad SK_ON 144  SK_SLOT 32
            .quad SC_MISS 256  CE_LV 32
            .quad QU_JOBS 192
            .quad PT_PETS 960  PT_GENES 3072  MU_WHERE 96
            .quad SY_RIPE 800
            .quad TV_TROPH 800  TV_FIELD 800  TV_CHEST 160  TV_SEEN 128
            .quad CV_CLEAR 16  CV_TOOK 1200  AR_TABLE 120
            .quad 0 0
:RP_NOTEN   .quad 0
:RP_CRY     .zero 192
# the save
:RP_NV     .quad 0
:RP_SA     .quad 0
:RP_SB     .quad 0
:RP_SN     .quad 0
:RP_PKLV   .quad 0
:RP_PKXP   .quad 0
:RP_PKATP  .quad 0
:RP_SVSLOT .quad 0
# the info screen
:RP_TAB    .quad 0
:RP_ROW    .quad 0
:RP_TS     .quad 1
:RP_HX     .quad 0
:RP_HY     .quad 0
:RP_PKWHO  .zero 72
:RP_PATH   .zero 80
:RP_NOTE   .zero 128
