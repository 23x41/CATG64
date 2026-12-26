# genemap.inc -- levels for helix out of a gene, any gene:  games/helix FILE
#   MAIN B  .include "genemap.inc"  :MAIN
#
#   GM_OPEN  (-- ok)          load the DNA that ARGV names; not ok: it has said why. GM_NAME is its name
#   GM_OPENF (name -- ok)     the same, for a name the program has itself (a saved game's)
#   GM_BUILD (level --)       level 1, 2 or 3 as a map at GM_MAP: rows of characters, each
#                             ends with a 0, and an empty row after the last one
#
# The gene is read three ways: level 1 as it is in the file, level 2 as the other strand,
# level 3 from its middle on and round again.
#
#   its length       3 x 3 rooms up to 500 bases, then 4 x 4, 5 x 5 (1500), 6 x 6 (5000) and
#                    7 x 7 (20000 and more).  A room is 3 cells wide
#   its letters      the way through: from the first room a tunnel is dug on and on, T up,
#                    C right, A down, G left; where that is no way, the next letter's; at a
#                    dead end back to the last room that has one.  So every room is reached
#   G+C              the walls: 64 bases for each room, under 42 % membranes, under 56 %
#                    mitochondria, else DNA.  Where 24 bases have fewer than 8 G and C, the wall
#                    between two rooms falls in: a short cut
#   stop codons      the doors: 24 bases for each way through; is there a TAA, TAG or TGA
#                    in them, in any frame, it has a door
#   codons           what is in a room.  First letter C, A or G: a slow, a fast or a tough
#                    virus; T: none.  The second one says in which corner.  The third
#                    room and every third after it have antibodies, the ones after them health if
#                    the third letter is C or G
#
# The nucleus is the room at the end of the longest way; its door is the purple one.

.const GM_SEQ  0xA00000             # the bases, 2 MB at most
.const GM_MAX  0x200000
.const GM_MAP  0x908000             # 33 bytes a row
.const GM_DEEP 0x909000             # a room's steps from the first one, + 1; 0: not dug yet
.const GM_FROM 0x909200             # the room it was dug from
.const GM_LIST 0x909400             # the rooms in the order they were dug
.const GM_STR  33

:GM_OPEN
  ARGV GM_OPENF B
:GM_OPENF                           # (name -- ok)
  D GM_NAME Z STRLEN K 80 MIN K 1 A MOVE  GM_NAME      # the name, with the 0 at its end
:GO_W                               # the name ends at a space
  D FETCH8 K 32 G N GO_W1 *
  K 1 A GO_W B
:GO_W1
  K 0 Z STORE8
  GM_NAME FSFIND D N GO_NF *
  D FSSIZE D K 0 L GO_DIR *  GM_MAX G GO_BIG *
  D FSSIZE GM_SEQ A GM_END T
  GM_SEQ FSLOAD N GO_IO *
  GM_SEQ D GM_TO T  K 1
:GO_L                               # ( p line-begins )  letters to 0 1 2 3, in place; > lines are names
  U GM_END F L N GO_E *
  U FETCH8 K 62 E P GO_HEAD *
  D FETCH8                          # ( p letter )
  D K 10 E GO_EOL1 *
  K 0xDF P K 65 S                   # A is 0, small letters too
  D K 26 ULT N GO_NO *
  GM_CODE A FETCH8 D K 4 L N GO_NO *
  GM_TO F STORE8  GM_TO F K 1 A GM_TO T
  K 1 A K 0 GO_L B
:GO_NO
  ! K 1 A K 0 GO_L B
:GO_EOL1
  ! K 1 A K 1 GO_L B
:GO_HEAD                            # ( p )  to the end of the line
  D GM_END F L N GO_E1 *
  D FETCH8 K 10 E GO_EOL *
  K 1 A GO_HEAD B
:GO_EOL
  K 1 A K 1 GO_L B
:GO_E
  !
:GO_E1
  ! GM_TO F GM_SEQ S D GM_LEN T
  K 30 L GO_SHORT *
  K 1 R
:GO_NF
  ! "no such file: " GO_SAY B
:GO_DIR
  ! ! "a folder is not a gene: " GO_SAY B
:GO_BIG
  ! "too big (2 MB at most): " GO_SAY B
:GO_IO
  "disk read error: " GO_SAY B
:GO_SHORT
  "no 30 bases of DNA in it: "
:GO_SAY
  GM_NAME PUTS CR K 0 R

:GM_BASE                            # (i -- base)  0 T 1 C 2 A 3 G, of this level's reading
  GM_LEN F %
  GM_WAY F K 2 E GB_2 *
  GM_WAY F K 3 E N GB_1 *
  GM_LEN F K 1 > A GM_LEN F %
:GB_1
  GM_SEQ A FETCH8 R
:GB_2
  GM_LEN F K 1 S Z S GM_SEQ A FETCH8 K 2 X R

:GM_GC                              # (first n -- how many of them are G or C)
  GM_N T K 0
:GC_L                               # ( i sum )
  GM_N F N GC_E *
  GM_N F K 1 S GM_N T
  U GM_BASE C K 1 P A  Z K 1 A Z GC_L B
:GC_E
  Z ! R
:GM_STOP                            # (first -- flag)  a stop codon in 24 bases, in any frame?
  K 22 GM_N T
:GS_L                               # ( i )
  D GM_BASE C N N GS_N *            # T
  D K 1 A GM_BASE C D K 2 E GS_A *  # TA
  K 3 E N GS_N *                    # TG
  D K 2 A GM_BASE C K 2 E GS_Y *    # TGA
  GS_N B
:GS_A
  ! D K 2 A GM_BASE C K 2 P GS_Y *  # TAA, TAG
:GS_N
  K 1 A GM_N F K 1 S D GM_N T GS_L *
  ! K 0 R
:GS_Y
  ! K 1 R

:GM_BUILD
  GM_WAY T
  GM_LEN F D K 500 G Z D K 1500 G Z D K 5000 G Z K 20000 G A A A K 3 A GM_SIDE T
  GM_LOOKS C GM_DIG C GM_CARVE C GM_FILL B

:GM_DIG                             # the way through
  GM_DEEP K 512 K 0 FILL
  K 1 GM_DEEP T  K 0 GM_LIST T  K 1 GM_COUNT T  K 0 GM_AT T  K 0 GM_CUR T
:GD_L
  GM_AT F GM_BASE C GM_DIR T  GM_AT F K 1 A GM_AT T
  K 4
:GD_D                               # ( ways left to try )
  D N GD_BACK *
  GM_CUR F GM_DIR F GM_NEXT C D K 0 L GD_NO *
  D K 3 < GM_DEEP A F GD_NO *
  GM_CUR F U K 3 < GM_FROM A T      # ( left room )
  GM_CUR F K 3 < GM_DEEP A F K 1 A U K 3 < GM_DEEP A T
  D GM_COUNT F K 3 < GM_LIST A T  GM_COUNT F K 1 A GM_COUNT T
  GM_CUR T ! GD_L B
:GD_NO
  ! GM_DIR F K 1 A K 3 P GM_DIR T K 1 S GD_D B
:GD_BACK
  ! GM_CUR F N GD_E *
  GM_CUR F K 3 < GM_FROM A F GM_CUR T GD_L B
:GD_E                               # the nucleus: the deepest room, the first of them
  K 0 GM_NUC T K 0
:GD_M
  D GM_SIDE F D M L N GD_ME *
  D K 3 < GM_DEEP A F GM_NUC F K 3 < GM_DEEP A F G N GD_MN *
  D GM_NUC T
:GD_MN
  K 1 A GD_M B
:GD_ME
  ! R
:GM_NEXT                            # (room direction -- room | -1)
  D K 0 E GN_U *  D K 1 E GN_R *  K 2 E GN_D *
  D GM_SIDE F % N GN_NO *  K 1 S R
:GN_U  ! D GM_SIDE F L GN_NO *  GM_SIDE F S R
:GN_R  ! D GM_SIDE F % K 1 A GM_SIDE F E GN_NO *  K 1 A R
:GN_D  GM_SIDE F A D GM_SIDE F D M L GN_OK *
:GN_NO
  ! K -1
:GN_OK
  R

:GM_CARVE
  GM_SIDE F K 2 < K 1 A GM_W T
  GM_MAP GM_W F K 1 A GM_STR M K 0 FILL
  K 0
:CR_W                               # ( cell )  walls, all of the kind of their room
  D GM_W F D M L N CR_R0 *
  D GM_W F % GM_X T  D GM_W F V GM_Y T
  GM_Y F K 2 > GM_SIDE F K 1 S MIN GM_SIDE F M  GM_X F K 2 > GM_SIDE F K 1 S MIN  A
  K 3 < GM_LOOK A F GM_PUT C
  K 1 A CR_W B
:CR_R0
  ! K 0
:CR_R                               # ( room )  hollow, and the ways to the right and down
  D GM_SIDE F D M L N CR_E *
  D GM_PLACE C
  K 9
:CR_H                               # ( room left )
  K 1 S D K 3 V K 1 S GM_CY F A GM_Y T  D K 3 % K 1 S GM_CX F A GM_X T  K 46 GM_PUT C
  D CR_H *
  !
  D K 0 CR_WAY C  D K 1 CR_WAY C
  K 1 A CR_R B
:CR_E
  ! R
:CR_WAY                             # (room 0 right | 1 down --)
  GM_DN T D GM_A T
  GM_DN F K 1 A GM_NEXT C D K 0 L CW_NO *  GM_B T
  GM_A F K 1 < GM_DN F A GM_LEN F M GM_SIDE F D M K 1 < V GM_AT T            # its 24 bases
  GM_A F K 3 < GM_FROM A F GM_B F E  GM_A F N N P                            # dug that way?
  GM_B F K 3 < GM_FROM A F GM_A F E  GM_B F N N P  O CW_DUG *
  GM_A F GM_NUC F E GM_B F GM_NUC F E O CW_R *
  GM_AT F K 24 GM_GC C K 8 L N CW_R *
:CW_DUG
  GM_A F GM_PLACE C
  GM_CX F K 2 GM_DN F N M A GM_X T  GM_CY F K 2 GM_DN F M A GM_Y T
  GM_A F GM_NUC F E GM_B F GM_NUC F E O CW_N *
  GM_AT F GM_STOP C CW_DOOR *
  K 46 GM_PUT B
:CW_DOOR  K 'D' GM_PUT B
:CW_N     K 'N' GM_PUT B
:CW_NO
  !
:CW_R
  R
:GM_PUT                             # (character --)  at GM_X GM_Y
  GM_Y F GM_STR M GM_X F A GM_MAP A STORE8 R
:GM_PLACE                           # (room --)  its middle to GM_CX GM_CY
  D GM_SIDE F % K 2 < K 2 A GM_CX T  GM_SIDE F V K 2 < K 2 A GM_CY T R
:GM_LOOKS                           # (--)  every room's wall
  K 0
:GL_L
  D GM_SIDE F D M L N CR_E *
  D GM_ROOM C K 64 GM_GC C
  D K 26 G Z K 35 G A K 3 < GM_WALLS A F U K 3 < GM_LOOK A T
  K 1 A GL_L B
:GM_ROOM  GM_LEN F M GM_SIDE F D M V R      # (room -- the first of its bases)

:GM_FILL                            # you, the bases, the nucleus, and the rest
  K 5 GM_THN T                      # things so far
  K 0 GM_PLACE C
  GM_CX F GM_X T GM_CY F GM_Y T  GM_LIST K 8 A F K 1 E K 62 K 118 GM_PICK C GM_PUT C
  GM_NUC F GM_PLACE C  GM_CX F GM_X T GM_CY F GM_Y T  K 'X' GM_PUT C
  K 0 GM_J T  K 1
:GF_L                               # ( place in the list )
  D GM_COUNT F L N CR_E *
  D K 3 < GM_LIST A F D GM_A T
  GM_NUC F E GF_SKIP *
  GM_A F GM_PLACE C
  K 0
:GF_B                               # is it one of the four rooms with a base?
  D K 1 A GM_COUNT F K 2 S M K 5 V GM_J F E GF_BASE *
  K 1 A D K 4 L GF_B *
  ! GF_V B
:GF_BASE
  GM_CX F GM_X T GM_CY F GM_Y T
  GM_ACGT A FETCH8 GM_PUT C
:GF_V
  GM_A F GM_ROOM C GM_AT T
  GM_AT F K 1 A GM_BASE C  D K 1 P K 1 < K 1 S GM_DX T  K 1 > K 1 < K 1 S GM_DY T    # the corner
  GM_AT F GM_BASE C D N GF_NOV *
  GM_CX F GM_DX F A GM_X T GM_CY F GM_DY F A GM_Y T
  K 48 A GM_THING C GF_I B
:GF_NOV
  !
:GF_I
  GM_CX F GM_DX F S GM_X T GM_CY F GM_DY F S GM_Y T
  GM_J F K 3 % D K 2 E GF_AMMO *
  N  GM_AT F K 2 A GM_BASE C K 1 P  P  GM_J F N N P N GF_N *
  K 'h' GM_THING C GF_N B
:GF_AMMO
  ! K 'a' GM_THING C
:GF_N
  GM_J F K 1 A GM_J T K 1 A GF_L B
:GF_SKIP
  K 1 A GF_L B
:GM_THING                           # (character --)  64 fit on a level
  GM_THN F K 64 L N GT_NO *
  GM_THN F K 1 A GM_THN T GM_PUT B
:GT_NO
  ! R
:GM_PICK                            # (flag a b -- a | b)
  @ GP_A *
  Z ! R
:GP_A
  ! R

.align 8
:GM_WALLS .quad 35 37 38            # # membrane  % mitochondria  & DNA
:GM_LOOK  .zero 392
:GM_LEN   .quad 0
:GM_WAY   .quad 1
:GM_SIDE  .quad 3
:GM_N     .quad 0
:GM_AT    .quad 0
:GM_CUR   .quad 0
:GM_DIR   .quad 0
:GM_COUNT .quad 0
:GM_NUC   .quad 0
:GM_W     .quad 0
:GM_X     .quad 0
:GM_Y     .quad 0
:GM_CX    .quad 0
:GM_CY    .quad 0
:GM_A     .quad 0
:GM_B     .quad 0
:GM_DN    .quad 0
:GM_J     .quad 0
:GM_DX    .quad 0
:GM_DY    .quad 0
:GM_THN   .quad 0
:GM_ACGT  .byte "ACGT"
:GM_CODE  .byte 2 9 1 9 9 9 3 9 9 9 9 9 9 9 9 9 9 9 9 0 0 9 9 9 9 9     # A C G T U
:GM_NAME  .zero 88
.align 8
:GM_END   .quad 0
:GM_TO    .quad 0
