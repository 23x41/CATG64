# flora.inc -- genes as plants, for programs with a garden in them (world.aa).  It comes after
# fasta.inc, dna.inc, g3d.inc and isle.inc.
#
#   PN_KEEPGENE (plant --)   after FA_ORFS: remember the bases of gene number `plant`, 0 to 4
#   PN_BUILD    (plant --)   its codons become parts (over what fasta.inc has read)
#   PN_PLANT    (plant --)   draw it, where G3_PLACE says; PN_INFO first, its size is PN_I_SIZE
#   PN_INFO     (plant -- its numbers)
#
# The rules are those of garden.aa, where they are explained.  At night the flowers glow.

.const PN_GENB   0x590000 # the bases of each plant, 4096 bytes: now, and from 2048 as in the file
.const PN_PRIMS  0x600000           # what it is made of: 128 bytes a part, 1024 parts a plant
.const PN_CODMAX 300
.const PN_BASMAX 1200
.const PN_I_NB    0                 # bases
.const PN_I_NB0   8                 # and in the file
.const PN_I_NC   16                 # codons that draw
.const PN_I_NP   24                 # parts
.const PN_I_SIZE 32                 # how much smaller it is drawn
.const PN_I_GROWN 40                # codons grown so far, 16.16
.const PN_I_AA   48                 # its gene in the file: amino acids, strand, first base
.const PN_I_SIGN 56
.const PN_I_FROM 64
.const PN_I_CNT  72                 # rods, leaves, flowers, branches
.const PN_I_HUE 104                 # its second codon: which colours the flowers have

:PN_INFO                            # (plant -- its numbers)
  K 7 < PN_PLANTS A R

:PN_KEEPGENE                        # (plant --)  the bases of gene number `plant`, and some more after its stop
  D PN_INFO C PN_PI T
  D K 12 < PN_GENB A PN_GB T
  FA_ORF C
  D F PN_PI F PN_I_AA A T  D K 8 A F PN_PI F PN_I_SIGN A T  D K 24 A F PN_PI F PN_I_FROM A T
  D K 8 A F K 0 G PN_KG_P *
  K 24 A F FA_LEN F Z S  FA_RC PN_KG_C B
:PN_KG_P
  K 24 A F K 1 S  FA_SEQ
:PN_KG_C                            # ( first strand )
  U A  FA_LEN F @ S PN_BASMAX MIN   # ( address n )
  D PN_PI F PN_I_NB A T  D PN_PI F PN_I_NB0 A T
  U PN_GB F K 2 ' MOVE
  PN_GB F K 2048 A Z MOVE R

:PN_AMINO                           # (codon -- letter)
  FA_CODE A FETCH8 R
# ---------------------------------------------------------------------
# growing: the codons of a plant become its parts
# ---------------------------------------------------------------------
# PN_HP is where the tip is, PN_HF the way it grows, PN_HL and PN_HU to its side (all
# three one long, and square to each other).  PN_LEFT is the codons that the
# branch may still use, PN_BRANCHES how many branches it is from the stem.
:PN_BUILD                           # (plant --)
  D PN_INFO C PN_PI T
  D K 12 < PN_GENB A PN_GB T
  K 17 < PN_PRIMS A PN_PW T
  K 0
:PN_BU_N                            # ( n )  how many codons draw: up to the stop
  D K 3 M K 3 A PN_PI F PN_I_NB A F G PN_BU_N1 *
  D K 3 M PN_GB F A FA_CODON C PN_AMINO C
  Z K 1 A Z  K '*' E PN_BU_N1 *
  D PN_CODMAX L PN_BU_N *
:PN_BU_N1
  D PN_PI F PN_I_NC A T  PN_LEFT T
  PN_SPROUT PN_HP K 96 MOVE  K 0 PN_BRANCHES T  K 0 PN_SP T
  K 0 PN_PI F PN_I_NP A T  PN_PI F PN_I_CNT A K 32 K 0 FILL
  K 0 PN_MAXY T K 0 PN_MAXR T
  PN_GB F K 3 A FA_CODON C PN_PI F PN_I_HUE A T  # the codon after the start: which flowers
  K 0 PN_IC T
:PN_BU_L
  PN_IC F PN_PI F PN_I_NC A F L N PN_BU_E *
  PN_IC F K 3 M PN_GB F A FA_CODON C D K 3 P PN_WOB T
  PN_AMINO C D PN_LETTER T
  D K '*' E PN_BU_ST *
  K 'A' S D PN_SIZES A FETCH8 PN_ARG T
  K 3 < PN_ACTS A F C
:PN_BU_1
  PN_LEFT F K 1 S PN_LEFT T
  PN_SP F N PN_BU_2 *
  PN_LETTER F K 'P' E PN_BU_P *
  PN_LEFT F K 0 G PN_BU_2 *
  K 78643 PN_LEAF C                 # a branch that is used up ends in a leaf
:PN_BU_P                            # back to where it began
  PN_SP F K 1 S PN_SP T
  PN_SP F K 112 M PN_STACK A PN_HP K 112 MOVE
  PN_LEFT F K 1 S  PN_PI F PN_I_NC A F PN_IC F S K 1 S MIN PN_LEFT T
:PN_BU_2
  PN_IC F K 1 A PN_IC T PN_BU_L B
:PN_BU_ST
  ! K 104858 PN_TOPFLOWER C PN_BU_1 B
:PN_BU_E                            # how big it is drawn: a long gene's plant is taller
  PN_PI F PN_I_NC A F K 393 M K 104858 A K 16 < PN_MAXY F K 131072 MAX V
  K 111411 K 16 < PN_MAXR F K 32768 MAX V  MIN PN_PI F PN_I_SIZE A T
  K 0x7FFF0000 PN_PI F PN_I_GROWN A T       # all of it is there at once
  R

:PN_NOTHING R
:PN_GROW                            # PN_ARG tenths long; on the stem 6/10 of that
  PN_ARG F K 65536 M K 10 V
  PN_BRANCHES F PN_GR_1 *
  K 39322 G3_MUL C
:PN_GR_1
  PN_HP PN_HF @ PN_VQ PN_VADD C
  K 0 PN_PART C
  PN_VQ PN_REC F K 40 A K 24 MOVE
  PN_LEFT F K 32 < G3_SQRT C K 1442 G3_MUL C K 2294 A PN_REC F K 88 A T
  PN_VQ PN_HP K 24 MOVE  PN_BOUNDS C
  PN_HF K 8 A D F  PN_BRANCHES F PN_GR_2 *  # and it looks up again, the stem more than a branch
  K 9830 A
:PN_GR_2
  K 6554 A Z T
  PN_HF PN_UNIT C
  PN_HU PN_HF PN_HL PN_CROSSV C  PN_HL PN_UNIT C
  PN_HF PN_HL PN_HU PN_CROSSV B

:PN_BRANCH
  PN_HL PN_HU K 391 PN_TURN C       # 137.5 degrees round: the golden angle, as real plants do
  PN_BRANCHES F K 4 L PN_LEFT F K 3 G P N PN_BR_L *
  PN_HP PN_SP F K 112 M PN_STACK A K 112 MOVE  PN_SP F K 1 A PN_SP T
  PN_LEFT F K 3 V K 3 A PN_LEFT T  PN_BRANCHES F K 1 A PN_BRANCHES T
  K 3 PN_COUNT C
  PN_HF PN_HL PN_ARG F K 10 M PN_TURN B
:PN_BR_L
  K 98304 PN_LEAF B

:PN_LEAFY
  PN_HL PN_HU K 391 PN_TURN C
  PN_ARG F K 65536 M K 10 V
:PN_LEAF                            # (length --)
  K 1 PN_PART C
  D PN_HL Z K 52429 G3_MUL C PN_SCALED C  PN_VT PN_HF K 2 ' K 39322 G3_MUL C PN_REC F K 40 A PN_VADD C
  PN_HU Z K 23593 G3_MUL C PN_SCALED C  PN_VT PN_REC F K 64 A K 24 MOVE
  PN_WOB F PN_REC F K 88 A T  R

:PN_BLOOM                           # on a stalk of its own, looking out and up
  PN_HL PN_HU K 391 PN_TURN C
  PN_HP PN_HL K 32768 PN_VT PN_VADD C  PN_VT PN_HF K 22938 PN_VQ PN_VADD C
  K 0 PN_PART C  PN_VQ PN_REC F K 40 A K 24 MOVE  K 1966 PN_REC F K 88 A T  K 4 PN_REC F K 96 A T
  K 2 PN_PART C  PN_VQ PN_REC F K 16 A K 24 MOVE
  PN_HU K 49152 PN_SCALED C  PN_VT PN_REC F K 40 A K 24 MOVE
  PN_HF K 34756 PN_SCALED C  PN_VT PN_HL K -34756 PN_REC F K 64 A PN_VADD C
  PN_WOB F PN_REC F K 88 A T  R
:PN_TOPFLOWER                       # (size --)
  K 2 PN_PART C
  PN_HL U PN_SCALED C PN_VT PN_REC F K 40 A K 24 MOVE
  PN_HU Z PN_SCALED C PN_VT PN_REC F K 64 A K 24 MOVE
  PN_WOB F PN_REC F K 88 A T  R

:PN_BENDF  PN_HF PN_HL PN_ARG F K 100 S PN_TURN B
:PN_BENDU  PN_HF PN_HU PN_ARG F K 100 S PN_TURN B
:PN_TWIST  PN_HL PN_HU PN_ARG F K 128 E K 8 < K 128 S PN_TURN B  # 128 is C; Y is the other way

:PN_PART                            # (kind --)  a new one, here
  PN_PW F PN_REC T  PN_PW F K 128 A PN_PW T
  D PN_COUNT C
  PN_REC F T  PN_IC F PN_REC F K 8 A T
  PN_HP PN_REC F K 16 A K 24 MOVE
  PN_BRANCHES F PN_REC F K 96 A T
  PN_PI F PN_I_NP A D F K 1 A Z T R
:PN_COUNT                           # (kind --)
  K 3 < PN_I_CNT A PN_PI F A D F K 1 A Z T R
:PN_BOUNDS
  PN_HP K 8 A F PN_MAXY F MAX PN_MAXY T
  PN_HP F ABS PN_HP K 16 A F ABS MAX PN_MAXR F MAX PN_MAXR T R

# vectors: three quads each
:PN_SCALED                          # (a k --)  into PN_VT
  PN_NOWHERE @ @ PN_VT              # ( nowhere a k vt )
:PN_VADD                            # (a b k to --)  a + k b
  PN_VD T PN_VK T PN_VB T PN_VA T
  K 0 PN_VA_1 C K 8 PN_VA_1 C K 16
:PN_VA_1
  D PN_VB F A F PN_VK F G3_MUL C  U PN_VA F A F A  Z PN_VD F A T R
:PN_TURN                            # (a b angle --)  both turn, a toward b
  D G3_COS C PN_TC T G3_SIN C PN_TN T  PN_VB T PN_VA T
  K 0 PN_TU_1 C K 8 PN_TU_1 C K 16
:PN_TU_1
  D PN_VA F A F PN_VK T  D PN_VB F A F PN_VD T
  PN_VK F PN_TC F G3_MUL C PN_VD F PN_TN F G3_MUL C A  U PN_VA F A T
  PN_VD F PN_TC F G3_MUL C PN_VK F PN_TN F G3_MUL C S  Z PN_VB F A T R
:PN_UNIT                            # (a --)  one long
  PN_VA T
  PN_VA F F D M  PN_VA F K 8 A F D M A  PN_VA F K 16 A F D M A  G3_SQRT C K 1 MAX PN_VK T
  K 0 PN_UN_1 C K 8 PN_UN_1 C K 16
:PN_UN_1
  PN_VA F A D F K 16 < PN_VK F V Z T R
:PN_CROSSV                          # (a b to --)
  PN_VD T PN_VB T PN_VA T
  K 8 K 16 PN_CR_1 C PN_VD F T  K 16 K 0 PN_CR_1 C PN_VD F K 8 A T  K 0 K 8 PN_CR_1 C PN_VD F K 16 A T R
:PN_CR_1
  U PN_VA F A F U PN_VB F A F G3_MUL C {
  PN_VA F A F Z PN_VB F A F G3_MUL C  } Z S R

:PN_PLANT                           # (plant --)  its parts, as far as they have grown
  K 17 < PN_PRIMS A D PN_PI F PN_I_NP A F K 7 < A  # ( part end )
:PN_PL_L
  U U L N PN_PL_E *
  U PN_REC T
  PN_PI F PN_I_GROWN A F PN_REC F K 8 A F K 16 < S D PN_AGE T
  K 0 G N PN_PL_E *                 # the rest is younger still
  K 0 G3_NV T
  PN_REC F F K 3 < PN_DRAWS A F C
  Z K 128 A Z PN_PL_L B
:PN_PL_E
  ! ! R

:PN_D_ROD
  K 65536 PN_AGE F MIN PN_HOW T
  PN_REC F K 16 A PN_P3 C
  K 0 PN_DO_1 C K 8 PN_DO_1 C K 16 PN_DO_1 C
  PN_REC F K 88 A F
  K 0x8A5A30 K 0x4CA048 PN_REC F K 96 A F K 3 MIN K 85 M G3_MIX C IS_TINT C G3_ROD B
:PN_DO_1                            # (o -- )  p + PN_HOW (q - p)
  PN_REC F A D K 16 A F Z K 40 A F U S PN_HOW F G3_MUL C A R
:PN_P3                              # (a -- x y z)
  D F Z D K 8 A F Z K 16 A F R
:PN_OPENED                          # leaves and flowers open slowly
  PN_AGE F K 12 V K 6554 A K 65536 MIN PN_HOW T R

:PN_AT                              # (along side -- point)  of the leaf or flower: p + along a + side b
  PN_HOW F G3_MUL C PN_VK T  PN_HOW F G3_MUL C PN_VA T
  K 0 PN_AT_1 C K 8 PN_AT_1 C K 16 PN_AT_1 C G3_POINT B
:PN_AT_1
  PN_REC F A D K 16 A F  U K 40 A F PN_VA F G3_MUL C A  Z K 64 A F PN_VK F G3_MUL C A R

:PN_D_LEAF
  PN_OPENED C
  PN_REC F K 88 A F K 2 < PN_LEAVES A FETCH32 IS_TINT C PN_INK T
  K 0 K 0 PN_AT C ! K 65536 K 0 PN_AT C ! K 32768 K 65536 PN_AT C ! K 32768 K -65536 PN_AT C !
  K 0 K 2 K 1 PN_INK F G3_TRI C
  K 0 K 1 K 3 PN_INK F K 215 G3_DIM C G3_TRI B  # the other half a little darker: a fold

:PN_D_FLOWER
  PN_OPENED C
  PN_REC F K 88 A F PN_PI F PN_I_HUE A F K 2 > A K 7 P K 2 < PN_PETALS A FETCH32 PN_GLOW C PN_INK T
  K 0 K 0 PN_AT C !
  K 0
:PN_DF_L                            # ( petal )  a kite each
  D K 5 L N PN_DF_E *
  D K 205 M
  D K 73 S K 49152 PN_RIM C ! D K 72089 PN_RIM C ! K 73 A K 49152 PN_RIM C !
  D K 3 M K 1 A PN_PT T
  K 0 PN_PT F D K 1 A PN_INK F G3_TRI C
  K 0 PN_PT F K 1 A D K 1 A PN_INK F K 225 G3_DIM C PN_GLOW C G3_TRI C
  K 1 A PN_DF_L B
:PN_DF_E
  !
  PN_REC F K 16 A PN_P3 C
  PN_REC F K 40 A F D M PN_REC F K 48 A F D M A PN_REC F K 56 A F D M A G3_SQRT C PN_HOW F G3_MUL C K 13107 G3_MUL C
  K 0xFFE890 PN_GLOW C G3_BALL B
:PN_GLOW                            # (rgb -- rgb)  at night it gives light
  IS_NIGHT F K 24 < O R
:PN_RIM                             # (angle r -- point)
  U G3_COS C U G3_MUL C  @ G3_SIN C @ G3_MUL C PN_AT B

.align 8
:PN_ACTS   .quad PN_GROW PN_NOTHING PN_TWIST PN_BRANCH PN_BRANCH PN_GROW PN_BLOOM PN_LEAFY PN_GROW PN_NOTHING PN_LEAFY PN_GROW PN_GROW
        .quad PN_BENDU PN_NOTHING PN_NOTHING PN_BENDU PN_LEAFY PN_BENDF PN_BENDF PN_NOTHING PN_GROW PN_GROW PN_NOTHING PN_TWIST PN_NOTHING
:PN_DRAWS  .quad PN_D_ROD PN_D_LEAF PN_D_FLOWER
:PN_SPROUT .quad 0 0 0  0 65536 0  -65536 0 0  0 0 65536
:PN_NOWHERE .quad 0 0 0
:PN_HP     .quad 0 0 0              # these six stay together: a branch keeps them
:PN_HF     .quad 0 0 0
:PN_HL     .quad 0 0 0
:PN_HU     .quad 0 0 0
:PN_LEFT   .quad 0
:PN_BRANCHES  .quad 0
:PN_STACK  .zero 672
:PN_SP     .quad 0
:PN_VT     .quad 0 0 0
:PN_VQ     .quad 0 0 0
:PN_VA     .quad 0
:PN_VB     .quad 0
:PN_VK     .quad 0
:PN_VD     .quad 0
:PN_TC     .quad 0
:PN_TN     .quad 0
:PN_PLANTS .zero 640
:PN_PI     .quad 0
:PN_GB     .quad 0
:PN_PW     .quad 0
:PN_REC    .quad 0
:PN_IC     .quad 0
:PN_WOB    .quad 0
:PN_ARG    .quad 0
:PN_LETTER .quad 0
:PN_MAXY   .quad 0
:PN_MAXR   .quad 0
:PN_AGE    .quad 0
:PN_HOW    .quad 0
:PN_INK    .quad 0
:PN_PT     .quad 0
:PN_LEAVES .dword 0x28A03C 0x3CC050 0x78D848 0x1E8250
:PN_PETALS .dword 0xFF4678 0xFF8238 0xFFD23C 0xB85AFF 0x58B8FF 0xFFFFFF 0xFF6AD0 0xFF3030
:PN_SIZES  .byte   6   0 128 15 11 12 0 13 10 0 17 10 10 140 0 0 60 20 140 60 0 8 14 0 20 0
