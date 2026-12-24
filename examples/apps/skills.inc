# skills.inc -- eighteen skills in three branches, a point to spend every other level, and
# the three new battle moves they teach.  It comes after fight.inc and items.inc.
#
#   SK_START   (--)             a hero who has learned nothing
#   SK_LEVEL   (--)             a level has been reached: a point at every even one
#   SK_HAS     (i -- flag)      is skill i learned?
#   SK_CAN     (i -- flag)      can it be learned now: a point, and the one above it learned
#   SK_LEARN   (i -- ok)        spend the point on it
#   SK_APPLY   (--)             the ones that change your numbers, after RP_APPLY
#   SK_XP      (n -- n)         what the Scientist branch adds to experience
#   SK_ATP     (n -- n)         and to the money a fight pays
#   SK_PRICE   (n -- n)         what a shop asks of you
#   SK_MEND    (n -- n)         how much a thing you use mends
#   SK_REFOLD  (n -- n)         how much a Refold mends
#   SK_RUNS    (-- flag)        does running away always work?
#   SK_CHEST   (-- n)           things a chest holds over the usual
#   SK_WALK    (n -- n)         how fast you walk
#   SK_MOVEOF  (key 1..4 -- move)   which move that key does for you
#   SK_MOVE    (i -- move | 0)  the move skill i teaches
#   SK_PUT     (i --)           that move into the next key, or out again
#   SK_NAME    (i -- text)      SK_WHAT (i -- text)  SK_BRNAME (b -- text)
#
# The three branches are Fighter (0-5), Explorer (6-11) and Scientist (12-17).  Within a
# branch they come in order: the second needs the first, and so on, so a hero of 50 levels
# has 25 points and cannot have everything.  Two players with the same gene can play it
# quite differently, which is the point of them.

.const SK_N    18
.const SK_PER  6                    # in each branch
.const SK_BRS  3

:SK_START                           # nothing learned, and the keys as they come
  SK_ON SK_N K 3 < K 0 FILL
  K 0 SK_PT T
  K 1 SK_SLOT T
  K 2 SK_SLOT K 8 A T
  K 3 SK_SLOT K 16 A T
  K 4 SK_SLOT K 24 A T R

:SK_LEVEL                           # a point every other level
  RP_LEVEL F K 2 % SKV_R *
  SK_PT F K 1 A SK_PT T
:SKV_R
  R

:SK_LEARNED                         # (-- how many you have learned)
  K 0 K 0                           # ( n i )
:SKL_L
  D SK_N L N SKL_E *
  D K 3 < SK_ON A F N SKL_N *
  Z K 1 A Z
:SKL_N
  K 1 A SKL_L B
:SKL_E
  ! R

:SK_HAS                             # (i -- flag)
  D K 0 L SKH_NO *
  D SK_N G SKH_NO *
  K 3 < SK_ON A F R
:SKH_NO
  ! K 0 R

:SK_CAN                             # (i -- flag)
  SK_PT F N SKC_NO *
  D SK_HAS C SKC_NO *               # it is learned already
  D SK_PER % N SKC_YES *            # the first of a branch needs nothing before it
  K 1 S SK_HAS C R
:SKC_YES
  ! K 1 R
:SKC_NO
  ! K 0 R

:SK_LEARN                           # (i -- ok)
  D SK_CAN C N SKL_NO *
  K 3 < SK_ON A K 1 Z T
  SK_PT F K 1 S SK_PT T
  RP_BASE C RP_APPLY C
  K 1 R
:SKL_NO
  ! K 0 R

# The passive ones.  RP_APPLY puts the protein's numbers and the spent points together and
# then calls this, so a skill is never counted twice however often the numbers are worked out.
:SK_APPLY
  K 0 SK_HAS C N SKA_1 *
  RP_POW F K 11 M K 10 V RP_POW T             # a strong arm
:SKA_1
  K 1 SK_HAS C N SKA_2 *
  RP_ARM F K 11 M K 10 V K 60 MIN RP_ARM T    # a thick coat
:SKA_2
  K 2 SK_HAS C N SKA_3 *
  RP_SPD F K 11 M K 10 V RP_SPD T             # quick
:SKA_3
  K 3 SK_HAS C N SKA_4 *
  RP_STING F K 2 A RP_STING T                 # venom
:SKA_4
  K 10 SK_HAS C N SKA_5 *
  RP_MAXHP F K 13 M K 12 V RP_MAXHP T         # a stout heart
:SKA_5
  R

:SK_XP                              # (n -- n)
  K 12 SK_HAS C N SKX_1 *
  K 5 M K 4 V                                 # a scholar
:SKX_1
  K 16 SK_HAS C N SKX_2 *
  K 11 M K 10 V                               # an analyst
:SKX_2
  R

:SK_ATP                             # (n -- n)
  K 9 SK_HAS C N SKT_1 *
  K 6 M K 5 V                                 # a wanderer
:SKT_1
  K 16 SK_HAS C N SKT_2 *
  K 11 M K 10 V
:SKT_2
  R

:SK_PRICE                           # (n -- n)
  K 14 SK_HAS C N SKR_1 *
  K 4 M K 5 V K 1 MAX                         # a trader
:SKR_1
  R

:SK_MEND                            # (n -- n)
  K 13 SK_HAS C N SKE_1 *
  K 3 M K 2 V                                 # a healer
:SKE_1
  R

:SK_REFOLD                          # (n -- n)
  K 4 SK_HAS C N SKF_1 *
  K 4 M K 3 V                                 # a second wind: a third, not a quarter
:SKF_1
  R

:SK_RUNS                            # (-- flag)  sure foot
  K 8 SK_HAS C R

:SK_CHEST                           # (-- n)  a forager finds one thing more
  K 7 SK_HAS C R

:SK_WALK                            # (n -- n)  long legs
  K 6 SK_HAS C N SKW_1 *
  K 8 M K 7 V
:SKW_1
  R

# ---------------------------------------------------------------------
# the moves these teach, and which key does which
# ---------------------------------------------------------------------
:SK_MOVE                            # (i -- move | 0)
  D K 5 E SKM_C *
  D K 11 E SKM_D *
  D K 17 E SKM_T *
  ! K 0 R
:SKM_C  ! K 5 R
:SKM_D  ! K 6 R
:SKM_T  ! K 7 R

:SK_MOVEOF                          # (key 1..4 -- move)
  K 1 S D K 0 L SKO_NO *
  D K 4 G SKO_NO *
  K 3 < SK_SLOT A F R
:SKO_NO
  ! K 1 R

:SK_MOVEIS                          # (move -- key | -1)  which key it is under now
  K 1                               # the first key is always Strike
:SKI_L                              # ( move key )
  D K 4 L N SKI_E *
  D K 3 < SK_SLOT A F K 2 ' E SKI_F *
  K 1 A SKI_L B
:SKI_E
  ! ! K -1 R
:SKI_F
  Z ! R

:SK_SETKEY                          # (move key --)
  K 3 < SK_SLOT A T R
:SK_DEFKEY                          # (key --)  what that key does without a skill
  D K 1 A Z K 3 < SK_SLOT A T R

:SK_PUT                             # (i --)  its move under the next key, or out again
  D SK_HAS C N SKP_R *
  SK_MOVE C D N SKP_R *
  D SK_MOVEIS C
  D K 0 L SKP_FIRST *
  D K 3 E SKP_LAST *
  D SK_DEFKEY C
  K 1 A SK_SETKEY C R
:SKP_FIRST
  ! K 1 SK_SETKEY C R
:SKP_LAST
  SK_DEFKEY C ! R
:SKP_R
  ! R

:SK_NAME                            # (i -- text)
  K 3 < SK_NAMES A F R
:SK_WHAT                            # (i -- text)
  K 3 < SK_WHATS A F R
:SK_BRNAME                          # (b -- text)
  K 3 < SK_BRNS A F R

.align 8
:SK_NAMES .quad SK_N0 SK_N1 SK_N2 SK_N3 SK_N4 SK_N5
          .quad SK_N6 SK_N7 SK_N8 SK_N9 SK_N10 SK_N11
          .quad SK_N12 SK_N13 SK_N14 SK_N15 SK_N16 SK_N17
:SK_WHATS .quad SK_W0 SK_W1 SK_W2 SK_W3 SK_W4 SK_W5
          .quad SK_W6 SK_W7 SK_W8 SK_W9 SK_W10 SK_W11
          .quad SK_W12 SK_W13 SK_W14 SK_W15 SK_W16 SK_W17
:SK_BRNS  .quad SK_B0 SK_B1 SK_B2
:SK_N0  .string "strong arm"
:SK_N1  .string "thick coat"
:SK_N2  .string "quick"
:SK_N3  .string "venom"
:SK_N4  .string "second wind"
:SK_N5  .string "crush"
:SK_N6  .string "long legs"
:SK_N7  .string "forager"
:SK_N8  .string "sure foot"
:SK_N9  .string "wanderer"
:SK_N10 .string "stout heart"
:SK_N11 .string "pathfinder"
:SK_N12 .string "scholar"
:SK_N13 .string "healer"
:SK_N14 .string "trader"
:SK_N15 .string "chemist"
:SK_N16 .string "analyst"
:SK_N17 .string "catalyst"
:SK_W0  .string "a tenth more power"
:SK_W1  .string "a tenth more armour"
:SK_W2  .string "a tenth more speed"
:SK_W3  .string "two more sting"
:SK_W4  .string "a Refold mends a third of you, not a quarter"
:SK_W5  .string "the move Crush: half the armour counts against it"
:SK_W6  .string "you walk a seventh faster"
:SK_W7  .string "a chest holds one thing more"
:SK_W8  .string "running away always works"
:SK_W9  .string "a fifth more ATP from a fight"
:SK_W10 .string "a twelfth more health"
:SK_W11 .string "the move Dodge: the next blow against you is halved"
:SK_W12 .string "a quarter more experience"
:SK_W13 .string "a thing you use mends half as much again"
:SK_W14 .string "a fifth off what a shop asks"
:SK_W15 .string "making a thing also pays experience"
:SK_W16 .string "a tenth more of all a fight pays"
:SK_W17 .string "the move Catalyse: your next blow counts double"
:SK_B0  .string "Fighter"
:SK_B1  .string "Explorer"
:SK_B2  .string "Scientist"
.align 8
:SK_PT    .quad 0                   # points not yet spent
:SK_ON    .zero 144                 # SK_N quads: 1 where it is learned
:SK_SLOT  .quad 1 2 3 4             # the move each of the four keys does
