# arena.inc -- the endgame: the arena of a city, the keeper of the genome, one life,
# and beginning again harder than before.
#
# B in a city opens the arena.  Enter sends in a wave: a creature of this island,
# of a kind taken in turn and of a level that climbs with the wave.  Beat it and
# you are paid for the wave and given back a quarter of your health; the next
# wave is harder.  Fall and the run is over, and goes in the table of best runs.
#
# After the last wave comes the keeper of the genome -- the island's longest gene
# at the level the game allows, which will not show itself to anybody who has not
# been under every city of the island and beaten the keeper of every gene.  Beat
# it and the game is won; after that the Game tab offers a new game and more: you
# keep everything you have and every creature of every island is five levels
# harder, for as many rounds as you care to take.
#
#   AR_START    (--)              a new hero
#   AR_HERE     (-- flag)         the city you stand in has an arena
#   AR_ARENA    (--)              the arena, until you walk out of it
#   AR_HARDER   (level -- level)  what the rounds of a new game do to a level
#   AR_SECRET   (-- flag)         whether the keeper of the genome would come
#   AR_DEADEND  (--)              one life, and it is spent: the closing screen
#   AR_NEWPLUS  (--)              keep everything and begin again, harder
#   AR_RECLINE  (-- text)         the line the Records page keeps
#   AR_WONLINE  (-- text)         and the one the Game tab shows when it is won
#
# It needs fight.inc, cave.inc (CV_PUTFOE puts a wave in, CV_ALLCLEAR asks after
# the caves), travel.inc (TV_REMAKE makes the island again) and rpg.inc.

.const AR_WAVES   12                # waves of the island's own creatures
.const AR_HEAL    4                 # a quarter of your health back between waves
.const AR_PAY     30                # ATP for a wave, times the wave
.const AR_BESTN   5                 # runs the table keeps
.const AR_NGUP    5                 # levels a round of the new game adds to everything
.const AR_TOP     40                # the level the keeper of the genome stands at

:AR_START                           # (--)
  AR_TABLE AR_BESTN K 3 M K 3 < K 0 FILL
  K 0 AR_RUNS T  K 0 AR_BESTW T  K 0 AR_ON T  K 0 AR_W T  K 0 AR_FELL T
  K 0 RP_NG T  K 0 RP_WONG T  K 0 RP_DEAD T R

:AR_HERE                            # (-- flag)  every city has one
  IT_SHOPC F K 0 L N R

:AR_HARDER                          # (level -- level)  the rounds of the new game
  RP_NG F AR_NGUP M A R

:AR_SECRET                          # (-- flag)  would the keeper of the genome come?
  CV_ALLCLEAR C R

# ---------------------------------------------------------------------
# a run
# ---------------------------------------------------------------------
:AR_ARENA                           # (--)
  K 1 AR_ON T  K 0 AR_OUT T  K 1 AR_FRESH T
  IT_SHOPC F K 0 MAX AR_CITY T
  K 0 AR_W T  K 0 AR_FELL T  K 0 AR_TOOK T
  &"the gate of the arena.  Enter sends in the first wave." AR_SAY C
:AR_L
  AR_KEYS C
  AR_OUT F AR_E *
  RP_DEAD F AR_E *
  UI_SIZED C N AR_L0 *
  UI_FIT C K 1 AR_FRESH T
:AR_L0
  AR_FRESH F N AR_L1 *
  K 0 AR_FRESH T AR_PAGE C
  FRAMES F K 1 A FRAMES T
:AR_L1
  K 4 PL_TICKS C !
  AR_L B
:AR_E
  AR_W F K 0 G N AR_E1 *
  AR_KEEP C                         # a run that got anywhere is kept
:AR_E1
  K 0 AR_ON T  K 0 AR_FRESH T
  PL_CLEAR C  __TICKS F PL_LAST T
  K -1 BARAT T  K 0 G3_NEW T  K 1 STALE T
  R

:AR_SAY                             # (text --)
  AR_MSG UI_NEW C UI_ADD C R

:AR_KINDOF                          # (-- kind)  the kinds come in turn
  FG_NK F K 1 MAX AR_W F K 1 S Z % R

:AR_LEVELOF                         # (-- level)  it climbs with the wave
  RP_LEVEL F AR_W F K 3 M K 2 V A AR_HARDER C K 2 MAX R

:AR_LAST                            # (-- flag)  the waves are all spent
  AR_W F AR_WAVES K 1 S G R

:AR_SEND                            # (--)  Enter at the gate
  AR_FELL F ARS_OVER *
  RP_DEAD F ARS_OVER *
  AR_LAST C ARS_GENOME *
  AR_W F K 1 A AR_W T
  AR_KINDOF C AR_LEVELOF C K 0 AR_FIGHT C N ARS_FELL *
  AR_PAY AR_W F M D RP_ATP F A RP_ATP T             # ( paid )
  RP_MAXHP F AR_HEAL V RP_HP F A RP_MAXHP F MIN RP_HP T
  AR_MSG UI_NEW C &"wave " UI_ADD C AR_W F UI_ADDN C &" is down.  " UI_ADD C
    UI_ADDN C &" ATP, and a quarter of your health back." UI_ADD C
  K 1 AR_FRESH T R
:ARS_FELL
  K 1 AR_FELL T
  AR_W F K 1 S K 0 MAX AR_W T       # the table keeps the waves you beat, not the one that beat you
  &"you are carried out of the arena.  The run is over." AR_SAY C
  K 1 AR_FRESH T R
:ARS_GENOME
  AR_SECRET C N ARS_QUIET *
  AR_W F K 1 A AR_W T
  K 0 AR_TOP AR_HARDER C K 1 AR_FIGHT C N ARS_FELL *
  AR_WIN C
  K 1 AR_FRESH T R
:ARS_QUIET
  &"the arena is quiet.  Something waits for one who has been under every city." AR_SAY C
  K 1 AR_FRESH T R
:ARS_OVER
  &"Esc keeps the run and takes you out" AR_SAY C
  K 1 AR_FRESH T R

:AR_FIGHT                           # (kind level boss -- won)
  CV_PUTFOE C D K 0 L ARF_NONE *                    # ( n )
  FG_FIGHT C
  FG_OVER F K 1 E R                   # the fight's own word for it: a creature's slot is not to
:ARF_NONE                             # be trusted, since any redraw re-points FG_FP
  ! K 0 R

:AR_WIN                             # (--)  the keeper of the genome has fallen
  RP_WONG F K 1 A RP_WONG T
  RP_ATP F AR_TOP RP_LEVEL F M A RP_ATP T
  AR_MSG UI_NEW C &"the keeper of the genome falls.  The island is yours, every gene of it.  "
    UI_ADD C &"The Game tab will begin it again, five levels harder." UI_ADD C R

# ---------------------------------------------------------------------
# the table of best runs
# ---------------------------------------------------------------------
:AR_AT                              # (i -- addr)  wave, level, day
  K 3 M K 3 < AR_TABLE A R

:AR_WAVEAT                          # (i -- wave)
  AR_AT C F R

:AR_KEEP                            # (--)  this run, in its place in the table
  AR_RUNS F K 1 A AR_RUNS T
  AR_W F AR_BESTW F G N ARK_1 *
  AR_W F AR_BESTW T
:ARK_1
  K 0 AR_I T
:ARK_L
  AR_I F AR_BESTN L N ARK_E *                       # where it belongs
  AR_W F AR_I F AR_WAVEAT C G ARK_PUT *
  AR_I F K 1 A AR_I T
  ARK_L B
:ARK_PUT
  AR_BESTN K 1 S AR_J T
:ARK_SH
  AR_J F AR_I F G N ARK_W *                         # the ones below it go down one
  AR_J F K 1 S AR_AT C  AR_J F AR_AT C  K 24 MOVE
  AR_J F K 1 S AR_J T
  ARK_SH B
:ARK_W
  AR_W F AR_I F AR_AT C T
  RP_LEVEL F AR_I F AR_AT C K 8 A T
  SY_DAYN C K 1 A AR_I F AR_AT C K 16 A T
:ARK_E
  R

# ---------------------------------------------------------------------
# one life, and beginning again
# ---------------------------------------------------------------------
:AR_DEADEND                         # (--)  the one life is spent
  K 1 AR_DON T  K 1 AR_FRESH T  K 0 AR_OUT T
:ARD_L
  AR_DKEYS C
  AR_OUT F ARD_E *
  UI_SIZED C N ARD_L0 *
  UI_FIT C K 1 AR_FRESH T
:ARD_L0
  AR_FRESH F N ARD_L1 *
  K 0 AR_FRESH T AR_DPAGE C
  FRAMES F K 1 A FRAMES T
:ARD_L1
  K 4 PL_TICKS C !
  ARD_L B
:ARD_E
  K 0 AR_DON T  K 0 AR_FRESH T  K 0 RP_DEAD T
  K 2 LEAVE T R                     # back to the three menus: this hero is spent

:AR_DKEYS
  UI_KEY C
  D K -1 E ARDK_E *
  AR_DID F K 1 A AR_DID T
  D K 10 E U K 13 E O U K 32 E O U K 27 E O U K 'Q' E O U K 'q' E O ARDK_OUT *
  ! AR_DKEYS B
:ARDK_E
  ! R
:ARDK_OUT
  ! K 1 AR_OUT T R

:AR_NEWPLUS                         # (--)  keep everything, begin again harder
  RP_NG F K 1 A RP_NG T
  RP_MAXHP F RP_HP T
  TV_REMAKE C                       # the same files, a new island, and the island's own things go
  AR_MSG UI_NEW C &"round " UI_ADD C RP_NG F K 1 A UI_ADDN C
    &" of this island begins.  Everything living on it is " UI_ADD C
    RP_NG F AR_NGUP M UI_ADDN C &" levels harder." UI_ADD C
  AR_MSG RP_TELL C R

# ---------------------------------------------------------------------
# the screen
# ---------------------------------------------------------------------
:AR_KEYS
  AR_DID F AR_KEYN F A AR_KEYN T
  K 0 AR_DID T
  UI_KEY C
  D K -1 E ARY_E *
  K 1 AR_DID T
  D K 27 E U K 'Q' E O U K 'q' E O ARY_OUT *
  D K 10 E U K 13 E O U K 32 E O ARY_GO *
  ! AR_KEYS B
:ARY_E
  ! R
:ARY_OUT
  ! K 1 AR_OUT T R
:ARY_GO
  ! AR_SEND C AR_KEYS B

:AR_PUT                             # (text x y rgb --)
  K -1 AR_TS F GTEXTS R
:AR_LINE                            # (text rgb --)
  AR_PX F AR_PY F @ AR_PUT C
  AR_PY F AR_TS F K 16 M A AR_PY T R
:AR_GAP
  AR_PY F AR_TS F K 8 M A AR_PY T R

:AR_HEAD                            # (title --)
  UI_TS F RP_OTEXT F K 2 A M K 3 V K 1 MAX AR_TS T
  K 0 K 0 UI_W F UI_H F K 0x0B0510 FILLRECT
  AR_TS F K 80 M AR_PX T
  AR_PX F AR_TS F K 14 M K 0xF0F6FF K -1 AR_TS F K 2 M GTEXTS
  AR_PX F AR_TS F K 72 M AR_PY T R

:AR_PAGE
  &"THE ARENA" AR_HEAD C
  AR_NOTE UI_NEW C &"of the city of gene " UI_ADD C AR_CITY F K 1 A UI_ADDN C
    &"      wave " UI_ADD C AR_W F UI_ADDN C &" of " UI_ADD C AR_WAVES UI_ADDN C
    &"      health " UI_ADD C RP_HP F UI_ADDN C &"/" UI_ADD C RP_MAXHP F UI_ADDN C
    &"      your level " UI_ADD C RP_LEVEL F UI_ADDN C
  AR_NOTE K 0xFFE45E AR_LINE C
  AR_GAP C
  AR_MSG K 0xF0F6FF AR_LINE C
  AR_GAP C
  AR_NEXTLINE C K 0x39FF8E AR_LINE C
  AR_GAP C
  AR_TABROWS C
  AR_GAP C
  AR_SECRETLINE C K 0xFF2BD6 AR_LINE C
  &"Enter  the next wave in        Esc or Q  out of the arena, and the run is kept"
    AR_PX F UI_H F AR_TS F K 16 M S K 0x6A7398 AR_PUT C R

:AR_NEXTLINE                        # (-- text)
  AR_FELL F ARNL_OVER *
  RP_DEAD F ARNL_OVER *
  AR_LAST C ARNL_LAST *
  AR_NOTE2 UI_NEW C &"next in: a creature of this island of level " UI_ADD C
    AR_LEVELOF C UI_ADDN C &", wave " UI_ADD C AR_W F K 1 A UI_ADDN C
  AR_NOTE2 R
:ARNL_LAST
  AR_SECRET C N ARNL_QUIET *
  AR_NOTE2 UI_NEW C &"next in: the keeper of the genome itself, of level " UI_ADD C
    AR_TOP AR_HARDER C UI_ADDN C
  AR_NOTE2 R
:ARNL_QUIET
  &"the waves are all spent, and the arena is quiet" R
:ARNL_OVER
  &"the run is over: Esc takes you out, and the table keeps it" R

:AR_SECRETLINE                      # (-- text)
  RP_WONG F K 0 G ARSL_WON *
  AR_SECRET C ARSL_READY *
  AR_NOTE2 UI_NEW C &"the keeper of the genome will not come: " UI_ADD C
    AR_LEFT C UI_ADDN C &" of this island's caves still keep theirs" UI_ADD C
  AR_NOTE2 R
:ARSL_READY
  &"every cave of this island is cleared, and something very large has noticed" R
:ARSL_WON
  AR_NOTE2 UI_NEW C &"the genome has been beaten " UI_ADD C RP_WONG F UI_ADDN C
    &" times, and this is round " UI_ADD C RP_NG F K 1 A UI_ADDN C
  AR_NOTE2 R

:AR_LEFT                            # (-- how many caves still keep their keeper)
  K 0 AR_N T  K 0 AR_I2 T
:ARLF_L
  AR_I2 F IT_NCITY F L N ARLF_E *
  AR_I2 F K 4 < IT_CITY A K 8 A F CV_CLEARED C ARLF_N *
  AR_N F K 1 A AR_N T
:ARLF_N
  AR_I2 F K 1 A AR_I2 T
  ARLF_L B
:ARLF_E
  AR_N F R

:AR_TABROWS                         # (--)  the best runs
  AR_RUNS F N ART_NONE *
  &"the best runs of this hero" K 0x8A93B8 AR_LINE C
  K 0 AR_I2 T
:ART_L
  AR_I2 F AR_BESTN L N ART_E *
  AR_I2 F AR_WAVEAT C N ART_E *
  AR_NOTE2 UI_NEW C &"   " UI_ADD C AR_I2 F K 1 A UI_ADDN C &".  wave " UI_ADD C
    AR_I2 F AR_WAVEAT C UI_ADDN C
    &",  at level " UI_ADD C AR_I2 F AR_AT C K 8 A F UI_ADDN C
    &",  on day " UI_ADD C AR_I2 F AR_AT C K 16 A F UI_ADDN C &" of the island" UI_ADD C
  AR_NOTE2 K 0xF0F6FF AR_LINE C
  AR_I2 F K 1 A AR_I2 T
  ART_L B
:ART_E
  R
:ART_NONE
  &"no run of yours is in the table yet" K 0x8A93B8 AR_LINE C R

:AR_DPAGE                           # the closing screen of a hero with one life
  &"ONE LIFE, AND IT IS SPENT" AR_HEAD C
  AR_NOTE UI_NEW C &"your hero fell with one life to give, and that is the end of this game."
    UI_ADD C
  AR_NOTE K 0xF0F6FF AR_LINE C
  AR_GAP C
  AR_NOTE UI_NEW C &"level " UI_ADD C RP_LEVEL F UI_ADDN C
    &",  experience " UI_ADD C RP_XP F UI_ADDN C
    &",  fights won " UI_ADD C RP_WON F UI_ADDN C
    &",  places walked " UI_ADD C RP_STEPS F UI_ADDN C
  AR_NOTE K 0xFFE45E AR_LINE C
  AR_NOTE UI_NEW C &"caves cleared " UI_ADD C CV_KEEPS F UI_ADDN C
    &",  best wave in the arena " UI_ADD C AR_BESTW F UI_ADDN C
    &",  crossings " UI_ADD C TV_SAILS F UI_ADDN C
  AR_NOTE K 0x39FF8E AR_LINE C
  AR_GAP C
  AR_TABROWS C
  &"Enter  back to the three menus"
    AR_PX F UI_H F AR_TS F K 16 M S K 0x6A7398 AR_PUT C R

:AR_RECLINE                         # (-- text)
  AR_NOTE2 UI_NEW C &"arena runs " UI_ADD C AR_RUNS F UI_ADDN C
    &"      best wave " UI_ADD C AR_BESTW F UI_ADDN C &" of " UI_ADD C AR_WAVES UI_ADDN C
    &"      the genome beaten " UI_ADD C RP_WONG F UI_ADDN C
    &"      round " UI_ADD C RP_NG F K 1 A UI_ADDN C
  AR_NOTE2 R

:AR_WONLINE                         # (-- text)  the Game tab's own row
  AR_NOTE2 UI_NEW C &"a new game, round " UI_ADD C RP_NG F K 2 A UI_ADDN C
    &": keep everything and make every creature " UI_ADD C
    RP_NG F K 1 A AR_NGUP M UI_ADDN C &" levels harder" UI_ADD C
  AR_NOTE2 R

.align 8
# saved with the game
:AR_TABLE .zero 120                 # AR_BESTN runs: wave, level, day
:AR_RUNS  .quad 0
:AR_BESTW .quad 0
:RP_NG    .quad 0                   # rounds of the new game taken
:RP_WONG  .quad 0                   # times the keeper of the genome has fallen
:RP_OONE  .quad 0                   # one life: Options sets it
# and the run you are in
:AR_ON    .quad 0
:AR_DON   .quad 0
:AR_OUT   .quad 0
:AR_FRESH .quad 0
:AR_W     .quad 0
:AR_FELL  .quad 0
:AR_TOOK  .quad 0
:AR_CITY  .quad 0
:AR_DID   .quad 0
:AR_KEYN  .quad 0
:RP_DEAD  .quad 0
:AR_I     .quad 0
:AR_J     .quad 0
:AR_I2    .quad 0
:AR_N     .quad 0
:AR_PX    .quad 0
:AR_PY    .quad 0
:AR_TS    .quad 1
:AR_MSG   .zero 256
:AR_NOTE  .zero 256
:AR_NOTE2 .zero 256
