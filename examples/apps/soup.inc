# soup.inc -- a genome run as a program, and kept from doing any harm: the stack
# machine that the evolution tank, the core war and the breeder all share.
#
# A genome is a row of cells, one codon each (0..63, in alphabetical order: AAA is 0,
# TTT is 63), and every codon is an opcode of this machine.  The 34 that are only
# arithmetic, stack and jumps run here, on a stack of the host's choosing; the other 30
# -- memory, ports, the CPU's own -- mean whatever the host makes of them, because a
# genome running loose must never be allowed near the kernel.
#
#   SO_RUN   (codon --)      run it.  SO_HANDLED 0: it is the host's, and the host
#                            calls its own word for it.  SO_STALL 1: too few on the
#                            stack, or the jump had nowhere to go; nothing happened
#   SO_PUSH  (v --)          the stack at SO_ST, SO_SN deep (SO_SMAX at most)
#   SO_POP   (-- v)          0 and a stall when it is empty
#   SO_AT    (i -- v)        SO_PUT (v i --)
#   SO_WRAP  (off -- off')   an offset folded into 0..SO_LEN-1, negatives included
#   SO_CELL  (off -- codon)  a cell of the genome at SO_ORG in the host's array SO_MEMA
#   SO_SETC  (codon off --)
#   SO_NEXT  (-- codon)      the cell at SO_IP; SO_IP steps on
#   SO_RND   (n -- 0..n-1)   dice, from SO_SEED (the same seed, the same run)
#   SO_HASH  (org n -- h)    16 bits of a genome: two the same hash the same
#   SO_LET   (codon k -- ch) a letter of a codon: k 0, 1 or 2
#   SO_NAME  (codon -- addr) the opcode's name, 8 letters, blank-filled
#
# The host sets SO_MEMA SO_ORG SO_LEN SO_IP SO_ST SO_SN SO_RSA SO_RN before a step and
# reads SO_SN SO_RN SO_IP after it.  tests/tanktest.py holds the tables here equal to
# OPDEF in CATG64.py, so they cannot drift from the assembler.

.const SO_SMAX 16                   # the data stack of a genome
.const SO_RMAX 8                    # and its return stack

:SO_RUN                             # (codon --)
  K 1 SO_HANDLED T  K 0 SO_STALL T
  D SO_NEEDS A FETCH8  SO_SN F G SO_RU_S *
  K 3 < SO_ACTS A F C R
:SO_RU_S
  ! K 1 SO_STALL T R
:SO_HOST                            # the host's business, not the core's
  K 0 SO_HANDLED T R

:SO_PUSH                            # (v --)
  SO_SN F SO_SMAX GE SO_PU_F *
  SO_SN F K 3 < SO_ST F A T
  SO_SN F K 1 A SO_SN T R
:SO_PU_F
  ! K 1 SO_STALL T R
:SO_POP                             # (-- v)
  SO_SN F N SO_PO_E *
  SO_SN F K 1 S D SO_SN T K 3 < SO_ST F A F R
:SO_PO_E
  K 1 SO_STALL T K 0 R
:SO_AT                              # (i -- v)
  K 3 < SO_ST F A F R
:SO_PUT                             # (v i --)
  K 3 < SO_ST F A T R

:SO_WRAP                            # (off -- off')
  SO_LEN F % SO_LEN F A SO_LEN F % R
:SO_CELL                            # (off -- codon)
  SO_WRAP C SO_ORG F A SO_MEMA F A FETCH8 R
:SO_SETC                            # (codon off --)
  SO_WRAP C SO_ORG F A SO_MEMA F A STORE8 R
:SO_NEXT                            # (-- codon)
  SO_IP F SO_CELL C
  SO_IP F K 1 A SO_WRAP C SO_IP T R

:SO_RND                             # (n -- 0..n-1)
  SO_SEED F K 6364136223846793005 M K 1442695040888963407 A D SO_SEED T
  K 33 SHR Z % R

:SO_HASH                            # (org n -- h)   FNV-1a, folded to 16 bits
  SO_HN T  SO_HO T
  K 2166136261 SO_H T  K 0 SO_HI T
:SO_HA_L
  SO_HI F SO_HN F GE SO_HA_E *
  SO_H F  SO_HI F SO_HO F A SO_MEMA F A FETCH8  XOR
  K 16777619 M K 0xFFFFFFFF P SO_H T
  SO_HI F K 1 A SO_HI T SO_HA_L B
:SO_HA_E
  SO_H F D K 16 SHR XOR K 0xFFFF P R

:SO_LET                             # (codon k -- ch)
  K 2 Z S K 2 M                       # (codon shift)   k 0 -> 4, 1 -> 2, 2 -> 0
  SHR K 3 P &"ACGT" A FETCH8 R

:SO_NAME                            # (codon -- addr)
  K 3 < SO_NAMES A R

# ---------------------------------------------------------------------
# the 29 that are only the stack, and the 5 jumps
# ---------------------------------------------------------------------
:SO_LIT                             # its number is the next cell of the genome
  SO_NEXT C SO_PUSH C R
:SO_DUP
  SO_SN F K 1 S SO_AT C SO_PUSH C R
:SO_DROP
  SO_SN F K 1 S SO_SN T R
:SO_SWAP
  SO_SN F K 1 S SO_I T  SO_I F K 1 S SO_J T
  SO_I F SO_AT C  SO_J F SO_AT C
  SO_I F SO_PUT C  SO_J F SO_PUT C R
:SO_OVER
  SO_SN F K 2 S SO_AT C SO_PUSH C R
:SO_ROT                             # (a b c -- b c a)
  SO_SN F K 1 S SO_I T  SO_I F K 1 S SO_J T  SO_J F K 1 S SO_M T
  SO_I F SO_AT C  SO_J F SO_AT C  SO_M F SO_AT C      # ( c b a )
  SO_I F SO_PUT C                                     # a on top
  SO_M F SO_PUT C                                     # b at the bottom of the three
  SO_J F SO_PUT C R                                   # c in the middle
:SO_PICK
  SO_POP C
  D K 0 L SO_PI_F *
  D SO_SN F GE SO_PI_F *
  SO_SN F K 1 S Z S SO_AT C SO_PUSH C R
:SO_PI_F
  ! K 1 SO_STALL T R
:SO_TOR
  SO_RN F SO_RMAX GE SO_TR_F *
  SO_POP C  SO_RN F K 3 < SO_RSA F A T
  SO_RN F K 1 A SO_RN T R
:SO_TR_F
  K 1 SO_STALL T R
:SO_RFROM
  SO_RN F N SO_RF_F *
  SO_RN F K 1 S D SO_RN T K 3 < SO_RSA F A F SO_PUSH C R
:SO_RF_F
  K 1 SO_STALL T R
:SO_ADD
  SO_POP C SO_POP C A SO_PUSH C R
:SO_SUB
  SO_POP C SO_POP C Z S SO_PUSH C R
:SO_MUL
  SO_POP C SO_POP C M SO_PUSH C R
:SO_DIV
  SO_POP C SO_POP C Z
  D N SO_DV_Z *
  V SO_PUSH C R
:SO_DV_Z
  ! ! K 0 SO_PUSH C R
:SO_MOD
  SO_POP C SO_POP C Z
  D N SO_MD_Z *
  % SO_PUSH C R
:SO_MD_Z
  ! ! K 0 SO_PUSH C R
:SO_UDIVMOD
  SO_POP C SO_POP C Z
  D N SO_UD_Z *
  UDIVMOD Z SO_PUSH C SO_PUSH C R
:SO_UD_Z
  ! ! K 0 SO_PUSH C K 0 SO_PUSH C R
:SO_NEG
  SO_POP C NEG SO_PUSH C R
:SO_AND
  SO_POP C SO_POP C P SO_PUSH C R
:SO_OR
  SO_POP C SO_POP C O SO_PUSH C R
:SO_XOR
  SO_POP C SO_POP C XOR SO_PUSH C R
:SO_INV
  SO_POP C INV SO_PUSH C R
:SO_SHL
  SO_POP C K 63 P SO_POP C Z < SO_PUSH C R
:SO_SHR
  SO_POP C K 63 P SO_POP C Z SHR SO_PUSH C R
:SO_SAR
  SO_POP C K 63 P SO_POP C Z SAR SO_PUSH C R
:SO_EQ
  SO_POP C SO_POP C E SO_PUSH C R
:SO_LT
  SO_POP C SO_POP C Z L SO_PUSH C R
:SO_GT
  SO_POP C SO_POP C Z G SO_PUSH C R
:SO_ULT
  SO_POP C SO_POP C Z ULT SO_PUSH C R
:SO_NOT
  SO_POP C N SO_PUSH C R
:SO_START
  R
:SO_JMP                             # (addr --)   inside the genome, and nowhere else
  SO_POP C SO_WRAP C SO_IP T R
:SO_JZ                              # (flag addr --)
  SO_POP C SO_POP C N SO_JZ_Y *
  ! R
:SO_JZ_Y
  SO_WRAP C SO_IP T R
:SO_JNZ                             # (flag addr --)
  SO_POP C SO_POP C SO_JN_Y *
  ! R
:SO_JN_Y
  SO_WRAP C SO_IP T R
:SO_CALL                            # (addr --)
  SO_RN F SO_RMAX GE SO_CA_F *
  SO_POP C SO_WRAP C
  SO_IP F SO_RN F K 3 < SO_RSA F A T
  SO_RN F K 1 A SO_RN T
  SO_IP T R
:SO_CA_F
  K 1 SO_STALL T R
:SO_RET
  SO_RN F N SO_RE_F *
  SO_RN F K 1 S D SO_RN T K 3 < SO_RSA F A F SO_WRAP C SO_IP T R
:SO_RE_F
  K 1 SO_STALL T R

.align 8
# how many the opcode wants on the stack, AAA first (the host's own are in here too)
:SO_NEEDS
.byte 0 2 2 1 0 0 0 0 0 2 1 1 2 2 0 2     # AAA LIT, AAC EQ, AAG ADD, AAT NOT, ACA INT ...
.byte 0 2 0 2 1 1 0 2 3 2 0 0 2 2 2 2     # CAA GETREG ...
.byte 1 2 2 1 0 0 2 1 0 0 0 1 1 0 0 1     # GAA FETCH16 ...
.byte 0 0 0 2 2 0 0 2 0 2 2 1 1 2 2 1     # TAA HALT ...
.align 8
# the core's word for it, or SO_HOST
:SO_ACTS
.quad SO_LIT     SO_EQ      SO_ADD     SO_NOT      # AAA LIT  AAC EQ  AAG ADD  AAT NOT
.quad SO_HOST    SO_HOST    SO_HOST    SO_HOST     # ACA INT  ACC STI  ACG LIDT  ACT CLI
.quad SO_HOST    SO_DIV     SO_PICK    SO_DUP      # AGA OUTL  AGC DIV  AGG PICK  AGT DUP
.quad SO_MUL     SO_SAR     SO_START   SO_ULT      # ATA MUL  ATC SAR  ATG START  ATT ULT
.quad SO_HOST    SO_SHR     SO_HOST    SO_SHL      # CAA GETREG  CAC SHR  CAG SETREG  CAT SHL
.quad SO_DROP    SO_NEG     SO_HOST    SO_MOD      # CCA DROP  CCC NEG  CCG RDMSR  CCT MOD
.quad SO_ROT     SO_JNZ     SO_HOST    SO_HOST     # CGA ROT  CGC JNZ  CGG LGDT  CGT LTR
.quad SO_XOR     SO_OVER    SO_SWAP    SO_HOST     # CTA XOR  CTC OVER  CTG SWAP  CTT STORE
.quad SO_HOST    SO_HOST    SO_HOST    SO_HOST     # GAA FETCH16  GAC STORE8  GAG STORE16  GAT FETCH8
.quad SO_HOST    SO_HOST    SO_HOST    SO_INV      # GCA STORE32  GCC FETCH32  GCG MOVE  GCT INV
.quad SO_HOST    SO_HOST    SO_HOST    SO_HOST     # GGA INW  GGC OUTB  GGG OUTW  GGT INB
.quad SO_TOR     SO_HOST    SO_RFROM   SO_HOST     # GTA TOR  GTC INL  GTG RFROM  GTT FILL
.quad SO_HOST    SO_HOST    SO_RET     SO_UDIVMOD  # TAA HALT  TAC CTXSW  TAG RET  TAT UDIVMOD
.quad SO_JZ      SO_HOST    SO_HOST    SO_SUB      # TCA JZ  TCC CPUID  TCG WRMSR  TCT SUB
.quad SO_HOST    SO_OR      SO_AND     SO_CALL     # TGA WAIT  TGC OR  TGG AND  TGT CALL
.quad SO_JMP     SO_LT      SO_GT      SO_HOST     # TTA JMP  TTC LT  TTG GT  TTT FETCH
.align 8
:SO_NAMES .string "LIT     EQ      ADD     NOT     INT     STI     LIDT    CLI     OUTL    DIV     PICK    DUP     MUL     SAR     START   ULT     GETREG  SHR     SETREG  SHL     DROP    NEG     RDMSR   MOD     ROT     JNZ     LGDT    LTR     XOR     OVER    SWAP    STORE   FETCH16 STORE8  STORE16 FETCH8  STORE32 FETCH32 MOVE    INV     INW     OUTB    OUTW    INB     TOR     INL     RFROM   FILL    HALT    CTXSW   RET     UDIVMOD JZ      CPUID   WRMSR   SUB     WAIT    OR      AND     CALL    JMP     LT      GT      FETCH   "
.align 8
:SO_MEMA    .quad 0
:SO_ORG     .quad 0
:SO_LEN     .quad 1
:SO_IP      .quad 0
:SO_ST      .quad 0
:SO_SN      .quad 0
:SO_RSA     .quad 0
:SO_RN      .quad 0
:SO_STALL   .quad 0
:SO_HANDLED .quad 1
:SO_SEED    .quad 1
:SO_I       .quad 0
:SO_J       .quad 0
:SO_M       .quad 0
:SO_H       .quad 0
:SO_HI      .quad 0
:SO_HO      .quad 0
:SO_HN      .quad 0
