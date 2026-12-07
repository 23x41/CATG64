# ops.inc -- this machine's own 64 codons and what each one does, for
# codon.aa.  A game jumps over it at its start:
#   MAIN B  .include "ops.inc"  :MAIN
#
#   O_COUNT                        64, as a constant
#   O_CODON   (i --)               print codon i (they are in alphabetical order)
#   O_NAME    (i --)               print the opcode it is
#   O_NAMEAT  (i -- address)       that name, 8 bytes, space-padded
#   O_FIND    (addr -- i | -1)     the entry whose name is that word, case folded
#   O_FINDC   (addr -- i | -1)     the entry whose codon is those three letters
#   O_UPPER   (c -- c)             a lower-case letter folded up, anything else
#                                  left alone: AND 0x5F would fold FETCH8's 8
#                                  into a control character
#
# The tables come out of CODON_TO_OP in CATG64.py, so they are the same
# mapping the assembler and `codon` at the shell use, not a copy by hand.
.const O_COUNT 64
:O_CODON                           # (i --)
  K 3 M O_CODONS A
  D FETCH8 PUTC K 1 A D FETCH8 PUTC K 1 A FETCH8 PUTC R

:O_NAMEAT                          # (i -- address)
  K 8 M O_NAMES A R

:O_NAME                            # (i --)
  O_NAMEAT C
  K 8 O_LEFT T
:ON_L
  D FETCH8 D K 33 LT ON_END *
  PUTC K 1 A
  O_LEFT F K 1 S D O_LEFT T ON_L *
:ON_END
  ! ! R

:O_FIND                            # (word address -- i | -1)
  O_WORD T
  K 0 O_IX T
:OF_L
  O_IX F O_NAMEAT C O_WORD F O_MATCH C OF_GOT *
  O_IX F K 1 A D O_IX T O_COUNT LT OF_L *
  K -1 R
:OF_GOT
  O_IX F R

:O_MATCH                           # (name word -- flag)  the word against 8 bytes
  O_WB T O_NA T
:OM_L
  O_WB F FETCH8 D N OM_END *
  O_UPPER C
  O_NA F FETCH8 E N OM_NO *
  O_NA F K 1 A O_NA T
  O_WB F K 1 A O_WB T OM_L B
:OM_END
  !                                # the word ran out: the name must too
  O_NA F FETCH8 K 33 LT R
:OM_NO
  K 0 R

:O_UPPER                           # (c -- c)  only letters move
  D K 97 S K 26 ULT N OU_R *
  K 32 S
:OU_R
  R

:O_CODONS .string "AAAAACAAGAATACAACCACGACTAGAAGCAGGAGTATAATCATGATTCAACACCAGCATCCACCCCCGCCTCGACGCCGGCGTCTACTCCTGCTTGAAGACGAGGATGCAGCCGCGGCTGGAGGCGGGGGTGTAGTCGTGGTTTAATACTAGTATTCATCCTCGTCTTGATGCTGGTGTTTATTCTTGTTT"
:O_NAMES  .string "LIT     EQ      ADD     NOT     INT     STI     LIDT    CLI     OUTL    DIV     PICK    DUP     MUL     SAR     START   ULT     GETREG  SHR     SETREG  SHL     DROP    NEG     RDMSR   MOD     ROT     JNZ     LGDT    LTR     XOR     OVER    SWAP    STORE   FETCH16 STORE8  STORE16 FETCH8  STORE32 FETCH32 MOVE    INV     INW     OUTB    OUTW    INB     TOR     INL     RFROM   FILL    HALT    CTXSW   RET     UDIVMOD JZ      CPUID   WRMSR   SUB     WAIT    OR      AND     CALL    JMP     LT      GT      FETCH   "
.align 8
:O_LEFT .quad 0
:O_IX   .quad 0
:O_WORD .quad 0
:O_NA   .quad 0
:O_WB   .quad 0

:O_FINDC                           # (addr -- i | -1)  three letters -> which entry
  O_WORD T
  K 0 O_IX T
:OC_L
  O_IX F K 3 M O_CODONS A O_NA T
  K 0 O_LEFT T
:OC_B
  O_WORD F O_LEFT F A FETCH8 O_UPPER C
  O_NA F O_LEFT F A FETCH8 E N OC_N *
  O_LEFT F K 1 A D O_LEFT T K 3 LT OC_B *
  O_IX F R
:OC_N
  O_IX F K 1 A D O_IX T O_COUNT LT OC_L *
  K -1 R
