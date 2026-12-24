# fauna.inc -- a gene as an animal, for programs with animals in them (world.aa).  It comes after
# fasta.inc, dna.inc, g3d.inc and isle.inc.
#
#   AN_READ   (name animal -- ok)   after FA_LOAD: the longest gene becomes animal 0 or 1; 0 if there is none
#   AN_BUILD  (--)                  its numbers and colours
#   AN_RAW    (bases codons animal --)  an animal from codons kept somewhere else, built at once
#   AN_HERE   (animal --)           AN_PI is it now
#   AN_SIZES  (--)                  AN_STRIDE and more of AN_PI
#   AN_SHAPE  (animal --)           its parts, as it stands at AN_I_STEP (1024 is two steps)
#   AN_DRAW   (--)                  them and its shadow, where G3_PLACE says
#
# The rules are those of creatures.aa, where they are explained.  A file saved there with S has
# the same animal here.

.const AN_GENB   0x570000 # the bases, 8192 bytes an animal: now, and from 4096 as they were
.const AN_PARTS  0x580000 # what it is made of: 96 bytes a part, 32768 an animal
.const AN_REGS   11
.const AN_REGMAX 118                # codons of a region at most: a gene is 1300, with start and stop
.const AN_EYES 0
.const AN_HORNS 1
.const AN_HEAD 2
.const AN_NECK 3
.const AN_BODY 4
.const AN_GIRTH 5
.const AN_LEGS 6
.const AN_BACK 7
.const AN_TAIL 8
.const AN_SKIN 9
.const AN_GAIT 10
.const AN_OILY 0
.const AN_ACID 1
.const AN_BASIC 2
.const AN_POLAR 3
.const AN_OTHER 4
.const AN_I_NC     0                # codons, with start and stop; 0: nobody there
.const AN_I_REG    8                # how many in each region
.const AN_I_KNOB  96                # five numbers a region
.const AN_I_READ 536                # codons read in each region: 0 after a stop
.const AN_I_COL  712                # its two colours
.const AN_I_COL2 720
.const AN_I_STOP 728                # the codon that stops it early, or 0
.const AN_I_STEP 744                # and in its step
.const AN_I_NP   752                # parts
.const AN_I_NAME 760                # 32 bytes

:AN_INFO                            # (animal -- its numbers)
  K 10 < AN_ANIMALS A R
:AN_HERE                            # (animal --)  AN_PI and AN_GB are its now
  D AN_INFO C AN_PI T  K 13 < AN_GENB A AN_GB T R
# ---------------------------------------------------------------------
# a file becomes an animal
# ---------------------------------------------------------------------
:AN_READ                            # (name animal -- ok)
  AN_HERE C  AN_BASENAME C
  AN_SAVED C AN_RE_OK *
  K 20 FA_ORFS C
  FA_NORF F N AN_RE_NO *
  K 0 FA_GENE C                     # ( address codons )
  AN_REGS AN_REGMAX M K 2 A MIN
  D AN_PI F AN_I_NC A T
  K 3 M AN_GB F Z MOVE
  K 0                               # the regions as equal as can be
:AN_RE_L                            # ( r )
  D AN_REGS L N AN_RE_L1 *
  AN_PI F AN_I_NC A F K 2 S         # ( r n )
  U K 1 A U M AN_REGS V             # ( r n end )
  K 2 ' K 2 ' M AN_REGS V S         # ( r n long )
  K 2 ' K 3 < AN_I_REG A AN_PI F A T !
  K 1 A AN_RE_L B
:AN_RE_L1
  !
:AN_RE_OK
  K 1 R
:AN_RE_NO
  K 0 R
:AN_RAW                             # (bases codons animal --)  an animal from codons kept elsewhere
  AN_HERE C                         # ( bases codons )
  AN_REGS AN_REGMAX M K 2 A MIN K 3 MAX
  D AN_PI F AN_I_NC A T
  K 3 M AN_GB F Z MOVE
  K 0                               # the regions as equal as can be, as in AN_READ
:AN_RW_L                            # ( r )
  D AN_REGS L N AN_RW_E *
  AN_PI F AN_I_NC A F K 2 S
  U K 1 A U M AN_REGS V
  K 2 ' K 2 ' M AN_REGS V S
  K 2 ' K 3 < AN_I_REG A AN_PI F A T !
  K 1 A AN_RW_L B
:AN_RW_E
  !
  AN_BUILD B

:AN_SAVED                           # (-- 0|1)  is it a file S has written?  Then all of it is the gene
  FA_TITLE &"creature " K 9
:AN_SA_C                            # ( p q n )
  D N AN_SA_C1 *
  @ @ U FETCH8 U FETCH8 E N AN_SA_NO2 *  # ( n p q )
  K 1 A Z K 1 A Z @ K 1 S AN_SA_C B
:AN_SA_NO2
  ! ! ! K 0 R
:AN_SA_C1
  ! !                               # ( p )
  K 0 AN_SUM T  K 0
:AN_SA_L                            # ( p r )
  D AN_REGS L N AN_SA_E *
  U ATOI                            # ( p r n )
  D K 1 L U AN_REGMAX G O AN_SA_NO3 *
  D AN_SUM F A AN_SUM T
  U K 3 < AN_I_REG A AN_PI F A T
  Z FA_NEXT C Z
  K 1 A AN_SA_L B
:AN_SA_NO3
  ! ! ! K 0 R
:AN_SA_E
  ! !
  AN_SUM F K 2 A D K 3 M FA_LEN F E N AN_SA_NO1 *
  D AN_PI F AN_I_NC A T  K 3 M FA_SEQ AN_GB F K 2 ' MOVE
  ! K 1 R
:AN_SA_NO1
  ! K 0 R

:AN_BASENAME                        # (name --)  without folders and the end, into AN_I_NAME
  D
:AN_BA_L                            # ( from p )
  D FETCH8 D N AN_BA_E *
  K '/' E N AN_BA_N *
  K 1 A Z ! D AN_BA_L B
:AN_BA_N
  K 1 A AN_BA_L B
:AN_BA_E
  ! !                               # ( from )
  AN_PI F AN_I_NAME A K 0
:AN_BA_C                            # ( from to n )
  D K 28 L N AN_BA_D *
  K 2 ' FETCH8 D N AN_BA_D1 *
  D K '.' E AN_BA_D1 *
  K 2 ' STORE8
  K 1 A Z K 1 A Z @ K 1 A @ @ AN_BA_C B
:AN_BA_D1
  !
:AN_BA_D
  ! K 0 Z STORE8 ! R

# ---------------------------------------------------------------------
# from codons to numbers
# ---------------------------------------------------------------------
:AN_AMINO                           # (codon -- letter)
  FA_CODE A FETCH8 R
:AN_KINDOF                          # (letter -- 0..4)
  K 'A' S AN_KINDS A FETCH8 R
:AN_CODN                            # (i -- codon number i of the gene)
  K 3 M AN_GB F A FA_CODON B

:AN_BUILD                           # (--)  AN_PI's knobs and colours
  K 0 AN_PI F AN_I_STOP A T
  K 1 AN_IC T  K 0 AN_GC3 T
  K 0
:AN_BU_R                            # ( region )
  D AN_REGS L N AN_BU_E *
  D AN_RG T
  AN_NUMS K 40 K 0 FILL  K 0 AN_RN T
  D K 3 < AN_I_REG A AN_PI F A F    # ( region left )
:AN_BU_C
  D N AN_BU_CE *
  AN_PI F AN_I_STOP A F AN_BU_CN *
  AN_IC F AN_CODN C D AN_AMINO C    # ( region left codon letter )
  D K '*' E AN_BU_ST *
  AN_KINDOF C K 3 < AN_NUMS A D F K 1 A Z T
  K 1 P AN_RG F AN_SKIN E P AN_GC3 F A AN_GC3 T  # C or G as the third base
  AN_RN F K 1 A AN_RN T
  AN_BU_CN B
:AN_BU_ST
  ! !  AN_IC F AN_PI F AN_I_STOP A T
:AN_BU_CN
  AN_IC F K 1 A AN_IC T
  K 1 S AN_BU_C B
:AN_BU_CE
  !
  AN_RN F U K 3 < AN_I_READ A AN_PI F A T
  K 0
:AN_BU_K                            # ( region kind )  how far from the average, in 1/48 of the spread
  D K 5 L N AN_BU_KE *
  K 0 AN_RN F N AN_BU_K0 *
  !
  D K 3 < AN_USUAL A F AN_WT T
  D K 3 < AN_NUMS A F K 8 < AN_RN F AN_WT F M S K 48 M
  K 256 AN_WT F S AN_WT F M AN_RN F M G3_SQRT C V K 128 A K 0 MAX K 255 MIN
:AN_BU_K0                           # ( region kind knob )
  K 2 ' K 5 M K 2 ' A K 3 < AN_I_KNOB A AN_PI F A T
  K 1 A AN_BU_K B
:AN_BU_KE
  ! K 1 A AN_BU_R B
:AN_BU_E
  !
  AN_SKIN K 3 < AN_I_READ A AN_PI F A F D N AN_BU_W *
  AN_GC3 F K 8 < Z V K 96 M K 8 > K 160 A  # C and G as third bases: a lighter shade
  AN_SKIN AN_OILY AN_KNOB C K 5 M AN_SKIN AN_ACID AN_KNOB C K 3 M A AN_SKIN AN_POLAR AN_KNOB C K 7 M A  # ( shade hue )
  D AN_HUE C K 2 ' G3_DIM C AN_PI F AN_I_COL A T
  AN_SKIN AN_OTHER AN_KNOB C K 1 > A K 64 A AN_HUE C Z G3_DIM C AN_PI F AN_I_COL2 A T R
:AN_BU_W                            # no skin region: white
  ! K 0xD8D8E0 AN_PI F AN_I_COL A T  K 0xB0B0BC AN_PI F AN_I_COL2 A T R

:AN_HUE                             # (n -- rgb)  round the rainbow, 256 a turn
  K 255 P K 3 <
  D K 8 > K 2 < AN_RAINBOW A D FETCH32 Z K 4 A FETCH32
  @ K 255 P G3_MIX B

:AN_KNOB                            # (region kind -- 0..255)
  Z K 5 M A K 3 < AN_I_KNOB A AN_PI F A F R
:AN_SOME                            # (region kind -- 0..3)
  AN_KNOB C K 6 > R
:AN_LIN                             # (region kind low high -- from low to high)
  U S { {  AN_KNOB C  } Z } M K 8 SAR A R
:AN_THERE                           # (region -- codons read)
  K 3 < AN_I_READ A AN_PI F A F R

# ---------------------------------------------------------------------
# the body: AN_PI's numbers become balls, rods, cones and triangles
# ---------------------------------------------------------------------
# It looks along z, and stands on y = 0.
:AN_SIZES                           # (--)  what more than one part needs
  AN_GIRTH AN_OILY K 18350 K 36700 AN_LIN C AN_GR T
  AN_BODY AN_OILY AN_KNOB C K 5 M K 8 > K 3 A AN_NSEG T
  AN_GR F K 40632 G3_MUL C AN_GAP T
  K 0 AN_LEGN T  K 0 AN_LEGL T
  AN_LEGS AN_THERE C N AN_SI_1 *
  AN_LEGS AN_OILY AN_SOME C K 1 A AN_LEGN T
  AN_LEGS AN_ACID K 22938 K 78643 AN_LIN C AN_LEGL T
:AN_SI_1
  AN_LEGL F K 19660 MAX AN_GAIT AN_OILY K 9830 K 29491 AN_LIN C G3_MUL C AN_STRIDE T
  AN_PI F AN_I_STEP A F K 1023 P AN_PH T R

:AN_SHAPE                           # (animal --)  all the parts, as it stands now
  D AN_HERE C  K 15 < AN_PARTS A D AN_PW T AN_PW0 T
  AN_SIZES C
  AN_PI F AN_I_COL A F D AN_C1 T K 205 G3_DIM C AN_C1D T
  AN_PI F AN_I_COL2 A F AN_C2 T
  AN_SPINE C  AN_LIMBS C  AN_NECKS C  AN_FACE C  AN_CROWN C  AN_RIDGE C  AN_REAR C
  AN_PW F AN_PW0 F S K 96 V AN_PI F AN_I_NP A T R

:AN_SPINE
  AN_LEGL F K 58982 G3_MUL C AN_GR F K 49152 G3_MUL C A
  AN_PH F K 1 < G3_SIN C AN_GAIT AN_BASIC K 0 K 5243 AN_LIN C G3_MUL C A AN_BODYY T
  AN_LEGN F AN_SP_0 *
  AN_BODYY F AN_GR F K 16384 G3_MUL C A AN_BODYY T  # it lies on its belly
:AN_SP_0
  AN_SKIN AN_OTHER AN_SOME C AN_PATT T
  K 0
:AN_SP_L                            # ( i )
  D AN_NSEG F L N AN_SP_E *
  D K 5 < AN_SEGS A AN_SG T
  D K 1 < K 1 A K 8 < AN_NSEG F V G3_SIN C AN_AR T  # an arch along the back
  D K 90 M AN_PH F A G3_SIN C AN_GAIT AN_POLAR K 0 K 5243 AN_LIN C G3_MUL C  AN_SG F T
  AN_BODY AN_BASIC K -6554 K 19660 AN_LIN C AN_AR F G3_MUL C AN_BODYY F A  AN_SG F K 8 A T
  AN_NSEG F K 1 S AN_GAP F M K 1 > U AN_GAP F M S  AN_SG F K 16 A T
  AN_GR F AN_AR F K 18350 G3_MUL C K 47186 A G3_MUL C  AN_SG F K 24 A T
  D K 1 P AN_PATT F P AN_C1 F AN_C2 F AN_EITHER C AN_CC T
  AN_AT0 C AN_SG F K 24 A F AN_CC F AN_PBALL C
  K 0 K -11796 K 0 AN_OFF C AN_SG F K 24 A F K 58982 G3_MUL C AN_CC F K 0xFFF4D8 K 150 G3_MIX C AN_PBALL C  # a pale belly
  AN_PATT F K 2 P N AN_SP_N *
  K 1 AN_SPOTS C K -1 AN_SPOTS C
:AN_SP_N
  K 1 A AN_SP_L B
:AN_SP_E
  ! R
:AN_EITHER                          # (flag a b -- a, or b if the flag is set)
  @ AN_PI_B * ! R
:AN_PI_B
  Z ! R
:AN_AT0                             # (-- x y z)  of the segment AN_SG
  AN_SG F F AN_SG F K 8 A F AN_SG F K 16 A F R
:AN_OFF                             # (a b c -- x y z)  that many times its radius from its middle
  AN_SG F K 24 A F G3_MUL C AN_SG F K 16 A F A AN_OZ T
  AN_SG F K 24 A F G3_MUL C AN_SG F K 8 A F A AN_OY T
  AN_SG F K 24 A F G3_MUL C AN_SG F F A AN_OY F AN_OZ F R
:AN_SPOTS                           # (side --)
  D K 45875 M K 29491 K 17039 AN_OFF C AN_SG F K 24 A F K 15729 G3_MUL C AN_C2 F AN_PBALL C
  K 28180 M K 47186 K -18350 AN_OFF C AN_SG F K 24 A F K 13107 G3_MUL C AN_C2 F AN_PBALL B

:AN_LIMBS
  AN_LEGS AN_BASIC K 3277 K 8520 AN_LIN C AN_THICK T
  AN_LEGS AN_POLAR K 78643 K 150733 AN_LIN C AN_THICK F G3_MUL C AN_FOOT T
  K 0
:AN_LI_L                            # ( pair )
  D AN_LEGN F L N AN_LI_E *
  AN_LEGN F K 1 E AN_LI_ONE *
  D AN_NSEG F K 1 S M AN_LEGN F K 1 S V AN_LI_1 B
:AN_LI_ONE
  AN_NSEG F K 1 >
:AN_LI_1
  K 5 < AN_SEGS A AN_SG T
  D K 512 M AN_PH F A AN_FI T  K 1 AN_LEG C
  D K 512 M AN_PH F A K 512 A AN_FI T  K -1 AN_LEG C
  K 1 A AN_LI_L B
:AN_LI_E
  ! R
:AN_LEG                             # (side --)  hip, knee and foot; AN_FI is where in the step
  D AN_SD T
  K 42598 M K -22938 K 0 AN_OFF C AN_HZ T AN_HY T AN_HX T
  AN_HX F AN_SD F K 11796 M A AN_FX T
  AN_FI F G3_SIN C K 0 MAX AN_LEGL F G3_MUL C K 19660 G3_MUL C AN_FOOT F A AN_FY T
  AN_HZ F AN_FI F G3_COS C AN_STRIDE F G3_MUL C S AN_FZ T
  AN_HX F AN_FX F A K 1 SAR AN_SD F K 5243 M A AN_KX T
  AN_HY F AN_FY F A K 1 SAR AN_KY T
  AN_HZ F AN_FZ F A K 1 SAR AN_LEGL F K 11796 G3_MUL C A AN_KZ T
  AN_HX F AN_HY F AN_HZ F AN_THICK F K 117965 G3_MUL C AN_C1D F AN_PBALL C
  AN_HX F AN_HY F AN_HZ F AN_KX F AN_KY F AN_KZ F AN_THICK F K 81920 G3_MUL C AN_C1D F AN_PROD C
  AN_KX F AN_KY F AN_KZ F AN_THICK F K 85197 G3_MUL C AN_C1D F AN_PBALL C
  AN_KX F AN_KY F AN_KZ F AN_FX F AN_FY F AN_FZ F AN_THICK F AN_C1D F AN_PROD C
  AN_FX F AN_FY F AN_FZ F AN_FOOT F K 1 > A AN_FOOT F AN_C2 F AN_PBALL B

:AN_NECKS                           # from the chest to AN_HX AN_HY AN_HZ, where the head is
  AN_HEAD AN_OILY K 15729 K 30147 AN_LIN C AN_HR T
  AN_SEGS AN_SG T  K 0 K 19660 K 26214 AN_OFF C AN_NZ T AN_NY T AN_NX T
  AN_NECK AN_OILY K 3277 K 78643 AN_LIN C AN_GR F K 1 > A AN_HR F K 2 > A AN_NL T
  AN_NECK AN_ACID K 60 K 230 AN_LIN C AN_PH F G3_SIN C K 3 < K 16 SAR A AN_FI T
  AN_NX F AN_HX T
  AN_FI F G3_SIN C AN_NL F G3_MUL C AN_NY F A AN_HY T
  AN_FI F G3_COS C AN_NL F G3_MUL C AN_NZ F A AN_HZ T
  K 0
:AN_NE_L                            # ( k )
  D K 8 L N AN_NE_E *
  AN_HX F  AN_HY F AN_NY F S K 2 ' M K 3 SAR AN_NY F A  AN_HZ F AN_NZ F S K 3 ' M K 3 SAR AN_NZ F A
  AN_GR F K 40632 G3_MUL C  AN_HR F K 38011 G3_MUL C U S K 5 ' M K 3 SAR A
  AN_C1 F AN_PBALL C
  K 1 A AN_NE_L B
:AN_NE_E
  ! R

:AN_FACE                            # head, snout, ears, eyes
  AN_HX F AN_HY F AN_HZ F AN_HR F AN_C1 F AN_PBALL C
  AN_HEAD AN_BASIC K 0 K 32768 AN_LIN C AN_NL T
  K 1
:AN_FC_L                            # ( k )
  D K 4 L N AN_FC_1 *
  AN_HX F AN_HY F AN_HR F K 9830 G3_MUL C S  AN_NL F K 3 ' M K 3 V AN_HR F K 36045 G3_MUL C A AN_HZ F A
  K 47186 K 4 ' K 6554 M S AN_HR F G3_MUL C
  AN_C1 F K 0xFFF4D8 K 60 G3_MIX C AN_PBALL C
  K 1 A AN_FC_L B
:AN_FC_1
  !
  AN_HX F AN_HY F  AN_NL F AN_HR F K 62259 G3_MUL C A AN_HZ F A  AN_HR F K 9830 G3_MUL C K 0x201820 AN_PBALL C  # the nose
  AN_HEAD AN_POLAR AN_KNOB C K 128 L AN_FC_2 *
  K 1 AN_EAR C K -1 AN_EAR C
:AN_FC_2
  AN_EYES AN_OILY AN_SOME C AN_EN T  # so many less one
  AN_EN F AN_EN F K 1 A M K 1 > K 24 M AN_EYEAT A AN_EA T
  AN_EYES AN_ACID K 13107 K 27525 AN_LIN C AN_HR F G3_MUL C AN_ER T
  AN_EYES AN_POLAR AN_KNOB C K 150 S K 0 MAX K 330 M AN_STALK T
  AN_EYES AN_BASIC AN_KNOB C AN_HUE C K 190 G3_DIM C AN_IRIS T
  K 0
:AN_FC_E                            # ( i )
  D AN_EN F G AN_FC_R *
  AN_EYE C AN_EA F K 24 A AN_EA T
  K 1 A AN_FC_E B
:AN_FC_R
  ! R
:AN_EAR                             # (side --)
  AN_SD T
  AN_HEAD AN_POLAR K -16384 K 45875 AN_LIN C AN_NL T
  AN_HX F AN_HR F K 36045 G3_MUL C AN_SD F M A  AN_HY F AN_HR F K 45875 G3_MUL C A  AN_HZ F AN_HR F K 9830 G3_MUL C S
  AN_HX F AN_HR F K 65536 G3_MUL C AN_NL F K 1 > A AN_SD F M A  AN_HY F AN_HR F K 45875 G3_MUL C A AN_NL F A  AN_HZ F AN_HR F K 16384 G3_MUL C S
  AN_HR F K 18350 G3_MUL C AN_C1D F AN_PCONE B
:AN_EYE                             # AN_EA is its place on the head, for a head of 1
  AN_EA F F D AN_HR F K 58982 G3_MUL C G3_MUL C Z AN_STALK F K 1 > G3_MUL C A AN_HX F A AN_KX T
  AN_EA F K 8 A F AN_HR F K 58982 G3_MUL C G3_MUL C AN_STALK F A AN_HY F A AN_KY T
  AN_EA F K 16 A F AN_HR F K 58982 G3_MUL C G3_MUL C AN_HZ F A AN_KZ T
  AN_STALK F N AN_EY_1 *
  AN_EA F F AN_HR F K 1 > G3_MUL C AN_HX F A  AN_EA F K 8 A F AN_HR F K 1 > G3_MUL C AN_HY F A  AN_EA F K 16 A F AN_HR F K 1 > G3_MUL C AN_HZ F A
  AN_KX F AN_KY F AN_KZ F AN_ER F K 26214 G3_MUL C AN_C1D F AN_PROD C
:AN_EY_1
  AN_CLOCK F K 511 P K 12 L AN_EY_LID *
  AN_KX F AN_KY F AN_KZ F AN_ER F K 0xF8F8F8 AN_PBALL C
  AN_EA F F K 19660 G3_MUL C AN_FX T
  AN_KX F AN_FX F AN_ER F G3_MUL C K 1 SAR A  AN_KY F  AN_KZ F AN_ER F K 32768 G3_MUL C A  AN_ER F K 45875 G3_MUL C  AN_IRIS F AN_PBALL C
  AN_KX F AN_FX F AN_ER F G3_MUL C A  AN_KY F  AN_KZ F AN_ER F K 58982 G3_MUL C A  AN_ER F K 26214 G3_MUL C  K 0x101010 AN_PBALL B
:AN_EY_LID
  AN_KX F AN_KY F AN_KZ F AN_ER F AN_C1D F AN_PBALL B

:AN_CROWN                           # up to three pairs of horns
  AN_HORNS AN_OILY K 9830 K 49152 AN_LIN C AN_NL T
  K 0
:AN_CR_L                            # ( k )
  D AN_HORNS AN_OTHER AN_SOME C L N AN_CR_E *
  D K 1 AN_HORN C D K -1 AN_HORN C
  K 1 A AN_CR_L B
:AN_CR_E
  ! R
:AN_HORN                            # (k side --)
  AN_SD T
  D K 13107 M K 16384 A AN_HR F G3_MUL C AN_SD F M AN_HX F A AN_KX T
  AN_HY F AN_HR F K 52429 G3_MUL C A AN_KY T
  AN_HZ F Z K 18350 M AN_HR F G3_MUL C S AN_KZ T
  AN_KX F AN_KY F AN_KZ F
  AN_KX F AN_NL F K 22938 G3_MUL C AN_SD F M A  AN_KY F AN_NL F A  AN_KZ F AN_HORNS AN_BASIC K -13107 K 32768 AN_LIN C AN_NL F G3_MUL C S
  AN_HR F K 11796 G3_MUL C K 0xE8DCC0 AN_PCONE B

:AN_RIDGE                           # on its back: nothing, spikes, plates or wings
  AN_BACK AN_OTHER AN_SOME C AN_KD T
  AN_KD F N AN_RI_R *
  AN_BACK AN_OILY K 7864 K 32768 AN_LIN C AN_NL T
  AN_KD F K 3 E AN_RI_W *
  K 0
:AN_RI_L                            # ( i )
  D AN_NSEG F L N AN_RI_E *
  D K 5 < AN_SEGS A AN_SG T
  K 0 K 55705 K 0 AN_OFF C AN_KZ T AN_KY T AN_KX T
  AN_KD F K 2 E AN_RI_P *
  AN_KX F AN_KY F AN_KZ F  AN_KX F AN_KY F AN_NL F A AN_KZ F AN_NL F K 19660 G3_MUL C S  AN_NL F K 19660 G3_MUL C AN_C2 F AN_PCONE C
  AN_RI_N B
:AN_RI_P                            # a plate stands along the back
  AN_KX F AN_KY F AN_KZ F AN_NL F K 39322 G3_MUL C A  AN_KX F AN_KY F AN_NL F K 91750 G3_MUL C A AN_KZ F
  AN_KX F AN_KY F AN_KZ F AN_NL F K 39322 G3_MUL C S  AN_C2 F AN_PTRI C
:AN_RI_N
  K 1 A AN_RI_L B
:AN_RI_E
  !
:AN_RI_R
  R
:AN_RI_W
  AN_SEGS K 32 A AN_SG T
  AN_BACK AN_OILY K 45875 K 111411 AN_LIN C AN_NL T
  AN_PH F K 1 < G3_SIN C K 90 M K 16 SAR K 70 A AN_FI T  # flapping
  K 1 AN_WING C K -1
:AN_WING                            # (side --)
  AN_SD T
  AN_SD F K 26214 M K 45875 K 0 AN_OFF C AN_KZ T AN_KY T AN_KX T
  AN_KX F AN_FI F G3_COS C AN_NL F G3_MUL C AN_SD F M A AN_FX T
  AN_KY F AN_FI F G3_SIN C AN_NL F G3_MUL C A AN_FY T
  AN_KX F AN_KY F AN_KZ F K 14418 A  AN_FX F AN_FY F AN_KZ F K 13107 S  AN_KX F AN_KY F AN_KZ F K 32768 S  AN_C2 F AN_PTRI C
  AN_KX F AN_KY F AN_KZ F K 32768 S  AN_FX F AN_FY F AN_KZ F K 13107 S
  AN_KX F AN_FX F A K 1 SAR AN_KY F AN_FY F A K 1 SAR AN_KZ F K 58982 S  AN_C2 F K 215 G3_DIM C AN_PTRI B

:AN_REAR                            # the tail
  AN_TAIL AN_THERE C N AN_RE_R *
  AN_NSEG F K 1 S K 5 < AN_SEGS A AN_SG T
  AN_AT0 C AN_KZ T AN_KY T AN_KX T
  AN_TAIL AN_POLAR AN_KNOB C K 9 M K 8 > K 3 A AN_TN T
  AN_TAIL AN_ACID K 6554 K 15729 AN_LIN C AN_NL T
  K -40 AN_FI T
  K 0
:AN_TL_L                            # ( k )
  D AN_TN F L N AN_TL_E *
  AN_FI F G3_SIN C AN_NL F G3_MUL C AN_KY F A K 5243 MAX AN_KY T
  AN_KZ F AN_FI F G3_COS C AN_NL F G3_MUL C S AN_KZ T
  D K 70 M AN_PH F Z S G3_SIN C U M K 1966 G3_MUL C AN_KX F A D AN_FX T
  AN_KY F AN_KZ F
  AN_TN F K 4 ' S AN_GR F K 42598 G3_MUL C M AN_TN F V K 3277 A
  K 4 ' K 1 P AN_PATT F P AN_C1 F AN_C2 F AN_EITHER C AN_PBALL C
  AN_FI F AN_TAIL AN_OILY K -6 K 42 AN_LIN C A AN_FI T
  K 1 A AN_TL_L B
:AN_TL_E
  !
  AN_TAIL AN_OTHER AN_KNOB C K 150 L AN_RE_R *
  AN_FX F AN_KY F AN_KZ F AN_NL F S K 9830 AN_C2 F AN_PBALL C  # something round at its end
:AN_RE_R
  R

:AN_PNEW                            # (kind --)
  AN_PW F AN_REC T  AN_PW F K 96 A AN_PW T  AN_REC F T R
:AN_PBALL                           # (x y z r rgb --)
  K 0 AN_PNEW C  AN_REC F K 88 A T AN_REC F K 80 A T
:AN_PB_1
  AN_REC F K 24 A T AN_REC F K 16 A T AN_REC F K 8 A T R
:AN_PROD                            # (x y z x y z r rgb --)
  K 1 AN_PNEW C AN_PR_1 B
:AN_PCONE                           # the same: from the round end to the tip
  K 2 AN_PNEW C
:AN_PR_1
  AN_REC F K 88 A T AN_REC F K 80 A T
:AN_PR_2
  AN_REC F K 48 A T AN_REC F K 40 A T AN_REC F K 32 A T AN_PB_1 B
:AN_PTRI                            # (three places, rgb --)
  K 3 AN_PNEW C  AN_REC F K 88 A T
  AN_REC F K 72 A T AN_REC F K 64 A T AN_REC F K 56 A T AN_PR_2 B

:AN_DRAW
  K 0 G3_NV T  AN_SHADOW C
  AN_PW0 F
:AN_DW_L                            # ( part )
  D AN_PW F L N AN_DW_E *
  K 0 G3_NV T
  D AN_REC T
  D F K 3 < AN_DRAWS A F C
  K 96 A AN_DW_L B
:AN_DW_E
  ! R
:AN_PLACE1 AN_REC F K 8 A
:AN_P3                              # (a -- x y z)
  D F Z D K 8 A F Z K 16 A F R
:AN_RCOL AN_REC F K 80 A F AN_REC F K 88 A F AN_TINT C R
:AN_TINT                            # (rgb -- rgb)  at night animals are easier to see than the ground
  IS_NIGHT F N AN_TI_R *
  K 150 G3_DIM C
:AN_TI_R
  R
:AN_D_BALL  AN_PLACE1 C AN_RCOL C G3_BALL B
:AN_D_ROD   AN_PLACE1 C AN_REC F K 32 A AN_P3 C AN_RCOL C G3_ROD B
:AN_D_TRI   AN_PLACE1 C G3_POINT C AN_REC F K 32 A AN_P3 C G3_POINT C AN_REC F K 56 A AN_P3 C G3_POINT C AN_RCOL C Z ! G3_TRI B
:AN_D_CONE                          # four sides
  AN_REC F K 32 A AN_P3 C G3_POINT C !
  K 0
:AN_DC_P
  D K 4 L N AN_DC_1 *
  D K 8 < D G3_COS C AN_REC F K 80 A F G3_MUL C AN_REC F K 8 A F A
  Z AN_REC F K 16 A F Z G3_SIN C AN_REC F K 80 A F G3_MUL C AN_REC F K 24 A F A G3_POINT C !
  K 1 A AN_DC_P B
:AN_DC_1
  ! K 0
:AN_DC_T
  D K 4 L N AN_DC_E *
  K 0 U K 1 A K 2 ' K 1 A K 3 P K 1 A AN_REC F K 88 A F AN_TINT C G3_TRI C
  K 1 A AN_DC_T B
:AN_DC_E
  ! R
:AN_SHADOW                          # an oval on the grass
  K 0 K 700 K 0 G3_POINT C !
  K 0
:AN_SH_P
  D K 12 L N AN_SH_1 *
  D K 1024 M K 12 V
  D G3_COS C AN_GR F K 81920 G3_MUL C G3_MUL C  K 700  @ G3_SIN C AN_GAP F AN_NSEG F M K 1 > AN_GR F A G3_MUL C G3_POINT C !
  K 1 A AN_SH_P B
:AN_SH_1
  ! K 0
:AN_SH_T
  D K 12 L N AN_SH_E *
  K 0 U K 1 A K 2 ' K 1 A K 12 % K 1 A K 0x24502A IS_TINT C G3_TRI C
  K 1 A AN_SH_T B
:AN_SH_E
  ! R

.align 8
:AN_DRAWS  .quad AN_D_BALL AN_D_ROD AN_D_CONE AN_D_TRI
:AN_USUAL  .quad 92 31 36 61 36     # of 256 amino acids in an average protein
:AN_EYEAT  .quad 0 34079 55706
        .quad 36045 32768 43909  -36045 32768 43909
        .quad 0 52429 39322  42598 22938 44564  -42598 22938 44564
        .quad 23593 49152 36045  -23593 49152 36045  49152 13107 41288  -49152 13107 41288
:AN_SEGS   .zero 256
:AN_NUMS   .zero 40
:AN_ANIMALS .zero 3072
:AN_PI     .quad 0
:AN_GB     .quad 0
:AN_PW     .quad 0
:AN_PW0    .quad 0
:AN_REC    .quad 0
:AN_SUM    .quad 0
:AN_IC     .quad 0
:AN_RG     .quad 0
:AN_RN     .quad 0
:AN_WT     .quad 0
:AN_GC3    .quad 0
:AN_GR     .quad 0
:AN_GAP    .quad 0
:AN_NSEG   .quad 0
:AN_LEGN   .quad 0
:AN_LEGL   .quad 0
:AN_STRIDE .quad 0
:AN_PH     .quad 0
:AN_BODYY  .quad 0
:AN_PATT   .quad 0
:AN_C1     .quad 0
:AN_C1D    .quad 0
:AN_C2     .quad 0
:AN_CC     .quad 0
:AN_SG     .quad 0
:AN_AR     .quad 0
:AN_OY     .quad 0
:AN_OZ     .quad 0
:AN_THICK  .quad 0
:AN_FOOT   .quad 0
:AN_FI     .quad 0
:AN_SD     .quad 0
:AN_HX     .quad 0
:AN_HY     .quad 0
:AN_HZ     .quad 0
:AN_FX     .quad 0
:AN_FY     .quad 0
:AN_FZ     .quad 0
:AN_KX     .quad 0
:AN_KY     .quad 0
:AN_KZ     .quad 0
:AN_NX     .quad 0
:AN_NY     .quad 0
:AN_NZ     .quad 0
:AN_NL     .quad 0
:AN_HR     .quad 0
:AN_EN     .quad 0
:AN_EA     .quad 0
:AN_ER     .quad 0
:AN_STALK  .quad 0
:AN_IRIS   .quad 0
:AN_KD     .quad 0
:AN_TN     .quad 0
:AN_CLOCK  .quad 100
:AN_RAINBOW .dword 0xFF5A4A 0xFF9A38 0xFFD84A 0x6CD24C 0x2CC8A8 0x3C96FF 0x6A5CFF 0xD050E8 0xFF5A4A
:AN_KINDS  .byte   0 4 4 1 1 0 4 2 0 4 2 0 0 3 4 4 3 2 3 3 4 0 0 4 4 4
