# isle.inc -- a genome as an island, for programs that walk about on one (world.aa).
#   MAIN B  .include "fasta.inc"  .include "dna.inc"  .include "g3d.inc"  .include "isle.inc"  :MAIN
#
#   IS_MITO    (--)          after FA_LOAD: the genetic code of its title (in a mitochondrion TGA is W)
#   IS_CODE0   (--)          the usual code again
#   IS_ISLAND  (--)          the bases fasta.inc has loaded become the tables below
#   IS_HIGHAT  (i j -- y)    how high the ground is at a place        IS_LAKE (place -- flag)
#   IS_SKY     (--)          fog and colours; IS_NIGHT 1 is night     IS_TINT (rgb -- rgb)
#   IS_HEAVEN IS_SEA IS_PATCH IS_CHARTS    a picture: see DRAW in world.aa.  IS_EX IS_EZ is the
#                            eye, IS_SY IS_CY where it looks, IS_ATX IS_ATZ the arrow on the map
#
# The rules are those of landscape.aa, where they are explained: GC is height, stop codons are
# springs, open reading frames are fields with a city in the middle.  A place is 1 wide, and
# the middle of the island is x = 0, z = 0.

.const IS_HT     0x500000           # for each place (z * IS_SIDE + x), a quad: its height, 0 to 1023,
.const IS_LEV    0x508000           # and with the hollows filled up
.const IS_FLOW   0x510000           # the stop codons whose water comes through
.const IS_DRAIN  0x518000           # the place it runs on to, + 1.  0: the sea
.const IS_OWN    0x520000           # the gene there, 1 ..., or 0
.const IS_HOUSE  0x528000           # how high, 16.16
.const IS_PAINT  0x530000           # and which colour
.const IS_LAND   0x538000           # the colour of the ground,
.const IS_CHART  0x540000           # and on the map
.const IS_PLACEOF 0x548000          # curve -> place
.const IS_CURVEOF 0x550000          # place -> curve
.const IS_LINK   0x558000           # the flood: the next one in the queue,
.const IS_ORDER  0x560000           # who was reached when,
.const IS_HEADQ  0x568000           # and a queue for each height
.const IS_TAILQ  0x56A000
.const IS_GENET  0x56C000           # the genes, 64 bytes each: amino acids, strand, from, to, first and last cell
.const IS_MAXGENE 99
.const IS_DEEP   80                 # a hollow filled up this much is a lake
.const IS_WATERC 0x2C78E0

:IS_OF                              # (place table -- what it has there)
  Z K 3 < A F R
:IS_SET                             # (what place table --)
  Z K 3 < A T R

# ---------------------------------------------------------------------
# building the island
# ---------------------------------------------------------------------
:IS_CODE0
  K '*' FA_CODE K 14 A STORE8 R
:IS_MITO                            # a mitochondrion: TGA is W
  IS_CODE0 C
  FA_TITLE
:IS_MI_L
  D FETCH8 N IS_MI_E *
  D &"mitochondrion"
:IS_MI_C                            # ( p a b )
  D FETCH8 N IS_MI_Y *
  U FETCH8 U FETCH8 E N IS_MI_N *
  K 1 A Z K 1 A Z IS_MI_C B
:IS_MI_N
  ! ! K 1 A IS_MI_L B
:IS_MI_Y
  ! !  K 'W' FA_CODE K 14 A STORE8
:IS_MI_E
  ! R

:IS_ISLAND
  K 0 IS_NGENE T  K 0 IS_STOPS T
  FA_LEN F K 4096 L K 32 M K 64 Z S IS_SIDE T
  IS_SIDE F D M IS_CELLS T
  IS_SIDE F K 11000 M K -344000 A K 200000 MAX IS_TALL T  # how high the peaks are: 5.5, or 3
  IS_HT K 0x6E000 K 0 FILL
  IS_FOLD C  IS_HEIGHTS C
  K 3
:IS_IS_S                            # rounder: three times each way
  K 1 IS_SMOOTH C IS_SIDE F IS_SMOOTH C
  K 1 S D IS_IS_S *
  !
  IS_STRETCH C  IS_FLOOD C  IS_GATHER C  IS_GENES C  IS_COLOURS B

:IS_FIRSTB                          # (cell -- its first base)
  FA_LEN F M IS_CELLS F V R
:IS_MIDB                            # (cell -- its middle one)
  D IS_FIRSTB C Z K 1 A IS_FIRSTB C A K 1 > R

:IS_FOLD                            # the Hilbert curve
  K 0
:IS_HB_L                            # ( d )
  D IS_CELLS F L N IS_HB_E *
  K 0 IS_HX T K 0 IS_HY T  K 1 IS_HS T
  D                                 # ( d rest )
:IS_HB_S
  IS_HS F IS_SIDE F L N IS_HB_P *
  D K 1 > K 1 P IS_RX T  D IS_RX F X K 1 P IS_RY T
  IS_RY F IS_HB_M *
  IS_RX F N IS_HB_X *
  IS_HS F K 1 S D IS_HX F S IS_HX T IS_HY F S IS_HY T
:IS_HB_X
  IS_HX F IS_HY F IS_HX T IS_HY T
:IS_HB_M
  IS_HS F IS_RX F M IS_HX F A IS_HX T  IS_HS F IS_RY F M IS_HY F A IS_HY T
  K 2 >  IS_HS F K 1 < IS_HS T IS_HB_S B
:IS_HB_P
  !
  D IS_HY F IS_SIDE F M IS_HX F A   # ( d d place )
  U U IS_CURVEOF IS_SET C
  Z IS_PLACEOF IS_SET C
  K 1 A IS_HB_L B
:IS_HB_E
  ! R

:IS_HEIGHTS                         # how many of the bases around each place are C or G, in 4096ths; and its springs
  FA_LEN F K 1 < IS_CELLS F V K 20 MAX IS_WIN T
  K 0
:IS_HE_L                            # ( c )
  D IS_CELLS F L N IS_HE_E *
  D IS_PLACEOF IS_OF C IS_HP T
  D IS_MIDB C D IS_WIN F S K 0 MAX IS_WA T  IS_WIN F A FA_LEN F MIN IS_WB T
  K 0 IS_WA F
:IS_HE_B                            # ( c n i )
  D IS_WB F L N IS_HE_B1 *
  D FA_SEQ A FETCH8 K 1 P @ A Z K 1 A IS_HE_B B
:IS_HE_B1
  !
  K 12 < IS_WB F IS_WA F S V IS_HP F IS_HT IS_SET C
  D K 1 A IS_FIRSTB C FA_LEN F K 2 S MIN IS_WB T
  K 0 U IS_FIRSTB C
:IS_HE_S                            # ( c n i )
  D IS_WB F L N IS_HE_S1 *
  D FA_SEQ A FA_CODON C FA_CODE A FETCH8 K '*' E @ A Z K 1 A IS_HE_S B
:IS_HE_S1
  !
  D IS_STOPS F A IS_STOPS T
  IS_HP F IS_FLOW IS_SET C
  K 1 A IS_HE_L B
:IS_HE_E
  ! R

:IS_SMOOTH                          # (step --)  a quarter of both neighbours, along x (1) or z (IS_SIDE)
  IS_STEPP T
  IS_HT IS_ORDER IS_CELLS F K 3 < MOVE  # (IS_ORDER is free until the flood)
  K 0
:IS_SM_L                            # ( p )
  D IS_CELLS F L N IS_SM_E *
  D IS_STEPP F K 1 E N IS_SM_Z *
  IS_SIDE F % IS_SM_1 B
:IS_SM_Z
  IS_SIDE F V
:IS_SM_1                            # ( p how-far-along )
  IS_ALONG T
  D IS_ORDER IS_OF C K 1 < IS_HV T
  D IS_ALONG F K 0 G IS_STEPP F M S IS_ORDER IS_OF C IS_HV F A IS_HV T
  D IS_ALONG F IS_SIDE F K 1 S L IS_STEPP F M A IS_ORDER IS_OF C IS_HV F A K 2 >
  U IS_HT IS_SET C
  K 1 A IS_SM_L B
:IS_SM_E
  ! R

:IS_STRETCH                         # the lowest becomes 0 and the highest 1023
  K 4096 IS_LOW T K 0 IS_HIGH T
  K 0
:IS_ST_L
  D IS_CELLS F L N IS_ST_M *
  D IS_HT IS_OF C D IS_LOW F MIN IS_LOW T IS_HIGH F MAX IS_HIGH T
  K 1 A IS_ST_L B
:IS_ST_M
  ! K 0
:IS_ST_N
  D IS_CELLS F L N IS_ST_E *
  D IS_HT IS_OF C IS_LOW F S K 1023 M IS_HIGH F IS_LOW F S K 1 MAX V
  U IS_HT IS_SET C
  K 1 A IS_ST_N B
:IS_ST_E
  ! R

# The sea rises and comes in from the coast, always over the lowest place it
# can reach.  Where it came from is where water runs off to; and a place that
# is lower than its way out is filled up to it.
:IS_FLOOD
  K 0 IS_DONE T
  K 0
:IS_FL_C                            # the coast
  D IS_CELLS F L N IS_FL_C1 *
  D IS_SIDE F % D N Z IS_SIDE F K 1 S E O
  U IS_SIDE F V D N Z IS_SIDE F K 1 S E O O N IS_FL_CN *
  D K 0 U IS_HT IS_OF C IS_REACH C
:IS_FL_CN
  K 1 A IS_FL_C B
:IS_FL_C1
  !
  K 0
:IS_FL_L                            # ( height )
  D K 1024 L N IS_FL_E *
  D K 3 < IS_HEADQ A D F D N IS_FL_N *  # ( height queue place+1 )
  D K 1 S IS_LINK IS_OF C K 2 ' T
  Z !
  K 1 S D IS_DONE F IS_ORDER IS_SET C  IS_DONE F K 1 A IS_DONE T  # ( height place )
  D IS_SIDE F % N IS_FL_1 *
  D K 1 S IS_SPREAD C
:IS_FL_1
  D IS_SIDE F % IS_SIDE F K 1 S E IS_FL_2 *
  D K 1 A IS_SPREAD C
:IS_FL_2
  D IS_SIDE F L IS_FL_3 *
  D IS_SIDE F S IS_SPREAD C
:IS_FL_3
  D IS_SIDE F A IS_CELLS F L N IS_FL_4 *
  D IS_SIDE F A IS_SPREAD C
:IS_FL_4
  ! IS_FL_L B
:IS_FL_N
  ! ! K 1 A IS_FL_L B
:IS_FL_E
  ! R
:IS_SPREAD                          # ( height place next -- height place )
  D IS_OWN IS_OF C IS_SP_N *        # (IS_OWN says who was reached, until there are genes)
  U K 1 A  U IS_HT IS_OF C K 4 ' MAX  IS_REACH C R
:IS_SP_N
  ! R
:IS_REACH                           # (place from+1 level --)  into the queue of its level
  IS_LVL T U IS_DRAIN IS_SET C
  IS_LVL F U IS_LEV IS_SET C
  K 1 U IS_OWN IS_SET C
  K 0 U IS_LINK IS_SET C
  K 1 A                             # ( place+1 )
  IS_LVL F K 3 < IS_HEADQ A F N IS_RE_1 *
  D IS_LVL F K 3 < IS_TAILQ A F K 1 S IS_LINK IS_SET C IS_RE_2 B
:IS_RE_1
  D IS_LVL F K 3 < IS_HEADQ A T
:IS_RE_2
  IS_LVL F K 3 < IS_TAILQ A T R

:IS_GATHER                          # the water: from the place reached last to the first
  IS_CELLS F
:IS_GA_L
  D N IS_GA_E *
  K 1 S
  D IS_ORDER IS_OF C D IS_DRAIN IS_OF C D N IS_GA_N *  # ( i place to+1 )
  K 1 S  Z IS_FLOW IS_OF C U IS_FLOW IS_OF C A Z IS_FLOW IS_SET C
  IS_GA_L B
:IS_GA_N
  ! ! IS_GA_L B
:IS_GA_E
  !
  IS_STOPS F K 48 V K 2 MAX IS_RIVER T
  IS_OWN IS_CELLS F K 3 < K 0 FILL R

:IS_WET                             # (place -- river or lake?)
  D IS_FLOW IS_OF C IS_RIVER F L N Z IS_LAKE C O R
:IS_LAKE                            # (place -- 0|1)
  D IS_LEV IS_OF C Z IS_HT IS_OF C S IS_DEEP L N R

:IS_GENES
  K 50 FA_ORFS C
  K 0
:IS_GE_L                            # ( i )
  D FA_NORF F L N IS_GE_E *
  IS_NGENE F IS_MAXGENE L N IS_GE_E *
  D FA_ORF C IS_REC T
  IS_REC F K 24 A F IS_REC F K 32 A F U U MIN K 1 S IS_GFROM T MAX IS_GTO T
  IS_GFROM F IS_CELLS F M FA_LEN F V IS_CA T
  IS_GTO F K 1 S IS_CELLS F M FA_LEN F V IS_CB T
  K 0 IS_CA F
:IS_GE_C                            # ( i taken c )
  D IS_CB F G IS_GE_C1 *
  D IS_PLACEOF IS_OF C IS_OWN IS_OF C K 0 G @ A Z K 1 A IS_GE_C B
:IS_GE_C1
  !
  K 1 < IS_CB F IS_CA F S K 1 A G IS_GE_N *  # most of it is in a longer one
  IS_NGENE F K 6 < IS_GENET A
  IS_REC F F U T  IS_REC F K 8 A F U K 8 A T
  IS_GFROM F U K 16 A T  IS_GTO F U K 24 A T  IS_CA F U K 32 A T  IS_CB F Z K 40 A T
  IS_NGENE F K 1 A IS_NGENE T
  IS_CB F IS_CA F S K 1 A D K 1 > IS_CA F A IS_CM T  K 3 > K 60 MIN IS_HALF T
  IS_CA F
:IS_GE_O                            # ( i c )
  D IS_CB F G IS_GE_O1 *
  D IS_PLACEOF IS_OF C IS_HP T
  IS_HP F IS_OWN IS_OF C IS_GE_ON *
  IS_NGENE F IS_HP F IS_OWN IS_SET C
  D IS_CM F S ABS D IS_HALF F G IS_HP F IS_WET C O IS_GE_ON1 *
  U IS_BUILD C IS_GE_ON B
:IS_GE_ON1
  !
:IS_GE_ON
  K 1 A IS_GE_O B
:IS_GE_O1
  !
:IS_GE_N
  K 1 A IS_GE_L B
:IS_GE_E
  ! R

:IS_BUILD                           # (from-the-middle cell --)  the house at IS_HP
  IS_MIDB C IS_GFROM F MAX IS_GTO F K 1 S MIN
  IS_REC F K 8 A F K 0 G IS_BL_P *
  IS_GTO F K 1 S Z S K 3 V K 3 M FA_LEN F IS_GTO F S A FA_RC IS_BL_1 B
:IS_BL_P
  IS_GFROM F S K 3 V K 3 M IS_GFROM F A FA_SEQ
:IS_BL_1
  A FA_CODON C FA_CODE A FETCH8     # ( away letter )
  D K '*' E IS_BL_S *
  K 'A' S D IS_KINDS A FETCH8 K 2 < IS_HUES A FETCH32 IS_HP F IS_PAINT IS_SET C
  IS_BULK A FETCH8 K 9000 M K 20000 A IS_BL_2 B
:IS_BL_S
  ! K 0x404048 IS_HP F IS_PAINT IS_SET C K 20000
:IS_BL_2                            # ( away high )  lower to the outskirts, and a tower in the middle
  U K 160 M IS_HALF F K 1 A V K 256 Z S M K 8 >
  Z N K 1 A M
  IS_HP F IS_HOUSE IS_SET C R

:IS_COLOURS                         # the ground and the map
  K 0
:IS_CO_L                            # ( p )
  D IS_CELLS F L N IS_CO_E *
  D IS_OWN IS_OF C D N IS_CO_W *
  K 3 P K 2 < IS_FIELDS A FETCH32 IS_CO_1 B
:IS_CO_W
  ! D IS_LEV IS_OF C K 7 > K 2 < IS_WILDS A FETCH32
:IS_CO_1                            # ( p rgb )
  U IS_HOUSE IS_OF C N IS_CO_2 *
  ! K 0x74748A
:IS_CO_2
  U K 1 P K 34 M K 256 Z S U Z G3_DIM C K 2 ' IS_LAND IS_SET C  # in strips
  U IS_LEV IS_OF C K 3 > K 128 A G3_DIM C  # the map is darker below, and has the water
  U IS_HOUSE IS_OF C N IS_CO_3 *
  ! K 0xFF5AB4
:IS_CO_3
  U IS_LAKE C N IS_CO_4 *
  ! K 0x58A8F0
:IS_CO_4
  U IS_FLOW IS_OF C IS_RIVER F L IS_CO_5 *
  ! IS_WATERC
:IS_CO_5
  U IS_CHART IS_SET C
  K 1 A IS_CO_L B
:IS_CO_E
  ! R

:IS_SKY
  IS_NIGHT F IS_SK_N *
  K 0x2868C0 IS_SKYTOP T K 0xC8DCF0 D G3_LOW T G3_TOP T K 110 G3_AMB T
  K 589824 K 1835008 K 0xC8DCF0 G3_FOG B
:IS_SK_N
  K 0x02040E IS_SKYTOP T K 0x141C40 D G3_LOW T G3_TOP T K 150 G3_AMB T
  K 589824 K 1835008 K 0x141C40 G3_FOG B

:IS_INSIDE                          # (i j -- 0|1)
  IS_SIDE F ULT Z IS_SIDE F ULT P R
:IS_HIGHAT                          # (i j -- y)  the ground; around the island it goes below the sea
  U U IS_INSIDE C N IS_HI_S *
  IS_SIDE F M A IS_LEV IS_OF C IS_TALL F M K 1023 V K 20000 A R
:IS_HI_S
  ! ! K -26000 R

# The library's background goes from the top of the picture to the bottom.
# Here the sky has to end at the horizon, in the colour of the haze.
:IS_HEAVEN
  G3_BEGIN C
  G3_H F D K 1 >  IS_PITCH F K 20 A D G3_SIN C G3_P F M Z G3_COS C V K 8 SAR A  # ( rows horizon )
  K 1 MAX U MIN G3_H T
  IS_SKYTOP F G3_TOP T
  G3_VIEW F K 0 G3_BE_R C
  G3_H T  G3_LOW F G3_TOP T R
:IS_WORLDAT                         # (i -- x)
  IS_SIDE F K 1 > S K 16 < R
:IS_SEEN                            # (x z -- 0|1)  may it be in the picture?  IS_AWAY is how far ahead it is
  IS_EZ F S IS_DZ T IS_EX F S IS_DX T
  IS_DX F IS_SY F G3_MUL C IS_DZ F IS_CY F G3_MUL C A D IS_AWAY T
  D K -130000 L U K 1900000 G O IS_SN_N *
  K 3 M K 2 SAR K 200000 A  IS_DX F IS_CY F G3_MUL C IS_DZ F IS_SY F G3_MUL C S ABS G R
:IS_SN_N
  ! K 0 R

:IS_TINT                            # (rgb -- rgb)  at night everything is darker
  IS_NIGHT F N IS_TI_R *
  K 70 G3_DIM C
:IS_TI_R
  R

:IS_SEA                             # tiles, so that each has its own share of the fog
  IS_EX F K 18 > K 18 < IS_SEAX T  IS_EZ F K 18 > K 18 < IS_SEAZ T
  K 0
:IS_SA_L                            # ( n )
  D K 225 L N IS_SA_E *
  D K 15 % K 7 S K 18 < IS_SEAX F A IS_WX T  D K 15 V K 7 S K 18 < IS_SEAZ F A IS_WZ T
  IS_WX F K 131072 A IS_WZ F K 131072 A IS_SEEN C N IS_SA_N *
  IS_WX F K 131072 A ABS IS_WZ F K 131072 A ABS MAX IS_SIDE F K 1 > K 4 S K 16 < L IS_SA_N *  # under the island
  K 0 G3_NV T
  IS_WX F K 0 IS_WZ F G3_POINT C !  IS_WX F K 262144 A K 0 IS_WZ F G3_POINT C !
  IS_WX F K 262144 A K 0 IS_WZ F K 262144 A G3_POINT C !  IS_WX F K 0 IS_WZ F K 262144 A G3_POINT C !
  IS_WX F IS_WZ F X K 18 > K 1 P K 2 < IS_WAVES A FETCH32 IS_TINT C IS_INK T
  K 0 K 1 K 2 IS_INK F G3_TRI C  K 0 K 2 K 3 IS_INK F G3_TRI C
:IS_SA_N
  K 1 A IS_SA_L B
:IS_SA_E
  ! R

:IS_PATCH                           # the ground from IS_II, IS_JJ to the next ones, and what stands at IS_II, IS_JJ
  IS_II F IS_JJ F IS_HIGHAT C IS_H0 T
  K 0 G3_NV T
  IS_WX F IS_H0 F IS_WZ F G3_POINT C !
  IS_WX F K 65536 A IS_II F K 1 A IS_JJ F IS_HIGHAT C IS_WZ F G3_POINT C !
  IS_WX F K 65536 A IS_II F K 1 A IS_JJ F K 1 A IS_HIGHAT C IS_WZ F K 65536 A G3_POINT C !
  IS_WX F IS_II F IS_JJ F K 1 A IS_HIGHAT C IS_WZ F K 65536 A G3_POINT C !
  IS_II F IS_JJ F IS_INSIDE C IS_HERE T
  IS_HERE F  IS_II F K 1 A IS_JJ F K 1 A IS_INSIDE C  P IS_PA_L *
  K 0xD8C48C IS_TINT C IS_INK T     # the beach
  K 0 K 1 K 2 IS_INK F G3_TRI C  K 0 K 2 K 3 IS_INK F G3_TRI C
  IS_HERE F IS_PA_T * R
:IS_PA_L
  IS_JJ F IS_SIDE F M IS_II F A IS_HP T
  IS_HP F IS_LAND IS_OF C IS_TINT C IS_INK T
  IS_HP F IS_LAKE C IS_HP F IS_SIDE F A K 1 A IS_LAKE C P IS_SHORE T  # a lake where all three corners are in it
  K 0 K 1 K 2  IS_HP F K 1 A IS_GROUNDC C G3_TRI C
  K 0 K 2 K 3  IS_HP F IS_SIDE F A IS_GROUNDC C G3_TRI C
:IS_PA_T
  IS_JJ F IS_SIDE F M IS_II F A IS_HP T
  IS_HP F IS_FLOW IS_OF C IS_RIVER F L IS_PA_1 *
  IS_STREAM C R
:IS_PA_1
  IS_HP F IS_HOUSE IS_OF C D N IS_PA_2 *
  IS_HOUSES B
:IS_PA_2
  !
:IS_PA_R
  R
:IS_GROUNDC                         # (third corner -- rgb)
  IS_LAKE C IS_SHORE F P IS_GC_W *
  IS_INK F R
:IS_GC_W
  IS_WATERC IS_TINT C R

:IS_HOUSES                          # (high --)
  IS_H0 F A IS_TOPY T  IS_H0 F K 40000 S IS_LOWY T
  IS_HP F IS_PAINT IS_OF C IS_NIGHT F N IS_HO_1 *
  K 0x1000000 O
:IS_HO_1
  IS_INK T
  K 0 G3_NV T
  IS_LOWY F IS_SQUARE C IS_TOPY F IS_SQUARE C
  K 0
:IS_HO_L                            # ( side )  0..3 below, 4..7 above
  D K 4 L N IS_HO_E *
  D D K 1 A K 3 P IS_SB T
  IS_SB F IS_SB F K 4 A IS_INK F G3_TRI C  # ( side )
  D IS_SB F K 4 A U K 4 A IS_INK F G3_TRI C
  K 1 A IS_HO_L B
:IS_HO_E
  !
  IS_INK F K 0xFFFFFF K 90 G3_MIX C IS_NIGHT F K 24 < O IS_INK T
  K 4 K 5 K 6 IS_INK F G3_TRI C  K 4 K 6 K 7 IS_INK F G3_TRI B
:IS_SQUARE                          # (y --)  its corners at that height
  IS_HV T
  IS_WX F K 21000 S IS_HV F IS_WZ F K 21000 S G3_POINT C !
  IS_WX F K 21000 A IS_HV F IS_WZ F K 21000 S G3_POINT C !
  IS_WX F K 21000 A IS_HV F IS_WZ F K 21000 A G3_POINT C !
  IS_WX F K 21000 S IS_HV F IS_WZ F K 21000 A G3_POINT C ! R

:IS_STREAM
  IS_HP F IS_FLOW IS_OF C K 60000 M IS_STOPS F K 1 MAX V K 8000 A K 24000 MIN IS_WIDE T
  IS_WATERC IS_TINT C IS_INK T
  K 1 G3_BOTH T  K 0 G3_NV T
  IS_II F IS_SI T IS_JJ F IS_SJ T
  K 0 K 0 IS_SHOREP C               # 0: the place, and 1 to 4 around it
  K 0 IS_WIDE F IS_SHOREP C  K 1 IS_WIDE F IS_SHOREP C  K 2 IS_WIDE F IS_SHOREP C  K 3 IS_WIDE F IS_SHOREP C
  K 0 K 1 K 2 IS_INK F G3_TRI C  K 0 K 2 K 3 IS_INK F G3_TRI C
  K 0 K 3 K 4 IS_INK F G3_TRI C  K 0 K 4 K 1 IS_INK F G3_TRI C
  IS_DOWNTO C IS_WY T
  IS_SI F IS_WY F K 3 < IS_STEPX A F A IS_SI T  IS_SJ F IS_WY F K 3 < IS_STEPZ A F A IS_SJ T
  K 0 K 0 IS_SHOREP C               # 5: the next place, 6 and 7 its two sides
  IS_WY F K 1 A K 3 P D IS_WIDE F IS_SHOREP C  K 1 A K 0 Z K 6 IS_INK F G3_TRI C
  IS_WY F K 3 A K 3 P D IS_WIDE F IS_SHOREP C  K 1 A K 0 Z K 7 IS_INK F G3_TRI C
  K 0 K 6 K 5 IS_INK F G3_TRI C  K 0 K 7 K 5 IS_INK F G3_TRI C
  K 0 G3_BOTH T R
:IS_SHOREP                          # (way w --)  the point w from IS_SI, IS_SJ to the next place that way
  IS_HV T K 3 < IS_STX T
  IS_SI F IS_WORLDAT C IS_STX F IS_STEPX A F IS_HV F M A
  IS_SI F IS_SJ F IS_HIGHAT C
  IS_SI F IS_STX F IS_STEPX A F A IS_SJ F IS_STX F IS_STEPZ A F A IS_HIGHAT C U S IS_HV F G3_MUL C A K 2200 A
  IS_SJ F IS_WORLDAT C IS_STX F IS_STEPZ A F IS_HV F M A
  G3_POINT C ! R
:IS_DOWNTO                          # (-- way)  0 east, 1 north, 2 west, 3 south: where the water goes
  IS_HP F IS_DRAIN IS_OF C D N IS_DO_SEA *
  K 1 S IS_HP F S
  D K 1 E IS_DO_0 *  D K -1 E IS_DO_2 *  K 0 G IS_DO_N *
  K 3 R
:IS_DO_SEA
  !
  IS_II F N IS_DO_W *  IS_II F IS_SIDE F K 1 S E IS_DO_EA *  IS_JJ F IS_DO_N * K 3 R
:IS_DO_0  !
:IS_DO_EA K 0 R
:IS_DO_2  !
:IS_DO_W  K 2 R
:IS_DO_N  K 1 R

:IS_UNDER1                          # (-- cell)  where on the curve IS_ATX IS_ATZ is, or -1 in the sea
  IS_ATX F K 32768 A K 16 SAR IS_SIDE F K 1 > A IS_GX T  IS_ATZ F K 32768 A K 16 SAR IS_SIDE F K 1 > A IS_GZ T
  IS_GX F IS_GZ F IS_INSIDE C N IS_UN_S *
  IS_GZ F IS_SIDE F M IS_GX F A IS_CURVEOF IS_OF C R
:IS_UN_S
  K -1 R

:IS_CHARTS                          # the map, in the corner of the picture
  G3_W F K 320 V K 2 MIN D N IS_CH_R *
  IS_DOTS T
  K 0
:IS_CH_L                            # ( p )
  D IS_CELLS F L N IS_CH_E *
  D IS_CHART IS_OF C  U IS_SIDE F %  K 2 ' IS_SIDE F V  K 1 IS_DOT C
  K 1 A IS_CH_L B
:IS_CH_E
  !
  IS_ATX F K 32768 A K 16 SAR IS_SIDE F K 1 > A IS_GX T  IS_ATZ F K 32768 A K 16 SAR IS_SIDE F K 1 > A IS_GZ T
  K 0
:IS_CH_W                            # ( n )  where you are, and where to
  D K 5 L N IS_CH_W1 *
  D D K 1 < IS_SY F M K 16 SAR IS_GX F A  Z K 1 < IS_CY F M K 16 SAR IS_GZ F A  # ( n i j )
  U U IS_INSIDE C N IS_CH_W2 *
  IS_SJ T IS_SI T  D N K 0xDFDF M K 0xFF2020 O IS_SI F IS_SJ F K 1 IS_DOT C
  K 1 A IS_CH_W B
:IS_CH_W2
  ! ! K 1 A IS_CH_W B
:IS_CH_W1
  ! R
:IS_CH_R
  ! R
:IS_DOT                             # (rgb i j size --)  a place on it
  !
  IS_SIDE F K 1 S Z S IS_DOTS F M K 4 A  # north is up
  Z IS_SIDE F Z S IS_DOTS F M G3_W F Z S K 4 S  Z G3_W F M A K 2 < G3_VIEW F A  # ( rgb address )
  K 0
:IS_DT_L
  D IS_DOTS F D M L N IS_DT_E *
  K 2 ' K 2 ' K 2 ' D IS_DOTS F % Z IS_DOTS F V G3_W F M A K 2 < A STORE32
  K 1 A IS_DT_L B
:IS_DT_E
  ! ! ! R

.align 8
:IS_PITCH  .quad 0
:IS_SKYTOP .quad 0
:IS_EX     .quad 0
:IS_EZ     .quad 0
:IS_NIGHT  .quad 0
:IS_SIDE   .quad 0
:IS_CELLS  .quad 0
:IS_TALL   .quad 0
:IS_WIN    .quad 0
:IS_WA     .quad 0
:IS_WB     .quad 0
:IS_HP     .quad 0
:IS_HX     .quad 0
:IS_HY     .quad 0
:IS_HS     .quad 0
:IS_RX     .quad 0
:IS_RY     .quad 0
:IS_STEPP  .quad 0
:IS_ALONG  .quad 0
:IS_HV     .quad 0
:IS_LOW    .quad 0
:IS_HIGH   .quad 0
:IS_STOPS  .quad 0
:IS_RIVER  .quad 0
:IS_DONE   .quad 0
:IS_LVL    .quad 0
:IS_REC    .quad 0
:IS_GFROM  .quad 0
:IS_GTO    .quad 0
:IS_CA     .quad 0
:IS_CB     .quad 0
:IS_CM     .quad 0
:IS_HALF   .quad 0
:IS_NGENE  .quad 0
:IS_DX     .quad 0
:IS_DZ     .quad 0
:IS_SY     .quad 0
:IS_CY     .quad 0
:IS_GX     .quad 0
:IS_GZ     .quad 0
:IS_II     .quad 0
:IS_JJ     .quad 0
:IS_WX     .quad 0
:IS_WZ     .quad 0
:IS_WY     .quad 0
:IS_AWAY   .quad 0
:IS_SEAX   .quad 0
:IS_SEAZ   .quad 0
:IS_INK    .quad 0
:IS_H0     .quad 0
:IS_HERE   .quad 0
:IS_SHORE  .quad 0
:IS_TOPY   .quad 0
:IS_LOWY   .quad 0
:IS_SB     .quad 0
:IS_WIDE   .quad 0
:IS_SI     .quad 0
:IS_SJ     .quad 0
:IS_STX    .quad 0
:IS_DOTS   .quad 0
:IS_ATX    .quad 0
:IS_ATZ    .quad 0
:IS_STEPX  .quad 1 0 -1 0
:IS_STEPZ  .quad 0 1 0 -1
:IS_FIELDS .dword 0xC8B050 0x9CB84A 0xB88A48 0xD0C878
:IS_WILDS  .dword 0x2A6838 0x2E7038 0x38783A 0x447E3E 0x587E48 0x6E7A5A 0x8C8884 0xE8EEF8
:IS_WAVES  .dword 0x2458A8 0x285EB0
:IS_HUES   .dword 0xE8B04C 0xE05050 0x4878E8 0x58C088 0xD8D8E0  # oily, acid, basic, polar, and C G P Y
:IS_KINDS  .byte 0 0 4 1 1 0 4 2 0 0 2 0 0 3 0 4 3 2 3 3 0 0 0  0 4 0
:IS_BULK   .byte 2 0 4 5 6 8 1 7 6 0 7 6 7 5 0 4 6 9 3 4 0 5 11 0 9 0
