# quest.inc -- the people of the gene cities, the jobs they hand out, the story of
# the virus, thirty achievements and the handful of tips a new player gets.
#
# A city has somebody in it.  Press T beside one and they talk: three jobs a day,
# the same three for everybody playing on that day, because the day itself is the
# seed.  A job is one of four kinds -- bring a thing, find a city, beat so many
# creatures, carry a parcel -- and when it is done the pay goes straight in.
#
#   QU_START   (--)            a new hero
#   QU_HERE    (-- flag)       is there anybody here to talk to?
#   QU_TALK    (--)            the person, until you walk away
#   QU_TICK    (--)            once an island tick: the day, the story, the tally
#   QU_WIN     (--)            a fight won
#   QU_CITY    (gene --)       you have walked into that gene's city
#   QU_PAGE    (--)            the Quests tab
#   QU_ROWS    (-- n)  QU_DOROW (--)
#   QU_TIPNOW  (-- text | 0)   the line the island shows a new player
#
# It needs rpg.inc for the purse, items.inc for the cities and the bag, fight.inc
# for the tally of wins, and ui.inc for the screen.

.const QU_NJOB   3                  # jobs on offer at once
.const QU_JSZ    64                 # bytes a job
.const QU_NACH   30                 # achievements
.const QU_NTIP   5
.const QU_NST    6                  # the stages of the story, 0 to 5
.const QU_DAYS   86400              # seconds in a day

.const QJ_KIND   0                  # 0 bring, 1 find, 2 beat, 3 deliver
.const QJ_WHAT   8                  # the thing, or the city
.const QJ_NEED   16
.const QJ_GOT    24
.const QJ_PAY    32
.const QJ_XP     40
.const QJ_ON     48                 # 0 nothing, 1 offered, 2 taken, 3 done

:QU_START                           # (--)
  K 0 QU_ON T  K 0 QU_ST T  K 0 QU_SB T  K 0 QU_SEEN T
  K 0 QU_DONE T  K 0 QU_TALKED T  K 0 QU_ACHN T  K 0 QU_ACHB T
  K 0 QU_TIPS T  K 0 QU_TIPI T  K 0 QU_TIPT T  K 0 QU_WB T
  K -1 QU_DAY T
  QU_JOBS QU_NJOB QU_JSZ M K 0 FILL
  R

:QU_HOWMANY                         # (-- how many achievements there are)
  QU_NACH R                         # (a word, so that a file included earlier can ask:
                                    #  the OS's own assembler wants a .const defined first)
:QU_JAT                             # (i -- addr)
  K 6 < QU_JOBS A R

:QU_HERE                            # (-- flag)  a city has somebody in it
  IT_SHOPC F K 0 L N R   # (>= 0: the city of gene 0 is a city too)

# ---------------------------------------------------------------------
# the day, and the three jobs it brings
# ---------------------------------------------------------------------
:QU_DAYNOW                          # (-- which day it is)
  EPOCH QU_DAYS V R

:QU_RND                             # (n -- 0..n-1)  the jobs' own dice
  QU_SEED F K 6364136223846793005 M K 1442695040888963407 A D QU_SEED T K 33 > Z % R

:QU_NEWDAY                          # (--)  the day has turned over
  QU_DAYNOW C D QU_DAY F E QU_ND_E *
  QU_DAY T
  K 0
:QU_ND_L                            # ( i )
  D QU_NJOB L N QU_ND_E2 *
  D QU_JAT C QJ_ON A F K 2 E QU_ND_N *   # a job you took is yours until it is done
  D QU_MAKE C
:QU_ND_N
  K 1 A QU_ND_L B
:QU_ND_E2
  ! R
:QU_ND_E
  ! R

:QU_MAKE                            # (i --)  job i, out of the day and its number
  D QU_IX T
  QU_DAY F K 4 M A K 1 A QU_SEED T
  QU_IX F QU_JAT C QU_JP T
  K 4 QU_RND C D QU_JP F QJ_KIND A T   # ( kind )
  D N QU_MK_B *
  D K 1 E QU_MK_F *
  D K 2 E QU_MK_T *
  QU_MK_D B
:QU_MK_B                            # bring so many of a thing
  ! IT_N QU_RND C QU_JP F QJ_WHAT A T
  K 2 QU_RND C K 1 A D QU_JP F QJ_NEED A T
  D K 60 M QU_PAID C QU_JP F QJ_PAY A T
  K 10 M QU_JP F QJ_XP A T
  QU_MK_E B
:QU_MK_F                            # find a city
  ! QU_ACITY C QU_JP F QJ_WHAT A T
  K 1 QU_JP F QJ_NEED A T
  K 80 QU_PAID C QU_JP F QJ_PAY A T
  K 12 QU_JP F QJ_XP A T
  QU_MK_E B
:QU_MK_T                            # beat so many creatures
  ! K 3 QU_RND C K 2 A D QU_JP F QJ_NEED A T
  K 0 QU_JP F QJ_WHAT A T
  D K 40 M QU_PAID C QU_JP F QJ_PAY A T
  K 12 M QU_JP F QJ_XP A T
  QU_MK_E B
:QU_MK_D                            # carry a parcel to a city
  ! QU_ACITY C QU_JP F QJ_WHAT A T
  K 1 QU_JP F QJ_NEED A T
  K 100 QU_PAID C QU_JP F QJ_PAY A T
  K 15 QU_JP F QJ_XP A T
:QU_MK_E
  K 0 QU_JP F QJ_GOT A T
  K 1 QU_JP F QJ_ON A T R

:QU_PAID                            # (base -- what it is worth at your level)
  RP_LEVEL F K 4 V K 1 A M R

:QU_ACITY                           # (-- a gene with a city, or 1)
  IT_NCITY F D N QU_AC_1 *
  QU_RND C K 3 < IT_CITY A K 8 A F K 1 A R
:QU_AC_1
  ! K 1 R

# ---------------------------------------------------------------------
# taking one, and doing it
# ---------------------------------------------------------------------
:QU_TAKE                            # (i -- ok)
  QU_JAT C QJ_ON A D F K 1 E N QU_TK_NO *
  K 2 Z T
  K 4 QU_TIP C                      # where the jobs you have taken are kept
  K 1 R
:QU_TK_NO
  ! K 0 R

:QU_WINS                            # (--)  fights won since the last look count for the jobs
  RP_WON F QU_WB F S K 0 MAX QU_N2 T
  RP_WON F QU_WB T
:QU_WS_L
  QU_N2 F N QU_WS_E *
  QU_N2 F K 1 S QU_N2 T
  QU_WIN C
  QU_WS_L B
:QU_WS_E
  R

:QU_WIN                             # (--)  one more fight won
  K 0
:QU_W_L
  D QU_NJOB L N QU_W_E *
  D QU_JAT C QU_JP T
  QU_JP F QJ_ON A F K 2 E N QU_W_N *
  QU_JP F QJ_KIND A F K 2 E N QU_W_N *
  QU_JP F QJ_GOT A D F K 1 A Z T
:QU_W_N
  K 1 A QU_W_L B
:QU_W_E
  ! QU_CHECK B

:QU_CITY                            # (gene --)  you are standing in that gene's city
  D K 1 S K 16 ULT N QU_CY_1 *
  D K 1 S K 1 Z < QU_SEEN F O QU_SEEN T
:QU_CY_1
  K 0 Z                             # ( i gene )
:QU_CY_L
  Z D QU_NJOB L N QU_CY_E *
  D QU_JAT C QU_JP T
  Z                                 # ( i gene )
  QU_JP F QJ_ON A F K 2 E N QU_CY_N *
  QU_JP F QJ_KIND A F D K 1 E Z K 3 E O N QU_CY_N *
  D QU_JP F QJ_WHAT A F E N QU_CY_N *
  QU_JP F QJ_NEED A F QU_JP F QJ_GOT A T
:QU_CY_N
  Z K 1 A Z
  QU_CY_L B
:QU_CY_E
  ! ! QU_CHECK B

:QU_HAVE                            # (--)  what the bag holds counts for a bring job
  K 0
:QU_H_L
  D QU_NJOB L N QU_H_E *
  D QU_JAT C QU_JP T
  QU_JP F QJ_ON A F K 2 E N QU_H_N *
  QU_JP F QJ_KIND A F N N QU_H_N *
  QU_JP F QJ_WHAT A F IT_HAS C QU_JP F QJ_GOT A T
:QU_H_N
  K 1 A QU_H_L B
:QU_H_E
  ! R

:QU_CHECK                           # (--)  pay for everything that is finished
  K 0
:QU_C_L
  D QU_NJOB L N QU_C_E *
  D QU_JAT C QU_JP T
  QU_JP F QJ_ON A F K 2 E N QU_C_N *
  QU_JP F QJ_GOT A F QU_JP F QJ_NEED A F L QU_C_N *
  K 3 QU_JP F QJ_ON A T
  QU_JP F QJ_PAY A F RP_PAY C
  QU_JP F QJ_XP A F RP_GAIN C
  QU_DONE F K 1 A QU_DONE T
  QU_SAID UI_NEW C &"job done: " UI_ADD C QU_JP F QJ_PAY A F UI_ADDN C
    &" ATP and " UI_ADD C QU_JP F QJ_XP A F UI_ADDN C &" experience" UI_ADD C
  QU_SAID RP_TELL C
:QU_C_N
  K 1 A QU_C_L B
:QU_C_E
  ! R

# ---------------------------------------------------------------------
# the story of the virus
# ---------------------------------------------------------------------
:QU_SEENN                           # (-- how many cities you have stood in)
  K 0 QU_N T  K 0
:QU_SN_L
  D K 16 L N QU_SN_E *
  D K 1 Z < QU_SEEN F P N QU_SN_N *
  QU_N F K 1 A QU_N T
:QU_SN_N
  K 1 A QU_SN_L B
:QU_SN_E
  ! QU_N F R

:QU_STORY                           # (--)  does this stage of it end here?
  QU_ST F N QU_SY_R *               # nothing begins until you have talked to somebody
  QU_ST F K 1 E QU_SY_1 *
  QU_ST F K 2 E QU_SY_2 *
  QU_ST F K 3 E QU_SY_3 *
  QU_ST F K 4 E QU_SY_4 *
  R                                 # stage five is the end of it
:QU_SY_1
  RP_WON F QU_SB F S K 3 L QU_SY_R *     # the virus is in the creatures: beat three
  QU_ONWARD B
:QU_SY_2
  K 3 IT_HAS C K 2 L QU_SY_R *           # two chaperones, to fold the cure
  QU_ONWARD B
:QU_SY_3
  QU_SEENN C K 3 L QU_SY_R *             # read the gene of three cities
  QU_ONWARD B
:QU_SY_4
  RP_QUIZ F QU_SB F S K 5 L QU_SY_R *    # and know five answers in a school
  QU_ONWARD B
:QU_SY_R
  R

:QU_ONWARD                          # (--)  the next stage of the story
  QU_ST F K 1 A QU_ST T
  QU_ST F K 1 E QU_ON_1 *
  RP_WON F QU_SB T
  QU_ST F K 4 E QU_ON_4 *
  QU_ON_P B
:QU_ON_1
  RP_WON F QU_SB T  QU_ON_P B
:QU_ON_4
  RP_QUIZ F QU_SB T
:QU_ON_P
  QU_ST F K 200 M K 100 A RP_PAY C
  QU_ST F K 20 M RP_GAIN C
  QU_SAID UI_NEW C &"the cure: " UI_ADD C
    QU_ST F K 3 < QU_STEP A F UI_ADD C
  QU_SAID RP_TELL C
  QU_ST F QU_NST K 1 S E N QU_ON_E *
  K 29 QU_EARN C                    # the virus is beaten
:QU_ON_E
  R

# ---------------------------------------------------------------------
# the tally: thirty of them, each over a number the game already keeps
# ---------------------------------------------------------------------
:QU_COUNT                           # (kind -- how far along you are)
  D N QU_CT_0 *
  D K 1 E QU_CT_1 *
  D K 2 E QU_CT_2 *
  D K 3 E QU_CT_3 *
  D K 4 E QU_CT_4 *
  D K 5 E QU_CT_5 *
  D K 6 E QU_CT_6 *
  D K 7 E QU_CT_7 *
  D K 8 E QU_CT_8 *
  D K 9 E QU_CT_9 *
  ! QU_ST F R                       # 10: how far the story has come
:QU_CT_0
  ! RP_STEPS F R
:QU_CT_1
  ! RP_WON F R
:QU_CT_2
  ! RP_LEVEL F R
:QU_CT_3
  ! RP_ATP F R
:QU_CT_4
  ! RP_QUIZ F R
:QU_CT_5
  ! QU_SEENN C R
:QU_CT_6
  ! CE_DIV F R
:QU_CT_7
  ! CA_PLAYED F R
:QU_CT_8
  ! QU_DONE F R
:QU_CT_9
  ! SK_LEARNED C R

:QU_ACAT                            # (i -- addr of its row)
  K 5 < QU_ACHT A R
:QU_HAD                             # (i -- 1 if it is yours)
  K 1 Z < QU_ACHB F P N N R
:QU_EARN                            # (i --)  if it is not yours yet, it is now
  D QU_HAD C QU_EA_NO *
  D K 1 Z < QU_ACHB F O QU_ACHB T
  QU_ACHN F K 1 A QU_ACHN T
  D QU_ACAT C K 24 A F RP_PAY C
  QU_SAID UI_NEW C &"achievement: " UI_ADD C
    D QU_ACAT C F UI_ADD C
    &"  (+" UI_ADD C D QU_ACAT C K 24 A F UI_ADDN C &" ATP)" UI_ADD C
  QU_SAID RP_TELL C
:QU_EA_NO
  ! R
:QU_ACHS                            # (--)  look over the whole tally
  K 0
:QU_AS_L
  D QU_NACH L N QU_AS_E *
  D QU_HAD C QU_AS_N *
  D QU_ACAT C K 8 A F QU_COUNT C
  U QU_ACAT C K 16 A F L QU_AS_N *
  D QU_EARN C
:QU_AS_N
  K 1 A QU_AS_L B
:QU_AS_E
  ! R

# ---------------------------------------------------------------------
# the tips a new player gets, once each
# ---------------------------------------------------------------------
:QU_TIP                             # (i --)  show it, if it has not been shown
  D K 1 Z < QU_TIPS F P QU_TP_NO *
  D K 1 Z < QU_TIPS F O QU_TIPS T
  QU_TIPI T  K 600 QU_TIPT T R
:QU_TP_NO
  ! R
:QU_TIPNOW                          # (-- text, or 0 while there is nothing to say)
  QU_TIPT F N QU_TN_NO *
  QU_TIPI F K 3 < QU_TIPT2 A F R
:QU_TN_NO
  K 0 R

# ---------------------------------------------------------------------
# once a tick
# ---------------------------------------------------------------------
:QU_TICK                            # (--)
  QU_NEWDAY C
  QU_WINS C
  QU_HAVE C
  QU_CHECK C
  QU_STORY C
  QU_ACHS C
  RP_STEPS F K 20 G N QU_TK_1 *
  K 0 QU_TIP C                      # the first walk
:QU_TK_1
  IT_SHOPC F K 0 L QU_TK_2 *
  K 1 QU_TIP C                      # the first city
  IT_SHOPC F K 1 A QU_CITY C
:QU_TK_2
  RP_LEVEL F K 1 G N QU_TK_3 *
  K 3 QU_TIP C                      # the first level
:QU_TK_3
  QU_TIPT F N QU_TK_4 *
  QU_TIPT F K 1 S QU_TIPT T
:QU_TK_4
  R

# ---------------------------------------------------------------------
# the person in the city
# ---------------------------------------------------------------------
:QU_WHO                             # (-- which person this city has)
  IT_SHOPC F K 0 MAX K 8 % R

:QU_TALK                            # (--)
  K 1 QU_ON T  K 0 QU_OUT T  K 1 QU_FRESH T
  QU_TALKED F K 1 A QU_TALKED T
  QU_ST F N QU_TL_1 *
  QU_TL_0 B
:QU_TL_1
  QU_ONWARD C                       # the first person you meet tells you of the virus
:QU_TL_0
  K 2 QU_TIP C
:QU_TL_L
  QU_KEYS C
  QU_OUT F QU_TL_E *
  UI_SIZED C N QU_TL_0A *
  UI_FIT C K 1 QU_FRESH T
:QU_TL_0A
  QU_FRESH F N QU_TL_1A *
  K 0 QU_FRESH T QU_TPAGE C
  FRAMES F K 1 A FRAMES T
:QU_TL_1A
  K 4 PL_TICKS C !
  QU_TL_L B
:QU_TL_E
  K 0 QU_ON T  K 0 QU_FRESH T
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:QU_KEYS
  QU_DID F QU_KEYN F A QU_KEYN T
  K 0 QU_DID T
  UI_KEY C
  D K -1 E QU_K_E *
  K 1 QU_DID T
  D K 27 E QU_K_OUT *
  D K 'Q' E U K 'q' E O QU_K_OUT *
  D K '1' S K 3 ULT QU_K_NUM *
  ! QU_KEYS B
:QU_K_E
  ! R
:QU_K_OUT
  ! K 1 QU_OUT T R
:QU_K_NUM
  K '1' S QU_TAKE C !
  K 1 QU_FRESH T QU_KEYS B

# ---------------------------------------------------------------------
# the screens
# ---------------------------------------------------------------------
:QU_PUT                             # (text x y rgb --)
  K -1 QU_TS F GTEXTS R
:QU_LINE                            # (text rgb --)
  QU_PX F QU_PY F @ QU_PUT C
  QU_PY F QU_TS F K 16 M A QU_PY T R
:QU_GAP
  QU_PY F QU_TS F K 8 M A QU_PY T R

:QU_JOBLINE                         # (i -- text)  what a job is, in words
  D QU_JAT C QU_JP T
  QU_SAID UI_NEW C K 1 A UI_ADDN C &"  " UI_ADD C
  QU_JP F QJ_KIND A F N QU_JL_B *
  QU_JP F QJ_KIND A F K 1 E QU_JL_F *
  QU_JP F QJ_KIND A F K 2 E QU_JL_T *
  &"carry a parcel to the city of gene " UI_ADD C QU_JP F QJ_WHAT A F UI_ADDN C
  QU_JL_E B
:QU_JL_B
  &"bring " UI_ADD C QU_JP F QJ_NEED A F UI_ADDN C &" x " UI_ADD C
  QU_JP F QJ_WHAT A F IT_NAME C UI_ADD C
  QU_JL_E B
:QU_JL_F
  &"find the city of gene " UI_ADD C QU_JP F QJ_WHAT A F UI_ADDN C
  QU_JL_E B
:QU_JL_T
  &"beat " UI_ADD C QU_JP F QJ_NEED A F UI_ADDN C &" creatures" UI_ADD C
:QU_JL_E
  &"   " UI_ADD C QU_JP F QJ_PAY A F UI_ADDN C &" ATP" UI_ADD C
  QU_JP F QJ_ON A F K 2 E N QU_JL_E2 *
  &"   (" UI_ADD C QU_JP F QJ_GOT A F UI_ADDN C &" of " UI_ADD C
  QU_JP F QJ_NEED A F UI_ADDN C &")" UI_ADD C
  QU_SAID R
:QU_JL_E2
  QU_JP F QJ_ON A F K 3 E N QU_JL_E3 *
  &"   done" UI_ADD C
:QU_JL_E3
  QU_SAID R

:QU_TPAGE                           # the person's own screen
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX QU_TS T
  K 0 K 0 UI_W F UI_H F K 0x060A16 FILLRECT
  QU_TS F K 80 M QU_PX T
  QU_WHO C K 3 < QU_WHON A F QU_PX F QU_TS F K 14 M K 0xF0F6FF K -1 QU_TS F K 2 M GTEXTS
  QU_TS F K 48 M QU_PY T
  QU_WHO C K 3 < QU_WHOS A F K 0xFFE45E QU_LINE C
  QU_GAP C
  QU_SAID UI_NEW C &"the cure, so far: " UI_ADD C QU_ST F K 3 < QU_STN A F UI_ADD C
  QU_SAID K 0x39FF8E QU_LINE C
  QU_GAP C
  &"today's work, and 1 2 3 take one on:" K 0x8A93B8 QU_LINE C
  K 0
:QU_TP_L
  D QU_NJOB L N QU_TP_E *
  D QU_JOBLINE C U QU_JAT C QJ_ON A F K 3 < QU_JINK A F QU_LINE C
  K 1 A QU_TP_L B
:QU_TP_E
  !
  &"Esc  back to the island" QU_PX F UI_H F QU_TS F K 16 M S K 0x6A7398 QU_PUT C R

:QU_ROWS                            # (-- rows the Quests tab has)
  QU_NJOB QU_NACH A R
:QU_DOROW                           # (--)  Enter on a row of the tab
  RP_ROW F QU_NJOB L N QU_DR_E *
  RP_ROW F QU_TAKE C N QU_DR_NO *
  &"you take the job on" RP_TELL C R
:QU_DR_NO
  &"that one is not on offer: a person in a city hands them out" RP_TELL C R
:QU_DR_E
  R

:QU_PAGE                            # the Quests tab
  &"Quests" RP_HEAD C
  RP_NOTE2 UI_NEW C &"the cure: " UI_ADD C QU_ST F K 3 < QU_STN A F UI_ADD C
  RP_NOTE2 K 0x39FF8E RP_OUTL C
  RP_NOTE2 UI_NEW C &"what to do now: " UI_ADD C QU_ST F K 3 < QU_STDO A F UI_ADD C
  RP_NOTE2 K 0xFFE45E RP_OUTL C
  RP_GAP C
  RP_NOTE2 UI_NEW C &"jobs -- " UI_ADD C QU_DONE F UI_ADDN C &" done, and " UI_ADD C
    QU_ACHN F UI_ADDN C &" of " UI_ADD C QU_NACH UI_ADDN C &" achievements" UI_ADD C
  RP_NOTE2 K 0x8A93B8 RP_OUTL C
  K 0
:QU_PG_L
  D QU_NJOB L N QU_PG_E *
  RP_ROWHERE C
  D QU_JOBLINE C RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  K 1 A QU_PG_L B
:QU_PG_E
  !
  RP_GAP C
  K 0
:QU_PA_L
  D QU_NACH L N QU_PA_E *
  RP_ROWHERE C
  RP_NOTE2 UI_NEW C
  D QU_HAD C N QU_PA_1 *
  &"[x] " UI_ADD C QU_PA_2 B
:QU_PA_1
  &"[ ] " UI_ADD C
:QU_PA_2
  D QU_ACAT C F UI_ADD C
  &"   " UI_ADD C
  D QU_ACAT C K 8 A F QU_COUNT C UI_ADDN C &" of " UI_ADD C
  D QU_ACAT C K 16 A F UI_ADDN C
  RP_NOTE2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T
  K 1 A QU_PA_L B
:QU_PA_E
  ! R

# ---------------------------------------------------------------------
:QU_WHON .quad QU_WN0 QU_WN1 QU_WN2 QU_WN3 QU_WN4 QU_WN5 QU_WN6 QU_WN7
:QU_WN0 .string "The ribosome keeper"   :QU_WN1 .string "The courier"
:QU_WN2 .string "The warden of the loop" :QU_WN3 .string "The old polymerase"
:QU_WN4 .string "The quiet chaperone"   :QU_WN5 .string "The reader of frames"
:QU_WN6 .string "The keeper of the vault" :QU_WN7 .string "The one who counts bases"
:QU_WHOS .quad QU_WS0 QU_WS1 QU_WS2 QU_WS3 QU_WS4 QU_WS5 QU_WS6 QU_WS7
:QU_WS0 .string "Every protein here was read by somebody.  Mine, by me."
:QU_WS1 .string "Things must go from one city to the next, and legs are what I lack."
:QU_WS2 .string "The loops are the soft part of a protein, and of a day."
:QU_WS3 .string "I have copied this gene more times than you have taken steps."
:QU_WS4 .string "Folding is patient work.  So, usually, am I."
:QU_WS5 .string "Shift the frame by one and the whole message is somebody else's."
:QU_WS6 .string "What is kept is kept.  What is spent was never really yours."
:QU_WS7 .string "Fifty-nine percent G and C in this one.  I counted twice."
:QU_STN  .quad QU_SN0 QU_SN1 QU_SN2 QU_SN3 QU_SN4 QU_SN5
:QU_SN0 .string "nobody has told you about it yet"
:QU_SN1 .string "a virus is loose on the island"
:QU_SN2 .string "you have a sample of it from a creature"
:QU_SN3 .string "two chaperones, to fold the cure"
:QU_SN4 .string "three cities have given you their genes"
:QU_SN5 .string "the cure is made, and the island is well again"
:QU_STDO .quad QU_SD0 QU_SD1 QU_SD2 QU_SD3 QU_SD4 QU_SD5
:QU_SD0 .string "find a city and press T to talk to whoever is in it"
:QU_SD1 .string "beat three creatures: the virus is in them"
:QU_SD2 .string "carry two chaperones in your bag"
:QU_SD3 .string "stand in the cities of three different genes"
:QU_SD4 .string "answer five questions right in a school"
:QU_SD5 .string "nothing: it is done, and the tally is yours to fill"
:QU_STEP .quad QU_SE0 QU_SE1 QU_SE2 QU_SE3 QU_SE4 QU_SE5
:QU_SE0 .string "nothing yet"
:QU_SE1 .string "a virus is loose, and you have agreed to help"
:QU_SE2 .string "you have the sample"
:QU_SE3 .string "the chaperones will fold it"
:QU_SE4 .string "three genes read, and the shape of it is clear"
:QU_SE5 .string "it is made.  The island is well again"
:QU_JINK .quad 0x6A7398 0xF0F6FF 0xFFE45E 0x39FF8E
:QU_TIPT2 .quad QU_TT0 QU_TT1 QU_TT2 QU_TT3 QU_TT4
:QU_TT0 .string "up and down walk, left and right turn, and Tab opens your creature"
:QU_TT1 .string "a city: L is its school, G is the house, and T is whoever lives here"
:QU_TT2 .string "1 2 3 take a job on, and the Quests tab keeps them"
:QU_TT3 .string "you have a point to spend: it is on the first tab, under your numbers"
:QU_TT4 .string "the job is yours now: the Quests tab says how far along it is"

# name, which number it is over, how far, what it pays
:QU_ACHT
  .quad QU_A0  0 200 50        .quad QU_A1  0 2000 150
  .quad QU_A2  1 1 50          .quad QU_A3  1 10 150
  .quad QU_A4  1 50 500        .quad QU_A5  1 200 2000
  .quad QU_A6  2 2 50          .quad QU_A7  2 5 200
  .quad QU_A8  2 10 600        .quad QU_A9  2 20 2500
  .quad QU_A10 3 1000 100      .quad QU_A11 3 10000 400
  .quad QU_A12 3 100000 2000   .quad QU_A13 4 10 100
  .quad QU_A14 4 50 400        .quad QU_A15 4 200 1500
  .quad QU_A16 5 2 100         .quad QU_A17 5 5 400
  .quad QU_A18 5 10 1200       .quad QU_A19 6 1 300
  .quad QU_A20 6 3 900         .quad QU_A21 7 1 50
  .quad QU_A22 7 25 300        .quad QU_A23 8 1 100
  .quad QU_A24 8 10 500        .quad QU_A25 8 30 1800
  .quad QU_A26 9 1 100         .quad QU_A27 9 6 400
  .quad QU_A28 9 18 1500       .quad QU_A29 10 5 3000
:QU_A0  .string "first steps"            :QU_A1  .string "a long walk"
:QU_A2  .string "your first fight won"   :QU_A3  .string "ten fights won"
:QU_A4  .string "fifty fights won"       :QU_A5  .string "two hundred fights won"
:QU_A6  .string "level two"              :QU_A7  .string "level five"
:QU_A8  .string "level ten"              :QU_A9  .string "level twenty"
:QU_A10 .string "a thousand ATP at once" :QU_A11 .string "ten thousand ATP at once"
:QU_A12 .string "a hundred thousand ATP" :QU_A13 .string "ten answers right"
:QU_A14 .string "fifty answers right"    :QU_A15 .string "two hundred answers right"
:QU_A16 .string "two cities seen"        :QU_A17 .string "five cities seen"
:QU_A18 .string "ten cities seen"        :QU_A19 .string "your cell divided"
:QU_A20 .string "three divisions"        :QU_A21 .string "a night at the house"
:QU_A22 .string "twenty-five games played" :QU_A23 .string "your first job done"
:QU_A24 .string "ten jobs done"          :QU_A25 .string "thirty jobs done"
:QU_A26 .string "your first skill"       :QU_A27 .string "six skills"
:QU_A28 .string "all eighteen skills"    :QU_A29 .string "the cure is made"
:QU_ON    .quad 0
:QU_OUT   .quad 0
:QU_FRESH .quad 0
:QU_KEYN  .quad 0
:QU_DID   .quad 0
:QU_DAY   .quad -1
:QU_SEED  .quad 1
:QU_IX    .quad 0
:QU_JP    .quad 0
:QU_N     .quad 0
:QU_N2    .quad 0
:QU_WB    .quad 0
:QU_ST    .quad 0                   # the stage of the story
:QU_SB    .quad 0                   # what the counter said when the stage began
:QU_SEEN  .quad 0                   # a bit for every city you have stood in
:QU_DONE  .quad 0
:QU_TALKED .quad 0
:QU_ACHN  .quad 0
:QU_ACHB  .quad 0
:QU_TIPS  .quad 0
:QU_TIPI  .quad 0
:QU_TIPT  .quad 0
:QU_TS    .quad 1
:QU_PX    .quad 0
:QU_PY    .quad 0
:QU_SAID  .zero 256
:QU_JOBS  .zero 192
