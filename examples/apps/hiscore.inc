# hiscore.inc -- the best scores, and a game put by to finish later, on the disk
#   MAIN B  .include "hiscore.inc"  :MAIN
# (first, because the OS's own assembler needs a .const defined before it is used).
#
# A game says its name once, and then has a table of the best HS_MAX scores and one saved
# game, both files on the disk:  /NAME.hi  is the table, as text anyone can read, and
# /NAME.sav is whatever bytes the game wants to find again.
#
#   HS_GAME   (name --)             which game this is, and read its table off the disk
#   HS_N      (-- n)                rows in the table, 0 to HS_MAX
#   HS_SCORE  (i -- score)          row i, the best first
#   HS_NOTE   (i -- text)           what was written beside it
#   HS_BEST   (-- score)            the best there is, 0 when the table is empty
#   HS_ADD    (score note -- rank)  put it in the table and write the file.  rank 1 is the
#                                   best ever; 0 means it did not make the table
#   HS_ROW    (i -- text)           "2. 1200  hard, level 3", a row for a screen
#   HS_WIPE   (--)                  empty the table, and the file with it
#   HS_PUT    (addr n -- ok)        those n bytes are the saved game
#   HS_GET    (addr n -- bytes)     read it back, n bytes at most; 0: there is none
#   HS_HAS    (-- flag)             is there one?
#   HS_DROP   (--)                  there is not any more
#
# The table is text: a # line that says whose it is, then a line for each score -- the
# number, two spaces, and the note.  Reading it again takes any line that begins with a
# number, so a table written by hand (or by the editor) is read just as happily.
.const HS_MAX   8                   # rows in the table
.const HS_NOTEB 32                  # bytes in a note, the 0 at its end counted
.const HS_TXT   0xDF0000            # the table as text
.const HS_TMAX  3968

:HS_GAME                            # (name --)
  HS_NAME T
  HS_PATH HS_NEW C   &"/" HS_ADDT C  HS_NAME F HS_ADDT C  &".hi" HS_ADDT C
  HS_SPATH HS_NEW C  &"/" HS_ADDT C  HS_NAME F HS_ADDT C  &".sav" HS_ADDT C
  K 0 HS_CNT T
  HS_READ B

:HS_N      HS_CNT F R
:HS_SCORE  K 3 < HS_SC A F R        # (i -- score)
:HS_NOTE   K 32 M HS_NT A R         # (i -- text)
:HS_BEST
  HS_CNT F N HSB_0 *
  K 0 HS_SCORE B
:HSB_0
  K 0 R

# ---------------------------------------------------------------------
# putting a score in
# ---------------------------------------------------------------------
:HS_ADD                             # (score note -- rank)
  HS_NEWN T
  D K 1 L HSA_NO *
  HS_NEWS T
  K 0
:HSA_F                              # ( i )  the first row this score beats
  D HS_CNT F GE HSA_AT *
  D HS_SCORE C HS_NEWS F L HSA_AT *
  K 1 A HSA_F B
:HSA_AT                             # ( i )  the row it takes
  D HS_MAX GE HSA_FULL *
  HS_CNT F K 1 A HS_MAX MIN K 1 S   # ( i j )  the last row there will be
:HSA_M                              # the rows under it move down, the last one first
  U U L N HSA_ME *
  HS_ROWCP C                        # ( i j )  it leaves j where it was
  K 1 S HSA_M B
:HSA_ME
  !
  D K 3 < HS_SC A  HS_NEWS F  Z T
  D K 32 M HS_NT A  HS_NEWN F  Z  HS_CPNOTE C
  HS_CNT F K 1 A HS_MAX MIN HS_CNT T
  HS_WRITE C !
  K 1 A R
:HSA_FULL
  ! K 0 R
:HSA_NO
  ! K 0 R

:HS_ROWCP                           # (j --)  row j takes what row j-1 holds; j stays
  D K 1 S K 3 < HS_SC A F
  U K 3 < HS_SC A T
  D K 1 S K 32 M HS_NT A
  U K 32 M HS_NT A
  HS_CPNOTE B

:HS_CPNOTE                          # (src dst --)  a note, cut to HS_NOTEB
  HS_CQ T HS_CR T
  K 0
:HSC_L                              # ( i )
  D HS_NOTEB K 1 S GE HSC_E *
  HS_CR F U A FETCH8
  D N HSC_E2 *
  U HS_CQ F A STORE8
  K 1 A HSC_L B
:HSC_E2
  !
:HSC_E
  HS_CQ F A K 0 Z STORE8 R

:HS_WIPE
  K 0 HS_CNT T
  HS_WRITE C ! R

# ---------------------------------------------------------------------
# the file
# ---------------------------------------------------------------------
:HS_WRITE                           # (-- ok)
  HS_TXT HS_NEW C
  &"# CATG64 best scores: " HS_ADDT C  HS_NAME F HS_ADDT C  K 10 HS_ADDC C
  K 0
:HSW_L                              # ( i )
  D HS_CNT F GE HSW_E *
  &"  " HS_ADDT C
  D HS_SCORE C HS_ADDN C
  &"  " HS_ADDT C
  D HS_NOTE C HS_ADDT C
  K 10 HS_ADDC C
  K 1 A HSW_L B
:HSW_E
  !
  HS_PATH HS_TXT  HS_SP F HS_TXT S  K 0 FSSAVE
  N R

:HS_READ                            # (--)  the table as the disk has it
  K 0 HS_CNT T
  HS_PATH FSFIND D N HSR_NO *
  D FSSIZE
  D K 1 L HSR_BAD *
  D HS_TMAX G HSR_BAD *
  HS_TN T
  HS_TXT FSLOAD N HSR_IO *
  K 0 HS_TXT HS_TN F A STORE8
  HS_PARSE B
:HSR_BAD
  ! !
  R
:HSR_IO
  R
:HSR_NO
  ! R

:HS_PARSE                           # (--)  the text at HS_TXT -> the rows
  K 0 HS_CNT T
  HS_TXT HS_P T
:HSP_L
  HS_CNT F HS_MAX GE HSP_E *
  HS_SKIPSP C
  HS_P F FETCH8 N HSP_E *
  HS_P F FETCH8 K 48 S K 10 ULT N HSP_SKIP *
  HS_NUMBER C
  D K 1 L HSP_DROP *
  HS_CNT F K 3 < HS_SC A T
  HS_SKIPSP1 C
  HS_NOTEIN C
  HS_CNT F K 1 A HS_CNT T
  HS_EOL C HSP_L B
:HSP_DROP
  !
:HSP_SKIP
  HS_EOL C HSP_L B
:HSP_E
  R

:HS_NOTEIN                          # (--)  the rest of the line is the note of row HS_CNT
  HS_CNT F K 32 M HS_NT A HS_CQ T
  K 0
:HSI_L                              # ( i )
  D HS_NOTEB K 1 S GE HSI_E *
  HS_P F FETCH8
  D N HSI_E2 *
  D K 10 E HSI_E2 *
  U HS_CQ F A STORE8
  K 1 A
  HS_P F K 1 A HS_P T
  HSI_L B
:HSI_E2
  !
:HSI_E
  HS_CQ F A K 0 Z STORE8 R

:HS_NUMBER                          # (-- n)  the digits at HS_P
  K 0
:HSU_L
  HS_P F FETCH8 K 48 S
  D K 10 ULT N HSU_E *
  Z K 10 M A
  HS_P F K 1 A HS_P T
  HSU_L B
:HSU_E
  ! R

:HS_SKIPSP                          # (--)  past spaces, tabs and the ends of lines
  HS_P F FETCH8 D N HSS_R *
  K 33 ULT N HSS_R2 *
  HS_P F K 1 A HS_P T HS_SKIPSP B
:HSS_R
  !
:HSS_R2
  R

:HS_SKIPSP1                         # (--)  past spaces and tabs, but not the end of the line
  HS_P F FETCH8 D K 32 E Z K 9 E O N HSP1_R *
  HS_P F K 1 A HS_P T HS_SKIPSP1 B
:HSP1_R
  R

:HS_EOL                             # (--)  past the end of this line
  HS_P F FETCH8 D N HSE_E *
  K 10 E HSE_NL *
  HS_P F K 1 A HS_P T HS_EOL B
:HSE_NL
  HS_P F K 1 A HS_P T R
:HSE_E
  ! R

# ---------------------------------------------------------------------
# the game put by
# ---------------------------------------------------------------------
:HS_PUT                             # (addr n -- ok)
  HS_SN T HS_SA T
  HS_SPATH HS_SA F HS_SN F K 0 FSSAVE
  N R

:HS_GET                             # (addr n -- bytes | 0)
  HS_SN T HS_SA T
  HS_SPATH FSFIND D N HSG_NO *
  D FSSIZE
  D K 1 L HSG_BAD *
  D HS_SN F G HSG_BAD *
  Z HS_SA F FSLOAD N HSG_IO *
  R
:HSG_BAD
  ! !
  K 0 R
:HSG_IO
  ! K 0 R
:HSG_NO
  ! K 0 R

:HS_HAS                             # (-- flag)
  HS_SPATH FSFIND D N HSH_NO *
  FSSIZE K 0 G R
:HSH_NO
  ! K 0 R

:HS_DROP                            # (--)
  HS_SPATH HS_TXT K 0 K 0 FSSAVE ! R

# ---------------------------------------------------------------------
# a row to show, and the texts this file builds
# ---------------------------------------------------------------------
:HS_ROW                             # (i -- text)
  HS_RB HS_NEW C
  D K 1 A HS_ADDN C
  &". " HS_ADDT C
  D HS_SCORE C HS_ADDN C
  &"  " HS_ADDT C
  HS_NOTE C HS_ADDT C
  HS_RB R

:HS_NEW                             # (buffer --)
  D HS_SP T K 0 Z STORE8 R
:HS_ADDT                            # (text --)
  D STRLEN
  U U K 1 A HS_SP F Z MOVE
  HS_SP F A HS_SP T ! R
:HS_ADDC                            # (byte --)
  HS_SP F STORE8  K 0 HS_SP F K 1 A STORE8
  HS_SP F K 1 A HS_SP T R
:HS_ADDN                            # (n --)
  HS_NUM C HS_ADDT B
:HS_NUM                             # (n -- text)
  HS_NB K 23 A K 0 U STORE8
:HSM_L
  K 1 S Z K 10 UDIVMOD Z K 48 A K 2 ' STORE8
  D N HSM_E *
  Z HSM_L B
:HSM_E
  ! R

.align 8
:HS_NAME  .quad 0
:HS_CNT   .quad 0
:HS_SP    .quad 0
:HS_P     .quad 0
:HS_TN    .quad 0
:HS_NEWS  .quad 0
:HS_NEWN  .quad 0
:HS_CQ    .quad 0
:HS_CR    .quad 0
:HS_SA    .quad 0
:HS_SN    .quad 0
:HS_SC    .zero 64
:HS_NT    .zero 256
:HS_PATH  .zero 104
:HS_SPATH .zero 104
:HS_RB    .zero 64
:HS_NB    .zero 24
