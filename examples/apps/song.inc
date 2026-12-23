# song.inc -- a song (lib/music.aa) kept as a gene: tracker, piano and music share it
#   MAIN B  .include "fasta.inc"  .include "song.inc"  :MAIN
#
#   SG_READ (name -- addr n)      a song from a file, a .song or DNA; n = 0: it is none, and
#                                 the reason has been printed
#   SG_SAVE (path title addr n -- errno)   write the n bytes of a song as DNA
#   SG_GOOD (addr n -- flag)      are all its parts there, and do they fit together?
#   SG_KEY  (key -- 0..28 | -1)   the keyboard as a piano, in semitones: Z S X D C ... is an
#                                 octave, Q 2 W 3 E ... the next one and a bit
#   SG_HZ   (note -- pitch)       MIDI's number (69 = A4) in hundredths of a hertz, for SOUND
#
# The gene: ATG, the length, the bytes, TAA.  Two bytes are a number below 65536, written
# as three digits of base 61, and each digit is one of the 61 codons that are not a stop.
# So it is one open reading frame from end to end: ribosome translates it, orf lists it, and
# a song.fa run by its name is a program.

.const SG_TEXT 0x900000             # the file being written, 300 KB at most
.const SG_BUF  0x960000             # the song that was read

:SG_READ
  D FSFIND D N SGR_NO *
  D FSSIZE D K 16 L U FA_MAX G O SGR_NO1 *
  SG_N T FA_SEQ FSLOAD N U Z SGR_NO *
  !
  FA_SEQ F SG_MAGIC F E SGR_RAW *
  FA_LOAD C N SGR_BAD *
  K 0 SG_P T
  SG_CODON C K 35 E N SGR_NOT *     # ATG
  SG_PAIR C D K 16 L SGR_NOT1 *
  SG_N T K 0
:SGR_L                              # ( i )
  D SG_N F L N SGR_OK *
  SG_PAIR C D K 0 L SGR_CUT *
  D K 255 P K 2 ' SG_BUF A STORE8   # ( i pair )
  K 8 > U SG_BUF A K 1 A STORE8
  K 2 A SGR_L B
:SGR_OK
  ! SG_BUF F SG_MAGIC F E N SGR_NOT *
  SG_BUF SG_N F R
:SGR_RAW
  !
  FA_SEQ SG_BUF SG_N F K 65536 MIN D SG_N T MOVE
  SG_BUF SG_N F R
:SGR_NO1
  !
:SGR_NO
  ! "no such file: " PUTS CR K 0 K 0 R
:SGR_CUT
  ! ! "the song is cut short by a stop codon, or by the end of the file" CR K 0 K 0 R
:SGR_NOT1
  !
:SGR_NOT
  FA_FILE F PUTS " is DNA, but not a song" CR
:SGR_BAD
  K 0 K 0 R

:SG_CODON                           # (-- codon | -1)  the next one of the file
  SG_P F K 3 A FA_LEN F G SGC_E *
  SG_P F FA_SEQ A FA_CODON C  SG_P F K 3 A SG_P T R
:SGC_E
  K -1 R
:SG_PAIR                            # (-- 0..65535 | negative)  the next three
  K 0
  SG_DIGIT C SG_DIGIT C SG_DIGIT B
:SG_DIGIT                           # (v -- 61 v + digit)  or far below 0, for good
  K 61 M
  SG_CODON C                        # ( v codon )
  D K 0 L U K 10 E O U K 11 E O U K 14 E O SGD_X *
  D K 11 G N SGD_1 *  K 2 S
  D K 12 G N SGD_1 *  K 1 S
:SGD_1
  A R
:SGD_X
  ! ! K -1000000 R

:SG_SAVE
  SG_N T SG_A T SG_T T SG_PATH T
  SG_TEXT SG_P T K 0 SG_COL T
  K '>' SG_OUT C
  SG_T F SG_P F SG_T F STRLEN MOVE  SG_T F STRLEN SG_P F A SG_P T
  K 10 SG_OUT C
  K 35 SG_PUT3 C
  SG_N F SG_PUT2 C
  K 0
:SGS_L                              # ( i )
  D SG_N F L N SGS_E *
  D SG_A F A FETCH8
  U K 1 A SG_N F L N SGS_1 *        # (an odd one at the end goes with a 0)
  U SG_A F A K 1 A FETCH8 K 8 < O
:SGS_1
  SG_PUT2 C
  K 2 A SGS_L B
:SGS_E
  !
  K 10 SG_PUT3 C                    # TAA
  SG_COL F N SGS_W *
  K 10 SG_OUT C
:SGS_W
  SG_PATH F SG_TEXT SG_P F SG_TEXT S K 0 FSSAVE R
:SG_PUT2                            # (0..65535 --)  three codons
  D K 3721 V SG_PUTD C  D K 61 V K 61 % SG_PUTD C  K 61 %
:SG_PUTD                            # (0..60 --)
  D K 9 G N SG_PUT3 *  K 2 A
  D K 13 G N SG_PUT3 *  K 1 A
:SG_PUT3                            # (codon --)
  D K 4 > SG_BASE C  D K 2 > SG_BASE C  SG_BASE C
  SG_COL F K 1 A K 20 % D SG_COL T SGP_R *
  K 10 SG_OUT C
:SGP_R
  R
:SG_BASE  K 3 P SG_TCAG A FETCH8
:SG_OUT                             # (byte --)
  SG_P F STORE8 SG_P F K 1 A SG_P T R

:SG_GOOD
  SG_N T SG_A T
  SG_N F K 16 L SGG_NO *
  SG_A F F SG_MAGIC F E N SGG_NO *
  K 8 SG_AT C N  K 9 SG_AT C K 1 S K 64 ULT N O  K 10 SG_AT C K 1 S K 8 ULT N O
  K 11 SG_AT C K 1 S K 64 ULT N O  K 12 SG_AT C N O  K 14 SG_AT C K 1 S K 16 ULT N O
  K 13 SG_AT C K 12 SG_AT C L N O SGG_NO *
  K 14 SG_AT C K 3 < K 16 A K 12 SG_AT C A                # where the patterns begin
  D K 9 SG_AT C K 10 SG_AT C M K 1 < K 11 SG_AT C M A SG_N F E N SGG_NO1 *
  K 12 SG_AT C
:SGG_L                              # ( p left )  every pattern in the order exists
  D N SGG_Y *
  Z K 1 S Z
  U SG_AT C K 11 SG_AT C L N SGG_NO2 *
  K 1 S SGG_L B
:SGG_Y
  ! ! K 1 R
:SGG_NO2
  !
:SGG_NO1
  !
:SGG_NO
  K 0 R
:SG_AT  SG_A F A FETCH8 R           # (offset -- byte)

:SG_KEY
  D K 44 S K 47 ULT N SGK_NO *      # , to Z
  K 44 S SG_KEYS A FETCH8 K 1 S R
:SGK_NO
  ! K -1 R
:SG_HZ
  D K 12 % K 2 < SG_OCT A FETCH32 Z K 12 V K 12 Z S > K 1 A K 1 > R   # (rounded)

.align 8
:SG_MAGIC .ascii "CATGSONG"
:SG_N    .quad 0
:SG_A    .quad 0
:SG_T    .quad 0
:SG_P    .quad 0
:SG_COL  .quad 0
:SG_PATH .quad 0
# C8 to B8, times 16
:SG_OCT  .dword 6697616 7095872 7517824 7964848 8438464 8940240 9471856 10035072 10631792 11264000 11933792 12643408
:SG_TCAG .ascii "TCAG"
# , - . / 0 to 9 : ; < = > ? @ A to Z: semitone + 1
:SG_KEYS .byte 13 0 15 17  28 0 14 16 0 19 21 23 0 26  0 16 0 0 0 0 0
.byte 0 8 5 4 17 0 7 9 25 11 0 14 12 10 27 29 13 18 2 20 24 6 15 3 22 1
