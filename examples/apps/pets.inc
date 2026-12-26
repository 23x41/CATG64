# pets.inc -- the creatures that walk with you, the eggs they leave, and the
# mutations your own gene takes when you grow.
#
# Beat a creature down to a quarter of its health and press P: it may come with
# you.  A pet that is out fights beside you, a blow of its own after yours.  Two
# pets make an egg, and the egg's gene is the two of them crossed over, the way
# a chromosome crosses in meiosis.  Walk and it hatches.
#
# A level brings a mutation: three real changes to one base of your own gene,
# with what each would do to the protein.  Take one and the gene is changed --
# your numbers, and the creature on the screen, follow from it.
#
#   PT_START   (--)             a new hero
#   PT_TICK    (--)             once a tick: eggs come on as you walk
#   PT_TAME    (-- ok)          try to keep the creature you are fighting
#   PT_HELP    (--)             your pet's blow, after your own
#   PT_OUTP    (-- addr | 0)    the pet that is out, if any
#   PT_ROWS / PT_DOROW / PT_BREEDROW / PT_PAGE     the Pets tab
#   MU_LEVEL   (--)             a level: three mutations to choose between
#   MU_ROWS / MU_DOROW / MU_LINE                   its rows, under the You tab
#
# It needs fight.inc for the kinds, fauna.inc for the hero's own gene, rpg.inc
# for the numbers and ui.inc for the screen.

.const PT_N      6                  # pets and eggs together
.const PT_PSZ    160
.const PT_GSZ    512                # 170 codons: enough for a pet, small in a save
.const PT_HATCH  150                # steps an egg waits
.const PT_TAMEAT 4                  # a quarter of its health, or less

.const PP_ON     0                  # 0 empty, 1 an egg, 2 a pet
.const PP_NC     8
.const PP_LV     16
.const PP_MAX    24
.const PP_HP     32
.const PP_ARM    40
.const PP_POW    48
.const PP_SPD    56
.const PP_STING  64
.const PP_TYPE   72
.const PP_AA     80
.const PP_P1     88                 # its parents, counted from 1; 0 for a wild one
.const PP_P2     96
.const PP_EGG    104                # steps it still has to wait
.const PP_KIND   112                # the kind it was tamed from, or -1
.const PP_NAME   120                # 40 letters

:PT_START                           # (--)
  PT_PETS PT_N PT_PSZ M K 0 FILL
  K -1 PT_OUT T  K -1 PT_PICK T  K 0 PT_NTAME T  K 0 PT_NBORN T
  K 0 MU_ON T  K 0 MU_LAST T R

:PT_AT                              # (i -- addr)
  D K 0 L PTA_0 *
  D PT_N G PTA_0 *
  PT_PSZ M PT_PETS A R
:PTA_0
  ! PT_PETS R
:PT_GAT                             # (i -- where its bases are)
  PT_GSZ M PT_GENES A R
:PT_FREE                            # (-- a slot with nothing in it, or -1)
  K 0
:PTF_L
  D PT_N L N PTF_NO *
  D PT_AT C PP_ON A F N PTF_GOT *
  K 1 A PTF_L B
:PTF_NO
  ! K -1 R
:PTF_GOT
  R
:PT_COUNT                           # (-- how many you have, eggs and all)
  K 0 K 0
:PTC_L                              # ( n i )
  D PT_N L N PTC_E *
  D PT_AT C PP_ON A F N PTC_N *
  Z K 1 A Z
:PTC_N
  K 1 A PTC_L B
:PTC_E
  ! R
:PT_OUTP                            # (-- the pet that is out, or 0)
  PT_OUT F K 0 L PTO_NO *
  PT_OUT F PT_AT C D PP_ON A F K 2 E N PTO_NO2 *
  D PP_HP A F N PTO_NO2 *
  R
:PTO_NO2
  !
:PTO_NO
  K 0 R

# ---------------------------------------------------------------------
# the numbers of a pet, out of its own bases
# ---------------------------------------------------------------------
:PT_FIGURE                          # (i --)  work out everything from the bases it holds
  D PT_AT C PT_P T
  PT_GAT C PT_B T
  PT_P F PP_NC A F K 1 S K 0 MAX PT_P F PP_AA A T     # the stop is not an amino acid
  PT_B F PT_P F PP_AA A F FG_COUNT C                  # (bases n), as a kind is counted
  FG_TALLY PT_P F PP_AA A F RP_FIGURE C
  RP_FHP F PT_P F PP_LV A F K 6 M K 94 A M K 100 V D PT_P F PP_MAX A T
    PT_P F PP_HP A T
  RP_FARM F PT_P F PP_LV A F K 4 M K 96 A M K 100 V K 60 MIN PT_P F PP_ARM A T
  RP_FPOW F PT_P F PP_LV A F K 4 M K 96 A M K 100 V PT_P F PP_POW A T
  RP_FSPD F PT_P F PP_SPD A T
  RP_FSTING F PT_P F PP_STING A T
  RP_FTYPE F PT_P F PP_TYPE A T R

# ---------------------------------------------------------------------
# taming
# ---------------------------------------------------------------------
:PT_CHANCE                          # (-- 0..100)  how likely it is to come with you
  FG_W1P F FW_HP A F K 100 M FG_W1P F FW_MAX A F K 1 MAX V   # ( percent of health left )
  K 100 Z S K 70 M K 100 V                                   # 70 at the last breath
  RP_LEVEL F FG_LV F S K 2 M A  K 5 MAX K 90 MIN R

:PT_TAME                            # (-- ok)  P in a fight: it costs you the turn either way
  PT_FREE C D K 0 L PTT_FULL *
  PT_SLOT T
  FG_W1P F FW_HP A F FG_W1P F FW_MAX A F PT_TAMEAT V K 1 MAX G PTT_STRONG *
  K 100 PL_RND C PT_CHANCE C L N PTT_NO *
  PT_SLOT F PT_AT C PT_P T
  K 2 PT_P F PP_ON A T
  FG_LV F PT_P F PP_LV A T
  FG_EK F PT_P F PP_KIND A T
  K 0 PT_P F PP_P1 A T  K 0 PT_P F PP_P2 A T  K 0 PT_P F PP_EGG A T
  FG_EK F FG_KSZ M FG_KIND A FK_NC A F K 170 MIN D PT_P F PP_NC A T
    K 3 M PT_NB T
  FG_KB1 C  PT_SLOT F PT_GAT C  PT_NB F  MOVE
  FG_EK F FG_KSZ M FG_KIND A FK_NAME A  PT_P F PP_NAME A  K 40 MOVE
  PT_SLOT F PT_FIGURE C
  PT_NTAME F K 1 A PT_NTAME T
  PT_OUT F K 0 L PTT_OUT *
  PTT_YES B
:PTT_OUT
  PT_SLOT F PT_OUT T                # the first one you keep walks with you
:PTT_YES
  FG_NEWLOG C PT_P F PP_NAME A FG_SAY C &" comes with you." FG_SAY C
  K 1 R
:PTT_NO
  FG_NEWLOG C &"It will not come with you." FG_SAY C
  K 0 R
:PTT_STRONG
  FG_NEWLOG C &"It is too strong to keep: wear it down first." FG_SAY C
  K 0 R
:PTT_FULL
  ! FG_NEWLOG C &"You have no room for another." FG_SAY C
  K 0 R

:PT_HELP                            # (--)  the pet strikes after you do
  FG_OVER F PTH_R *
  FG_W1P F FW_HP A F N PTH_R *
  PT_OUTP C D N PTH_R2 *
  PT_P T
  PT_P F PP_POW A F K 3 V K 1 A
  K 100 M K 100 FG_W1P F FW_ARM A F A V K 1 MAX        # ( hurt )
  D FG_W1P F FW_HP A F Z S K 0 MAX FG_W1P F FW_HP A T
  FG_NEWLOG C PT_P F PP_NAME A FG_SAY C &" helps: " FG_SAY C FG_SAYN C
    &" off it." FG_SAY C
  FG_W1P F FW_HP A F N PTH_WIN *
  R
:PTH_WIN
  FG_WINNINGS C K 1 FG_OVER T K 9 FG_PH T R
:PTH_R2
  !
:PTH_R
  R

# ---------------------------------------------------------------------
# breeding: the two of them crossed over, the way a chromosome crosses
# ---------------------------------------------------------------------
:PT_BREED                           # (a b -- ok)  two pets, and an egg if there is room
  PT_B2 T PT_B1 T
  PT_B1 F PT_B2 F E PTB_SAME *
  PT_B1 F PT_AT C PP_ON A F K 2 E N PTB_NOT *
  PT_B2 F PT_AT C PP_ON A F K 2 E N PTB_NOT *
  PT_FREE C D K 0 L PTB_FULL *
  PT_SLOT T
  PT_B1 F PT_AT C PP_NC A F  PT_B2 F PT_AT C PP_NC A F  MIN K 170 MIN PT_NC T
  PT_NC F K 2 V K 1 MAX PL_RND C K 1 A PT_CROSS T      # where the two strands cross
  PT_SLOT F PT_GAT C PT_DST T
  PT_B1 F PT_GAT C  PT_DST F  PT_CROSS F K 3 M  MOVE
  PT_B2 F PT_GAT C PT_CROSS F K 3 M A
    PT_DST F PT_CROSS F K 3 M A
    PT_NC F PT_CROSS F S K 3 M  MOVE
  PT_SLOT F PT_AT C PT_P T
  K 1 PT_P F PP_ON A T
  PT_NC F PT_P F PP_NC A T
  PT_B1 F PT_AT C PP_LV A F PT_B2 F PT_AT C PP_LV A F A K 2 V K 1 MAX
    PT_P F PP_LV A T
  PT_B1 F K 1 A PT_P F PP_P1 A T
  PT_B2 F K 1 A PT_P F PP_P2 A T
  K -1 PT_P F PP_KIND A T
  PT_HATCH PT_P F PP_EGG A T
  PT_NAMEIT C
  K 1 R
:PTB_SAME
  &"a pet cannot breed with itself" RP_TELL C K 0 R
:PTB_NOT
  &"both of them have to be pets, not eggs" RP_TELL C K 0 R
:PTB_FULL
  ! &"there is no room for an egg" RP_TELL C K 0 R

:PT_NAMEIT                          # (--)  the egg's name: the head of one, the tail of the other
  PT_B1 F PT_AT C PP_NAME A STRLEN K 2 V K 1 MAX K 8 MIN PT_HN T
  PT_B1 F PT_AT C PP_NAME A  PT_P F PP_NAME A  PT_HN F  MOVE
  PT_B2 F PT_AT C PP_NAME A STRLEN K 2 V PT_TH T          # where the tail of the other begins
  PT_B2 F PT_AT C PP_NAME A STRLEN PT_TH F S K 1 MAX K 12 MIN PT_TN T
  PT_B2 F PT_AT C PP_NAME A PT_TH F A
    PT_P F PP_NAME A PT_HN F A  PT_TN F  MOVE
  K 0 PT_P F PP_NAME A PT_HN F A PT_TN F A STORE8 R

:PT_TICK                            # (--)  an egg comes on while you walk
  RP_STEPS F PT_LAST F S K 0 MAX D N PTK_R *
  RP_STEPS F PT_LAST T
  PT_STEP T
  K 0
:PTK_L
  D PT_N L N PTK_E *
  D PT_AT C PT_P T
  PT_P F PP_ON A F K 1 E N PTK_N *
  PT_P F PP_EGG A F PT_STEP F S K 0 MAX D PT_P F PP_EGG A T
  N N PTK_N *
  D PT_HATCHIT C
:PTK_N
  K 1 A PTK_L B
:PTK_E
  ! R
:PTK_R
  ! RP_STEPS F PT_LAST T R

:PT_HATCHIT                         # (i --)  the egg opens
  D PT_AT C PT_P T
  K 2 PT_P F PP_ON A T
  PT_FIGURE C
  PT_NBORN F K 1 A PT_NBORN T
  RP_SAYIT C &"an egg opens: " RP_ADDIT C PT_P F PP_NAME A RP_ADDIT C
    &" is yours" RP_ADDIT C RP_SHOWIT C
  PT_OUT F K 0 L PTH_OUT *          # the first one you have walks with you
  ! R
:PTH_OUT
  PT_OUT T R

# ---------------------------------------------------------------------
# the Pets tab
# ---------------------------------------------------------------------
:PT_ROWS
  PT_N R
:PT_DOROW                           # Enter: this one walks with you
  RP_ROW F PT_AT C PP_ON A F K 2 E N PTD_NOT *
  RP_ROW F PT_OUT F E PTD_IN *
  RP_ROW F PT_OUT T
  RP_SAYIT C RP_ROW F PT_AT C PP_NAME A RP_ADDIT C &" walks with you" RP_ADDIT C
    RP_SHOWIT C R
:PTD_IN
  K -1 PT_OUT T
  &"it stays behind" RP_TELL C R
:PTD_NOT
  RP_ROW F PT_AT C PP_ON A F K 1 E N PTD_NO2 *
  RP_SAYIT C &"the egg has " RP_ADDIT C RP_ROW F PT_AT C PP_EGG A F RP_ADDN C
    &" steps to go" RP_ADDIT C RP_SHOWIT C R
:PTD_NO2
  &"there is nothing in that place" RP_TELL C R

:PT_BREEDROW                        # B: pick two, and they leave an egg
  RP_ROW F PT_AT C PP_ON A F K 2 E N PTB_NOT2 *
  PT_PICK F K 0 L PTBR_1 *
  PT_PICK F RP_ROW F PT_BREED C !
  K -1 PT_PICK T R
:PTBR_1
  RP_ROW F PT_PICK T
  RP_SAYIT C RP_ROW F PT_AT C PP_NAME A RP_ADDIT C
    &" is ready: B on another one and they leave an egg" RP_ADDIT C RP_SHOWIT C R
:PTB_NOT2
  &"only a pet can breed, and only with another pet" RP_TELL C R

:PT_PAGE
  &"Pets" RP_HEAD C
  RP_NOTE2 UI_NEW C &"Enter sends one out to fight beside you; B on two of them " UI_ADD C
    &"leaves an egg" UI_ADD C
  RP_NOTE2 K 0x8A93B8 RP_OUTL C
  RP_NOTE2 UI_NEW C &"tamed " UI_ADD C PT_NTAME F UI_ADDN C
    &"      hatched " UI_ADD C PT_NBORN F UI_ADDN C
    &"      P in a fight keeps a weakened creature" UI_ADD C
  RP_NOTE2 K 0x6A7398 RP_OUTL C
  RP_GAP C
  K 0
:PTP_L
  D PT_N L N PTP_E *
  RP_ROWHERE C
  D PT_LINE C RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  K 1 A PTP_L B
:PTP_E
  ! R

:PT_LINE                            # (i -- text)
  D PT_AT C PT_P T
  RP_NOTE3 UI_NEW C
  D PT_OUT F E N PTL_1 *
  &"> " UI_ADD C PTL_2 B
:PTL_1
  &"  " UI_ADD C
:PTL_2
  PT_P F PP_ON A F N PTL_EMPTY *
  PT_P F PP_ON A F K 1 E PTL_EGG *
  ! PT_P F PP_NAME A UI_ADD C
  &"   level " UI_ADD C PT_P F PP_LV A F UI_ADDN C
  &"   life " UI_ADD C PT_P F PP_MAX A F UI_ADDN C
  &"   power " UI_ADD C PT_P F PP_POW A F UI_ADDN C
  &"   " UI_ADD C PT_P F PP_AA A F UI_ADDN C &" aa" UI_ADD C
  PT_P F PP_P1 A F N PTL_R *
  &"   of " UI_ADD C PT_P F PP_P1 A F UI_ADDN C &" and " UI_ADD C
    PT_P F PP_P2 A F UI_ADDN C
  PTL_R B
:PTL_EGG
  ! &"an egg of " UI_ADD C PT_P F PP_P1 A F UI_ADDN C &" and " UI_ADD C
    PT_P F PP_P2 A F UI_ADDN C
  &"   " UI_ADD C PT_P F PP_EGG A F UI_ADDN C &" steps to go" UI_ADD C
  PTL_R B
:PTL_EMPTY
  ! &"-- nothing here --" UI_ADD C
:PTL_R
  RP_NOTE3 R

# ---------------------------------------------------------------------
# mutations: three real changes to one base of your own gene
# ---------------------------------------------------------------------
:MU_LEVEL                           # (--)  a level brings three of them
  RP_AA F K 4 L MUL_R *
  K 0
:MUL_L
  D K 3 L N MUL_E *
  D MU_ONE C
  K 1 A MUL_L B
:MUL_E
  !
  K 1 MU_ON T R
:MUL_R
  R

:MU_ONE                             # (i --)  one change, drawn from your own gene
  D K 5 < MU_WHERE A MU_WP T
  RP_AA F K 2 S K 1 MAX PL_RND C K 1 A MU_CODON T     # not the start codon
  K 3 PL_RND C MU_PLACE T
  K 0 AN_HERE C
  MU_CODON F AN_CODN C MU_OLD T
  K 3 PL_RND C K 1 A MU_OLD F MU_SHIFT C A K 3 P MU_NEW2 T
  MU_CODON F MU_WP F T              # (value addr) each time: the store takes them that way
  MU_PLACE F MU_WP F K 8 A T
  MU_NEW2 F MU_WP F K 16 A T
  MU_CODONOF C MU_WP F K 24 A T R

:MU_SHIFT                           # (codon -- the base now at MU_PLACE)
  MU_PLACE F K 2 S N MU_SH_2 *
  MU_PLACE F K 1 S N MU_SH_1 *
  K 4 V K 4 V K 3 P R
:MU_SH_1
  K 4 V K 3 P R
:MU_SH_2
  K 3 P R

:MU_CODONOF                         # (-- the codon the change would make)
  MU_OLD F MU_PUT C R
:MU_PUT                             # (codon -- the codon with MU_NEW2 at MU_PLACE)
  MU_PLACE F N MU_PT_0 *
  MU_PLACE F K 1 E MU_PT_1 *
  K 60 P MU_NEW2 F A R              # the third base, the other two kept
:MU_PT_0
  K 15 P MU_NEW2 F K 4 M K 4 M A R
:MU_PT_1
  D K 48 P Z K 3 P A MU_NEW2 F K 4 M A R

:MU_ROWS                            # (-- rows of mutation on the You tab)
  MU_ON F N MU_RW_0 *
  K 3 R
:MU_RW_0
  K 0 R

:MU_DOROW                           # (i --)  take that one: the gene itself changes
  MU_ON F N MU_DR_R *
  D K 0 L U K 3 G O MU_DR_R *
  K 5 < MU_WHERE A MU_WP T
  K 0 AN_HERE C
  MU_WP F F K 3 M  MU_WP F K 8 A F  A  AN_GB F A           # ( addr of the base )
  MU_WP F K 16 A F  Z STORE8                               # and the base is changed
  K 0 MU_ON T
  MU_LAST F K 1 A MU_LAST T
  RP_STATS C                        # every number of yours is read again from the gene
  K 0 AN_HERE C AN_BUILD C          # and so is the shape of you
  RP_SAYIT C &"the gene is changed at codon " RP_ADDIT C MU_WP F F RP_ADDN C
    &": you are made of something a little different now" RP_ADDIT C RP_SHOWIT C R
:MU_DR_R
  ! R

:MU_LINE                            # (i -- text)  what that change would be, in words
  K 5 < MU_WHERE A MU_WP T
  RP_NOTE3 UI_NEW C
  &"codon " UI_ADD C MU_WP F F UI_ADDN C &"  " UI_ADD C
  MU_OLDOF C SC_ADDCODON C
  &" -> " UI_ADD C
  MU_WP F K 24 A F SC_ADDCODON C
  &"   " UI_ADD C
  MU_OLDOF C SC_AA C SC_ADDAA C
  &" -> " UI_ADD C
  MU_WP F K 24 A F SC_AA C SC_ADDAA C
  &"   " UI_ADD C MU_KINDOF C UI_ADD C
  RP_NOTE3 R
:MU_OLDOF                           # (-- the codon as it is now)
  K 0 AN_HERE C MU_WP F F AN_CODN C R
:MU_KINDOF                          # (-- silent, missense or nonsense, in words)
  MU_OLDOF C SC_AA C MU_WP F K 24 A F SC_AA C E MU_KO_S *
  MU_WP F K 24 A F SC_AA C K '*' E MU_KO_N *
  &"missense: a different amino acid" R
:MU_KO_S
  &"silent: the same amino acid" R
:MU_KO_N
  &"nonsense: a stop where no stop was" R

# ---------------------------------------------------------------------
:PT_PETS   .zero 960                # PT_N x PT_PSZ
:PT_GENES  .zero 3072               # and the bases each of them is made of
:PT_OUT    .quad -1
:PT_PICK   .quad -1
:PT_NTAME  .quad 0
:PT_NBORN  .quad 0
:PT_LAST   .quad 0
:PT_STEP   .quad 0
:PT_P      .quad 0
:PT_B      .quad 0
:PT_B1     .quad 0
:PT_B2     .quad 0
:PT_NB     .quad 0
:PT_NC     .quad 0
:PT_CROSS  .quad 0
:PT_DST    .quad 0
:PT_SLOT   .quad 0
:PT_HN     .quad 0
:PT_TH     .quad 0
:PT_TN     .quad 0
:MU_ON     .quad 0
:MU_LAST   .quad 0
:MU_WP     .quad 0
:MU_CODON  .quad 0
:MU_PLACE  .quad 0
:MU_OLD    .quad 0
:MU_NEW2   .quad 0
:MU_WHERE  .zero 96                 # three of them: codon, place, base, the codon it makes
