# cell.inc -- the cell you keep.  It is one cell of the creature you play, and
# it works while you walk: mitochondria make ATP, enzymes make them faster,
# ribosomes read the gene and pay you experience, and a bigger nucleus lets
# every part grow further.  When it is big enough it can divide, and a cell
# that has divided is better at everything for the rest of the game.
#
#   CE_START  (--)            a new game: an empty cell
#   CE_TICK   (--)            one tick of the island's clock
#   CE_RATE   (-- atp)        ATP a second, as the cell stands
#   CE_APPLY  (--)            what the cell adds to your creature's numbers
#   CE_ROWS   (-- n)          rows on the Cell tab
#   CE_LINE   (i --)          one of them
#   CE_DOROW  (--)            Enter on the row the cursor is on
#   CE_PAGE   (--)            the whole tab
#
# Levels, costs and what has been made are in the save.  So is the clock
# reading of when the cell was last looked at, which is how it goes on
# working while the game is not running -- up to eight hours of it.

.const CE_N      4                  # parts: mitochondria, ribosomes, enzymes, nucleus
.const CE_CAP0   10                 # how far a part can go before the nucleus grows
.const CE_CAPN   5                  # ... and how much each level of nucleus adds
.const CE_AWAYH  28800              # eight hours, in seconds
.const CE_DIVAT  20                 # levels in all before the cell can divide

:CE_START                           # (--)
  CE_LV CE_N K 3 < K 0 FILL
  K 0 CE_DIV T  K 0 CE_MADE T  K 0 CE_ACC T  K 0 CE_XACC T
  K 0 CE_WHEN T  K 0 CE_SEC T  K 0 CE_SAID T R

# ---------------------------------------------------------------------
# what it makes
# ---------------------------------------------------------------------
:CE_AT                              # (i -- addr)
  K 0 MAX CE_N K 1 S MIN K 3 < CE_LV A R
:CE_LEVEL                           # (i -- level)
  CE_AT C F R
:CE_CAP                             # (i -- how far that part can go)
  K 3 E CE_CP_N *
  K 3 CE_LEVEL C CE_CAPN M CE_CAP0 A R
:CE_CP_N
  CE_CAP0 R                         # the nucleus itself stops at ten

:CE_RATE                            # (-- ATP a minute)
  K 0 CE_LEVEL C K 20 M                     # mitochondria, twenty a minute each
  K 2 CE_LEVEL C K 10 A M K 10 V            # enzymes, a tenth more each
  CE_DIV F K 2 A M K 2 V R                  # and half again for every division

:CE_XRATE                           # (-- experience a minute)
  K 1 CE_LEVEL C R                          # one for every ribosome

:CE_APPLY                           # (--)  the cell makes the creature stronger
  K 1 CE_LEVEL C K 4 V CE_DIV F A RP_POW F A RP_POW T
  K 3 CE_LEVEL C K 2 M RP_MAXHP F A RP_MAXHP T
  R

:CE_TICK                            # (--)  one tick, 100 to the second
  CE_RATE C CE_ACC F A D CE_ACC T           # a minute is 6000 ticks of the island clock
  K 6000 V D N CE_TI_1 *
  D K 6000 M CE_ACC F Z S CE_ACC T          # ( atp )  the rest stays for next time
  D CE_MADE F A CE_MADE T
  SK_ATP C RP_PAY C
  CE_TI_2 B
:CE_TI_1
  !
:CE_TI_2
  CE_XRATE C CE_XACC F A D CE_XACC T
  K 6000 V D N CE_TI_3 *                    # a minute of ribosomes is a point of experience
  D K 6000 M CE_XACC F Z S CE_XACC T
  SK_XP C RP_GAIN C
  CE_TI_4 B
:CE_TI_3
  !
:CE_TI_4
  CE_SEC F K 1 A D CE_SEC T
  K 100 L N CE_TI_5 *                       # the wall clock is read once a second, no more
  R
:CE_TI_5
  K 0 CE_SEC T
  CE_AWAY B

:CE_AWAY                            # (--)  pay for the time nobody was looking
  EPOCH                                     # ( now )
  D CE_WHEN F D N CE_AW_NEW *               # ( now now when )
  S D K 2 L CE_AW_NO *                      # ( now gap )  a second or two is just play
  CE_AWAYH MIN
  CE_RATE C M K 60 V K 2 V D N CE_AW_NO1 *  # away, a cell makes half as much
  D CE_MADE F A CE_MADE T
  D CE_SAID T
  SK_ATP C RP_PAY C
  CE_WHEN T R
:CE_AW_NO1                          # ( now atp )  nothing was owed after all
  ! CE_WHEN T R
:CE_AW_NO                           # ( now gap )
  ! CE_WHEN T R
:CE_AW_NEW                          # the first look: nothing is owed
  ! ! CE_WHEN T R

# ---------------------------------------------------------------------
# buying, and dividing
# ---------------------------------------------------------------------
:CE_COST                            # (i -- what the next level costs)
  D CE_LEVEL C Z K 3 < CE_BASE A F          # ( level cost )
  Z                                         # ( cost level )
:CE_CO_L
  D N CE_CO_E *
  K 1 S Z K 5 M K 4 V Z                     # a quarter more at every level
  CE_CO_L B
:CE_CO_E
  ! R

:CE_BUY                             # (i -- 1 bought | 0 no)
  D CE_LEVEL C U CE_CAP C L N CE_BY_FULL *
  D CE_COST C RP_ATP F U L CE_BY_POOR *     # ( i cost )
  RP_ATP F Z S RP_ATP T
  D CE_AT C D F K 1 A Z T
  ! RP_BASE C RP_APPLY C                    # the parts that make you stronger, at once
  K 1 R
:CE_BY_POOR
  ! ! K 0 R
:CE_BY_FULL
  ! K -1 R

:CE_LEVELS                          # (-- how many levels the cell has in all)
  K 0 K 0
:CE_LE_L                            # ( sum i )
  D CE_N L N CE_LE_E *
  D CE_LEVEL C @ A Z
  K 1 A CE_LE_L B
:CE_LE_E
  ! R

:CE_CANDIV                          # (-- flag)
  CE_LEVELS C CE_DIVAT K 1 S G R

:CE_DIVIDE                          # (-- flag)
  CE_CANDIV C N CE_DV_NO *
  CE_LV CE_N K 3 < K 0 FILL
  CE_DIV F K 1 A CE_DIV T
  K 0 CE_ACC T  K 0 CE_XACC T
  RP_BASE C RP_APPLY C
  K 1 R
:CE_DV_NO
  K 0 R

# ---------------------------------------------------------------------
# the tab
# ---------------------------------------------------------------------
:CE_ROWS                            # (-- n)
  CE_N K 1 A R                      # the parts, and the row that divides

:CE_DOROW                           # (--)  Enter on RP_ROW
  RP_ROW F CE_N L N CE_DO_DIV *
  RP_ROW F CE_BUY C
  D K 1 E CE_DO_YES *
  D N CE_DO_POOR *
  ! RP_NOTE UI_NEW C &"that part is as big as the nucleus allows" UI_ADD C R
:CE_DO_YES
  ! RP_NOTE UI_NEW C &"grown: " UI_ADD C RP_ROW F K 3 < CE_NAME A F UI_ADD C
    &", and the cell makes " UI_ADD C CE_RATE C UI_ADDN C &" ATP a minute" UI_ADD C R
:CE_DO_POOR
  ! RP_NOTE UI_NEW C &"you have not the ATP for that" UI_ADD C R
:CE_DO_DIV
  CE_DIVIDE C N CE_DO_NODIV *
  RP_NOTE UI_NEW C &"the cell divides.  Division " UI_ADD C CE_DIV F UI_ADDN C
    &": every daughter is better at everything" UI_ADD C R
:CE_DO_NODIV
  RP_NOTE UI_NEW C &"the cell must have " UI_ADD C CE_DIVAT UI_ADDN C
    &" levels in it before it can divide" UI_ADD C R

:CE_LINE                            # (i --)  one part, as a row
  D CE_N L N CE_LN_DIV *
  RP_ROWHERE C
  RP_NOTE2 UI_NEW C
  D K 3 < CE_NAME A F UI_ADD C
  &"   level " UI_ADD C D CE_LEVEL C UI_ADDN C
  &" of " UI_ADD C D CE_CAP C UI_ADDN C
  &"   " UI_ADD C D K 3 < CE_WHAT A F UI_ADD C
  &"   next " UI_ADD C D CE_COST C UI_ADDN C &" ATP" UI_ADD C
  !
  RP_NOTE2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T R
:CE_LN_DIV
  !
  RP_ROWHERE C
  RP_NOTE2 UI_NEW C &"Divide the cell" UI_ADD C
  &"   " UI_ADD C CE_LEVELS C UI_ADDN C &" of " UI_ADD C CE_DIVAT UI_ADDN C
  &" levels   divisions so far " UI_ADD C CE_DIV F UI_ADDN C
  RP_NOTE2 RP_ROWINK C RP_OUTL C
  RP_RN F K 1 A RP_RN T R

:CE_PAGE                            # (the page writes in RP_NOTE2: RP_NOTE is what the
  &"Your cell" RP_HEAD C             #  screen says last happened, and is not ours to use)
  RP_NOTE2 UI_NEW C &"it makes " UI_ADD C CE_RATE C UI_ADDN C &" ATP a minute"  UI_ADD C
    &", and " UI_ADD C CE_XRATE C UI_ADDN C &" experience a minute" UI_ADD C
  RP_NOTE2 K 0xFFE45E RP_OUTL C
  RP_NOTE2 UI_NEW C &"it has made " UI_ADD C CE_MADE F UI_ADDN C &" ATP in all" UI_ADD C
  RP_NOTE2 K 0x8A93B8 RP_OUTL C
  CE_SAID F N CE_PG_1 *
  RP_NOTE2 UI_NEW C &"while you were away it made " UI_ADD C CE_SAID F UI_ADDN C
    &" of them" UI_ADD C
  RP_NOTE2 K 0x39FF8E RP_OUTL C
:CE_PG_1
  RP_GAP C
  K 0 RP_RN T
  K 0
:CE_PG_L                            # ( i )
  D CE_ROWS C L N CE_PG_E *
  D CE_LINE C
  K 1 A CE_PG_L B
:CE_PG_E
  !
  RP_GAP C
  &"a cell works while you walk, and while the game is off -- eight hours of it"
    K 0x6A7398 RP_OUTL C
  &"Enter grows the part the cursor is on" K 0x6A7398 RP_OUTL C R

# ---------------------------------------------------------------------
:CE_NAME  .quad CE_NM0 CE_NM1 CE_NM2 CE_NM3
:CE_NM0 .string "Mitochondria"  :CE_NM1 .string "Ribosomes"
:CE_NM2 .string "Enzymes"       :CE_NM3 .string "Nucleus"
:CE_WHAT  .quad CE_WH0 CE_WH1 CE_WH2 CE_WH3
:CE_WH0 .string "20 ATP a minute each"
:CE_WH1 .string "an experience a minute each, and power"
:CE_WH2 .string "a tenth more ATP each"
:CE_WH3 .string "every part may grow 5 further, and health"
:CE_BASE  .quad 50 80 200 1000
:CE_LV    .zero 32
:CE_DIV   .quad 0
:CE_MADE  .quad 0
:CE_ACC   .quad 0
:CE_XACC  .quad 0
:CE_WHEN  .quad 0
:CE_SEC   .quad 0
:CE_SAID  .quad 0                   # what the last spell away was worth
