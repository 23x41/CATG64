# school.inc -- the schools of the gene cities.  Every city has one, and in it
# six kinds of question about DNA: base pairs, the genetic code, where a gene
# begins, what a mutation does, which enzyme cuts, and who a protein is.  A
# right answer pays experience and ATP, and pays more the quicker it comes; a
# wrong one says why, and the question goes in a book and comes back later.
#
#   SC_START   (--)             a new game: an empty book
#   SC_HERE    (-- flag)        is there a school where you stand?
#   SC_SCHOOL  (--)             the school, until you walk out of it
#   SC_MAKE    (kind seed --)   build a question: the same pair always builds
#                               the same question, which is how the book works
#   SC_ANSWER  (i --)           answer the one on the screen with option i
#
# It needs ui.inc for the screen and the texts, rpg.inc for the hero who is paid,
# and skills.inc for what a scholar earns.  The genetic code below is the same
# table as examples/apps/games/bio.inc keeps, and a test holds the two together;
# it is written out again here because the game is built inside CATG64 itself,
# from the flat /src, where an include of another folder cannot be found.

.const SC_NQ     6                  # kinds of question
.const SC_ROUND  5                  # questions in a round
.const SC_MISSN  16                 # how many missed ones the book keeps
.const SC_TIME   1500               # ticks to answer: 15 seconds
.const SC_OPTW   96                 # room for one answer
.const SC_NAA    21                 # amino acids, with the stop
.const SC_NENZ   6                  # enzymes the school knows
.const SC_NWHO   10                 # proteins it asks about

:SC_START                           # (--)  a new game
  K 0 SC_MISSC T  K 0 SC_MISSW T  K 0 SC_ON T
  SC_MISS SC_MISSN K 4 < K 0 FILL R

:SC_HERE                            # (-- flag)  a city you are standing in has one
  IT_SHOPC F K 0 L N R   # (>= 0: the city of gene 0 is a city too)

# ---------------------------------------------------------------------
# the school itself
# ---------------------------------------------------------------------
:SC_SCHOOL                          # (--)
  K 1 SC_ON T  K 0 SC_OUT T  K 1 SC_FRESH T
  IT_SHOPC F K 0 MAX SC_CITY T
  SC_ROUNDSTART C
:SC_L
  SC_KEYS C
  SC_OUT F SC_E *
  UI_SIZED C N SC_L0 *
  UI_FIT C K 1 SC_FRESH T
:SC_L0
  SC_FRESH F N SC_L1 *
  K 0 SC_FRESH T SC_PAGE C
  FRAMES F K 1 A FRAMES T           # the school counts its redraws too
:SC_L1
  K 4 PL_TICKS C SC_TOCK C
  SC_L B
:SC_E
  K 0 SC_ON T  K 0 SC_FRESH T       # nothing of it is left waiting to be drawn
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:SC_ROUNDSTART                      # (--)  five questions, and nothing earned yet
  K 0 SC_GOT T  K 0 SC_ASKED T  K 0 SC_XP T  K 0 SC_ATP T
  SC_ROUND SC_LEFT T
  SC_NEXT B

:SC_NEXT                            # (--)  the next question, or the end of the round
  SC_LEFT F N SC_NX_END *
  K 0 SC_PH T  K -1 SC_PICK T  K 0 SC_LATE T
  SC_TIME SC_CLOCK T
  SC_BOOKTAKE C N SC_NX_NEW *       # a missed one comes back, one time in three
  SC_NX_UP B
:SC_NX_NEW
  SC_NQ PL_RND C  K 1000000 PL_RND C  SC_MAKE C
:SC_NX_UP
  SC_BUILT F K 1 A SC_BUILT T       # questions built, so a watcher knows one is ready
  K 1 SC_FRESH T R
:SC_NX_END
  K 2 SC_PH T  K 1 SC_FRESH T R

:SC_TOCK                            # (ticks --)  the clock, while a question is up
  SC_PH F SC_TO_N *
  SC_CLOCK F D SC_SEC T
  Z S K 0 MAX D SC_CLOCK T
  N SC_TO_OUT *
  SC_SEC F K 100 V SC_CLOCK F K 100 V E N SC_TO_DR *
  R
:SC_TO_DR
  K 1 SC_FRESH T R
:SC_TO_OUT
  K 1 SC_LATE T  K -1 SC_ANSWER C R # the clock ran out: no answer at all
:SC_TO_N
  ! R

# ---------------------------------------------------------------------
# answering
# ---------------------------------------------------------------------
:SC_ANSWER                          # (i --)  -1 when the clock ran out
  SC_PH F N SC_AN_1 *
  ! R                               # not while the answer is up
:SC_AN_1
  D SC_NOPT F ULT N SC_AN_LATE *
  D SC_PICK T
  SC_RIGHT F E SC_AN_RIGHT *
  SC_AN_WRONG B
:SC_AN_LATE
  !
  K -1 SC_PICK T
  SC_AN_WRONG B
:SC_AN_RIGHT
  RP_QUIZ F K 1 A RP_QUIZ T
  SC_GOT F K 1 A SC_GOT T
  RP_LEVEL F K 6 A  SC_CLOCK F SC_TIME A M  SC_TIME K 2 M V  K 1 MAX  D
  SK_XP C D SC_XP F A SC_XP T RP_GAIN C
  SK_ATP C D SC_ATP F A SC_ATP T RP_PAY C
  SC_AN_E B
:SC_AN_WRONG
  SC_BOOKADD C
:SC_AN_E
  RP_QUIZN F K 1 A RP_QUIZN T
  SC_ASKED F K 1 A SC_ASKED T
  SC_LEFT F K 1 S K 0 MAX SC_LEFT T
  K 1 SC_PH T  K 1 SC_FRESH T R

# ---------------------------------------------------------------------
# the book of the ones you missed
# ---------------------------------------------------------------------
:SC_BOOKADD                         # (--)  this question goes in the book
  SC_KIND F  SC_MISSW F K 4 < SC_MISS A T
  SC_SEED F  SC_MISSW F K 4 < SC_MISS A K 8 A T
  SC_MISSW F K 1 A SC_MISSN % SC_MISSW T
  SC_MISSC F K 1 A SC_MISSN MIN SC_MISSC T R

:SC_BOOKTAKE                        # (-- flag)  1 if an old question is the next one
  SC_MISSC F N SC_BT_NO *
  K 3 PL_RND C SC_BT_NO *           # one time in three
  SC_MISSC F PL_RND C K 4 <         # ( at )
  D SC_MISS A F  Z SC_MISS A K 8 A F  SC_MAKE C
  SC_BOOKDROP C
  K 1 R
:SC_BT_NO
  K 0 R

:SC_BOOKDROP                        # (--)  the question now on the screen leaves the book
  K 0
:SC_BD_L                            # ( i )
  D SC_MISSC F L N SC_BD_E *
  D K 4 < SC_MISS A D F SC_KIND F E N SC_BD_N *
  D K 8 A F SC_SEED F E N SC_BD_N *
  SC_BD_CUT C
:SC_BD_N
  ! K 1 A SC_BD_L B
:SC_BD_E
  ! R
:SC_BD_CUT                          # ( i addr -- i addr )  it is taken out, the rest close up
  !
  D
:SC_BC_L                            # ( i j )
  D K 1 A SC_MISSC F L N SC_BC_E *
  D K 1 A K 4 < SC_MISS A F  U K 4 < SC_MISS A T
  D K 1 A K 4 < SC_MISS A K 8 A F  U K 4 < SC_MISS A K 8 A T
  K 1 A SC_BC_L B
:SC_BC_E
  !
  SC_MISSC F K 1 S K 0 MAX SC_MISSC T
  SC_MISSC F SC_MISSW T
  SC_MISS                           # ( i addr )  so the caller's drop still works
  R

# ---------------------------------------------------------------------
# building a question
# ---------------------------------------------------------------------
:SC_MAKE                            # (kind seed --)
  D SC_SEED T  SC_ST T
  D SC_KIND T
  K 0 SC_UN T
  K 0 SC_QT2 STORE8
  D K 1 E SC_MK1 *
  D K 2 E SC_MK2 *
  D K 3 E SC_MK3 *
  D K 4 E SC_MK4 *
  D K 5 E SC_MK5 *
  SC_MK0 B

:SC_RND                             # (n -- 0..n-1)  the question's own dice
  SC_ST F K 1103515245 M K 12345 A K 0x3FFFFFFF P SC_ST T
  SC_ST F K 9 > Z % R

:SC_OPTAT                           # (i -- addr)
  SC_OPTW M SC_OPTB A R
:SC_NEWOPT                          # (i --)  begin writing answer i
  SC_OPTAT C UI_NEW C R
:SC_ADDBASE                         # (code --)  T C A G
  SC_BASE C UI_ADDC C R
:SC_ADDCODON                        # (codon --)  its three letters
  D K 16 V SC_ADDBASE C
  D K 4 V K 3 P SC_ADDBASE C
  K 3 P SC_ADDBASE C R
:SC_ADDAAIX                         # (ix --)  the three-letter name of amino acid ix
  K 3 M SC_NAMES3 A
  D FETCH8 UI_ADDC C K 1 A D FETCH8 UI_ADDC C K 1 A FETCH8 UI_ADDC C R
:SC_ADDAA                           # (letter --)
  SC_AAIX C D K 0 L SC_AA_NO *
  SC_ADDAAIX B
:SC_AA_NO
  ! &"???" UI_ADD C R
:SC_PUTB                            # (codon pos v -- codon2)  base pos of it becomes v
  Z D K 0 E SC_PB_0 *  D K 1 E SC_PB_1 *
  !  Z K 4 V K 4 M A R               # ( codon v )  the last base
:SC_PB_0                            # ( codon v )  the first
  ! K 16 M Z K 15 P A R
:SC_PB_1                            # ( codon v )  the middle one
  ! K 4 M Z D K 48 P Z K 3 P A A R

:SC_AA                              # (codon -- letter)  what it makes, * for a stop
  SC_TABLE A FETCH8 R
:SC_BASE                            # (code -- letter)  0..3 as T C A G
  SC_BASES A FETCH8 R
:SC_AAIX                            # (letter -- 0..20 | -1)  where it is in SC_LETTERS
  K 0
:SC_AX_L                            # ( letter i )
  D SC_LETTERS A FETCH8 D N SC_AX_NO *
  K 2 ' E SC_AX_GOT *
  K 1 A SC_AX_L B
:SC_AX_GOT
  Z ! R
:SC_AX_NO
  ! ! ! K -1 R

:SC_USEADD                          # (ix --)  that answer is taken
  SC_UN F K 3 < SC_USED A T
  SC_UN F K 1 A SC_UN T R
:SC_USEDQ                           # (ix -- flag)
  K 0
:SC_UQ_L                            # ( ix i )
  D SC_UN F L N SC_UQ_NO *
  D K 3 < SC_USED A F                             # ( ix i v )
  K 2 ' E SC_UQ_YES *                             # the same as the one we were given?
  K 1 A SC_UQ_L B
:SC_UQ_YES
  ! ! K 1 R
:SC_UQ_NO
  ! ! K 0 R
:SC_OTHER                           # (n -- ix)  one not taken yet, and now it is
  K 50 SC_TRY T
:SC_OT_L
  D SC_RND C
  D SC_USEDQ C N SC_OT_GOT *
  !
  SC_TRY F K 1 S D SC_TRY T N SC_OT_ANY *
  SC_OT_L B
:SC_OT_ANY
  D SC_RND C
:SC_OT_GOT
  Z !
  D SC_USEADD C R

# ---------------------------------------------------------------------
# the six kinds
# ---------------------------------------------------------------------
:SC_MK0                             # base pairs, against the clock
  !
  K 4 SC_RND C SC_B T
  SC_QT UI_NEW C &"Which base pairs with " UI_ADD C SC_B F SC_ADDBASE C
    &" on the other strand?" UI_ADD C
  K 4 SC_NOPT T
  K 0
:SC_M0_L                            # ( i )  the four bases are the four answers
  D K 4 L N SC_M0_E *
  D SC_NEWOPT C  D SC_ADDBASE C
  K 1 A SC_M0_L B
:SC_M0_E
  !
  SC_B F K 2 X SC_RIGHT T
  SC_WHY UI_NEW C &"A pairs with T by two bonds, C with G by three." UI_ADD C R

:SC_MK1                             # the genetic code
  !
  K 64 SC_RND C SC_C T
  SC_QT UI_NEW C &"Which amino acid does the codon " UI_ADD C SC_C F SC_ADDCODON C
    &" make?" UI_ADD C
  K 4 SC_NOPT T
  SC_C F SC_AA C SC_AAIX C D SC_IX T SC_USEADD C
  K 4 SC_RND C SC_RIGHT T
  K 0
:SC_M1_L                            # ( i )
  D K 4 L N SC_M1_E *
  D SC_NEWOPT C
  D SC_RIGHT F E SC_M1_R *
  SC_NAA SC_OTHER C SC_ADDAAIX C
  K 1 A SC_M1_L B
:SC_M1_R
  SC_IX F SC_ADDAAIX C
  K 1 A SC_M1_L B
:SC_M1_E
  !
  SC_WHY UI_NEW C SC_C F SC_ADDCODON C &" makes " UI_ADD C SC_IX F SC_ADDAAIX C
    &": 64 codons for 20 amino acids and a stop." UI_ADD C R

:SC_MK2                             # where a gene begins
  !
  K 0 SC_I T
:SC_M2_G                            # bases that hold no ATG of their own
  SC_I F K 24 L N SC_M2_GE *
  K 4 SC_RND C SC_T0 T
  SC_I F K 2 L SC_M2_PUT *
  SC_SEQ SC_I F A K 2 S FETCH8 K 'A' E
  SC_SEQ SC_I F A K 1 S FETCH8 K 'T' E P
  SC_T0 F K 3 E P N SC_M2_PUT *
  K 1 SC_T0 T
:SC_M2_PUT
  SC_T0 F SC_BASE C  SC_SEQ SC_I F A STORE8
  SC_I F K 1 A SC_I T SC_M2_G B
:SC_M2_GE
  K 0 SC_SEQ K 24 A STORE8
  K 19 SC_RND C K 2 A SC_P T        # and one planted ATG
  K 'A' SC_SEQ SC_P F A STORE8
  K 'T' SC_SEQ SC_P F K 1 A A STORE8
  K 'G' SC_SEQ SC_P F K 2 A A STORE8
  SC_QT UI_NEW C &"At which base does this gene begin?" UI_ADD C
  SC_QT2 UI_NEW C SC_SEQ UI_ADD C
  K 4 SC_NOPT T
  SC_P F SC_USEADD C
  K 4 SC_RND C SC_RIGHT T
  K 0
:SC_M2_L                            # ( i )
  D K 4 L N SC_M2_E *
  D SC_NEWOPT C
  &"base " UI_ADD C
  D SC_RIGHT F E SC_M2_R *
  K 22 SC_OTHER C K 1 A UI_ADDN C
  K 1 A SC_M2_L B
:SC_M2_R
  SC_P F K 1 A UI_ADDN C
  K 1 A SC_M2_L B
:SC_M2_E
  !
  SC_WHY UI_NEW C &"A gene begins at ATG, the start codon, which makes Met." UI_ADD C R

:SC_MK3                             # the mutation doctor
  !
  K 50 SC_TRY T
:SC_M3_C                            # a codon that is not itself a stop
  K 64 SC_RND C D SC_C T
  SC_AA C K '*' E N SC_M3_C1 *
  SC_TRY F K 1 S D SC_TRY T SC_M3_C *
:SC_M3_C1
  K 3 SC_RND C SC_P T               # which base changes
  K 50 SC_TRY T
:SC_M3_B                            # to one it was not
  K 4 SC_RND C SC_T0 T
  SC_C F SC_P F SC_T0 F SC_PUTB C D SC_C2 T
  SC_C F E N SC_M3_B1 *
  SC_TRY F K 1 S D SC_TRY T SC_M3_B *
:SC_M3_B1
  SC_QT UI_NEW C &"The codon " UI_ADD C SC_C F SC_ADDCODON C &" becomes " UI_ADD C
    SC_C2 F SC_ADDCODON C &".  What kind of change is that?" UI_ADD C
  K 3 SC_NOPT T
  K 0 SC_NEWOPT C &"nothing: the same amino acid" UI_ADD C
  K 1 SC_NEWOPT C &"one amino acid for another" UI_ADD C
  K 2 SC_NEWOPT C &"a stop, and the protein ends early" UI_ADD C
  SC_C F SC_AA C  SC_C2 F SC_AA C  E SC_M3_SIL *
  SC_C2 F SC_AA C K '*' E SC_M3_NON *
  K 1 SC_RIGHT T
  SC_WHY UI_NEW C SC_C F SC_ADDCODON C &" makes " UI_ADD C SC_C F SC_AA C SC_ADDAA C
    &" and " UI_ADD C SC_C2 F SC_ADDCODON C &" makes " UI_ADD C SC_C2 F SC_AA C SC_ADDAA C
    &": a missense change." UI_ADD C R
:SC_M3_SIL
  K 0 SC_RIGHT T
  SC_WHY UI_NEW C &"Both make " UI_ADD C SC_C F SC_AA C SC_ADDAA C
    &": the protein is the same, so the change is silent." UI_ADD C R
:SC_M3_NON
  K 2 SC_RIGHT T
  SC_WHY UI_NEW C SC_C2 F SC_ADDCODON C
    &" is a stop: the protein ends there, a nonsense change." UI_ADD C R

:SC_MK4                             # which enzyme cuts here
  !
  SC_NENZ SC_RND C D SC_W T SC_USEADD C
  SC_QT UI_NEW C &"Which enzyme cuts " UI_ADD C
    SC_W F K 3 < SC_ENZS A F UI_ADD C &" ?" UI_ADD C
  K 4 SC_NOPT T
  K 4 SC_RND C SC_RIGHT T
  K 0
:SC_M4_L                            # ( i )
  D K 4 L N SC_M4_E *
  D SC_NEWOPT C
  D SC_RIGHT F E SC_M4_R *
  SC_NENZ SC_OTHER C K 3 < SC_ENZN A F UI_ADD C
  K 1 A SC_M4_L B
:SC_M4_R
  SC_W F K 3 < SC_ENZN A F UI_ADD C
  K 1 A SC_M4_L B
:SC_M4_E
  !
  SC_WHY UI_NEW C SC_W F K 3 < SC_ENZN A F UI_ADD C &" cuts " UI_ADD C
    SC_W F K 3 < SC_ENZS A F UI_ADD C
    &": a palindrome, the same on both strands." UI_ADD C R

:SC_MK5                             # who am I
  !
  SC_NWHO SC_RND C D SC_W T SC_USEADD C
  SC_QT UI_NEW C &"Who am I?" UI_ADD C
  SC_QT2 UI_NEW C SC_W F K 3 < SC_WHOC A F UI_ADD C
  K 4 SC_NOPT T
  K 4 SC_RND C SC_RIGHT T
  K 0
:SC_M5_L                            # ( i )
  D K 4 L N SC_M5_E *
  D SC_NEWOPT C
  D SC_RIGHT F E SC_M5_R *
  SC_NWHO SC_OTHER C K 3 < SC_WHON A F UI_ADD C
  K 1 A SC_M5_L B
:SC_M5_R
  SC_W F K 3 < SC_WHON A F UI_ADD C
  K 1 A SC_M5_L B
:SC_M5_E
  !
  SC_WHY UI_NEW C &"It is " UI_ADD C SC_W F K 3 < SC_WHON A F UI_ADD C
    &": /dna has " UI_ADD C SC_W F K 3 < SC_WHOF A F UI_ADD C &".fa" UI_ADD C R

# ---------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------
:SC_KEYS
  UI_KEY C
  D K -1 E SC_K_E *
  D K 27 E U K 'Q' E O U K 'q' E O SC_K_OUT *
  D K 10 E U K 13 E O U K 32 E O SC_K_GO *
  D K '1' S K 4 ULT SC_K_NUM *
  ! SC_KEYS B
:SC_K_E
  ! R
:SC_K_OUT
  ! K 1 SC_OUT T R
:SC_K_GO
  !
  SC_PH F K 1 E SC_K_NEXT *
  SC_PH F K 2 E SC_K_MORE *
  SC_KEYS B
:SC_K_NEXT
  SC_NEXT C SC_KEYS B
:SC_K_MORE
  SC_ROUNDSTART C SC_KEYS B
:SC_K_NUM
  K '1' S SC_ANSWER C SC_KEYS B

# ---------------------------------------------------------------------
# the screen
# ---------------------------------------------------------------------
:SC_PUT                             # (text x y rgb --)
  K -1 SC_TS F GTEXTS R
:SC_LINE                            # (text rgb --)  a row, and the next is lower
  SC_PX F SC_PY F @ SC_PUT C
  SC_PY F SC_TS F K 16 M A SC_PY T R

:SC_PAGE
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX SC_TS T
  K 0 K 0 UI_W F UI_H F K 0x080412 FILLRECT
  SC_TS F K 80 M SC_PX T
  &"SCHOOL" SC_PX F SC_TS F K 14 M K 0xF0F6FF K -1 SC_TS F K 2 M GTEXTS
  SC_NOTE UI_NEW C &"the school of gene " UI_ADD C SC_CITY F K 1 A UI_ADDN C
    &"      round of " UI_ADD C SC_ROUND UI_ADDN C &" questions" UI_ADD C
  SC_NOTE SC_PX F SC_TS F K 40 M K 0x8A93B8 SC_PUT C
  SC_NOTE UI_NEW C &"question " UI_ADD C
  SC_ASKED F SC_PH F N SC_PG_Q1 *                   # while its answer is up it is still this one
  SC_PG_Q2 B
:SC_PG_Q1
  K 1 A
:SC_PG_Q2
  SC_ROUND MIN UI_ADDN C
  &" of " UI_ADD C SC_ROUND UI_ADDN C
    &"      right " UI_ADD C SC_GOT F UI_ADDN C
    &"      earned " UI_ADD C SC_XP F UI_ADDN C &" experience, " UI_ADD C
    SC_ATP F UI_ADDN C &" ATP" UI_ADD C
  SC_NOTE SC_PX F SC_TS F K 58 M K 0xFFE45E SC_PUT C
  SC_PX F SC_TS F K 106 M SC_PY T
  SC_PH F K 2 E SC_PG_END *
  SC_CLOCKBAR C
  SC_QT K 0xF0F6FF SC_LINE C
  SC_QT2 FETCH8 N SC_PG_1 *
  SC_QT2 K 0x40E8FF SC_LINE C
:SC_PG_1
  SC_PY F SC_TS F K 8 M A SC_PY T
  K 0
:SC_PG_L                            # ( i )  the answers
  D SC_NOPT F L N SC_PG_LE *
  D SC_OPTLINE C
  K 1 A SC_PG_L B
:SC_PG_LE
  !
  SC_PH F N SC_PG_HINT *
  SC_PY F SC_TS F K 8 M A SC_PY T
  SC_PICK F SC_RIGHT F E SC_PG_GOOD *
  SC_NOTE UI_NEW C
  SC_LATE F N SC_PG_W1 *
  &"The clock ran out.  " UI_ADD C SC_PG_W2 B
:SC_PG_W1
  &"No.  " UI_ADD C
:SC_PG_W2
  SC_WHY UI_ADD C
  SC_NOTE K 0xFF5A5A SC_LINE C
  SC_PG_HINT B
:SC_PG_GOOD
  SC_NOTE UI_NEW C &"Yes.  " UI_ADD C SC_WHY UI_ADD C
  SC_NOTE K 0x39FF8E SC_LINE C
:SC_PG_HINT
  SC_PH F N SC_PG_H1 *
  &"Enter  the next question        Esc  leave the school"
    SC_PX F UI_H F SC_TS F K 16 M S K 0x6A7398 SC_PUT C R
:SC_PG_H1
  &"a number answers        Esc  leave the school"
    SC_PX F UI_H F SC_TS F K 16 M S K 0x6A7398 SC_PUT C R

:SC_OPTLINE                         # (i --)  one answer, in the colour it has earned
  D SC_NOTE UI_NEW C K 1 A UI_ADDN C &"   " UI_ADD C
  D SC_OPTAT C UI_ADD C
  K 0xF0F6FF
  SC_PH F N SC_OL_P *
  U SC_RIGHT F E SC_OL_G *
  U SC_PICK F E SC_OL_B *
  ! K 0x6A7398
  SC_OL_P B
:SC_OL_G
  ! K 0x39FF8E SC_OL_P B
:SC_OL_B
  ! K 0xFF5A5A
:SC_OL_P                            # ( i rgb )
  Z !
  SC_NOTE Z SC_LINE C R

:SC_CLOCKBAR                        # (--)  how long is left to answer
  SC_PH F SC_CB_E *
  SC_PX F  SC_TS F K 86 M  SC_TS F K 240 M  SC_TS F K 4 M  K 0x241B3C FILLRECT
  SC_PX F  SC_TS F K 86 M
  SC_TS F K 240 M SC_CLOCK F M SC_TIME V K 1 MAX
  SC_TS F K 4 M  K 0xFF2BD6 FILLRECT
  R
:SC_CB_E
  R

:SC_PG_END                          # the round is over
  SC_NOTE UI_NEW C &"You answered " UI_ADD C SC_GOT F UI_ADDN C &" of " UI_ADD C
    SC_ASKED F UI_ADDN C &" right." UI_ADD C
  SC_NOTE K 0xF0F6FF SC_LINE C
  SC_PY F SC_TS F K 8 M A SC_PY T
  SC_NOTE UI_NEW C &"The school paid you " UI_ADD C SC_XP F UI_ADDN C
    &" experience and " UI_ADD C SC_ATP F UI_ADDN C &" ATP." UI_ADD C
  SC_NOTE K 0xFFE45E SC_LINE C
  SC_MISSC F N SC_PG_E1 *
  SC_NOTE UI_NEW C &"The book holds " UI_ADD C SC_MISSC F UI_ADDN C
    &" you missed, and they come back." UI_ADD C
  SC_NOTE K 0x8A93B8 SC_LINE C
:SC_PG_E1
  &"Enter  another round        Esc  leave the school"
    SC_PX F UI_H F SC_TS F K 16 M S K 0x6A7398 SC_PUT C R

# ---------------------------------------------------------------------
# what the school knows
# ---------------------------------------------------------------------
# the standard genetic code: bases are T=0 C=1 A=2 G=3, so a codon is 16a+4b+c
:SC_TABLE   .string "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
:SC_LETTERS .string "ARNDCQEGHILKMFPSTWYV*"
:SC_NAMES3  .string "AlaArgAsnAspCysGlnGluGlyHisIleLeuLysMetPheProSerThrTrpTyrValend"
:SC_BASES   .string "TCAG"

:SC_ENZN   .quad SC_EN0 SC_EN1 SC_EN2 SC_EN3 SC_EN4 SC_EN5
:SC_EN0 .string "EcoRI"     :SC_EN1 .string "BamHI"    :SC_EN2 .string "HindIII"
:SC_EN3 .string "PstI"      :SC_EN4 .string "NotI"     :SC_EN5 .string "SmaI"
:SC_ENZS   .quad SC_ES0 SC_ES1 SC_ES2 SC_ES3 SC_ES4 SC_ES5
:SC_ES0 .string "GAATTC"    :SC_ES1 .string "GGATCC"   :SC_ES2 .string "AAGCTT"
:SC_ES3 .string "CTGCAG"    :SC_ES4 .string "GCGGCCGC" :SC_ES5 .string "CCCGGG"

:SC_WHON   .quad SC_WN0 SC_WN1 SC_WN2 SC_WN3 SC_WN4 SC_WN5 SC_WN6 SC_WN7 SC_WN8 SC_WN9
:SC_WN0 .string "beta globin"      :SC_WN1 .string "insulin"
:SC_WN2 .string "GFP"            :SC_WN3 .string "luciferase"
:SC_WN4 .string "spider silk"      :SC_WN5 .string "conotoxin"
:SC_WN6 .string "antifreeze protein"         :SC_WN7 .string "Dsup"
:SC_WN8 .string "beta-galactosidase"         :SC_WN9 .string "lysozyme"
:SC_WHOC   .quad SC_WC0 SC_WC1 SC_WC2 SC_WC3 SC_WC4 SC_WC5 SC_WC6 SC_WC7 SC_WC8 SC_WC9
:SC_WC0 .string "I carry oxygen in your blood: one wrong letter is sickle cell."
:SC_WC1 .string "I tell your cells to take the sugar out of the blood."
:SC_WC2 .string "A jellyfish lent me, and I glow green wherever biology tags a cell."
:SC_WC3 .string "I make the cold light in a beetle tail on a summer night."
:SC_WC4 .string "I am spun into a thread stronger than steel for its weight."
:SC_WC5 .string "A snail no bigger than a thumb hunts fish with me."
:SC_WC6 .string "I keep the blood of a fish from freezing in a polar sea."
:SC_WC7 .string "I wrap the DNA of a water bear, and shield it from harm."
:SC_WC8 .string "I split lactose, and I turn a colony of bacteria blue."
:SC_WC9 .string "I break the walls of bacteria, in tears and in egg white."
:SC_WHOF   .quad SC_WF0 SC_WF1 SC_WF2 SC_WF3 SC_WF4 SC_WF5 SC_WF6 SC_WF7 SC_WF8 SC_WF9
:SC_WF0 .string "human-beta-globin"   :SC_WF1 .string "human-insulin"
:SC_WF2 .string "jellyfish-gfp"       :SC_WF3 .string "firefly-luciferase"
:SC_WF4 .string "spider-silk"         :SC_WF5 .string "cone-snail-conotoxin"
:SC_WF6 .string "fish-antifreeze"     :SC_WF7 .string "tardigrade-dsup"
:SC_WF8 .string "ecoli-lacz"          :SC_WF9 .string "human-lysozyme"

# ---------------------------------------------------------------------
# what it remembers
# ---------------------------------------------------------------------
:SC_ON     .quad 0                  # the school is open
:SC_OUT    .quad 0
:SC_FRESH  .quad 0
:SC_CITY   .quad 0
:SC_PH     .quad 0                  # 0 asking, 1 the answer is up, 2 the round is over
:SC_KIND   .quad 0
:SC_SEED   .quad 0
:SC_ST     .quad 0                  # the question's own dice
:SC_NOPT   .quad 0
:SC_RIGHT  .quad 0
:SC_PICK   .quad -1
:SC_LATE   .quad 0
:SC_CLOCK  .quad 0
:SC_SEC    .quad 0
:SC_LEFT   .quad 0
:SC_GOT    .quad 0
:SC_ASKED  .quad 0
:SC_XP     .quad 0
:SC_ATP    .quad 0
:SC_UN     .quad 0
:SC_TRY    .quad 0
:SC_I      .quad 0
:SC_B      .quad 0
:SC_C      .quad 0
:SC_C2     .quad 0
:SC_IX     .quad 0
:SC_P      .quad 0
:SC_W      .quad 0
:SC_T0     .quad 0
:SC_TS     .quad 1
:SC_PX     .quad 0
:SC_PY     .quad 0
:SC_BUILT  .quad 0                  # how many questions have been built
:SC_MISSC  .quad 0                  # how many questions are in the book
:SC_MISSW  .quad 0                  # where the next one goes
:SC_USED   .zero 64
:SC_SEQ    .zero 32
:SC_QT     .zero 192
:SC_QT2    .zero 192
:SC_WHY    .zero 256
:SC_NOTE   .zero 256
:SC_OPTB   .zero 384
:SC_MISS   .zero 256                # SC_MISSN pairs: the kind and the seed
