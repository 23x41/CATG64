# sky.inc -- the island's own clock: the hour, the season, the weather it brings, the fruit
# that ripens under it, and a tune read off the ground you walk on.
#
# The clock is the machine's clock, twenty times over, so a day on the island is seventy-two
# minutes of ours and everybody playing at the same moment is under the same sky.  Nothing
# here is kept in a variable that could drift: the hour, the season and the weather are all
# worked out from the time, which is why two players see the same storm.
#
#   SY_START   (--)            a new hero
#   SY_TICK    (--)            once a tick: the hour turns, fruit ripens, a note is played
#   SY_SKY     (--)            the colours of the sky and the air, for this hour and weather
#   SY_HOUR    (-- 0..23)      SY_MINUTE  SY_DAYN  SY_SEASON (0..3)  SY_DARK (0|1)
#   SY_WTH     (-- 0..5)       clear, cloud, rain, fog, storm, snow
#   SY_SIGHT   (-- percent)    how far you can see       SY_GROW (-- percent) how fast plants grow
#   SY_NEAR    (-- distance)   how near a creature has to be to meet you, under this sky
#   SY_PICK    (--)            P on the island: pick the fruit of the field you stand in
#   SY_LINE    (-- text)       the sky, for the bar
#
# It needs isle.inc for the ground, items.inc for the bag, fight.inc for the creatures,
# rpg.inc for the hero and play.inc for the clock.

.const SY_FAST   20                 # the island's clock runs twenty times ours: a day is 72 minutes
.const SY_SEALEN 3                  # island days in a season
.const SY_SPELL  3                  # island hours one spell of weather lasts
.const SY_NW     6                  # kinds of weather
.const SY_MAXG   100                # fields it keeps the ripeness of
.const SY_RIPEN  100                # ripeness that bears fruit
.const SY_FULL   200                # and all it ever reaches: a field left alone bears twice
.const SY_NOTES  5                  # notes to an octave: five, so nothing it plays is sour

# ---------------------------------------------------------------------
# the clock
# ---------------------------------------------------------------------
:SY_START                           # (--)
  K 0 SY_OFF T  K 0 SY_PICKED T  K 0 SY_FRUIT T    # (SY_FIX and SY_HOLD keep the -1
                                                   #  they are written with, so that a
                                                   #  test can hold the sky from the
                                                   #  first picture the island bakes)
  SY_RIPE SY_MAXG K 3 < K 0 FILL
  K -1 SY_LASTH T  K -1 SY_LASTW T  K 0 SY_MINS T
  K 0 SY_NOTE T  K 0 SY_PH T  K 0 SY_WHEN T  K 70 SY_GAP T R

:SY_CLOCK                           # (-- the island's own seconds, from the machine's clock)
  EPOCH SY_FAST M SY_OFF F A R
:SY_DAYN                            # (-- which day of the island it is)
  SY_CLOCK C K 86400 V R
:SY_NOW                             # (-- seconds into this day)
  SY_CLOCK C K 86400 % R
:SY_HOUR                            # (-- 0..23)
  SY_HOLD F K 0 L N SY_HR_H *       # a test, or a long look at one hour, can hold it
  SY_NOW C K 3600 V R
:SY_HR_H
  SY_HOLD F K 24 % R
:SY_MINUTE
  SY_NOW C K 60 V K 60 % R
:SY_SEASON                          # (-- 0 spring, 1 summer, 2 autumn, 3 winter)
  SY_DAYN C SY_SEALEN V K 4 % R
:SY_DAWN                            # (-- the hour the light comes)
  SY_SEASON C K 3 < SY_DAWNT A F R
:SY_DUSK                            # (-- and the hour it goes)
  SY_SEASON C K 3 < SY_DUSKT A F R
:SY_DARK                            # (-- 1 while it is night)
  SY_HOUR C D SY_DAWN C L Z SY_DUSK C K 1 S G O R
:SY_LIGHT                           # (-- 0..100)  how much of the day's light there is
  SY_DARK C SY_LI_N *
  SY_HOUR C SY_DAWN C E SY_LI_UP *
  SY_HOUR C SY_DUSK C K 1 S E SY_LI_DOWN *
  K 100 R
:SY_LI_UP                           # the hour of dawn: it comes up through it
  SY_MINUTE C K 100 M K 60 V R
:SY_LI_DOWN                         # and the hour of dusk goes down through it
  K 100 SY_MINUTE C K 100 M K 60 V S R
:SY_LI_N
  K 0 R

# ---------------------------------------------------------------------
# the weather: the same for everybody, that day and that spell of hours
# ---------------------------------------------------------------------
:SY_WROLL                           # (-- 0..99)  one throw for this spell, from the day itself
  SY_DAYN C K 24 M SY_HOUR C SY_SPELL V A K 1 A
  K 6364136223846793005 M K 1442695040888963407 A
  K 33 SHR K 100 % R

:SY_WTH                             # (-- 0 clear, 1 cloud, 2 rain, 3 fog, 4 storm, 5 snow)
  SY_FIX F K 0 L N SY_W_FIX *       # a test, or the sky key, can hold it still
  SY_WROLL C SY_LEFT T
  SY_SEASON C SY_NW M K 3 < SY_WTAB A SY_WP T
  K 0 SY_WI T
:SY_W_L
  SY_WI F SY_NW K 1 S G SY_W_E *    # the last kind takes whatever is left over
  SY_LEFT F SY_WP F SY_WI F K 3 < A F L SY_W_E *
  SY_LEFT F SY_WP F SY_WI F K 3 < A F S SY_LEFT T
  SY_WI F K 1 A SY_WI T
  SY_W_L B
:SY_W_E
  SY_WI F R
:SY_W_FIX
  SY_FIX F R

:SY_WTHN                            # (-- what the sky is doing, in words)
  SY_WTH C K 3 < SY_WNAME A F R
:SY_SEASONN
  SY_SEASON C K 3 < SY_SNAME A F R

:SY_SIGHT                           # (-- percent)  how far you can see under it
  SY_WTH C K 3 < SY_SIGHTT A F R
:SY_GROW                            # (-- percent)  how fast a plant grows under it, and in this season
  SY_WTH C K 3 < SY_GROWT A F
  SY_SEASON C K 3 < SY_GROWS A F M K 100 V R
:SY_NEAR                            # (-- how near a creature has to be to meet you)
  FG_NEAR SY_WTH C K 3 < SY_NEART A F M K 100 V R

# ---------------------------------------------------------------------
# the sky itself
# ---------------------------------------------------------------------
:SY_SKY                             # (--)  the colours, the light and the air
  SY_DARK C IS_NIGHT T              # whatever keeps to the night follows this
  SY_LIGHT C K 256 M K 100 V SY_L T   # G3_MIX counts in 256ths, not in a hundred
  K 0x02040E K 0x2868C0 SY_L F G3_MIX C IS_SKYTOP T       # night sky -> day sky
  K 0x141C40 K 0xC8DCF0 SY_L F G3_MIX C SY_HAZE T         # and the haze with it
  SY_L F K 0 G  SY_L F K 256 L  P N SY_SK_1 *              # halfway up or down: a warm horizon
  SY_HAZE F K 0xFF9A4D K 40 G3_MIX C SY_HAZE T
  IS_SKYTOP F K 0xFF7A3C K 25 G3_MIX C IS_SKYTOP T
:SY_SK_1
  SY_WTH C K 3 < SY_WINK A F D N SY_SK_2 *                # and the weather paints the air
  SY_HAZE F Z K 60 G3_MIX C SY_HAZE T
  SY_SK_3 B
:SY_SK_2
  !
:SY_SK_3
  SY_HAZE F D G3_LOW T G3_TOP T
  K 150 K 110 SY_L F G3_MIX C G3_AMB T                    # the night is lit flatter than the day
  K 589824 SY_SIGHT C M K 100 V
  K 1835008 SY_SIGHT C M K 100 V
  SY_HAZE F G3_FOG B

:SY_LINE                            # (-- text)  the hour, the season and the sky, for the bar
  SY_SAID UI_NEW C
  SY_HOUR C K 10 L N SY_LN_1 *
  &"0" UI_ADD C
:SY_LN_1
  SY_HOUR C UI_ADDN C &":" UI_ADD C
  SY_MINUTE C K 10 L N SY_LN_2 *
  &"0" UI_ADD C
:SY_LN_2
  SY_MINUTE C UI_ADDN C
  &"   " UI_ADD C SY_SEASONN C UI_ADD C
  &"   " UI_ADD C SY_WTHN C UI_ADD C
  SY_FIELD C D N SY_LN_3 *
  &"   fruit " UI_ADD C SY_RIPEAT C K 100 MIN UI_ADDN C &"%" UI_ADD C
  SY_SAID R
:SY_LN_3
  ! SY_SAID R

# ---------------------------------------------------------------------
# the fields, and what ripens in them
# ---------------------------------------------------------------------
:SY_PLACE                           # (-- the place you are standing on)
  WALKERS W_Z A F K 16 SAR IS_SIDE F K 1 > A  K 0 MAX IS_SIDE F K 1 S MIN
  IS_SIDE F M
  WALKERS W_X A F K 16 SAR IS_SIDE F K 1 > A  K 0 MAX IS_SIDE F K 1 S MIN
  A R
:SY_FIELD                           # (-- the gene of the field you stand in, or 0)
  SY_PLACE C IS_OWN IS_OF C         # ( gene )  R is a plain return, so the flag must be spent
  D SY_MAXG L SY_FD_OK *            #  on a jump: this island may have more genes than the
  ! K 0 R                           #  ripeness table keeps room for
:SY_FD_OK
  R
:SY_RIPEAT                          # (gene -- how ripe its fruit is)
  K 3 < SY_RIPE A F R

:SY_RIPENING                        # (--)  every field comes on a little, by the weather over it
  SY_GROW C K 100 V K 1 MAX SY_BY T                     # what a minute of this sky is worth
  IS_NGENE F K 1 A SY_MAXG MIN SY_LIM T
  K 1 SY_I T
:SY_RI_L
  SY_I F SY_LIM F L N SY_RI_E *
  SY_I F TV_SOWGROW C SY_I F SY_RIPEAT C A SY_FULL MIN
    SY_I F K 3 < SY_RIPE A T
  SY_I F K 1 A SY_I T
  SY_RI_L B
:SY_RI_E
  R

:SY_PICK                            # (--)  P on the island
  SY_FIELD C D N SY_PK_NO *
  D SY_RIPEAT C SY_RIPEN L SY_PK_GREEN *
  D SY_RIPEAT C SY_RIPEN V K 1 MAX SY_N T                 # left alone, a field bears twice over
  K 0 Z K 3 < SY_RIPE A T
  SY_N F K 2 M K 1 A SY_FRUITN T                          # bases, and the thing they make
  SY_GIVE C
  SY_PICKED F K 1 A SY_PICKED T R
:SY_PK_GREEN                        # ( gene )  SY_RIPEAT spends it
  RP_SAYIT C &"the fruit here is " RP_ADDIT C SY_RIPEAT C RP_ADDN C
    &" of the way ripe" RP_ADDIT C RP_SHOWIT C R
:SY_PK_NO
  ! &"no field here, so nothing to pick" RP_TELL C R

:SY_GIVE                            # (--)  the fruit of this field, which is the field's own bases
  K 0 SY_I T
:SY_GI_L
  SY_I F SY_FRUITN F L N SY_GI_E *
  K 4 PL_RND C K 1 IT_BASEGIVE C
  SY_I F K 1 A SY_I T
  SY_GI_L B
:SY_GI_E
  RP_SAYIT C &"you pick " RP_ADDIT C SY_FRUITN F RP_ADDN C
    &" bases of fruit" RP_ADDIT C RP_SHOWIT C R

# ---------------------------------------------------------------------
# a tune, read off the ground you walk on
# ---------------------------------------------------------------------
:SY_DANGER                          # (-- 0 none, 1 something about, 2 something upon you)
  K 0 SY_D T  K 0 SY_I T
:SY_DA_L
  SY_I F FG_NF F L N SY_DA_E *
  SY_I F FG_FSZ M FG_FOE A SY_FP T
  SY_FP F FF_LIVE A F K 1 E N SY_DA_N *
  SY_FP F FF_X A F WALKERS W_X A F S D G3_MUL C
  SY_FP F FF_Z A F WALKERS W_Z A F S D G3_MUL C A SY_DD T
  SY_DD F  SY_NEAR C D G3_MUL C  G N SY_DA_2 *
  SY_DD F  SY_NEAR C K 3 M D G3_MUL C  G N SY_DA_1 *
:SY_DA_N
  SY_I F K 1 A SY_I T
  SY_DA_L B
:SY_DA_1
  SY_D F K 1 MAX SY_D T
  SY_DA_N B
:SY_DA_2
  K 2 SY_D T
  SY_DA_N B
:SY_DA_E
  SY_D F R

:SY_GAPNOW                          # (-- ticks between one note and the next)
  K 70 SY_DARK C K 20 M A  SY_DANGER C K 25 M S  K 25 MAX R

:SY_MUSIC                           # (--)  one note, now and then
  RP_OMUS F N SY_MU_R *
  TICKN F SY_WHEN F S SY_GAP F L SY_MU_R *      # (the gap the last note set: looking for danger
  TICKN F SY_WHEN T                             #  every tick would cost the island its pictures)
  SY_GAPNOW C SY_GAP T
  SY_PH F K 1 A K 8 % SY_PH T
  SY_PLACE C SY_FIELD C K 7 M A SY_PH F K 3 M A SY_NOTES % SY_NI T
  SY_DARK C SY_MU_N *
  SY_NI F K 3 < SY_SCALED A F SY_MU_1 B
:SY_MU_N
  SY_NI F K 3 < SY_SCALEN A F
:SY_MU_1
  SY_PLACE C IS_LEV IS_OF C K 600 G N SY_MU_2 *           # high ground sings an octave up
  K 2 M
:SY_MU_2
  D SY_NOTE T
  SY_DANGER C K 2 E N SY_MU_3 *                           # and danger has an edge to it
  K 6 Z SY_MU_4 B
:SY_MU_3
  SY_DARK C SY_MU_5 *
  K 2 Z SY_MU_4 B
:SY_MU_5
  K 1 Z
:SY_MU_4
  RP_OMUS F K 14 M  K 220  SOUND ! R
:SY_MU_R
  R

# ---------------------------------------------------------------------
# the tick
# ---------------------------------------------------------------------
:SY_READ                            # (--)  what the clock says, where anything can read it
  SY_DARK C IS_NIGHT T              # whatever keeps to the night follows the hour
  SY_DAYN C SY_DAYV T
  SY_HOUR C SY_HOURV T
  SY_MINUTE C SY_MINV T
  SY_SEASON C SY_SEASONV T
  SY_WTH C SY_WTHV T
  SY_LIGHT C SY_LIGHTV T
  SY_SIGHT C SY_SIGHTV T
  SY_GROW C SY_GROWV T
  SY_NEAR C SY_NEARV T R

:SY_TICK                            # (--)
  SY_READ C
  SY_NOW C K 60 V D SY_MINS F E SY_TK_1 *                 # a minute of the island's day
  SY_MINS T
  SY_RIPENING C
  SY_TK_2 B
:SY_TK_1
  !
:SY_TK_2
  SY_HOUR C SY_LASTH F E N SY_TK_H *
  SY_WTH C SY_LASTW F E N SY_TK_W *
  SY_MUSIC B
:SY_TK_H                            # the hour has turned
  SY_LASTH F SY_WAS T
  SY_HOUR C SY_LASTH T
  SY_SKY C                          # the light of the new hour
  SY_WAS F K 0 L SY_TK_W *                                # the first look says nothing
  SY_HOUR C SY_DAWN C E SY_TK_DAWN *
  SY_HOUR C SY_DUSK C E SY_TK_DUSK *
  SY_TK_W B
:SY_TK_DAWN
  &"the light comes back over the island" RP_TELL C
  SY_TK_W B
:SY_TK_DUSK
  &"the light goes, and the creatures of the night are up" RP_TELL C
:SY_TK_W
  SY_WTH C D SY_LASTW F E SY_TK_3 *
  SY_LASTW F K 0 L SY_TK_5 *                              # the first look says nothing of it either
  SY_LASTW T
  SY_SKY C
  SY_WORD C D N SY_TK_4 *
  RP_TELL C
  SY_MUSIC B
:SY_TK_5
  SY_LASTW T
  SY_SKY C
  SY_MUSIC B
:SY_TK_4
  !
  SY_MUSIC B
:SY_TK_3
  !
  SY_MUSIC B

:SY_WORD                            # (-- what the weather says of itself, or 0)
  SY_WTH C K 3 < SY_WSAID A F R

:SY_SKIP                            # (--)  N on the island: three hours on
  SY_OFF F K 10800 A SY_OFF T
  SY_SKY C
  RP_SAYIT C &"three hours go by: it is " RP_ADDIT C SY_HOUR C RP_ADDN C
    &" o'clock, and the sky is " RP_ADDIT C SY_WTHN C RP_ADDIT C RP_SHOWIT C R

# ---------------------------------------------------------------------
:SY_DAWNT  .quad 5 4 6 7            # spring, summer, autumn, winter
:SY_DUSKT  .quad 21 22 20 18
:SY_SNAME  .quad SY_S0 SY_S1 SY_S2 SY_S3
:SY_S0 .string "spring"
:SY_S1 .string "summer"
:SY_S2 .string "autumn"
:SY_S3 .string "winter"
:SY_WNAME  .quad SY_W0 SY_W1 SY_W2 SY_W3 SY_W4 SY_W5
:SY_W0 .string "clear"
:SY_W1 .string "cloud"
:SY_W2 .string "rain"
:SY_W3 .string "fog"
:SY_W4 .string "a storm"
:SY_W5 .string "snow"
:SY_WSAID  .quad SY_D0 SY_D1 SY_D2 SY_D3 SY_D4 SY_D5
:SY_D0 .string "the sky clears"
:SY_D1 .string "cloud comes over"
:SY_D2 .string "it begins to rain, and everything green takes it in"
:SY_D3 .string "a fog comes down: you cannot see far, and nor can anything else"
:SY_D4 .string "a storm breaks, and the creatures are bold in it"
:SY_D5 .string "snow begins, and the island goes quiet"
# clear  cloud  rain  fog  storm  snow -- in a hundred, by season
:SY_WTAB   .quad 35 25 25 10  5  0        # spring
           .quad 50 20 15  5 10  0        # summer
           .quad 25 30 20 20  5  0        # autumn
           .quad 30 25  5 15  5 20        # winter
:SY_SIGHTT .quad 100 95 80 40 65 70       # how far you see
:SY_GROWT  .quad 100 110 220 120 160 30   # how fast a plant grows
:SY_GROWS  .quad 140 110 90 40            # and the season over that
:SY_NEART  .quad 100 100 90 60 130 80     # how near a creature comes before it meets you
:SY_WINK   .quad 0 0x6A7398 0x8A93B8 0xC9D2E0 0x4A4466 0xFFFFFF   # what it paints the air
:SY_SCALED .quad 22000 24700 27500 33000 36700   # by day: five notes, and nothing sour in them
:SY_SCALEN .quad 16500 18500 19600 22000 24700   # by night, lower and darker
:SY_RIPE   .zero 800                # SY_MAXG fields
:SY_OFF    .quad 0
:SY_FIX    .quad -1
:SY_HOLD   .quad -1
:SY_PICKED .quad 0
:SY_FRUIT  .quad 0
:SY_FRUITN .quad 0
:SY_LASTH  .quad -1
:SY_LASTW  .quad -1
:SY_MINS   .quad 0
:SY_NOTE   .quad 0
:SY_PH     .quad 0
:SY_WHEN   .quad 0
:SY_GAP    .quad 70
:SY_L      .quad 0
:SY_HAZE   .quad 0
:SY_LEFT   .quad 0
:SY_WI     .quad 0
:SY_WP     .quad 0
:SY_N      .quad 0
:SY_LIM    .quad 0
:SY_BY     .quad 0
:SY_WAS    .quad 0
:SY_I      .quad 0
:SY_D      .quad 0
:SY_DD     .quad 0
:SY_FP     .quad 0
:SY_NI     .quad 0
:SY_DAYV   .quad 0                  # what the last tick made of the clock: the bar, the Records
:SY_HOURV  .quad 0                  #  tab and the tests all read these rather than work it out
:SY_MINV   .quad 0
:SY_SEASONV .quad 0
:SY_WTHV   .quad 0
:SY_LIGHTV .quad 0
:SY_SIGHTV .quad 0
:SY_GROWV  .quad 0
:SY_NEARV  .quad 26000
:SY_SAID   .zero 128
