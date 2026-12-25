# cave.inc -- the cave under a gene city.  Every gene city has one, and the cave
# is the shape of that gene: room by room it is read off the gene's own codons.
#
#   three G or C in the codon    solid rock, and no room at all (three bonds hold it)
#   no G or C in it              a pit: the weakest rock has fallen away
#   a stop, or a proline          the stair down: the chain of the protein ends, or kinks
#   a charged amino acid         treasure, which the cave has drawn to itself
#   anything else                an empty room
#
# Three floors of five rooms by five, each floor read from the codons that follow
# the last, and in the deepest open room of the third floor the keeper of the
# gene waits: that gene's own creature, four levels above you.  In the dark one
# move in five wakes something, so a cave is walked carefully.
#
#   CV_START    (--)              a new hero: no cave has been gone into
#   CV_HERE     (-- flag)         the city you stand in has a cave under it
#   CV_CAVE     (--)              the cave, until you climb out of it
#   CV_CLEARED  (gene -- flag)    its keeper has fallen
#   CV_NEWISLE  (--)              you have sailed away: these caves are not yours
#   CV_PUTFOE   (kind lv boss -- n) a creature of the island, here and ready to fight
#   CV_ALLCLEAR (-- flag)         every cave of this island is cleared
#   CV_ROOM     (floor i -- kind) what that room is, out of the gene
#   CV_RECLINE  (-- text)        the line the Records page keeps
#
# It needs fight.inc (the creatures and the fight itself), items.inc (the city
# you stand in, and bases), rpg.inc (health and the purse) and ui.inc.

.const CV_SIDE   5                  # a floor is five rooms by five
.const CV_ROOMS  25
.const CV_FLOORS 3
.const CV_PIT    14                 # a pit takes level * this / 10 health, less your armour
.const CV_FIND   40                 # bases in a find, and ATP with them
.const CV_WAKE   5                  # one move in this many wakes something
.const CV_BOSSUP 4                  # levels the keeper has over you
.const CV_GOLD   120                # ATP the keeper is worth, times your level
.const CV_GENES  16                 # caves remembered: one for every city
# what a room is
.const CV_ROCK   0
.const CV_EMPTY  1
.const CV_PITR   2
.const CV_GOLDR  3
.const CV_STAIR  4

:CV_START                           # (--)
  CV_CLEAR CV_GENES K 0 FILL
  CV_TOOK CV_GENES CV_FLOORS M CV_ROOMS M K 0 FILL
  K 0 CV_WENT T  K 0 CV_PITS T  K 0 CV_FINDS T  K 0 CV_DEEP T  K 0 CV_KEEPS T
  K 0 CV_ON T  K -1 CV_GENE T R

:CV_NEWISLE                         # (--)  another island's caves are none of yours
  CV_CLEAR CV_GENES K 0 FILL
  CV_TOOK CV_GENES CV_FLOORS M CV_ROOMS M K 0 FILL R

:CV_HERE                            # (-- flag)  a city has a cave under it
  IT_SHOPC F K 0 L N R

:CV_CLEARED                         # (gene -- flag)
  D K 0 L CVC_NO *
  D CV_GENES L N CVC_NO *
  CV_CLEAR A FETCH8 R
:CVC_NO
  ! K 0 R

# ---------------------------------------------------------------------
# the gene becomes rooms
# ---------------------------------------------------------------------
:CV_KINDOF                          # (gene -- k | -1)  whose creature that gene is
  CV_G T  K 0
:CVK_L                              # ( k )
  D FG_NK F L N CVK_NO *
  D FG_KSZ M FG_KIND A FK_GENE A F CV_G F E CVK_Y *
  K 1 A CVK_L B
:CVK_Y
  R
:CVK_NO
  ! K -1 R

:CV_CODON                           # (i -- 0..63)  codon i of the cave's gene, over and over
  CV_K F K 0 L CVCO_NO *
  CV_NC C K 1 MAX %
  K 3 M  CV_K F K 12 < FG_KBASE A A  FA_CODON B
:CVCO_NO
  ! K 0 R

:CV_NC                              # (-- how many codons the gene has)
  CV_K F K 0 L CVN_NO *
  CV_K F FG_KSZ M FG_KIND A FK_NC A F K 1 MAX R
:CVN_NO
  K 1 R

:CV_GC                              # (codon -- 0..3)  G or C among its three bases
  D K 4 > K 1 P                     # C is 1 and G is 3, so an odd base is one of them
  U K 2 > K 1 P A
  Z K 1 P A R

:CV_ROOM                            # (floor i -- kind)
  CV_I T  CV_FL2 T
  CV_I F K 0 E CVR_WAY *            # the stair's own landing is always a room
  CV_FL2 F CV_ROOMS M CV_I F A CV_CODON C CV_V T
  CV_V F CV_GC C CV_C T
  CV_C F K 3 E CVR_ROCK *
  CV_C F K 0 E CVR_PIT *
  CV_V F AN_AMINO C CV_T T
  CV_T F K '*' E  CV_T F K 'P' E  O CVR_STAIR *   # a stop, or a proline's kink in the chain
  CV_T F CV_CHARGED C CVR_GOLD *
  CV_EMPTY R
:CVR_WAY
  CV_EMPTY R
:CVR_ROCK
  CV_ROCK R
:CVR_PIT
  CV_PITR R
:CVR_STAIR
  CV_FL2 F CV_FLOORS K 1 S L N CVR_WAY *   # the lowest floor has nowhere to go
  CV_STAIR R
:CVR_GOLD
  CV_GOLDR R

:CV_CHARGED                         # (letter -- flag)  D E K R H: the charged ones
  D K 'D' E U K 'E' E O U K 'K' E O U K 'R' E O U K 'H' E O Z ! R

:CV_OPEN                            # (floor i -- flag)  a room one can walk into
  CV_ROOM C CV_ROCK E N R

:CV_BOSSAT                          # (-- i)  the deepest open room of the lowest floor
  CV_ROOMS K 1 S
:CVB_L                              # ( i )
  D K 0 G N CVB_E *
  CV_FLOORS K 1 S U CV_OPEN C CVB_E *
  K 1 S CVB_L B
:CVB_E
  R

:CV_ISBOSS                          # (-- flag)  the keeper's room, whether it is dead or not
  CV_FL F CV_FLOORS K 1 S E N CVI_NO *
  CV_AT F CV_BOSSAT C E R
:CVI_NO
  K 0 R

:CV_WHAT                            # (-- kind)  what the room you are in is
  CV_FL F CV_AT F CV_ROOM C R

# ---------------------------------------------------------------------
# what a room remembers
# ---------------------------------------------------------------------
:CV_TOOKAT                          # (-- addr)  the byte that keeps this room's find
  CV_GENE F K 0 MAX CV_GENES K 1 S MIN
  CV_FLOORS M CV_FL F A CV_ROOMS M CV_AT F A CV_TOOK A R

:CV_SEENAT                          # (-- addr)  and whether you have been in it
  CV_FL F CV_ROOMS M CV_AT F A CV_SEEN A R

# ---------------------------------------------------------------------
# the room itself
# ---------------------------------------------------------------------
:CV_CAVE                            # (--)
  K 1 CV_ON T  K 0 CV_OUT T  K 1 CV_FRESH T
  IT_SHOPC F K 0 MAX CV_GENE T
  CV_GENE F CV_KINDOF C CV_K T
  K 0 CV_FL T  K 0 CV_AT T
  CV_SEEN CV_FLOORS CV_ROOMS M K 0 FILL
  K 1 CV_SEENAT C STORE8
  CV_WENT F K 1 A CV_WENT T
  &"you climb down under the city.  The rock is the gene itself." CV_SAY C
:CV_L
  CV_KEYS C
  CV_OUT F CV_E *
  UI_SIZED C N CV_L0 *
  UI_FIT C K 1 CV_FRESH T
:CV_L0
  CV_FRESH F N CV_L1 *
  K 0 CV_FRESH T CV_PAGE C
  FRAMES F K 1 A FRAMES T
:CV_L1
  K 4 PL_TICKS C !
  CV_L B
:CV_E
  K 0 CV_ON T  K 0 CV_FRESH T
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:CV_SAY                             # (text --)
  CV_MSG UI_NEW C UI_ADD C R

:CV_GO                              # (dx dy --)
  CV_DY T CV_DX T
  CV_AT F CV_SIDE % CV_DX F A CV_X T
  CV_AT F CV_SIDE V CV_DY F A CV_Y T
  CV_X F K 0 L CV_X F CV_SIDE K 1 S G O CVG_WALL *
  CV_Y F K 0 L CV_Y F CV_SIDE K 1 S G O CVG_WALL *
  CV_Y F CV_SIDE M CV_X F A CV_N T
  CV_FL F CV_N F CV_OPEN C N CVG_ROCK *
  CV_N F CV_AT T
  CV_ENTER C R
:CVG_WALL
  &"the cave ends that way" CV_SAY C
  K 1 CV_FRESH T R
:CVG_ROCK
  &"solid rock that way: three bonds hold it" CV_SAY C
  K 1 CV_FRESH T R

:CV_ENTER                           # (--)  what the room you have come into does
  K 1 CV_FRESH T
  K 1 CV_SEENAT C STORE8
  CV_ISBOSS C CVE_BOSS *
  CV_WHAT C D CV_PITR E CVE_PIT *
  D CV_GOLDR E CVE_GOLD *
  D CV_STAIR E CVE_STAIR *
  !
  &"an empty room, cut out of the gene" CV_SAY C
  CV_MAYBE C R
:CVE_PIT
  !
  &"a pit, where the weakest rock fell away" CV_SAY C
  CV_HURT C R
:CVE_GOLD
  !
  CV_TOOKAT C FETCH8 N CVE_G1 *
  &"this find is already in your purse" CV_SAY C
  CV_MAYBE C R
:CVE_G1
  CV_TAKE C
  CV_MAYBE C R
:CVE_STAIR
  !
  &"a stair goes down.  Enter takes it." CV_SAY C
  CV_MAYBE C R
:CVE_BOSS
  CV_GENE F CV_CLEARED C CVE_B1 *
  &"the keeper of the gene is here, and it has seen you.  Enter fights it." CV_SAY C R
:CVE_B1
  &"the keeper's room, and the keeper is dead" CV_SAY C R

:CV_HURT                            # (--)  a pit
  RP_LEVEL F CV_PIT M K 10 V K 1 MAX                # ( damage )
  K 100 RP_ARM F K 80 MIN S M K 100 V K 1 MAX       # armour softens it
  D CV_D T
  RP_HP F Z S K 1 MAX RP_HP T
  CV_PITS F K 1 A CV_PITS T
  CV_MSG UI_NEW C &"a pit, and it costs you " UI_ADD C CV_D F UI_ADDN C
    &" health" UI_ADD C R

:CV_TAKE                            # (--)  the treasure of a charged codon
  CV_FLOORS CV_FL F S CV_FIND M                     # deeper rooms hold more
  RP_LEVEL F K 2 V A  CV_D T
  CV_FL F CV_ROOMS M CV_AT F A CV_CODON C K 4 V K 3 P CV_BK T
  CV_BK F CV_D F IT_BASEGIVE C
  RP_ATP F CV_D F K 2 M A RP_ATP T
  K 1 CV_TOOKAT C STORE8
  CV_FINDS F K 1 A CV_FINDS T
  CV_MSG UI_NEW C &"the cave kept " UI_ADD C CV_D F UI_ADDN C &" bases of " UI_ADD C
    CV_BK F IT_BASEN A FETCH8 UI_ADDC C
    &", and " UI_ADD C CV_D F K 2 M UI_ADDN C &" ATP with them" UI_ADD C R

:CV_DOWN                            # (--)  the stair
  CV_WHAT C CV_STAIR E N CVD_NO *
  CV_FL F K 1 A CV_FL T
  K 0 CV_AT T
  K 1 CV_SEENAT C STORE8
  CV_FL F CV_DEEP F G N CVD_1 *
  CV_FL F CV_DEEP T
:CVD_1
  CV_MSG UI_NEW C &"down to floor " UI_ADD C CV_FL F K 1 A UI_ADDN C
    &" of " UI_ADD C CV_FLOORS UI_ADDN C &", where the gene reads on" UI_ADD C
  K 1 CV_FRESH T R
:CVD_NO
  R

# ---------------------------------------------------------------------
# what lives down here
# ---------------------------------------------------------------------
:CV_MAYBE                           # (--)  the dark wakes something
  RP_OPEACE F CVM_NO *                              # not in a peaceful game
  CV_WAKE PL_RND C CVM_NO *
  FG_NK F N CVM_NO *
  FG_NK F PL_RND C                                  # ( kind )
  RP_LEVEL F CV_FL F A K 1 MAX K 40 MIN K 0 CV_FIGHTIT C R
:CVM_NO
  R

:CV_KEEPER                          # (--)  Enter in the keeper's room
  CV_ISBOSS C N CVKP_NO *
  CV_GENE F CV_CLEARED C CVKP_NO *
  CV_K F K 0 L CVKP_NO *
  CV_K F RP_LEVEL F CV_BOSSUP A K 40 MIN K 1 CV_FIGHTIT C
  R
:CVKP_NO
  R

:CV_PUTFOE                          # (kind level boss -- n | -1)  one of them, here and ready
  CV_B T CV_LV T CV_KK T              # (the arena puts its waves in with this too)
  CV_SLOT C D K 0 L CVPF_NO *                       # ( n )
  D FG_FSZ M FG_FOE A CV_FP T                       # ( n )
  CV_KK F CV_FP F FF_KIND A T
  WALKERS F CV_FP F FF_X A T
  WALKERS W_Z A F CV_FP F FF_Z A T
  K 1 CV_FP F FF_LIVE A T
  K 0 CV_FP F FF_WAIT A T
  CV_B F CV_FP F FF_BOSS A T
  K 0 CV_FP F FF_NIGHT A T
  CV_LV F CV_FP F FF_LV A T
:CVPF_NO
  R

:CV_ALLCLEAR                        # (-- flag)  every city of this island has given up its keeper
  IT_NCITY F N CVAC_NO *
  K 0
:CVAC_L                             # ( i )
  D IT_NCITY F L N CVAC_Y *
  D K 4 < IT_CITY A K 8 A F CV_CLEARED C N CVAC_N *
  K 1 A CVAC_L B
:CVAC_Y
  ! K 1 R
:CVAC_N
  ! K 0 R
:CVAC_NO
  K 0 R

:CV_FIGHTIT                         # (kind level boss --)
  D CV_BB T
  CV_PUTFOE C D K 0 L CVF_NO *                      # ( n )
  FG_FIGHT C
  FG_OVER F K 1 E CVF_WON *           # the fight's own word for it: a creature's slot is not to
                                      # be trusted, since any redraw re-points FG_FP
  &"you are back in the dark of the cave" CV_SAY C
  K 1 CV_FRESH T R
:CVF_WON
  CV_BB F N CVF_W1 *
  K 1 CV_GENE F K 0 MAX CV_GENES K 1 S MIN CV_CLEAR A STORE8
  CV_KEEPS F K 1 A CV_KEEPS T
  RP_ATP F RP_LEVEL F CV_GOLD M A RP_ATP T
  CV_MSG UI_NEW C &"the keeper of the gene falls, and the cave is yours: " UI_ADD C
    RP_LEVEL F CV_GOLD M UI_ADDN C &" ATP out of the dark" UI_ADD C
  K 1 CV_FRESH T R
:CVF_W1
  &"it falls, and the cave is quiet again" CV_SAY C
  K 1 CV_FRESH T R
:CVF_NO
  !
  &"nothing comes: the island has no creature to spare" CV_SAY C R

:CV_SLOT                            # (-- n | -1)  a slot on the island's list to put one in
  K 0
:CVS_L                              # ( n )
  D FG_NF F L N CVS_NEW *
  D FG_FSZ M FG_FOE A FF_LIVE A F N CVS_Y *         # one that has been beaten: its slot is free
  K 1 A CVS_L B
:CVS_NEW
  D FG_MAXF L N CVS_FAR *
  D K 1 A FG_NF T
:CVS_Y
  R
:CVS_FAR                            # the list is full and every one of them is alive, so the
  !                                 # farthest away gives up its place: nothing down here can
  K -1 CV_SN T  K -1 CV_SD T        # see it, and the island makes another in its own time
  K 0
:CVSF_L                             # ( n )
  D FG_NF F L N CVSF_E *
  D FG_FSZ M FG_FOE A FF_BOSS A F CVSF_N *
  D FG_FSZ M FG_FOE A CV_SP T
  CV_SP F FF_X A F WALKERS F S ABS
  CV_SP F FF_Z A F WALKERS W_Z A F S ABS A                      # ( n away )
  D CV_SD F G N CVSF_N1 *
  D CV_SD T  U CV_SN T
:CVSF_N1
  !
:CVSF_N
  K 1 A CVSF_L B
:CVSF_E
  ! CV_SN F R

# ---------------------------------------------------------------------
# the screen
# ---------------------------------------------------------------------
:CV_KEYS                            # CV_KEYN counts the keys that are finished with
  CV_DID F CV_KEYN F A CV_KEYN T
  K 0 CV_DID T
  UI_KEY C
  D K -1 E CVY_E *
  K 1 CV_DID T
  D K 27 E U K 'Q' E O U K 'q' E O CVY_OUT *
  D K 1001 E U K 'W' E O U K 'w' E O CVY_UP *
  D K 1002 E U K 'S' E O U K 's' E O CVY_DN *
  D K 1004 E U K 'A' E O U K 'a' E O CVY_LF *
  D K 1003 E U K 'D' E O U K 'd' E O CVY_RT *
  D K 10 E U K 13 E O U K 32 E O CVY_GO *
  ! CV_KEYS B
:CVY_E
  ! R
:CVY_OUT
  ! K 1 CV_OUT T R
:CVY_UP
  ! K 0 K -1 CV_GO C CV_KEYS B
:CVY_DN
  ! K 0 K 1 CV_GO C CV_KEYS B
:CVY_LF
  ! K -1 K 0 CV_GO C CV_KEYS B
:CVY_RT
  ! K 1 K 0 CV_GO C CV_KEYS B
:CVY_GO
  !
  CV_ISBOSS C CVY_G1 *
  CV_DOWN C CV_KEYS B
:CVY_G1
  CV_KEEPER C CV_KEYS B

:CV_PUT                             # (text x y rgb --)
  K -1 CV_TS F GTEXTS R
:CV_LINE                            # (text rgb --)
  CV_PX F CV_PY F @ CV_PUT C
  CV_PY F CV_TS F K 16 M A CV_PY T R
:CV_GAP
  CV_PY F CV_TS F K 8 M A CV_PY T R

:CV_PAGE
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX CV_TS T
  K 0 K 0 UI_W F UI_H F K 0x05030C FILLRECT
  CV_TS F K 80 M CV_PX T
  &"THE CAVE" CV_PX F CV_TS F K 14 M K 0xF0F6FF K -1 CV_TS F K 2 M GTEXTS
  CV_NOTE UI_NEW C &"under the city of gene " UI_ADD C CV_GENE F K 1 A UI_ADDN C
    &"      floor " UI_ADD C CV_FL F K 1 A UI_ADDN C &" of " UI_ADD C CV_FLOORS UI_ADDN C
    &"      health " UI_ADD C RP_HP F UI_ADDN C &"/" UI_ADD C RP_MAXHP F UI_ADDN C
  CV_NOTE CV_PX F CV_TS F K 40 M K 0xFFE45E CV_PUT C
  CV_PX F CV_TS F K 72 M CV_PY T
  CV_MAP C
  CV_GAP C
  CV_MSG CV_PX F CV_PY F K 0xF0F6FF CV_PUT C
  CV_PY F CV_TS F K 20 M A CV_PY T
  CV_NOTE UI_NEW C &"in this room: " UI_ADD C CV_ROOMNAME C UI_ADD C
  CV_NOTE K 0x39FF8E CV_LINE C
  &"#  rock that three bonds hold     .  a room     !  a pit     $  a find     v  a stair down     K  the keeper"
    K 0x6A7398 CV_LINE C
  &"arrows or WASD  from room to room       Enter  the stair, or the keeper       Esc  climb out"
    CV_PX F UI_H F CV_TS F K 16 M S K 0x6A7398 CV_PUT C R

:CV_ROOMNAME                        # (-- text)
  CV_ISBOSS C CVRN_BOSS *
  CV_WHAT C D CV_PITR E CVRN_PIT *
  D CV_GOLDR E CVRN_GOLD *
  D CV_STAIR E CVRN_STAIR *
  ! &"nothing but cut rock" R
:CVRN_PIT
  ! &"a pit in the floor" R
:CVRN_GOLD
  !
  CV_TOOKAT C FETCH8 N CVRN_G1 *
  &"a find, already taken" R
:CVRN_G1
  &"a find, where the charge drew it" R
:CVRN_STAIR
  ! &"the stair down" R
:CVRN_BOSS
  CV_GENE F CV_CLEARED C CVRN_B1 *
  &"the keeper of the gene" R
:CVRN_B1
  &"the keeper's room, now quiet" R

:CV_MAP                             # (--)  five rows of five rooms
  K 0 CV_MY T
:CVM_L                              # (--)
  CV_MY F CV_SIDE L N CVM_E *
  CV_ROW UI_NEW C
  K 0 CV_MX T
:CVM_R
  CV_MX F CV_SIDE L N CVM_R1 *
  &"  " UI_ADD C
  CV_MY F CV_SIDE M CV_MX F A CV_GLYPH C UI_ADDC C
  CV_MX F K 1 A CV_MX T
  CVM_R B
:CVM_R1
  CV_ROW K 0xF0F6FF CV_LINE C
  CV_MY F K 1 A CV_MY T
  CVM_L B
:CVM_E
  R

:CV_GLYPH                           # (i -- character)
  CV_N2 T
  CV_N2 F CV_AT F E CVGL_YOU *
  CV_FL F CV_N2 F CV_ROOM C CV_T2 T
  CV_T2 F CV_ROCK E CVGL_ROCK *
  CV_FL F CV_ROOMS M CV_N2 F A CV_SEEN A FETCH8 N CVGL_DARK *
  CV_FL F CV_FLOORS K 1 S E CV_N2 F CV_BOSSAT C E P CVGL_BOSS *
  CV_T2 F CV_PITR E CVGL_PIT *
  CV_T2 F CV_GOLDR E CVGL_GOLD *
  CV_T2 F CV_STAIR E CVGL_STAIR *
  K '.' R
:CVGL_YOU
  K '@' R
:CVGL_ROCK
  K '#' R
:CVGL_DARK
  K '?' R
:CVGL_BOSS
  K 'K' R
:CVGL_PIT
  K '!' R
:CVGL_GOLD
  CV_FL F CV_ROOMS M CV_N2 F A
  CV_GENE F K 0 MAX CV_GENES K 1 S MIN CV_FLOORS M CV_ROOMS M A CV_TOOK A FETCH8 CVGL_TAKEN *
  K '$' R
:CVGL_TAKEN
  K '.' R
:CVGL_STAIR
  K 'v' R

# ---------------------------------------------------------------------
# the Records page
# ---------------------------------------------------------------------
:CV_RECLINE                         # (-- text)  the line the Records page keeps for the caves
  CV_NOTE UI_NEW C &"caves gone down into " UI_ADD C CV_WENT F UI_ADDN C
    &"      deepest floor " UI_ADD C CV_DEEP F K 1 A UI_ADDN C
    &"      finds " UI_ADD C CV_FINDS F UI_ADDN C
    &"      pits " UI_ADD C CV_PITS F UI_ADDN C
    &"      keepers beaten " UI_ADD C CV_KEEPS F UI_ADDN C
  CV_NOTE R

.align 8
# saved: what you have done under the island
:CV_CLEAR .zero 16
:CV_TOOK  .zero 1200
:CV_WENT  .quad 0
:CV_PITS  .quad 0
:CV_FINDS .quad 0
:CV_DEEP  .quad 0
:CV_KEEPS .quad 0
# the cave you are in
:CV_ON    .quad 0
:CV_OUT   .quad 0
:CV_FRESH .quad 0
:CV_GENE  .quad -1
:CV_K     .quad -1
:CV_FL    .quad 0
:CV_AT    .quad 0
:CV_DID   .quad 0
:CV_KEYN  .quad 0
:CV_SEEN  .zero 75
# working
:CV_G     .quad 0
:CV_I     .quad 0
:CV_FL2   .quad 0
:CV_C     .quad 0
:CV_T     .quad 0
:CV_V     .quad 0
:CV_X     .quad 0
:CV_Y     .quad 0
:CV_N     .quad 0
:CV_DX    .quad 0
:CV_DY    .quad 0
:CV_D     .quad 0
:CV_BK    .quad 0
:CV_B     .quad 0
:CV_LV    .quad 0
:CV_KK    .quad 0
:CV_FP    .quad 0
:CV_SN    .quad 0
:CV_SD    .quad 0
:CV_SP    .quad 0
:CV_BB    .quad 0
:CV_MX    .quad 0
:CV_MY    .quad 0
:CV_N2    .quad 0
:CV_T2    .quad 0
:CV_PX    .quad 0
:CV_PY    .quad 0
:CV_TS    .quad 1
:CV_MSG   .zero 192
:CV_NOTE  .zero 256
:CV_ROW   .zero 64
