# items.inc -- what you carry, what you wear, and what you make out of bases.
#
# Everything here is made of the same stuff the island is: three bases are a codon, a codon
# is an amino acid, and an amino acid is a thing.  So the bag is DNA you have not spent yet.
#
#   IT_START                        (--)          an empty bag, nothing worn
#   IT_SOW                          (--)          chests by the rivers and the houses
#   IT_TICK                         (--)          open the one you are standing on
#   IT_HAS      (type -- n)                       how many you have
#   IT_GIVE     (type n --)                       put some in the bag
#   IT_TAKE     (type -- ok)                      take one out
#   IT_CRAFT    (b1 b2 b3 -- type | -1)           three bases -> a thing
#   IT_OFLETTER (letter -- type | -1)             which thing an amino acid makes
#   IT_WEAR     (type -- ok)                      put it on, the old one back in the bag
#   IT_WEARUP   (--)                              add what you wear to your numbers
#   IT_USE      (type -- ok)                      drink it, on the island
#   IT_BATTLE   (type -- ok)                      or in a fight
#   IT_SHOPAT   (city --)                         what the shop in that city sells
#   IT_BUY      (i -- ok)   IT_SELL (type -- ok)
#   IT_NAME     (type -- text)   IT_WHAT (type -- text)   IT_RARE (type -- text)
#
# The tables are in the program; the bag and the chests are variables, so they save.

.const IT_N      18                 # kinds of thing
.const IT_TSZ    64                 # bytes a kind in IT_TYPES
.const IT_SLOTS  5                  # body, claws, boots, lamp, coat
.const IT_SHOPN  6                  # what a shop keeps
.const IT_MAXCH  24                 # chests on the island
.const IT_MAXCITY 16                # cities whose shops are kept
.const IT_SHOPR  70000              # how near the middle of a city its shop is open
.const IT_CHSZ   32                 # bytes a chest

# IT_TYPES, a row a kind:  name  class  slot  rarity  price  amount  letter  spare
# class 0: to use.  slot is then what it does: 1 heal, 2 cure the poison, 3 keep it off,
#          4 the other one loses a turn, 5 armour for the fight.
# class 1: to wear.  slot 0 body (armour), 1 claws (power), 2 boots (speed), 3 lamp, 4 coat.
:IT_TYPES
  .quad IT_NM0  0 1 0   10  15  'G' 0     # fruit
  .quad IT_NM1  0 1 0   24  40  'A' 0     # ATP drink
  .quad IT_NM2  0 1 2   80 120  'W' 0     # big ATP drink
  .quad IT_NM3  0 2 1   40   0  'S' 0     # chaperone
  .quad IT_NM4  0 3 1   55   0  'T' 0     # antibody
  .quad IT_NM5  0 4 2   70   0  '*' 0     # stop codon
  .quad IT_NM6  0 5 1   35  12  'N' 0     # fold-up
  .quad IT_NM7  1 0 0   45   6  'K' 0     # silk vest
  .quad IT_NM8  1 0 1  110  14  'R' 0     # silk armour
  .quad IT_NM9  1 0 3  320  24  'M' 0     # keratin plate
  .quad IT_NM10 1 1 0   50   6  'H' 0     # keratin claws
  .quad IT_NM11 1 1 2  140  12  'E' 0     # chitin claws
  .quad IT_NM12 1 1 3  360  20  'C' 0     # venom claws
  .quad IT_NM13 1 2 1   75   8  'P' 0     # collagen boots
  .quad IT_NM14 1 2 2  170  16  'F' 0     # elastin boots
  .quad IT_NM15 1 3 1   90   1  'Y' 0     # GFP lamp
  .quad IT_NM16 1 4 2  130   1  'L' 0     # antifreeze coat
  .quad IT_NM17 1 0 2  150  18  'V' 0     # chitin shell

:IT_NM0  .string "fruit"
:IT_NM1  .string "ATP drink"
:IT_NM2  .string "big ATP drink"
:IT_NM3  .string "chaperone"
:IT_NM4  .string "antibody"
:IT_NM5  .string "stop codon"
:IT_NM6  .string "fold-up"
:IT_NM7  .string "silk vest"
:IT_NM8  .string "silk armour"
:IT_NM9  .string "keratin plate"
:IT_NM10 .string "keratin claws"
:IT_NM11 .string "chitin claws"
:IT_NM12 .string "venom claws"
:IT_NM13 .string "collagen boots"
:IT_NM14 .string "elastin boots"
:IT_NM15 .string "GFP lamp"
:IT_NM16 .string "antifreeze coat"
:IT_NM17 .string "chitin shell"
.align 8

:IT_WHAT0 .string "heals you"
:IT_WHAT1 .string "cures the poison"
:IT_WHAT2 .string "keeps the poison off"
:IT_WHAT3 .string "it loses a turn"
:IT_WHAT4 .string "armour for the fight"
:IT_WHAT5 .string "armour"
:IT_WHAT6 .string "power"
:IT_WHAT7 .string "speed"
:IT_WHAT8 .string "light at night"
:IT_WHAT9 .string "warmth"
.align 8
:IT_USES  .quad IT_WHAT0 IT_WHAT1 IT_WHAT2 IT_WHAT3 IT_WHAT4
:IT_WORNS .quad IT_WHAT5 IT_WHAT6 IT_WHAT7 IT_WHAT8 IT_WHAT9

:IT_RA0 .string "common"
:IT_RA1 .string "uncommon"
:IT_RA2 .string "rare"
:IT_RA3 .string "one of a kind"
.align 8
:IT_RARES .quad IT_RA0 IT_RA1 IT_RA2 IT_RA3

:IT_SLOTN0 .string "body"
:IT_SLOTN1 .string "claws"
:IT_SLOTN2 .string "boots"
:IT_SLOTN3 .string "lamp"
:IT_SLOTN4 .string "coat"
.align 8
:IT_SLOTNS .quad IT_SLOTN0 IT_SLOTN1 IT_SLOTN2 IT_SLOTN3 IT_SLOTN4

:IT_BASEN .string "TCAG"
.align 8

# ---------------------------------------------------------------- the table

:IT_AT                              # (type -- row)
  IT_TSZ M IT_TYPES A R
:IT_NAME                            # (type -- text)
  IT_AT C F R
:IT_CLASS                           # (type -- 0 use | 1 wear)
  IT_AT C K 8 A F R
:IT_SLOT                            # (type -- what it does, or where it goes)
  IT_AT C K 16 A F R
:IT_RARITY                          # (type -- 0..3)
  IT_AT C K 24 A F R
:IT_PRICE                           # (type -- ATP)
  IT_AT C K 32 A F R
:IT_AMOUNT                          # (type -- how much)
  IT_AT C K 40 A F R
:IT_LETTER                          # (type -- the amino acid it is made of)
  IT_AT C K 48 A F R
:IT_RARE                            # (type -- text)
  IT_RARITY C K 3 < IT_RARES A F R
:IT_WHAT                            # (type -- text)  what it is for, in words
  D IT_CLASS C IT_WH_W *
  IT_SLOT C K 1 S K 0 MAX K 4 MIN K 3 < IT_USES A F R
:IT_WH_W
  IT_SLOT C K 0 MAX K 4 MIN K 3 < IT_WORNS A F R
:IT_SLOTNAME                        # (slot -- text)
  K 0 MAX K 4 MIN K 3 < IT_SLOTNS A F R

:IT_OFLETTER                        # (letter -- type | -1)
  IT_WANT T  K 0
:IT_OL_L
  D IT_N L N IT_OL_E *
  D IT_LETTER C IT_WANT F E IT_OL_Y *
  K 1 A IT_OL_L B
:IT_OL_E
  ! K -1 R
:IT_OL_Y
  R

# ---------------------------------------------------------------- the bag

:IT_START                           # (--)  a fruit and a drink to begin with
  IT_BAG IT_N K 3 < K 0 FILL
  IT_WORN IT_SLOTS K 3 < K 0 FILL
  IT_BASE K 32 K 0 FILL
  K 0 K 2 IT_GIVE C
  K 1 K 1 IT_GIVE C
  K 0 IT_CHN T  K -1 IT_SHOPC T  K 0 IT_OPENED T R

:IT_HAS                             # (type -- n)
  K 3 < IT_BAG A F R
:IT_GIVE                            # (type n --)
  Z D IT_HAS C @ A K 0 MAX Z K 3 < IT_BAG A T R
:IT_TAKE                            # (type -- ok)
  D IT_HAS C N IT_TK_NO *
  K -1 IT_GIVE C K 1 R
:IT_TK_NO
  ! K 0 R
:IT_COUNT                           # (-- how many things you carry)
  K 0 K 0
:IT_CO_L                            # ( sum type )
  D IT_N L N IT_CO_E *
  D IT_HAS C @ A Z
  K 1 A IT_CO_L B
:IT_CO_E
  ! R

:IT_BASEHAS                         # (base -- n)
  K 0 MAX K 3 MIN K 3 < IT_BASE A F R
:IT_BASEGIVE                        # (base n --)
  Z D IT_BASEHAS C @ A K 0 MAX Z K 0 MAX K 3 MIN K 3 < IT_BASE A T R
:IT_BASES                           # (-- how many bases you have)
  K 0 IT_BASEHAS C  K 1 IT_BASEHAS C A  K 2 IT_BASEHAS C A  K 3 IT_BASEHAS C A R

# ---------------------------------------------------------------- making things

:IT_CRAFT                           # (b1 b2 b3 -- type | -1)  three bases make a thing
  IT_C3 T IT_C2 T IT_C1 T
  IT_CODON C FA_CODE A FETCH8 IT_OFLETTER C    # what it would make: if nothing, nothing is spent
  D K 0 L IT_CR_NO2 *
  IT_CAN C N IT_CR_NO *
  IT_C1 F K -1 IT_BASEGIVE C        # the three bases are spent
  IT_C2 F K -1 IT_BASEGIVE C
  IT_C3 F K -1 IT_BASEGIVE C
  D K 1 IT_GIVE C R
:IT_CR_NO2
  ! K -1 R
:IT_CR_NO
  ! K -1 R
:IT_CODON                           # (-- the codon those three bases spell)
  IT_C1 F K 4 M IT_C2 F A K 4 M IT_C3 F A R
:IT_CAN                             # (-- have you those three bases?)
  IT_C1 F IT_BASEHAS C IT_SAME C L IT_CN_NO *
  IT_C2 F IT_BASEHAS C IT_C2 F IT_SAME2 C L IT_CN_NO *
  IT_C3 F IT_BASEHAS C IT_C3 F IT_SAME3 C L IT_CN_NO *
  K 1 R
:IT_CN_NO
  K 0 R
:IT_SAME                            # (-- how many of IT_C1 the three of them ask for)
  IT_C1 F IT_SAME3 C R
:IT_SAME2
  IT_SAME3 B
:IT_SAME3                           # (base -- how many of it the three ask for)
  IT_WANT2 T K 0
  IT_C1 F IT_WANT2 F E A
  IT_C2 F IT_WANT2 F E A
  IT_C3 F IT_WANT2 F E A
  R

# ---------------------------------------------------------------- wearing

:IT_WORNAT                          # (slot -- type | -1)
  K 3 < IT_WORN A F K 1 S R
:IT_WEAR                            # (type -- ok)
  D IT_CLASS C N IT_WE_NO *
  D IT_HAS C N IT_WE_NO *
  D IT_TAKE C !
  D IT_SLOT C D IT_WORNAT C         # ( type slot old )
  D K 0 L IT_WE_1 *
  K 1 IT_GIVE C IT_WE_2 B           # what you had on goes back in the bag
:IT_WE_1
  !
:IT_WE_2                            # ( type slot )
  K 3 < IT_WORN A                   # ( type addr )
  Z K 1 A Z T                       # worn[slot] = type + 1
  RP_BASE C RP_APPLY C IT_WEARUP C K 1 R
:IT_WE_NO
  ! K 0 R
:IT_OFF                             # (slot -- ok)
  D IT_WORNAT C D K 0 L IT_OF_NO *
  K 1 IT_GIVE C
  K 3 < IT_WORN A K 0 Z T
  RP_BASE C RP_APPLY C IT_WEARUP C K 1 R
:IT_OF_NO
  ! ! K 0 R

:IT_WEARUP                          # (--)  what you wear, on top of your own numbers
  K 0 IT_BONUS C RP_ARM F A RP_ARM T
  K 1 IT_BONUS C RP_POW F A RP_POW T
  K 2 IT_BONUS C RP_SPD F A RP_SPD T
  K 3 IT_BONUS C IT_LIGHT T
  K 4 IT_BONUS C IT_WARM T R
:IT_BONUS                           # (slot -- how much it is worth)
  IT_WORNAT C D K 0 L IT_BO_NO *
  IT_AMOUNT C R
:IT_BO_NO
  ! K 0 R

# ---------------------------------------------------------------- using

:IT_USE                             # (type -- ok)  on the island: only the healing ones
  D IT_CLASS C IT_US_NO *
  D IT_SLOT C K 1 E N IT_US_NO *
  D IT_HAS C N IT_US_NO *
  D IT_TAKE C !
  IT_AMOUNT C SK_MEND C RP_MEND C K 1 R
:IT_US_NO
  ! K 0 R

:IT_BATTLE                          # (type -- ok)  in a fight, where the rest of them work
  D IT_CLASS C IT_BA_NO *
  D IT_HAS C N IT_BA_NO *
  D IT_SLOT C IT_WORK T
  D IT_AMOUNT C IT_MUCH T
  D IT_TAKE C !
  FG_NEWLOG C &"You use the " FG_SAY C D IT_NAME C FG_SAY C &"." FG_SAY C
  !
  IT_WORK F K 1 E IT_BA_HEAL *
  IT_WORK F K 2 E IT_BA_CURE *
  IT_WORK F K 3 E IT_BA_KEEP *
  IT_WORK F K 4 E IT_BA_STOP *
  IT_WORK F K 5 E IT_BA_ARM *
  K 1 R
:IT_BA_HEAL                         # FG_HEAL mends whoever struck last, which is not always you
  FG_W0P F FW_HP A D F IT_MUCH F A  FG_W0P F FW_MAX A F MIN  Z T
  &" You feel better." FG_SAY C K 1 R
:IT_BA_CURE
  K 0 FG_W0P F FW_POIS A T
  &" The poison is gone." FG_SAY C K 1 R
:IT_BA_KEEP
  K 0 FG_W0P F FW_POIS A T  K 1 IT_GUARD T
  &" No poison can touch you now." FG_SAY C K 1 R
:IT_BA_STOP
  K 1 FG_W1P F FW_SKIP A T
  &" It stops where it stands." FG_SAY C K 1 R
:IT_BA_ARM
  FG_W0P F FW_ARM A D F IT_MUCH F A K 90 MIN Z T
  &" You fold up tight." FG_SAY C K 1 R
:IT_BA_NO
  ! K 0 R

:IT_FIRST                           # (-- type | -1)  the first thing you could use in a fight
  K 0
:IT_FI_L
  D IT_N L N IT_FI_E *
  D IT_CLASS C N IT_FI_1 *
  K 1 A IT_FI_L B
:IT_FI_1
  D IT_HAS C N IT_FI_2 *
  R
:IT_FI_2
  K 1 A IT_FI_L B
:IT_FI_E
  ! K -1 R

# ---------------------------------------------------------------- chests

:IT_SOW                             # (--)  one by every house, and some along the rivers
  K 0 IT_CHN T
  K 0
:IT_SW_L                            # ( cell )
  D IS_CELLS F L N IT_SW_E *
  IT_CHN F IT_MAXCH L N IT_SW_E *
  D IS_HOUSE IS_OF C IT_SW_H *
  D IS_FLOW IS_OF C IT_SW_W *
:IT_SW_N
  K 1 A IT_SW_L B
:IT_SW_H
  D IT_PUT C IT_SW_N B
:IT_SW_W
  D K 3 % IT_SW_N *                 # not at every one of them
  D IT_PUT C IT_SW_N B
:IT_SW_E
  ! R
:IT_PUT                             # (place --)  a chest there, if one can stand on it
  D GOODP C N IT_PT_NO *
  IT_CHN F IT_CHSZ M IT_CHEST A IT_CP T
  D PLACEX C IT_CP F T
  PLACEZ C IT_CP F K 8 A T
  K 0 IT_CP F K 16 A T              # not yet opened
  K 4 PL_RND C K 2 A IT_CP F K 24 A T
  IT_CHN F K 1 A IT_CHN T R
:IT_PT_NO
  ! R

:IT_TICK                            # (--)  open the one you stand on
  K 0
:IT_TI_L
  D IT_CHN F L N IT_TI_E *
  D IT_CHSZ M IT_CHEST A IT_CP T
  IT_CP F K 16 A F IT_TI_N *        # already open
  IT_CP F F WALKERS F S D G3_MUL C
  IT_CP F K 8 A F WALKERS W_Z A F S D G3_MUL C A
  K 26000 D G3_MUL C G N IT_TI_O *
:IT_TI_N
  K 1 A IT_TI_L B
:IT_TI_O
  D IT_OPEN C IT_TI_N B
:IT_TI_E
  ! R

:IT_OPEN                            # (i --)  what is in it
  IT_CHSZ M IT_CHEST A IT_CP T
  K 1 IT_CP F K 16 A T
  IT_OPENED F K 1 A IT_OPENED T
  IT_CP F K 24 A F SK_CHEST C K 2 M A IT_CN T   # how many bases, and more for a forager
  K 0
:IT_OP_L
  D IT_CN F L N IT_OP_E *
  K 4 PL_RND C K 1 IT_BASEGIVE C
  K 1 A IT_OP_L B
:IT_OP_E
  !
  RP_SAYIT C &"A chest: " RP_ADDIT C IT_CN F RP_ADDN C &" bases" RP_ADDIT C
  K 6 PL_RND C N IT_OP_R *          # and now and then a thing as well
  IT_N PL_RND C D K 1 IT_GIVE C
  &", and a " RP_ADDIT C IT_NAME C RP_ADDIT C
:IT_OP_R
  RP_SHOWIT C R

# ---------------------------------------------------------------- the cities

:IT_CITYSEE                         # (--)  where every gene's city is, once the island is made
  K 0 IT_NCITY T
  K 0
:IT_CY_L                            # ( gene )
  D IS_NGENE F L N IT_CY_E *
  IT_NCITY F IT_MAXCITY L N IT_CY_E *
  D FG_CITY C D K 0 L IT_CY_N *     # ( gene place )
  IT_NCITY F K 4 < IT_CITY A D      # ( gene place addr addr )
  @ Z T                             # ( gene addr )  the place
  K 8 A U Z T                       # ( gene )  and whose city it is
  IT_NCITY F K 1 A IT_NCITY T
  K 1 A IT_CY_L B
:IT_CY_N                            # ( gene place )
  ! K 1 A IT_CY_L B
:IT_CY_E
  ! R

:IT_CITYD                           # (i -- how far away it is, squared)
  K 4 < IT_CITY A F                 # ( place )
  D PLACEX C WALKERS F S D G3_MUL C # ( place dx2 )
  Z PLACEZ C WALKERS W_Z A F S D G3_MUL C A R

:IT_WHERE                           # (--)  the shop of the city you are standing in, if any
  K -1 IT_NEARC T
  K 0
:IT_WH_L                            # ( i )
  D IT_NCITY F L N IT_WH_E *
  D IT_CITYD C IT_SHOPR D G3_MUL C G N IT_WH_HIT *
  K 1 A IT_WH_L B
:IT_WH_HIT                          # ( i )
  K 4 < IT_CITY A K 8 A F IT_NEARC T
  IT_WH_E2 B
:IT_WH_E
  !
:IT_WH_E2
  IT_NEARC F IT_SHOPC F E IT_WH_R *         # the same as last tick: nothing to do
  IT_NEARC F K 0 L IT_WH_NO *
  IT_NEARC F IT_SHOPAT C R                  # a city you have just walked into
:IT_WH_NO
  K -1 IT_SHOPC T R
:IT_WH_R
  R

:IT_SHOPROWS                        # (-- how many rows the shop has here)
  IT_SHOPC F K 0 L IT_SR_NO *
  IT_SHOPN R
:IT_SR_NO
  K 0 R

:IT_SHOPAT                          # (city --)  what this city's shop keeps
  D IT_SHOPC T
  K 7 M K 3 A
  K 0
:IT_SH_L                            # ( seed i )
  D IT_SHOPN L N IT_SH_E *
  U IT_N % U K 3 < IT_SHOP A T      # ( seed i ): the seed picks what it keeps
  Z K 13 M K 7 A Z
  K 1 A IT_SH_L B
:IT_SH_E
  ! ! R
:IT_SHOPTYPE                        # (i -- type)
  K 0 MAX IT_SHOPN K 1 S MIN K 3 < IT_SHOP A F R
:IT_BUY                             # (i -- ok)
  IT_SHOPTYPE C D IT_PRICE C SK_PRICE C
  D RP_AFFORD C N IT_BY_NO *
  K 0 Z S RP_PAY C                  # the price comes OFF your ATP (RP_PAY hands you money)
  K 1 IT_GIVE C K 1 R
:IT_BY_NO
  ! ! K 0 R
:IT_SELL                            # (type -- ok)
  D IT_HAS C N IT_SE_NO *
  D IT_TAKE C !
  IT_PRICE C K 2 V RP_PAY C K 1 R
:IT_SE_NO
  ! K 0 R

# ---------------------------------------------------------------- the numbers

:IT_BAG    .quad 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
:IT_WORN   .quad 0 0 0 0 0
:IT_BASE   .quad 0 0 0 0
:IT_SHOP   .quad 0 0 0 0 0 0
:IT_SHOPC  .quad 0
:IT_LIGHT  .quad 0
:IT_WARM   .quad 0
:IT_GUARD  .quad 0
:IT_OPENED .quad 0
:IT_CHN    .quad 0
:IT_CP     .quad 0
:IT_CN     .quad 0
:IT_WANT   .quad 0
:IT_WANT2  .quad 0
:IT_WORK   .quad 0
:IT_MUCH   .quad 0
:IT_C1     .quad 0
:IT_C2     .quad 0
:IT_C3     .quad 0
:IT_CHEST  .zero 768             # IT_MAXCH * IT_CHSZ
:IT_CITY   .zero 256             # IT_MAXCITY: the place of a city, and whose gene it is
:IT_NCITY  .quad 0
:IT_NEARC  .quad -1

# ---------------------------------------------------------------- for the Bag tab

:IT_NHELD                           # (-- how many kinds you hold)
  K 0 K 0
:IT_NH_L                            # ( sum type )
  D IT_N L N IT_NH_E *
  D IT_HAS C K 0 G @ A Z
  K 1 A IT_NH_L B
:IT_NH_E
  ! R
:IT_HELDAT                          # (i -- type | -1)  the i'th kind you hold
  IT_WANT T  K 0
:IT_HA_L                            # ( type )
  D IT_N L N IT_HA_E *
  D IT_HAS C N IT_HA_N *
  IT_WANT F N IT_HA_Y *
  IT_WANT F K 1 S IT_WANT T
:IT_HA_N
  K 1 A IT_HA_L B
:IT_HA_Y
  R
:IT_HA_E
  ! K -1 R
:IT_NWORNS                          # (-- how many of the five slots are filled)
  K 0 K 0
:IT_NW_L                            # ( sum slot )
  D IT_SLOTS L N IT_NW_E *
  D IT_WORNAT C K 0 L N @ A Z        # one more if that slot is filled
  K 1 A IT_NW_L B
:IT_NW_E
  ! R
:IT_WORNIDX                         # (i -- slot | -1)
  IT_WANT T  K 0
:IT_WI_L
  D IT_SLOTS L N IT_WI_E *
  D IT_WORNAT C K 0 L IT_WI_N *
  IT_WANT F N IT_WI_Y *
  IT_WANT F K 1 S IT_WANT T
:IT_WI_N
  K 1 A IT_WI_L B
:IT_WI_Y
  R
:IT_WI_E
  ! K -1 R

:IT_MAKEIT                          # (-- ok)  make what IT_MAKE's codon spells
  IT_MAKELET C IT_OFLETTER C K 0 L IT_MK_NIL *
  IT_MAKE F K 4 V K 4 V K 3 P
  IT_MAKE F K 4 V K 3 P
  IT_MAKE F K 3 P
  IT_CRAFT C
  D K 0 L IT_MK_NO *
  K 15 SK_HAS C N IT_MK_1 *
  K 5 RP_GAIN C                     # a chemist learns something by making it
:IT_MK_1
  RP_SAYIT C &"you make a " RP_ADDIT C IT_NAME C RP_ADDIT C RP_SHOWIT C K 1 R
:IT_MK_NO
  ! RP_SAYIT C &"you have not the bases for that" RP_ADDIT C RP_SHOWIT C K 0 R
:IT_MK_NIL
  RP_SAYIT C &"that codon makes nothing you can hold" RP_ADDIT C RP_SHOWIT C K 0 R
:IT_MAKELET                         # (-- the amino acid that codon spells)
  IT_MAKE F FA_CODE A FETCH8 R
:IT_MAKENAME                        # (-- its three letters, in TCAG)
  IT_NOTE UI_NEW C
  IT_MAKE F K 4 V K 4 V K 3 P IT_BASEN A FETCH8 UI_ADDC C
  IT_MAKE F K 4 V K 3 P IT_BASEN A FETCH8 UI_ADDC C
  IT_MAKE F K 3 P IT_BASEN A FETCH8 UI_ADDC C
  IT_NOTE R
:IT_MAKE   .quad 35                 # ATG to begin with
:IT_NOTE   .zero 64

:IT_MAKEWHAT                        # (-- text)  what that codon would make
  IT_MAKELET C IT_OFLETTER C
  D K 0 L IT_MW_NO *
  IT_NAME C R
:IT_MW_NO
  ! &"nothing" R
