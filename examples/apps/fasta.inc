# fasta.inc -- shared by orf.aa, translate.aa and gc.aa: the command line,
# and a FASTA (or bare sequence) file read off the disk as bases.
# A program jumps over it at its start:   MAIN B  .include "fasta.inc"  :MAIN
# (first, because the OS's own assembler needs a .const defined before it is used).
#
#   FA_ARGS    (--)          ARGV -> FA_ARG1 (the file name) and FA_ARG2 (the rest, or "")
#   FA_NEXT    (p -- p')     past one word and the spaces after it: the next argument
#   FA_LOAD    (name -- ok)  read the file, or print why not (ok = 0).  Then FA_SEQ holds
#                            FA_LEN bases as codes T=0 C=1 A=2 G=3 (the genetic code's
#                            order, so a codon is 16a+4b+c and a complement is code XOR 2),
#                            FA_TITLE is the first > line and FA_OTHER counts the other
#                            IUPAC letters (N, R, Y, ...), which are left out.  U reads as T,
#                            lower case as upper case; > and ; lines are not sequence.
#   FA_REVCOMP (--)          the other strand, read 5' to 3', at FA_RC
#   FA_CODON   (addr -- i)   the codon at addr as 0..63;  FA_CODE A FETCH8 is its amino acid
#   FA_PUTW    (n w --)      n right-aligned in w columns
#
# Bases match playground/bio.js (Bio.parse); the code is NCBI table 1.

.const FA_SEQ 0x600000              # the file is read here, and its bases replace it
.const FA_MAX 0x300000              # files up to 3 MB
.const FA_RC  0x900000              # the reverse complement, up to 0xC00000

:FA_ARGS                            # (--)
  ARGV FA_ARGBUF ARGV STRLEN K 250 MIN MOVE
  FA_ARGBUF
:FAA_SP1                            # ( p )  spaces before the name
  D FETCH8 K 32 E N FAA_W *
  K 1 A FAA_SP1 B
:FAA_W
  D FA_ARG1 T
:FAA_W1                             # the name ends at a space (or a tab, or the end)
  D FETCH8 K 32 G N FAA_WE *
  K 1 A FAA_W1 B
:FAA_WE
  D FETCH8 N FAA_REST *
  K 0 U STORE8 K 1 A
:FAA_SP2
  D FETCH8 K 32 E N FAA_REST *
  K 1 A FAA_SP2 B
:FAA_REST
  FA_ARG2 T R

:FA_NEXT                            # (p -- p')
  D FETCH8 K 32 G N FAN_SP *
  K 1 A FA_NEXT B
:FAN_SP
  D FETCH8 K 32 E N FAN_E *
  K 1 A FAN_SP B
:FAN_E
  R

:FA_LOAD                            # (name -- ok)
  D FA_FILE T
  FSFIND D N FAL_NF *
  D FSSIZE                          # ( id size )
  D K 0 L FAL_DIR *
  D FA_MAX G FAL_BIG *
  FA_SIZE T
  FA_SEQ FSLOAD N FAL_IO *
  FA_PARSE C K 1 R
:FAL_NF
  ! "no such file: " FA_FILE F PUTS "   (try ls, or ls dna/small)" CR K 0 R
:FAL_DIR
  ! ! FA_FILE F PUTS " is a folder, not a file" CR K 0 R
:FAL_BIG
  ! ! FA_FILE F PUTS " is too big (3 MB at most)" CR K 0 R
:FAL_IO
  "disk read error" CR K 0 R

:FA_PARSE                           # the file at FA_SEQ -> its bases, in the same place
  FA_SEQ FA_SIZE F A FA_END T
  FA_SEQ FA_W T  K 0 FA_OTHER T  K 1 FA_BOL T  K 0 FA_TITLE STORE8
  FA_SEQ
:FAP_L                              # ( p )  the bases are written at FA_W, never past p
  D FA_END F ULT N FAP_E *
  D FETCH8                          # ( p ch )
  FA_BOL F N FAP_MID *
  D K 62 E FAP_HEAD *               # >
  D K 59 E FAP_HEAD *               # ;
:FAP_MID
  D K 10 E FA_BOL T
  D K 96 G U K 123 L P N FAP_UC *
  K 32 S                            # lower case -> upper case
:FAP_UC
  D K 85 E N FAP_U *
  ! K 84                            # U -> T
:FAP_U
  D FA_CODEOF C                     # ( p ch code )
  D K 0 L FAP_NB *
  FA_W F STORE8 !
  FA_W F K 1 A FA_W T
  K 1 A FAP_L B
:FAP_NB
  ! FA_ISIUPAC C FA_OTHER F A FA_OTHER T
  K 1 A FAP_L B
:FAP_HEAD                           # ( p ch )  a > or ; line; the first > line is the title
  K 62 E FA_TITLE FETCH8 N P N FAP_SKIP *
  D K 1 A FA_I T  K 0 FA_J T
:FAP_T
  FA_I F FA_END F ULT N FAP_SKIP *
  FA_I F FETCH8 D K 32 L FAP_TD *
  FA_TITLE FA_J F A STORE8
  K 0 FA_TITLE FA_J F A K 1 A STORE8
  FA_J F K 1 A D FA_J T K 76 G FAP_SKIP *
  FA_I F K 1 A FA_I T FAP_T B
:FAP_TD
  !
:FAP_SKIP                           # ( p )  on to the end of the line
  D FA_END F ULT N FAP_E *
  D FETCH8 K 10 E FAP_L *
  K 1 A FAP_SKIP B
:FAP_E
  ! FA_W F FA_SEQ S FA_LEN T R

:FA_CODEOF                          # (ch -- code | -1)
  D K 84 E FAC_T *
  D K 67 E FAC_C *
  D K 65 E FAC_A *
  D K 71 E FAC_G *
  ! K -1 R
:FAC_T
  ! K 0 R
:FAC_C
  ! K 1 R
:FAC_A
  ! K 2 R
:FAC_G
  ! K 3 R

:FA_ISIUPAC                         # (ch -- 0|1)
  &"RYSWKMBDHVN"
:FAI_L
  D FETCH8 N FAI_NO *
  U U FETCH8 E FAI_YES *
  K 1 A FAI_L B
:FAI_YES
  ! ! K 1 R
:FAI_NO
  ! ! K 0 R

:FA_REVCOMP                         # (--)
  K 0
:FAR_L                              # ( i )  FA_RC[i] = complement of FA_SEQ[len-1-i]
  D FA_LEN F L N FAR_E *
  FA_LEN F K 1 S U S FA_SEQ A FETCH8 K 2 X
  U FA_RC A STORE8
  K 1 A FAR_L B
:FAR_E
  ! R

:FA_CODON                           # (addr -- 0..63)
  D FETCH8 K 4 M U K 1 A FETCH8 A K 4 M Z K 2 A FETCH8 A R

:FA_PUTW                            # (n w --)
  U FA_DIGITS C S
:FAW_L
  D K 0 G N FAW_E *
  K 32 PUTC K 1 S FAW_L B
:FAW_E
  ! PUTN R

:FA_DIGITS                          # (n -- how many characters PUTN prints)
  D K 0 L Z ABS K 1 Z
:FAD_L                              # ( minus digits n )
  D K 9 G N FAD_E *
  K 10 V Z K 1 A Z FAD_L B
:FAD_E
  ! A R

:FA_CODE .string "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
.align 8
:FA_ARG1   .quad 0
:FA_ARG2   .quad 0
:FA_FILE   .quad 0
:FA_SIZE   .quad 0
:FA_LEN    .quad 0
:FA_OTHER  .quad 0
:FA_END    .quad 0
:FA_W      .quad 0
:FA_BOL    .quad 0
:FA_I      .quad 0
:FA_J      .quad 0
:FA_TITLE  .zero 80
:FA_ARGBUF .zero 256
