# travel.inc -- getting about the island: swimming, gliding if your gene gives you wings,
# fishing the lakes, sowing a field, a house of your own in a city, and the roads between
# the cities.  It comes after sky.inc, and world.aa asks it for
#
#   TV_START   (--)              a new game
#   TV_TICK    (--)              every tick: the water, the glide, the line, the cities seen
#   TV_SWIMKEY (--)              E: wade in, or come out
#   TV_GLIDEKEY (--)             J: spread your wings
#   TV_FISHKEY (--)              K: cast a line
#   TV_SOWKEY  (--)              O: sow the field you stand in
#   TV_WET     (-- 0|1)          are you out in the water?  (the walk and the creatures ask)
#   TV_SOWNAT  (gene -- 0|1)     sky.inc asks: a sown field grows half as fast again
#   TV_LINE    (-- text)         what the bar says of all this
#   TV_PAGE / TV_ROWS / TV_DOROW the Home tab
#
# Every number of it is the island's own: which fish a lake holds is the base under the
# water, how big it is is how much C and G the water sits on, and wings are glycine, which
# is what a feather is mostly made of.

.const TV_WING   7                  # glycine in a hundred: a gene with this much gives wings
.const TV_DROP   9000               # how far the ground must fall away in front for a glide
.const TV_GLIDEN 300                # ticks one glide may last
.const TV_CAST   120                # ticks a cast waits for a bite
.const TV_SOWC   2                  # bases a sowing costs
.const TV_SOWB   40                 # and the ripeness it puts into the field
.const TV_SOWM   150                # a sown field grows this much in a hundred
.const TV_MAXT   100                # kinds the trophy shelf keeps
.const TV_HOURS  12
.const TV_MAXB   8                  # boats moored at a city
.const TV_SAILH  6                  # island hours a crossing takes                 # places of road an island hour carries you

# ---------------------------------------------------------------------
# a new game
# ---------------------------------------------------------------------
:TV_START                           # (--)
  K 0 TV_SWIM T  K 0 TV_GLIDE T  K 0 TV_GLN T  K 0 TV_FISH T  K 0 TV_FISHN T
  K -1 TV_HOME T  K -1 TV_HOMEP T  K 0 TV_CAUGHT T  K 0 TV_BIG T  K 0 TV_BIGK T
  K 0 TV_SOWS T  K 0 TV_SLEPT T  K 0 TV_TRAVN T
  TV_TROPH K 800 K 0 FILL
  TV_FIELD K 800 K 0 FILL
  TV_CHEST K 160 K 0 FILL
  TV_SEEN K 128 K 0 FILL R

# ---------------------------------------------------------------------
# the water
# ---------------------------------------------------------------------
:TV_WET                             # (-- 0|1)  is the place you stand in under water?
  SY_PLACE C IS_LAKE B

:TV_NEARW                           # (-- 0|1)  water under you or beside you (TV_WP: where)
  K 0 TV_W T  K -1 TV_WP T
  SY_PLACE C TV_P T
  TV_P F TV_WSET C
  TV_P F K 1 A TV_WSET C
  TV_P F K 1 S TV_WSET C
  TV_P F IS_SIDE F A TV_WSET C
  TV_P F IS_SIDE F S TV_WSET C
  TV_W F R
:TV_WSET                            # (place --)
  D IS_LAKE C N TVW_R *
  D TV_WP T
  K 1 TV_W T
:TVW_R
  ! R

:TV_SWIMKEY                         # (--)  E
  TV_SWIM F TVS_OFF *
  TV_NEARW C N TVS_NONE *
  K 1 TV_SWIM T  K 0 TV_INW T
  &"you wade into the water" RP_TELL C R
:TVS_OFF
  TV_WET C TVS_IN *
  K 0 TV_SWIM T
  &"you keep to the land" RP_TELL C R
:TVS_IN
  &"not while you are out in the water" RP_TELL C R
:TVS_NONE
  &"there is no water here to swim in" RP_TELL C R

# ---------------------------------------------------------------------
# wings, and the glide
# ---------------------------------------------------------------------
:TV_WINGS                           # (-- 0|1)  does your gene give you wings?
  RP_TALLY RP_TP T  RP_AA F RP_AN T
  &"G" RP_SHARE C K TV_WING L N TVW_YES *
  K 0 R
:TVW_YES
  K 1 R

:TV_AHEAD                           # (-- x z)  three places in front of you
  K 0 WHO C
  WP F W_YAW A F K 16 >
  D G3_SIN C K 300000 G3_MUL C WP F W_X A F A
  Z G3_COS C K 300000 G3_MUL C WP F W_Z A F A R

:TV_FALLS                           # (-- 0|1)  does the ground fall away in front of you?
  K 0 WHO C
  WP F W_X A F WP F W_Z A F GROUND C
  TV_AHEAD C GROUND C S
  K TV_DROP G R

:TV_GLIDEKEY                        # (--)  J
  TV_WINGS C N TVG_NONE *
  TV_WET C TVG_WET *
  TV_GLIDE F TVG_ON *
  TV_FALLS C N TVG_FLAT *
  K 1 TV_GLIDE T  K TV_GLIDEN TV_GLN T
  &"you spread your wings and go" RP_TELL C R
:TVG_NONE
  &"your gene gives you no wings: there is too little glycine in it" RP_TELL C R
:TVG_WET
  &"not out of the water" RP_TELL C R
:TVG_ON
  &"you are already in the air" RP_TELL C R
:TVG_FLAT
  &"the ground has to fall away in front of you" RP_TELL C R

:TV_GLIDING                         # (--)  a tick in the air
  TV_GLN F K 1 S D TV_GLN T K 0 G N TVGL_END *
  TV_FALLS C N TVGL_END *
  TV_AHEAD C
  U U FREE C N TVGL_DROP *
  K 0 WHO C
  WP F W_Z A T WP F W_X A T
  RP_STEPS F K 3 A RP_STEPS T
  R
:TVGL_DROP
  ! !
:TVGL_END
  K 0 TV_GLIDE T
  &"you come down" RP_TELL C R

# ---------------------------------------------------------------------
# fishing: which fish is the base under the water, how big is its C and G
# ---------------------------------------------------------------------
:TV_FISHKEY                         # (--)  K
  TV_FISH F TVF_BUSY *
  TV_NEARW C N TVF_NONE *
  K 1 TV_FISH T  K TV_CAST TV_FISHN T
  &"you cast a line into the water" RP_TELL C R
:TVF_BUSY
  &"your line is already in the water" RP_TELL C R
:TVF_NONE
  &"there is no water within reach" RP_TELL C R

:TV_FISHING                         # (--)  a tick of waiting
  TV_FISHN F K 1 S D TV_FISHN T K 0 G TVFG_R *
  K 0 TV_FISH T
  TV_LAND C
:TVFG_R
  R

:TV_BASEAT                          # (place -- base 0..3)
  IS_CURVEOF IS_OF C IS_MIDB C FA_SEQ A FETCH8 K 3 P R

:TV_LAND                            # (--)  what the water gives up
  TV_NEARW C N TVL_GONE *
  TV_WP F TV_P T
  TV_P F TV_BASEAT C TV_K T
  TV_P F IS_HT IS_OF C K 200 V  RP_LEVEL F K 3 V A  K 2 A  K 12 MIN TV_NB T
  TV_K F TV_NB F IT_BASEGIVE C
  TV_CAUGHT F K 1 A TV_CAUGHT T
  TV_NB F TV_BIG F G N TVL_1 *
  TV_NB F TV_BIG T  TV_K F TV_BIGK T
:TVL_1
  TV_K F TV_FISHNM C TV_NMP T
  RP_SAYIT C &"you land a " RP_ADDIT C TV_NMP F RP_ADDIT C
    &", " RP_ADDIT C TV_NB F RP_ADDN C &" bases" RP_ADDIT C RP_SHOWIT C R
:TVL_GONE
  &"the line comes back empty: no water within reach" RP_TELL C R

:TV_FISHNM                          # (base -- its name)
  K 3 P K 3 < TV_FISHT2 A F R

# ---------------------------------------------------------------------
# sowing a field
# ---------------------------------------------------------------------
:TV_SOWNAT                          # (gene -- 0|1)  is that field sown?
  D K 0 G N TVA_NO *
  D SY_MAXG L N TVA_NO *
  K 3 < TV_FIELD A F R
:TVA_NO
  ! K 0 R

:TV_SOWGROW                         # (gene -- what a minute of this sky puts into that field)
  TV_SOWNAT C N TVS_G1 *            # (sky.inc asks; a sown field grows half as fast again)
  SY_BY F K TV_SOWM M K 100 V K 1 MAX R
:TVS_G1
  SY_BY F R

:TV_SPEND                           # (n --)  take that many bases, whichever you hold
  TV_N T
:TVP_L
  TV_N F K 0 G N TVP_R *
  K 0 TV_B T
:TVP_K
  TV_B F K 4 L N TVP_R *
  TV_B F IT_BASEHAS C N TVP_N *
  TV_B F K -1 IT_BASEGIVE C
  TV_N F K 1 S TV_N T
  TVP_L B
:TVP_N
  TV_B F K 1 A TV_B T
  TVP_K B
:TVP_R
  R

:TV_SOWKEY                          # (--)  O
  SY_FIELD C D N TVO_NONE *
  D TV_SOWNAT C TVO_DONE *
  IT_BASES C K TV_SOWC L TVO_POOR *
  K TV_SOWC TV_SPEND C
  D K 1 Z K 3 < TV_FIELD A T
  D SY_RIPEAT C K TV_SOWB A SY_FULL MIN Z K 3 < SY_RIPE A T
  TV_SOWS F K 1 A TV_SOWS T
  &"you sow the field, and it will grow the faster for it" RP_TELL C R
:TVO_NONE
  ! &"this is nobody's field: there is nothing here to sow" RP_TELL C R
:TVO_DONE
  ! &"this field is sown already" RP_TELL C R
:TVO_POOR
  ! RP_SAYIT C &"sowing costs " RP_ADDIT C K TV_SOWC RP_ADDN C &" bases" RP_ADDIT C
    RP_SHOWIT C R

# ---------------------------------------------------------------------
# the cities: which you have seen, and the roads between them
# ---------------------------------------------------------------------
:TV_SEE                             # (--)  the city you stand in is one you have seen
  K 0 TV_I T
:TVE_L
  TV_I F IT_NCITY F L N TVE_R *
  TV_I F IT_CITYD C IT_SHOPR D G3_MUL C G N TVE_N *
  K 1 TV_I F K 3 < TV_SEEN A T
:TVE_N
  TV_I F K 1 A TV_I T
  TVE_L B
:TVE_R
  R

:TV_SEENN                           # (-- how many cities you have seen)
  K 0 TV_I T  K 0 TV_N T
:TVN_L
  TV_I F IT_NCITY F L N TVN_R *
  TV_I F K 3 < TV_SEEN A F N TVN_N *
  TV_N F K 1 A TV_N T
:TVN_N
  TV_I F K 1 A TV_I T
  TVN_L B
:TVN_R
  TV_N F R

:TV_SEENAT                          # (n -- city | -1)  the nth city you have seen
  TV_N T  K 0 TV_I T
:TVS_L
  TV_I F IT_NCITY F L N TVS_NO *
  TV_I F K 3 < TV_SEEN A F N TVS_N *
  TV_N F N TVS_GOT *
  TV_N F K 1 S TV_N T
:TVS_N
  TV_I F K 1 A TV_I T
  TVS_L B
:TVS_GOT
  TV_I F R
:TVS_NO
  K -1 R

:TV_CITYPL                          # (city -- place)
  K 4 < IT_CITY A F R
:TV_CITYG                           # (city -- whose it is)
  K 4 < IT_CITY A K 8 A F R

:TV_AWAY                            # (place -- how many places away you are)
  D IS_SIDE F % Z IS_SIDE F V        # ( x z )
  Z SY_PLACE C IS_SIDE F % S ABS
  Z SY_PLACE C IS_SIDE F V S ABS A R

:TV_GOCITY                          # (city --)
  D TV_CITYPL C TV_P T
  TV_CITYG C TV_G T
  TV_P F TV_AWAY C K TV_HOURS V K 1 A K 12 MIN TV_H T
  TV_P F TV_WALKTO C N TVC_NO *
  TV_H F K 3600 M SY_OFF F A SY_OFF T
  TV_TRAVN F K 1 A TV_TRAVN T
  K 0 TV_SWIM T  K 0 TV_GLIDE T  K 0 TV_FISH T
  RP_SAYIT C &"you take the road to the city of gene " RP_ADDIT C TV_G F RP_ADDN C
    &": " RP_ADDIT C TV_H F RP_ADDN C &" hours" RP_ADDIT C RP_SHOWIT C R
:TVC_NO
  &"there is nowhere to stand there" RP_TELL C R

:TV_WALKTO                          # (place -- ok)  put yourself there, or near it
  D GOODP C TVW_GO *
  K 40 TV_T T
:TVW_L
  TV_T F N TVW_NO *
  D NEARP C D GOODP C TVW_GO2 *
  !
  TV_T F K 1 S TV_T T
  TVW_L B
:TVW_GO2
  Z !
:TVW_GO
  K 0 WHO C
  D PLACEX C D WP F W_X A T WP F W_GX A T
  PLACEZ C D WP F W_Z A T WP F W_GZ A T
  K 1 R
:TVW_NO
  ! K 0 R

# ---------------------------------------------------------------------
# the house: its bed, its chest, its shelf of trophies, and its garden
# ---------------------------------------------------------------------
:TV_ATHOME                          # (-- 0|1)  are you standing in your own city?
  TV_HOME F K 0 L TVH_NO *
  IT_SHOPC F TV_HOME F E R
:TVH_NO
  K 0 R

:TV_TAKEHOUSE                       # (--)  the empty house by the gate becomes yours
  IT_SHOPC F K 0 L TVT_NOC *
  IT_SHOPC F TV_HOME T
  K 0 TV_I T
:TVT_L
  TV_I F IT_NCITY F L N TVT_E *
  TV_I F TV_CITYG C TV_HOME F E N TVT_N *
  TV_I F TV_CITYPL C TV_HOMEP T
  TVT_E B
:TVT_N
  TV_I F K 1 A TV_I T
  TVT_L B
:TVT_E
  RP_SAYIT C &"the empty house by the gate of the city of gene " RP_ADDIT C
    TV_HOME F RP_ADDN C &" is yours" RP_ADDIT C RP_SHOWIT C R
:TVT_NOC
  &"a house of your own stands in a city: walk into one" RP_TELL C R

:TV_SLEEP                           # (--)  the bed: until the light comes back
  TV_ATHOME C N TVZ_NO *
  SY_DAWN C SY_HOUR C S K 24 A K 24 % D N TVZ_DAY *
  K 3600 M SY_OFF F A SY_OFF T
  TVZ_1 B
:TVZ_DAY
  ! K 86400 SY_OFF F A SY_OFF T
:TVZ_1
  RP_MAXHP F RP_HP T
  TV_SLEPT F K 1 A TV_SLEPT T
  K 0 TV_SWIM T  K 0 TV_GLIDE T  K 0 TV_FISH T
  &"you sleep in your own bed, and wake whole at first light" RP_TELL C R
:TVZ_NO
  &"your own bed is in your own house" RP_TELL C R

:TV_WON                             # (kind --)  one more of that kind on the shelf
  D K 0 L TVO_R *
  D K TV_MAXT L N TVO_R *
  D K 3 < TV_TROPH A D F K 1 A Z T
  ! R
:TVO_R
  ! R

:TV_TROPHN                          # (-- how many kinds you have beaten)
  K 0 TV_I T  K 0 TV_N T
:TVR_L
  TV_I F K TV_MAXT L N TVR_R *
  TV_I F K 3 < TV_TROPH A F N TVR_N *
  TV_N F K 1 A TV_N T
:TVR_N
  TV_I F K 1 A TV_I T
  TVR_L B
:TVR_R
  TV_N F R

:TV_CHESTN                          # (-- how many things are in the chest)
  K 0 TV_I T  K 0 TV_N T
:TVCH_L
  TV_I F IT_N L N TVCH_R *
  TV_N F TV_I F K 3 < TV_CHEST A F A TV_N T
  TV_I F K 1 A TV_I T
  TVCH_L B
:TVCH_R
  TV_N F R

:TV_CHKINDS                         # (-- how many kinds are in the chest)
  K 0 TV_I T  K 0 TV_N T
:TVCK_L
  TV_I F IT_N L N TVCK_R *
  TV_I F K 3 < TV_CHEST A F N TVCK_N *
  TV_N F K 1 A TV_N T
:TVCK_N
  TV_I F K 1 A TV_I T
  TVCK_L B
:TVCK_R
  TV_N F R

:TV_CHAT                            # (n -- type | -1)  the nth kind in the chest
  TV_N T  K 0 TV_I T
:TVB_L
  TV_I F IT_N L N TVB_NO *
  TV_I F K 3 < TV_CHEST A F N TVB_N *
  TV_N F N TVB_GOT *
  TV_N F K 1 S TV_N T
:TVB_N
  TV_I F K 1 A TV_I T
  TVB_L B
:TVB_GOT
  TV_I F R
:TVB_NO
  K -1 R

:TV_PUTIN                           # (type --)  one of them into the chest
  D IT_TAKE C N TVI_NO *
  D K 3 < TV_CHEST A D F K 1 A Z T
  RP_SAYIT C IT_NAME C RP_ADDIT C &" goes into the chest" RP_ADDIT C RP_SHOWIT C R
:TVI_NO
  ! &"you are not carrying one of those" RP_TELL C R

:TV_TAKEOUT                         # (type --)  and one of them out again
  D K 3 < TV_CHEST A F N TVU_NO *
  D K 3 < TV_CHEST A D F K 1 S Z T
  D K 1 IT_GIVE C
  RP_SAYIT C IT_NAME C RP_ADDIT C &" comes out of the chest" RP_ADDIT C RP_SHOWIT C R
:TVU_NO
  ! &"the chest has none of those" RP_TELL C R

# ---------------------------------------------------------------------
# the tick, and what the bar says
# ---------------------------------------------------------------------
:TV_TICK                            # (--)
  TV_WET C TV_WETV T                # the bar, the walk and the creatures all ask this
  TV_WN F K 1 S D TV_WN T K 0 G TVT_0 *     # the wings and the cities are looked at once a
  K 100 TV_WN T  TV_WINGS C TV_WINGV T      # second: a tick of the island is dear, and neither
  TV_SEE C                                  # a gene nor a city moves in a hundredth of one
:TVT_0
  TV_SWIM F N TVT_1 *
  TV_WETV F N TVT_DRY *
  K 1 TV_INW T                      # you have reached the water, so leaving it ends the swim
:TVT_1
  TV_GLIDE F N TVT_2 *
  TV_GLIDING C
:TVT_2
  TV_FISH F N TVT_3 *
  TV_FISHING C
:TVT_3
  R
:TVT_DRY
  TV_INW F N TVT_1 *                # you are still on your way to the edge
  K 0 TV_SWIM T  K 0 TV_INW T
  &"you come out of the water" RP_TELL C
  TVT_1 B

# ---------------------------------------------------------------------
# the boats: every landscape on the disk is an island somebody can sail to,
# and the date picks the one the sea is kindest to today
# ---------------------------------------------------------------------
:TV_FLEET                           # (--)  what the harbour has, read off the disk once
  TV_FLN F K 0 G TVFL_R *
  K 0 TV_NB2 T
  FINDDIRS C
  K 1 TV_FD T                         # the folders are numbered from one, as the menu numbers them
:TVFL_L
  TV_FD F NDIRS F G TVFL_E *
  TV_FD F READDIR C
  K 0 TV_FI T
:TVFL_R2
  TV_FI F NLIST F L N TVFL_N *
  TV_NB2 F TV_MAXB L N TVFL_N *
  TV_PATH UI_NEW C &"/dna/" UI_ADD C TV_FD F DIRNAME C UI_ADD C &"/" UI_ADD C
    TV_FI F NAMEAT C UI_ADD C
  TV_PATH CHO K 128 A STREQ TVFL_SAME *
  TV_PATH TV_NB2 F K 6 < TV_BOATS A K 64 MOVE
  TV_NB2 F K 1 A TV_NB2 T
:TVFL_SAME
  TV_FI F K 1 A TV_FI T
  TVFL_R2 B
:TVFL_N
  TV_FD F K 1 A TV_FD T
  TVFL_L B
:TVFL_E
  TV_NB2 F TV_FLN T
:TVFL_R
  R

:TV_NBOAT                           # (-- how many boats)
  TV_FLEET C  TV_FLN F K 0 MAX R

:TV_BOATAT                          # (i -- path)
  K 6 < TV_BOATS A R

:TV_BOATNAME                        # (i -- name)  the file alone, without its folder
  TV_BOATAT C TV_BN T                 # (it has its own counter: the rows are drawn in a loop
  TV_BN F STRLEN TV_BI T              #  that keeps its place in TV_I)
:TVBN_L
  TV_BI F K 0 G N TVBN_E *
  TV_BN F TV_BI F A FETCH8 K 47 E TVBN_Y *
  TV_BI F K 1 S TV_BI T
  TVBN_L B
:TVBN_Y
  TV_BN F TV_BI F A K 1 A R
:TVBN_E
  TV_BN F R

:TV_TODAY                           # (-- i | -1)  the island of the day, by the date
  TV_NBOAT C D K 0 G N TVTD_NO *
  EPOCH K 86400 V Z % R
:TVTD_NO
  ! K -1 R

:TV_SAIL                            # (i -- ok)  the boat puts out, and the island is another gene
  D TV_NBOAT C ULT N TVSA_NO *
  D TV_BOATAT C  CHO K 128 A  K 64 MOVE
  TV_REMAKE C N TVSA_BAD *
  SY_OFF F SY_FAST TV_SAILH M K 3600 M A SY_OFF T      # the crossing takes six island hours
  SY_TICK C
  TV_SAILS F K 1 A TV_SAILS T
  RP_SAYIT C &"the boat puts out, and you come ashore on " RP_ADDIT C
    TV_BOATNAME C RP_ADDIT C RP_SHOWIT C
  K 1 R
:TVSA_BAD
  ! &"that file is no island: the sea gives it back" RP_TELL C
  K 0 R
:TVSA_NO
  ! K 0 R

:TV_REMAKE                          # (-- ok)  the island, made again out of the file in CHO
  CHO K 128 A FA_LOAD C N TVRM_NO *   # (the arena's new game asks for this too)
  FA_LEN F K 60 L TVRM_NO *
  TITLES K 80 A TITLE C
  IS_MITO C IS_ISLAND C IS_CODE0 C FG_LEARN C
  IS_TALL F K 9 M K 4 > IS_TALL T
  VEGET C REGIONS C SETTLE C FG_SOW C IT_SOW C IT_CITYSEE C
  TV_NEWISLE C
  SY_SKY C SPRITES C
  K 1 R
:TVRM_NO
  K 0 R

:TV_NEWISLE                         # (--)  what a new island does not remember
  K -1 TV_HOME T  K -1 TV_HOMEP T
  TV_SEEN K 128 K 0 FILL
  TV_FIELD K 800 K 0 FILL
  SY_RIPE SY_MAXG K 3 < K 0 FILL
  CV_NEWISLE C                        # (and the caves of the island you have left: the OS
                                      #  assembler will not take a .const a file before it used)
  K 0 TV_SWIM T  K 0 TV_INW T  K 0 TV_GLIDE T  K 0 TV_FISH T
  K -1 TV_FLN T R                     # the harbour is read again: this island is not on its list

:TV_BOATROWS                        # (--)  the boats, and which one today belongs to
  K 0 TV_I T
:TVBR2_L
  TV_I F TV_NBOAT C L N TVBR2_E *
  RP_ROWHERE C
  TV_SAID2 UI_NEW C &"sail to " UI_ADD C TV_I F TV_BOATNAME C UI_ADD C
  TV_TODAY C D TV_TODAYV T  TV_I F E N TVBR2_1 *
  &"   -- the island of the day" UI_ADD C
:TVBR2_1
  TV_SAID2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  TV_I F K 1 A TV_I T
  TVBR2_L B
:TVBR2_E
  R

:TV_LINE                            # (-- text)  swimming, gliding, or a line in the water
  TV_SAID UI_NEW C
  TV_GLIDE F N TVL_2 *
  &"   gliding" UI_ADD C
  TVL_E B
:TVL_2
  TV_FISH F N TVL_3 *
  &"   a line in the water" UI_ADD C
  TVL_E B
:TVL_3
  TV_SWIM F N TVL_E *
  &"   swimming" UI_ADD C
:TVL_E
  TV_SAID R

# ---------------------------------------------------------------------
# the Home tab
# ---------------------------------------------------------------------
:TV_ROWS                            # (-- n)  the house, the things, the chest, the roads, the boats
  K 1 IT_NHELD C A TV_CHKINDS C A TV_SEENN C A TV_NBOAT C A R

:TV_DOROW                           # (--)  Enter on a row
  RP_ROW F N TVD_HOUSE *
  RP_ROW F K 1 S TV_R T
  TV_R F IT_NHELD C L TVD_PUT *
  TV_R F IT_NHELD C S TV_R T
  TV_R F TV_CHKINDS C L TVD_OUT *
  TV_R F TV_CHKINDS C S TV_R T
  TV_R F TV_SEENN C L TVD_GO *
  TV_R F TV_SEENN C S TV_R T
  TV_R F TV_NBOAT C L TVD_SAIL *
  R
:TVD_HOUSE
  TV_HOME F K 0 L TVD_TAKE *
  TV_SLEEP B
:TVD_TAKE
  TV_TAKEHOUSE B
:TVD_PUT
  TV_R F IT_HELDAT C D K 0 L TVD_NO *
  TV_PUTIN B
:TVD_OUT
  TV_R F TV_CHAT C D K 0 L TVD_NO *
  TV_TAKEOUT B
:TVD_GO
  TV_R F TV_SEENAT C D K 0 L TVD_NO *
  TV_GOCITY B
:TVD_SAIL
  TV_R F TV_SAIL C !                  # the island is another one now, so the screen must go
  K 1 RP_OUT T  K 0 INFOON T  K 1 STALE T R
:TVD_NO
  ! R

:TV_PAGE                            # (--)
  &"Home" RP_HEAD C
  RP_NOTE2 UI_NEW C &"E wades into the water   J glides   K casts a line   O sows a field" UI_ADD C
  RP_NOTE2 K 0x8A93B8 RP_OUTL C
  RP_NOTE2 UI_NEW C &"wings: " UI_ADD C
  TV_WINGS C N TVPG_1 *
  &"yours are open" UI_ADD C
  TVPG_2 B
:TVPG_1
  &"your gene has too little glycine" UI_ADD C
:TVPG_2
  &"      caught " UI_ADD C TV_CAUGHT F UI_ADDN C
  &"      biggest " UI_ADD C TV_BIG F UI_ADDN C &" bases" UI_ADD C
  &"      sown " UI_ADD C TV_SOWS F UI_ADDN C
  RP_NOTE2 K 0x6A7398 RP_OUTL C
  RP_GAP C
  RP_ROWHERE C
  TV_HOUSELINE C RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  TV_BAGROWS C
  TV_CHROWS C
  TV_ROADROWS C
  TV_BOATROWS C
  RP_GAP C
  TV_SHELF C
  TV_GARDEN C R

:TV_HOUSELINE                       # (-- text)
  TV_SAID2 UI_NEW C
  TV_HOME F K 0 L TVHL_NONE *
  &"your house in the city of gene " UI_ADD C TV_HOME F UI_ADDN C
  TV_ATHOME C N TVHL_AWAY *
  &"   -- Enter: sleep until first light" UI_ADD C
  TVHL_E B
:TVHL_AWAY
  &"   -- its bed is a long way off" UI_ADD C
  TVHL_E B
:TVHL_NONE
  &"no house of your own yet" UI_ADD C
  IT_SHOPC F K 0 L TVHL_E *
  &"   -- Enter: take the empty house by the gate" UI_ADD C
:TVHL_E
  TV_SAID2 R

:TV_BAGROWS                         # (--)  what you carry: Enter puts one in the chest
  K 0 TV_I T
:TVBR_L
  TV_I F IT_NHELD C L N TVBR_E *
  RP_ROWHERE C
  TV_SAID2 UI_NEW C &"put away " UI_ADD C TV_I F IT_HELDAT C IT_NAME C UI_ADD C
  TV_SAID2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  TV_I F K 1 A TV_I T
  TVBR_L B
:TVBR_E
  R

:TV_CHROWS                          # (--)  and what the chest holds
  K 0 TV_I T
:TVCR_L
  TV_I F TV_CHKINDS C L N TVCR_E *
  RP_ROWHERE C
  TV_SAID2 UI_NEW C &"take out " UI_ADD C TV_I F TV_CHAT C D IT_NAME C UI_ADD C
    &" (" UI_ADD C K 3 < TV_CHEST A F UI_ADDN C &")" UI_ADD C
  TV_SAID2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  TV_I F K 1 A TV_I T
  TVCR_L B
:TVCR_E
  R

:TV_ROADROWS                        # (--)  the roads you know
  K 0 TV_I T
:TVRR_L
  TV_I F TV_SEENN C L N TVRR_E *
  RP_ROWHERE C
  TV_SAID2 UI_NEW C &"the road to the city of gene " UI_ADD C
    TV_I F TV_SEENAT C D TV_CITYG C UI_ADDN C
    &", " UI_ADD C TV_CITYPL C TV_AWAY C D UI_ADDN C
    &" places (" UI_ADD C K TV_HOURS V K 1 A K 12 MIN UI_ADDN C &" hours)" UI_ADD C
  TV_SAID2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  TV_I F K 1 A TV_I T
  TVRR_L B
:TVRR_E
  R

:TV_SHELF                           # (--)  the trophies
  TV_SAID2 UI_NEW C &"on the shelf: " UI_ADD C
  TV_TROPHN C D N TVSH_NONE *
  UI_ADDN C &" kinds beaten, " UI_ADD C RP_WON F UI_ADDN C &" fights won" UI_ADD C
  TVSH_E B
:TVSH_NONE
  ! &"nothing yet" UI_ADD C
:TVSH_E
  TV_SAID2 K 0xFFC94D RP_OUTL C R

:TV_GARDEN                          # (--)  the fields you have sown
  TV_SAID2 UI_NEW C &"in the garden: " UI_ADD C
  TV_SOWS F N TVGA_NONE *
  K 0 TV_I T  K 0 TV_N T
:TVGA_L
  TV_I F IS_NGENE F L N TVGA_E *
  TV_I F TV_SOWNAT C N TVGA_N *
  TV_N F K 3 L N TVGA_N *
  TV_N F N TVGA_1 *
  &", " UI_ADD C
:TVGA_1
  &"gene " UI_ADD C TV_I F UI_ADDN C &" at " UI_ADD C
    TV_I F SY_RIPEAT C K 100 MIN UI_ADDN C &"%" UI_ADD C
  TV_N F K 1 A TV_N T
:TVGA_N
  TV_I F K 1 A TV_I T
  TVGA_L B
:TVGA_E
  TV_SOWS F K 3 G N TVGA_O *
  &" and more" UI_ADD C
  TVGA_O B
:TVGA_NONE
  &"nothing sown yet" UI_ADD C
:TVGA_O
  TV_SAID2 K 0x39FF8E RP_OUTL C R

# ---------------------------------------------------------------------
:TV_FISHT2 .quad TV_FN0 TV_FN1 TV_FN2 TV_FN3
:TV_FN0 .string "thymine eel"
:TV_FN1 .string "cytosine carp"
:TV_FN2 .string "adenine minnow"
:TV_FN3 .string "guanine pike"

:TV_SWIM   .quad 0                  # saved with the game
:TV_GLIDE  .quad 0
:TV_GLN    .quad 0
:TV_FISH   .quad 0
:TV_FISHN  .quad 0
:TV_HOME   .quad -1
:TV_HOMEP  .quad -1
:TV_CAUGHT .quad 0
:TV_BIG    .quad 0
:TV_BIGK   .quad 0
:TV_SOWS   .quad 0
:TV_SLEPT  .quad 0
:TV_TRAVN  .quad 0

:TV_WETV   .quad 0                  # and the working ones, which are not
:TV_INW    .quad 0
:TV_NMP    .quad 0
:TV_WINGV  .quad 0
:TV_WN     .quad 1
:TV_P      .quad 0
:TV_W      .quad 0
:TV_WP     .quad -1
:TV_I      .quad 0
:TV_N      .quad 0
:TV_B      .quad 0
:TV_K      .quad 0
:TV_NB     .quad 0
:TV_G      .quad 0
:TV_H      .quad 0
:TV_R      .quad 0
:TV_T      .quad 0
:TV_SAILS  .quad 0
:TV_FLN    .quad -1
:TV_NB2    .quad 0
:TV_FD     .quad 0
:TV_FI     .quad 0
:TV_BN     .quad 0
:TV_BI     .quad 0
:TV_TODAYV .quad -1
:TV_PATH   .zero 96
:TV_BOATS  .zero 512
:TV_SAID   .zero 128
:TV_SAID2  .zero 256
:TV_TROPH  .zero 800                # TV_MAXT kinds
:TV_FIELD  .zero 800                # SY_MAXG fields, sown or not
:TV_CHEST  .zero 160                # IT_N kinds in the chest
:TV_SEEN   .zero 128                # IT_MAXCITY cities
