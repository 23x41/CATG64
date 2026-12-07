# bio.inc -- the standard genetic code, for the games that ask you to read
# DNA: protein.aa and mutate.aa.  A game jumps over it at its start:
#   MAIN B  .include "bio.inc"  :MAIN
#
#   B_CODON   (a b c -- codon)      three base codes -> 0..63
#   B_AA      (codon -- letter)     what it makes: a letter, * for a stop
#   B_AAIX    (letter -- 0..20)     where that letter is in B_LETTERS, or -1
#   B_NAME3   (letter --)           print its three-letter name (Ala, Arg, ...)
#   B_BASE    (code -- letter)      0..3 -> T C A G
#   B_CODE    (letter -- code | -1) T C A G (or U, or lower case) -> 0..3
#   B_PUTCODON (codon --)           print it as three letters
#
# Bases are coded T=0 C=1 A=2 G=3, the order the genetic code's own table is
# written in, so a codon is 16a+4b+c and a complement is the code XOR 2 --
# the same convention as examples/apps/fasta.inc.
:B_CODON                           # (a b c -- codon)
  Z K 4 M A Z K 16 M A R

:B_AA                              # (codon -- letter)
  B_TABLE A FETCH8 R

:B_AAIX                            # (letter -- index | -1)
  K 0 B_IX T
:BX_L
  B_IX F B_LETTERS A FETCH8 D N BX_NO *
  U E BX_GOT *
  B_IX F K 1 A B_IX T BX_L B
:BX_GOT
  ! B_IX F R
:BX_NO
  ! ! K -1 R

:B_NAME3                           # (letter --)
  B_AAIX C D K 0 LT BN_NO *
  K 3 M B_NAMES3 A
  D FETCH8 PUTC K 1 A D FETCH8 PUTC K 1 A FETCH8 PUTC R
:BN_NO
  ! "???" R

:B_BASE                            # (code -- letter)
  B_BASES A FETCH8 R

:B_CODE                            # (letter -- code | -1)
  K 95 P                           # upper case; U reads as T
  D K 85 E BC_U *
  K 0 B_IX T
:BC_L
  B_IX F B_BASES A FETCH8 D N BC_NO *
  U E BC_GOT *
  B_IX F K 1 A B_IX T BC_L B
:BC_GOT
  ! B_IX F R
:BC_NO
  ! ! K -1 R
:BC_U
  ! K 0 R

:B_PUTCODON                        # (codon --)
  D K 16 V B_BASE C PUTC
  D K 4 V K 3 P B_BASE C PUTC
  K 3 P B_BASE C PUTC R

:B_TABLE   .string "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
:B_LETTERS .string "ARNDCQEGHILKMFPSTWYV*"
:B_NAMES3  .string "AlaArgAsnAspCysGlnGluGlyHisIleLeuLysMetPheProSerThrTrpTyrValend"
:B_BASES   .string "TCAG"
.align 8
:B_IX .quad 0
