# dna.inc -- reading DNA: genes, codon and k-mer counts, and random numbers
# that a sequence decides.  It works on the bases fasta.inc has loaded:
#   MAIN B  .include "fasta.inc"  .include "dna.inc"  :MAIN
#
#   FA_ORFS   (min --)       every open reading frame of at least min amino acids, on both
#                            strands, longest first: FA_NORF records at FA_ORFTAB.  It fills
#                            FA_RC too.  FA_MANY is 1 if there were more than FA_MAXORFS.
#   FA_ORF    (i -- rec)     record i, 48 bytes: amino acids (without the stop), strand 1 or -1,
#                            frame 1 2 3 or -1 -2 -3, start, end (1-based, on the file's
#                            strand; start > end on the - strand), 1 = it has no stop
#   FA_GENE   (i -- addr n)  its codons, n of them with the stop: FA_CODON reads one
#   FA_TALLY  (addr n table --)  count n codons into 64 quads
#   FA_KMERS  (k table --)   count every run of k bases, overlapping, into 4^k quads.  A run's
#                            number is its bases as digits in base 4 (T=0 C=1 A=2 G=3), so with
#                            k = 3 it is FA_CODON's.  Letters left out (N) do not break a run.
#   FA_TOP    (table n -- i) the biggest of n quads (the first, if several are)
#   FA_KDNA   (i k --)       print run i as k letters
#   FA_SEED   (--)           start the random numbers from all of FA_SEQ: the same sequence
#                            always gives the same ones, and one changed base gives others
#   FA_RAND   (n -- 0..n-1)  the next one, n below 2^32
#   FA_PUT1   (n w --)       n tenths as 12.3, right-aligned in w columns
#
# Genes are those of Bio.orfs in playground/bio.js.

.const FA_ORFTAB  0xC00000
.const FA_MAXORFS 40000             # ... up to APP_LIMIT

:FA_ORFS                            # (min --)
  FA_MIN T  K 0 FA_NORF T  K 0 FA_MANY T
  FA_REVCOMP C
  FA_SEQ K 1 FO_STRAND C
  FA_RC K -1 FO_STRAND C
  FO_SORT B

:FO_STRAND                          # (bases strand --)  the three frames of one strand
  FO_SIGN T FO_BASE T
  K 0 FO_FRAME C K 1 FO_FRAME C K 2 FO_FRAME B

:FO_FRAME                           # (f --)
  D FO_FR T  K -1 FO_OPEN T
:FOF_L                              # ( i )
  D K 3 A FA_LEN F G FOF_E *
  D FO_BASE F A FA_CODON C          # ( i codon )
  FO_OPEN F K 0 L N FOF_NS *
  D K 35 E N FOF_NS *               # ATG
  U FO_OPEN T
:FOF_NS
  FA_CODE A FETCH8 K 42 E N FOF_NX *
  FO_OPEN F K 0 L FOF_CL *
  D FO_OPEN F S K 3 V FA_MIN F L FOF_CL *
  FO_OPEN F U K 3 A K 0 FO_ADD C
:FOF_CL
  K -1 FO_OPEN T
:FOF_NX
  K 3 A FOF_L B
:FOF_E                              # ( i )  one still open runs off the end
  !
  FO_OPEN F K 0 L FOF_R *
  FA_LEN F FO_OPEN F S K 3 V D FA_MIN F L FOF_R0 *
  K 3 M FO_OPEN F A FO_OPEN F Z K 1 FO_ADD B
:FOF_R0
  !
:FOF_R
  R

:FO_ADD                             # (a b nostop --)  bases a..b-1 of this strand
  FA_NORF F FA_MAXORFS L N FOA_FULL *
  FA_NORF F FA_ORF C FO_REC T
  FO_REC F K 40 A T
  U U Z S K 3 V K 1 S FO_REC F K 40 A F A FO_REC F T     # amino acids: codons, less the stop
  FO_SIGN F D FO_REC F K 8 A T  FO_FR F K 1 A M FO_REC F K 16 A T
  FO_SIGN F K 0 G N FOA_MINUS *
  FO_REC F K 32 A T  K 1 A FO_REC F K 24 A T  FOA_DONE B
:FOA_MINUS                          # the - strand: positions on the file's strand
  FA_LEN F Z S K 1 A FO_REC F K 32 A T
  FA_LEN F Z S FO_REC F K 24 A T
:FOA_DONE
  FA_NORF F K 1 A FA_NORF T R
:FOA_FULL
  ! ! !  K 1 FA_MANY T R

:FO_SORT                            # longest first; equal ones keep their order
  K 1
:FOS_L                              # ( k )
  D FA_NORF F L N FOS_E *
  D FA_ORF C FO_TMP K 48 MOVE
  D
:FOS_IN                             # ( k j )
  D N FOS_PUT *
  D K 1 S FA_ORF C F FO_TMP F L N FOS_PUT *
  D K 1 S FA_ORF C U FA_ORF C K 48 MOVE
  K 1 S FOS_IN B
:FOS_PUT
  FO_TMP Z FA_ORF C K 48 MOVE
  K 1 A FOS_L B
:FOS_E
  ! R

:FA_ORF                             # (i -- rec)
  K 48 M FA_ORFTAB A R

:FA_GENE                            # (i -- addr n)
  FA_ORF C
  D K 24 A F  U K 8 A F K 0 G N FG_MINUS *
  K 1 S FA_SEQ A FG_N B
:FG_MINUS                           # base p of the file is base len-p of the other strand
  FA_LEN F Z S FA_RC A
:FG_N                               # ( rec addr )
  Z D F K 1 A  Z K 40 A F S R       # the amino acids, and the stop if there is one

:FA_TALLY                           # (addr n table --)
  FK_T T FK_N T
  FK_T F K 512 K 0 FILL
:FTA_L                              # ( addr )
  FK_N F K 0 G N FTA_E *
  D FA_CODON C K 3 < FK_T F A D F K 1 A Z T
  FK_N F K 1 S FK_N T
  K 3 A FTA_L B
:FTA_E
  ! R

:FA_KMERS                           # (k table --)
  FK_T T  D FK_K T
  K 1 Z K 1 < < FK_N T              # 4^k
  FK_T F FK_N F K 3 < K 0 FILL
  K 0 FK_V T  K 0
:FKM_L                              # ( i )  FK_V is the run that ends at base i
  D FA_LEN F L N FKM_E *
  FK_V F K 2 < U FA_SEQ A FETCH8 O FK_N F K 1 S P FK_V T
  K 1 A
  D FK_K F L FKM_L *                # not k bases yet
  FK_V F K 3 < FK_T F A D F K 1 A Z T
  FKM_L B
:FKM_E
  ! R

:FA_TOP                             # (table n -- i)
  FK_N T FK_T T  K 0 K 0
:FTO_L                              # ( best i )
  D FK_N F L N FTO_E *
  U K 3 < FK_T F A F  U K 3 < FK_T F A F  L N FTO_N *
  Z ! D
:FTO_N
  K 1 A FTO_L B
:FTO_E
  ! R

:FA_KDNA                            # (i k --)
  D N FKD_E *
  K 1 S
  U U K 1 < > K 3 P FA_LETTERS A FETCH8 PUTC
  FA_KDNA B
:FKD_E
  ! ! R

:FA_SEED                            # (--)  FNV-1a over the bases
  K 0xCBF29CE484222325
  K 0
:FSE_L                              # ( h i )
  D FA_LEN F L N FSE_E *
  D FA_SEQ A FETCH8 @ X K 0x100000001B3 M Z
  K 1 A FSE_L B
:FSE_E
  !
  D FSE_R *                         # (0 would stay 0)
  ! K 1
:FSE_R
  FA_STATE T R

:FA_RAND                            # (n -- 0..n-1)  xorshift64*
  FA_STATE F
  D K 12 > X  D K 25 < X  D K 27 > X
  D FA_STATE T
  K 0x2545F4914F6CDD1D M K 32 >  M K 32 > R

:FA_PUT1                            # (n w --)
  U K 10 V Z K 2 S FA_PUTW C  "." K 10 % PUTN R

:FA_LETTERS .string "TCAG"
.align 8
:FA_NORF   .quad 0
:FA_MANY   .quad 0
:FA_MIN    .quad 0
:FA_STATE  .quad 1
:FO_BASE   .quad 0
:FO_SIGN   .quad 0
:FO_FR     .quad 0
:FO_OPEN   .quad 0
:FO_REC    .quad 0
:FO_TMP    .zero 48
:FK_T      .quad 0
:FK_K      .quad 0
:FK_N      .quad 0
:FK_V      .quad 0
