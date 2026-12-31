# g3d.inc -- solid 3-D for programs: triangles, balls and rods with a depth
# buffer, light and fog, drawn into a picture in memory and shown with BLIT.
#   MAIN B  .include "g3d.inc"  :MAIN
#
# Numbers are fixed point, 65536 = 1.  x is right, y up, z ahead.  A turn is
# 1024: yaw turns right, pitch looks up, roll leans right.  A colour is
# 0xRRGGBB; 0x1RRGGBB glows (no light falls on it, only fog).
#
#   G3_INIT   (mem w h --)   first.  The picture is w x h at most (lower is faster) and is
#                            stretched over the screen.  mem: 0x72010 + 8*w*h bytes of yours
#   G3_CORES  (--)           after G3_INIT: all of the machine's processor cores fill the picture
#                            (with one core nothing changes).  Then what is drawn is in G3_VIEW
#                            only after G3_DONE (--), which G3_SHOW does itself
#   G3_BEGIN  (--)           a new frame: the background from G3_TOP down to G3_LOW
#   G3_SHOW   (--)           the frame onto the screen; the lowest G3_KEEP pixels stay yours
#   G3_CAMERA (x y z yaw pitch roll --)      where you are and look
#   G3_PLACE  (x y z yaw pitch roll size --) where the next things are; their own x y z
#                            are turned, times size, and moved there
#   G3_WORLD  (--)           their x y z are the world's again
#   G3_MESH   (mesh --)      .quad points faces, x y z of each point,
#                            then .dword a b c colour of each face
#   G3_POINT  (x y z -- i)   or point by point (4093 after each PLACE or WORLD) ...
#   G3_TRI    (a b c rgb --) ... and a triangle of three.  From its front a b c go
#                            counterclockwise; the back is not drawn unless G3_BOTH is 1
#   G3_BALL   (x y z r rgb --)               lit from the top left of the picture
#   G3_ROD    (x y z x y z r rgb --)         a round bar from one place to the other
#   G3_LIGHT  (x y z --)     the direction the light comes from.  G3_AMB, 0..256, is what
#                            the dark side gets
#   G3_FOG    (near far rgb --)  things fade into rgb; past far they are not drawn.  far 0: none
#   G3_SIN    (a -- s)   G3_COS (a -- s)   G3_SQRT (n -- root)
#   G3_DIM    (rgb n -- rgb)  n/256 of it    G3_MIX (rgb rgb2 n -- rgb)  n/256 of the way to rgb2
#
# How: a point goes through one 3 x 3 matrix (object and camera together) and
# is divided by its depth.  A triangle that reaches behind you is cut at
# G3_NEAR.  Each is filled row by row; 1/depth is linear across the picture,
# so it is added up from pixel to pixel, and the depth buffer holds the
# nearest so far.  Light and fog are worked out once a triangle.
# The picture's own words are G3_W, G3_H (size) and G3_VIEW (pixels, a row
# after the other, 4 bytes each); G3_LENS is the zoom (205 = 64 degrees).

.const G3_NEAR 16384                # a quarter: nothing nearer is drawn
.const G3_MAXV 4094                 # points; two more are for cutting
.const G3_ONEZ 0x200000000000       # 2^45: 1/depth in the depth buffer, below 2^32

:G3_INIT                            # (mem w h --)
  G3_MH T G3_MW T  K 0 G3_JOBS T  K 15 A K -16 P
  D G3_SINT T
  D K 0x2000 A G3_BT T              # the ball
  D K 0x12000 A G3_ROWB T           # rows stretched for BLIT
  D K 0x32000 A G3_VT T             # points, 64 bytes each: x y z, on the picture x y, 1/depth
  K 0x72000 A G3_ZB T
  G3_MW F G3_MH F M K 2 < G3_OFF T  # from a pixel's depth to its colour
  G3_ZB F G3_OFF F A G3_VIEW T
  G3_SINES C  G3_BALLT C
  K -2 K 3 K -2 G3_LIGHT C
  K 0 K 0 K 0 K 0 K 0 K 0 G3_CAMERA C
  G3_FIT B

:G3_FIT                             # how big a dot is, and where the picture goes
  GWIDTH G3_SW T  GHEIGHT G3_SH T
  G3_SW F G3_MW F A K 1 S G3_MW F V
  G3_SH F G3_KEEP F S G3_MH F A K 1 S G3_MH F V
  MAX K 1 MAX K 6 MIN G3_SC T
  G3_SW F G3_SC F V G3_MW F MIN K 1 MAX G3_W T
  G3_SH F G3_KEEP F S G3_SC F V G3_MH F MIN K 1 MAX G3_H T
  G3_SW F G3_W F G3_SC F M S K 1 > G3_XO T
  G3_SH F G3_KEEP F S G3_H F G3_SC F M S K 0 MAX K 1 > G3_YO T
  G3_W F K 2 < G3_PIT T
  G3_W F K 7 < G3_CX T  G3_H F K 7 < G3_CY T
  G3_W F G3_LENS F M G3_P T
  K 0 K 0 G3_SW F G3_SH F G3_KEEP F S K 0 FILLRECT
  K 1 G3_NEW T R                    # a program that keeps rows draws them again when this is 1

:G3_BEGIN
  GWIDTH G3_SW F E GHEIGHT G3_SH F E P G3_BE_S *
  G3_FIT C
:G3_BE_S
  G3_W F G3_LENS F M G3_P T
  G3_ZB F G3_PIT F G3_H F M K 0 FILL
  G3_WORLD C  K 0 G3_JN T
  G3_VIEW F  K 0
:G3_BE_R                            # ( p row )
  D G3_H F L N G3_BE_E *
  G3_TOP F G3_LOW F K 2 ' K 8 < G3_H F V G3_MIX C  K 2 ' STORE32
  K 4
:G3_BE_D                            # ( p row n )  n bytes of the row are done: twice as many
  D G3_PIT F L N G3_BE_N *
  K 2 ' D K 2 ' A  G3_PIT F K 3 ' S K 3 ' MIN MOVE
  K 1 < G3_BE_D B
:G3_BE_N
  !  Z G3_PIT F A Z  K 1 A G3_BE_R B
:G3_BE_E
  ! ! R

:G3_SHOW
  G3_DONE C
  G3_SC F K 1 E G3_SH_1 *
  G3_VIEW F  K 0
:G3_SH_R                            # ( src row )
  D G3_H F L N G3_SH_E *
  G3_ROWB F G3_SRP T
  U D G3_PIT F A G3_SRE T           # ( src row s )
:G3_SH_P
  D FETCH32 D K 32 < O              # ( src row s two-pixels )
  K 0
:G3_SH_2                            # ( .. two i )
  U U K 3 < G3_SRP F A T
  K 1 A D K 1 < G3_SC F L G3_SH_2 *
  ! !
  G3_SRP F G3_SC F K 2 < A G3_SRP T
  K 4 A D G3_SRE F L G3_SH_P *
  !
  K 1
:G3_SH_C                            # ( src row i )  the same row again
  D G3_SC F L N G3_SH_B *
  G3_ROWB F D K 2 ' G3_PIT F M G3_SC F M A G3_PIT F G3_SC F M MOVE
  K 1 A G3_SH_C B
:G3_SH_B
  !
  G3_ROWB F G3_XO F K 2 ' G3_SC F M G3_YO F A  G3_W F G3_SC F M  G3_SC F BLIT
  Z G3_PIT F A Z K 1 A G3_SH_R B
:G3_SH_E
  ! ! R
:G3_SH_1
  G3_VIEW F G3_XO F G3_YO F G3_W F G3_H F BLIT R

# ---------------------------------------------------------------------
# where things are
# ---------------------------------------------------------------------
:G3_BASIS                           # (yaw pitch roll m --)  its right, up and ahead, three rows
  G3_BM T
  D G3_SIN C G3_SR T G3_COS C G3_CR T
  D G3_SIN C G3_SP T G3_COS C G3_CP T
  D G3_SIN C G3_SY T G3_COS C G3_CY1 T
  G3_SY F G3_SP F G3_MUL C ~ G3_UX T       # up, before the roll; right is (cos yaw, 0, -sin yaw)
  G3_CY1 F G3_SP F G3_MUL C ~ G3_UZ T
  G3_CR F G3_CY1 F G3_MUL C  G3_SR F G3_UX F G3_MUL C S  G3_BM F T
  G3_SR F G3_CP F G3_MUL C ~  G3_BM F K 8 A T
  G3_CR F G3_SY F G3_MUL C ~  G3_SR F G3_UZ F G3_MUL C S  G3_BM F K 16 A T
  G3_SR F G3_CY1 F G3_MUL C  G3_CR F G3_UX F G3_MUL C A  G3_BM F K 24 A T
  G3_CR F G3_CP F G3_MUL C  G3_BM F K 32 A T
  G3_CR F G3_UZ F G3_MUL C  G3_SR F G3_SY F G3_MUL C S  G3_BM F K 40 A T
  G3_SY F G3_CP F G3_MUL C  G3_BM F K 48 A T
  G3_SP F G3_BM F K 56 A T
  G3_CY1 F G3_CP F G3_MUL C  G3_BM F K 64 A T R
:G3_MUL
  M K 16 SAR R

:G3_CAMERA                          # (x y z yaw pitch roll --)
  G3_CM G3_BASIS C
  G3_EZ T G3_EY T G3_EX T
  G3_SUN C
:G3_WORLD
  K 0 G3_NV T  K 65536 G3_SIZE T
  G3_CM G3_M K 72 MOVE
  K 0 K 0 K 0 G3_AT B

:G3_PLACE                           # (x y z yaw pitch roll size --)
  G3_SIZE T
  G3_OM G3_BASIS C
  K 0 G3_NV T
  K 0
:G3_PL_L                            # ( i )  the camera's rows times the object's
  D K 9 L N G3_PL_E *
  D K 3 % K 24 M G3_OM A D F G3_PX T D K 8 A F G3_PY T K 16 A F G3_PZ T
  D K 3 V K 24 M G3_CM A G3_ROW3 C  G3_SIZE F G3_MUL C
  U K 3 < G3_M A T
  K 1 A G3_PL_L B
:G3_PL_E
  !
:G3_AT                              # (x y z --)  and the move
  G3_EZ F S G3_PZ T G3_EY F S G3_PY T G3_EX F S G3_PX T
  G3_CM G3_ROW3 C G3_TX T
  G3_CM K 24 A G3_ROW3 C G3_TY T
  G3_CM K 48 A G3_ROW3 C G3_TZ T R

:G3_ROW3                            # (row -- v)  a row of a matrix times G3_PX PY PZ
  D F G3_PX F M  U K 8 A F G3_PY F M A  Z K 16 A F G3_PZ F M A  K 16 SAR R

:G3_PUT                             # (x y z rec --)  through the matrix
  G3_R T G3_PZ T G3_PY T G3_PX T
  G3_M G3_ROW3 C G3_TX F A  G3_R F T
  G3_M K 24 A G3_ROW3 C G3_TY F A  G3_R F K 8 A T
  G3_M K 48 A G3_ROW3 C G3_TZ F A  G3_R F K 16 A T R

:G3_PROJ                            # (rec --)  onto the picture, in 1/256 of a pixel
  G3_R T
  G3_R F K 16 A F
  D G3_NEAR L G3_PJ_N *
  D G3_R F F G3_P F M Z V G3_CX F A  G3_R F K 24 A T
  D G3_R F K 8 A F G3_P F M Z V G3_CY F Z S  G3_R F K 32 A T
  G3_ONEZ Z V G3_R F K 40 A T R
:G3_PJ_N
  ! R

:G3_REC                             # (i -- rec)
  K 6 < G3_VT F A R

:G3_POINT                           # (x y z -- i)
  G3_NV F G3_REC C G3_PUT C
  G3_R F G3_PROJ C
  G3_NV F D K 1 A K 4093 MIN G3_NV T R

:G3_MESH                            # (mesh --)
  K 0 G3_NV T
  D F G3_MN T  D K 8 A F G3_MF T  K 16 A
:G3_ME_P                            # ( p )
  G3_MN F N G3_ME_F *
  D F U K 8 A F K 2 ' K 16 A F G3_POINT C !
  K 24 A  G3_MN F K 1 S G3_MN T G3_ME_P B
:G3_ME_F
  G3_MF F N G3_ME_E *
  D FETCH32 U K 4 A FETCH32 K 2 ' K 8 A FETCH32 K 3 ' K 12 A FETCH32 G3_TRI C
  K 16 A  G3_MF F K 1 S G3_MF T G3_ME_F B
:G3_ME_E
  ! R

# ---------------------------------------------------------------------
# a triangle
# ---------------------------------------------------------------------
:G3_TRI                             # (a b c rgb --)
  G3_C T
  G3_REC C G3_V2 T G3_REC C G3_V1 T G3_REC C G3_V0 T
  K 0 G3_LIT T
  G3_V0 F K 16 A F G3_V1 F K 16 A F G3_V2 F K 16 A F       # ( z0 z1 z2 )
  U U A K 3 ' A K 3 V G3_Z T
  G3_NEAR L Z G3_NEAR L A Z G3_NEAR L A                    # how many are behind
  G3_FFAR F N G3_TR_N *
  G3_Z F G3_FFAR F G G3_TR_D *
:G3_TR_N
  D G3_TR_C *
  !
  G3_V0 F G3_V1 F G3_V2 F G3_FACE B
:G3_TR_D
  ! R
:G3_TR_C                            # cut it: three or four corners are left
  K 3 E G3_TR_R *
  K 0 G3_KN T  G3_MAXV G3_REC C G3_KS T
  G3_V0 F G3_V1 F G3_EDGE C
  G3_V1 F G3_V2 F G3_EDGE C
  G3_V2 F G3_V0 F G3_EDGE C
  G3_K F G3_K K 8 A F G3_K K 16 A F G3_FACE C
  G3_KN F K 4 L G3_TR_R *
  G3_K F G3_K K 16 A F G3_K K 24 A F G3_FACE B
:G3_TR_R
  R

:G3_EDGE                            # (p q --)  p if it is ahead, and where p-q comes through
  U K 16 A F G3_NEAR L G3_ED_B *
  U G3_KEEPV C
  D K 16 A F G3_NEAR L N G3_ED_D *
  Z G3_CUT B
:G3_ED_B
  D K 16 A F G3_NEAR L G3_ED_D *
:G3_CUT                             # (behind ahead --)  always from behind, so neighbours agree
  G3_KA T G3_KB T
  G3_KA F K 16 A F G3_KB F K 16 A F S G3_KD T
  K 0 G3_CUT1 C  G3_KS F T
  K 8 G3_CUT1 C  G3_KS F K 8 A T
  G3_NEAR G3_KS F K 16 A T
  G3_KS F G3_PROJ C
  G3_KS F G3_KEEPV C
  G3_KS F K 64 A G3_KS T R
:G3_CUT1                            # (offset -- v)
  D G3_KB F A F  Z G3_KA F A F U S  G3_NEAR G3_KB F K 16 A F S M G3_KD F V A R
:G3_ED_D
  ! ! R
:G3_KEEPV                           # (rec --)
  G3_KN F K 3 < G3_K A T  G3_KN F K 1 A G3_KN T R

:G3_XY                              # (rec -- x y)
  D K 24 A F Z K 32 A F R

:G3_AREA                            # (--)  twice the area of G3_R0 R1 R2, and its sides
  G3_R0 F G3_XY C G3_Y0 T G3_X0 T
  G3_R1 F G3_XY C G3_Y0 F S G3_DY1 T G3_X0 F S G3_DX1 T
  G3_R2 F G3_XY C G3_Y0 F S G3_DY2 T G3_X0 F S G3_DX2 T
  G3_DX1 F G3_DY2 F M G3_DX2 F G3_DY1 F M S G3_AR T R

:G3_FACE                            # (p q r --)  three corners that are all ahead
  G3_R2 T G3_R1 T G3_R0 T
  G3_AREA C
  G3_AR F K 0 L G3_FA_F *           # the front (y goes down on the picture)
  G3_AR F N G3_BOTH F N O G3_FA_R *
:G3_FA_F
  G3_X0 F  D G3_DX1 F A  U G3_DX2 F A                  # none of it on the picture?
  K 2 ' K 2 ' MAX U MAX K 1 L G3_FA_3 *
  MIN MIN G3_W F K 8 < L N G3_FA_R *
  G3_Y0 F  D G3_DY1 F A  U G3_DY2 F A
  K 2 ' K 2 ' MAX U MAX K 1 L G3_FA_3 *
  MIN MIN G3_H F K 8 < L N G3_FA_R *
  G3_LIT F G3_FA_L *
  G3_SHADE C
:G3_FA_L
  G3_R0 G3_R1 G3_SORT C  G3_R1 G3_R2 G3_SORT C  G3_R0 G3_R1 G3_SORT C      # top, middle, bottom
  G3_FILL3 B
:G3_FA_3
  ! ! !
:G3_FA_R
  R
:G3_SORT                            # (a b --)  two variables: the higher corner first
  U F K 32 A F U F K 32 A F G G3_SO_X *
  ! ! R
:G3_SO_X
  U F U F                           # ( a b p q )
  K 3 ' T Z T ! R                   # ( a b p ) -> p into b
:G3_SLOPE                           # (dx dy -- s)  65536 = one to the side for each one down
  Z K 16 < Z V R
:G3_GRAD                            # (n -- n * 256 / area)
  D ABS K 0x40000000000000 L G3_GR_S *
  G3_AR F K 8 SAR V R
:G3_GR_S
  K 8 < G3_AR F V R
:G3_ROWOF                           # (y -- row)  the first one whose middle is not above y
  K 127 A K 8 SAR R

:G3_FILL3
  G3_JOBS F G3_LATER3 *
:G3_NOW3
  G3_AREA C
  G3_R0 F K 40 A F D G3_Z0 T
  G3_R1 F K 40 A F U S G3_DZ1 T
  G3_R2 F K 40 A F Z S G3_DZ2 T
  G3_DZ1 F G3_DY2 F M G3_DZ2 F G3_DY1 F M S G3_GRAD C G3_ZX T
  G3_DX1 F G3_DZ2 F M G3_DX2 F G3_DZ1 F M S G3_GRAD C G3_ZY T
  G3_Y0 F G3_ROWOF C G3_LO F MAX G3_ROW T
  G3_ROW F K 8 < K 128 A G3_Y0 F S G3_ZY F M                # 1/depth at the start of that row
  K 128 G3_X0 F S G3_ZX F M A K 8 SAR G3_Z0 F A G3_ZR T
  G3_ROW F G3_PIT F M G3_ZB F A G3_ZP T
  G3_DX2 F G3_DY2 F G3_SLOPE C G3_LS T                      # the side from top to bottom
  G3_R0 F G3_LS F G3_START C G3_LX T
  G3_R0 F G3_DX1 F G3_DY1 F G3_R1 F G3_HALF C
  G3_R1 F G3_DX2 F G3_DX1 F S G3_DY2 F G3_DY1 F S G3_R2 F G3_HALF B
:G3_START                           # (rec slope -- x)  where that side is in row G3_ROW, x 2^24
  U K 24 A F K 16 <  G3_ROW F K 8 < K 128 A K 3 ' K 32 A F S  K 2 ' M A
  Z ! Z ! R

:G3_HALF                            # (from dx dy to --)  the rows down to that corner
  K 32 A F G3_ROWOF C G3_H F MIN G3_END T
  G3_ROW F G3_END F L N G3_HA_0 *
  G3_SLOPE C D G3_SS T G3_START C G3_SX T
:G3_HA_R
  G3_LX F G3_SX F
  G3_AR F K 0 G G3_HA_S *
  Z
:G3_HA_S                            # ( left right )
  K 0x7FFFFF A K 24 SAR G3_W F MIN  Z K 0x7FFFFF A K 24 SAR K 0 MAX        # ( end x )
  U U G N G3_HA_N *
  D G3_ZX F M G3_ZR F A  Z K 2 < G3_ZP F A                 # ( end z p )
  @ K 2 < G3_ZP F A G3_PE T
:G3_HA_P                            # ( z p )  every pixel comes through here
  D FETCH32 K 2 ' L N G3_HA_X *
  U U STORE32
  G3_COL F U G3_OFF F A STORE32
:G3_HA_X
  K 4 A Z G3_ZX F A Z
  D G3_PE F L G3_HA_P *
:G3_HA_N
  ! !
  G3_LX F G3_LS F K 8 < A G3_LX T
  G3_SX F G3_SS F K 8 < A G3_SX T
  G3_ZR F G3_ZY F A G3_ZR T
  G3_ZP F G3_PIT F A G3_ZP T
  G3_ROW F K 1 A D G3_ROW T
  G3_END F L G3_HA_R *
  R
:G3_HA_0
  ! ! ! R

# ---------------------------------------------------------------------
# light and fog
# ---------------------------------------------------------------------
:G3_SHADE                           # (--)  G3_C in the light, for the triangle G3_V0 V1 V2
  K 1 G3_LIT T
  G3_C F D K 24 > G3_SD_G *
  !
  G3_V2 F G3_LESS0 C  G3_PZ T G3_PY T G3_PX T
  G3_V1 F G3_LESS0 C  G3_CROSS C G3_NORM C
  G3_NX F G3_LX1 F M G3_NY F G3_LY1 F M A G3_NZ F G3_LZ1 F M A K 16 SAR
  G3_AR F K 0 L G3_SD_F *
  ~                                 # we see its back
:G3_SD_F
  K 0 MAX  K 256 G3_AMB F S M K 16 > G3_AMB F A
  G3_C F Z G3_DIM C
:G3_SD_G
  K 0xFFFFFF P G3_HAZE C G3_COL T R
:G3_LESS0                           # (rec -- x y z)  from corner 0 to it
  D F G3_V0 F F S  U K 8 A F G3_V0 F K 8 A F S  @ K 16 A F G3_V0 F K 16 A F S R
:G3_CROSS                           # (x y z --)  G3_N = G3_P x that
  G3_QZ T G3_QY T G3_QX T
  G3_PY F G3_QZ F M G3_PZ F G3_QY F M S G3_NX T
  G3_PZ F G3_QX F M G3_PX F G3_QZ F M S G3_NY T
  G3_PX F G3_QY F M G3_PY F G3_QX F M S G3_NZ T R

:G3_NORM                            # (--)  G3_N at length 1
  G3_NX F ABS G3_NY F ABS O G3_NZ F ABS O
  D K 0x20000000 L G3_NO_1 *
  !
  G3_NX F K 4 SAR G3_NX T G3_NY F K 4 SAR G3_NY T G3_NZ F K 4 SAR G3_NZ T
  G3_NORM B
:G3_NO_1
  D N G3_NO_0 *
  K 0x10000 L N G3_NO_2 *
  G3_NX F K 8 < G3_NX T G3_NY F K 8 < G3_NY T G3_NZ F K 8 < G3_NZ T
  G3_NORM B
:G3_NO_0
  ! R
:G3_NO_2
  G3_NX F D M G3_NY F D M A G3_NZ F D M A G3_SQRT C
  G3_NX F K 16 < U V G3_NX T
  G3_NY F K 16 < U V G3_NY T
  G3_NZ F K 16 < Z V G3_NZ T R

:G3_LIGHT                           # (x y z --)
  G3_NZ T G3_NY T G3_NX T G3_NORM C
  G3_NX G3_LW K 24 MOVE
:G3_SUN                             # the light as the camera sees it
  G3_LW F G3_PX T G3_LW K 8 A F G3_PY T G3_LW K 16 A F G3_PZ T
  G3_CM G3_ROW3 C G3_LX1 T
  G3_CM K 24 A G3_ROW3 C G3_LY1 T
  G3_CM K 48 A G3_ROW3 C G3_LZ1 T R

:G3_FOG                             # (near far rgb --)
  G3_FC T G3_FFAR T G3_FNEAR T R
:G3_HAZE                            # (rgb -- rgb)  at depth G3_Z
  G3_FFAR F N G3_HZ_R *
  G3_FC F  G3_Z F G3_FNEAR F S K 8 < G3_FFAR F G3_FNEAR F S V K 0 MAX K 256 MIN  G3_MIX B
:G3_HZ_R
  R
:G3_MIX                             # (rgb rgb2 n -- rgb)
  D { G3_DIM C Z K 256 } S G3_DIM C A R
:G3_DIM                             # (rgb n -- rgb)
  U K 0xFF00FF P U M K 8 > K 0xFF00FF P
  @ K 0xFF00 P @ M K 8 > K 0xFF00 P O R

# ---------------------------------------------------------------------
# balls and rods
# ---------------------------------------------------------------------
:G3_BALL                            # (x y z r rgb --)
  G3_C T  G3_SIZE F G3_MUL C G3_BR T
  G3_MAXV G3_REC C G3_PUT C
  G3_R F K 16 A F D G3_Z T
  G3_BR F S G3_NEAR L G3_BA_R *
  G3_FFAR F N G3_BA_N *
  G3_Z F G3_FFAR F G G3_BA_R *
:G3_BA_N
  G3_R F G3_PROJ C
  G3_BR F G3_P F M G3_Z F V D G3_BP T        # its radius on the picture
  K 64 L G3_BA_R *
  G3_R F G3_XY C                             # ( x y )
  D G3_BP F A G3_ROWOF C G3_H F MIN G3_END T
  G3_BP F S D G3_BY T G3_ROWOF C K 0 MAX G3_ROW T
  D G3_BP F A G3_ROWOF C G3_W F MIN G3_BXE T
  G3_BP F S D G3_BX T G3_ROWOF C K 0 MAX G3_BXA T
  G3_ROW F G3_END F L G3_BXA F G3_BXE F L P N G3_BA_R *
  K 0x40000000 G3_BP F V G3_BU T             # the ball in the table is 128 across
  G3_R F K 40 A F D G3_ZR T
  G3_BR F M G3_Z F V G3_ZX T                 # and it bulges toward you
  G3_BPALS C
  G3_JOBS F G3_LATERB *
:G3_BA_L
  G3_ROW F K 8 < K 128 A G3_BY F S G3_BU F M K 24 > K 9 < G3_BT F A G3_BTR T
  G3_ROW F G3_PIT F M G3_ZB F A
  D G3_BXE F K 2 < A G3_PE T
  G3_BXA F K 2 < A
  G3_BXA F K 8 < K 128 A G3_BX F S G3_BU F M K 8 > Z       # ( u p )
:G3_BA_P
  U K 16 > K 2 < G3_BTR F A FETCH32
  D N G3_BA_1 *
  D K 8 > G3_ZX F M K 8 > G3_ZR F A                        # ( u p entry z )
  K 2 ' FETCH32 U L N G3_BA_2 *
  K 2 ' STORE32
  K 255 P K 2 < G3_BPAL A FETCH32 U G3_OFF F A STORE32
  G3_BA_X B
:G3_BA_2
  !
:G3_BA_1
  !
:G3_BA_X
  K 4 A Z G3_BU F A Z
  D G3_PE F L G3_BA_P *
  ! !
  G3_ROW F K 1 A D G3_ROW T
  G3_END F L G3_BA_L *
:G3_BA_R
  R

# ---------------------------------------------------------------------
# more than one core
# ---------------------------------------------------------------------
# Triangles and balls are not filled at once but written down, where they are
# on the picture and in their colours: 144 bytes each.  +0: 0 a triangle, 1 a
# ball  +8 its first row  +16 the last + 1.  Then the picture is cut in bands,
# and each core takes one after the other and fills what is in it.  Every band
# goes through the list in the same order, so the picture is the same.
.const G3_JSZ 144
:G3_CORES
  CORES K 1 E G3_CO_R *
  K 0x600000
:G3_LISTS                           # (bytes --)  in so much of SHARED: depths, the picture, the ball, the list
  G3_JEND T  SHARED D G3_JEND F A G3_JSZ S G3_JEND T
  D G3_ZB T  G3_OFF F A D G3_VIEW T  G3_OFF F A       # ( where the ball goes )
  G3_BT F U K 0x10000 MOVE  D G3_BT T
  K 0x10000 A G3_JOBS T  K 0 G3_JN T
  CORES K 3 M G3_BANDS T
:G3_CO_R
  R
:G3_JOB                             # (first end kind -- address)  a new one
  G3_JN F G3_JSZ M G3_JOBS F A      # ( first end kind p )
  U U T Z !
  U U K 16 A T Z !
  U U K 8 A T Z ! R
:G3_LATER3
  G3_R0 F K 32 A F G3_ROWOF C K 0 MAX  G3_R2 F K 32 A F G3_ROWOF C G3_H F MIN
  DDUP L G3_LA_3 *
  ! ! R
:G3_LA_3
  K 0 G3_JOB C
  G3_COL F U K 24 A T
  G3_R0 F K 24 A U K 32 A K 24 MOVE
  G3_R1 F K 24 A U K 56 A K 24 MOVE
  G3_R2 F K 24 A U K 80 A K 24 MOVE
:G3_LA_E                            # ( p )
  G3_JN F K 1 A G3_JN T
  G3_JSZ A G3_JEND F G G3_FULL *
  R
:G3_FULL                            # no room for more: fill what there is
  G3_COL F { G3_DONE C } G3_COL T R
:G3_LATERB
  G3_ROW F G3_END F K 1 G3_JOB C
  G3_BX U K 24 A K 40 MOVE          # BX BY BXA BXE BU
  G3_ZR F U K 64 A T  G3_ZX F U K 72 A T
  G3_BPAL U K 80 A K 64 MOVE
  G3_LA_E B
:G3_DONE                            # (--)  fill all that is written down
  G3_JN F N G3_CO_R *
  G3_H F G3_JH T
  G3_BAND G3_BANDS F G3_LAST APP_BASE S ONCORES G3_DO_E *
  K 0                               # a core crashed: all of it here (twice does no harm)
:G3_DO_L
  D G3_BANDS F L N G3_DO_X *
  D G3_BAND C K 1 A G3_DO_L B
:G3_DO_X
  !
:G3_DO_E
  K 0 G3_JN T  K 0 G3_LO T  G3_JH F G3_H T R
:G3_BAND                            # (band --)
  D G3_JH F M G3_BANDS F V G3_LO T  K 1 A G3_JH F M G3_BANDS F V G3_H T
  G3_JOBS F  G3_JN F
:G3_BN_L                            # ( p left )
  D N G3_BN_E *
  U K 8 A F G3_H F L  K 2 ' K 16 A F G3_LO F G  P N G3_BN_N *
  U F G3_BN_B *
  U K 24 A F G3_COL T
  U D K 8 A G3_R0 T D K 32 A G3_R1 T K 56 A G3_R2 T
  G3_NOW3 C
:G3_BN_N
  K 1 S Z G3_JSZ A Z G3_BN_L B
:G3_BN_B
  U D K 24 A G3_BX K 40 MOVE
  D K 64 A F G3_ZR T D K 72 A F G3_ZX T
  D K 80 A G3_BPAL K 64 MOVE
  D K 8 A F G3_LO F MAX G3_ROW T  K 16 A F G3_H F MIN G3_END T
  G3_BA_L C G3_BN_N B
:G3_BN_E
  ! ! R
:G3_BPALS                           # its 16 colours: 15 from dark to light, and the shine
  K 0
:G3_BP_L
  D K 16 L N G3_BP_E *
  G3_C F K 24 > G3_BP_G *
  D K 15 E G3_BP_W *
  G3_C F U K 2 A K 4 < G3_DIM C G3_BP_S B
:G3_BP_W
  G3_C F K 0xFFFFFF K 140 G3_MIX C G3_BP_S B
:G3_BP_G
  G3_C F K 0xFFFFFF P
:G3_BP_S
  G3_HAZE C U K 2 < G3_BPAL A STORE32
  K 1 A G3_BP_L B
:G3_BP_E
  ! R

:G3_ROD                             # (x y z x y z r rgb --)  the half of it that you see
  G3_C T  G3_SIZE F G3_MUL C G3_BR T
  G3_NV F K 4080 G G3_RO_6 *
  G3_MAXV K 1 A G3_REC C G3_PUT C
  G3_MAXV G3_REC C G3_PUT C
  G3_MAXV G3_REC C D G3_V0 T K 64 A G3_LESS0 C
  G3_PZ T G3_PY T G3_PX T           # along the rod
  G3_V0 F D F U K 8 A F @ K 16 A F G3_CROSS C G3_NORM C
  G3_NX G3_SIDEV K 24 MOVE          # to its side, and then toward you
  G3_NX F G3_NY F G3_NZ F G3_CROSS C G3_NORM C
  G3_NV F G3_RB T
  K -65536 K 0 G3_RIM C  K -32768 K 56756 G3_RIM C
  K 32768 K 56756 G3_RIM C  K 65536 K 0 G3_RIM C
  G3_RB F G3_NV T                   # these points are not kept
  K 0
:G3_RO_L                            # ( i )  three sides, two triangles each
  D K 6 L N G3_RO_E *
  D G3_RB F A
  D U K 2 A U K 3 A G3_C F G3_TRI C
  D U K 3 A Z K 1 A G3_C F G3_TRI C
  K 2 A G3_RO_L B
:G3_RO_E
  !
  R
:G3_RO_6
  ! ! ! ! ! ! R
:G3_RIM                             # (side front --)  the points there at both ends
  G3_BR F G3_MUL C G3_QY T  G3_BR F G3_MUL C G3_QX T
  G3_MAXV G3_RIM1 C  G3_MAXV K 1 A
:G3_RIM1                            # (end --)
  G3_REC C G3_KA T
  G3_NV F G3_REC C G3_KB T
  K 0 G3_RIM2 C K 8 G3_RIM2 C K 16 G3_RIM2 C
  G3_KB F G3_PROJ C
  G3_NV F K 1 A G3_NV T R
:G3_RIM2                            # (offset --)
  D G3_KA F A F
  U G3_SIDEV A F G3_QX F G3_MUL C A
  U G3_NX A F G3_QY F G3_MUL C A
  Z G3_KB F A T R

# ---------------------------------------------------------------------
# numbers and tables
# ---------------------------------------------------------------------
:G3_COS
  K 256 A
:G3_SIN                             # (angle -- 16.16)
  K 1023 P K 3 < G3_SINT F A F R

:G3_SQRT                            # (n -- root)  rounded down, by Newton
  D K 1 L G3_SQ_0 *
  K 1 U
:G3_SQ_G                            # ( n x t )  start above it
  D N G3_SQ_N *
  K 8 > Z K 4 < Z G3_SQ_G B
:G3_SQ_N
  !
:G3_SQ_L
  U U V U A K 1 >                   # ( n x better )
  U U G N G3_SQ_E *
  Z ! G3_SQ_L B
:G3_SQ_E
  ! Z ! R
:G3_SQ_0
  ! K 0 R

:G3_SINES                           # a quarter by s(i+1) = 2 cos(a) s(i) - s(i-1), a = 2 pi / 1024,
  K 0 G3_S0 T  K 6588356 G3_S1 T  K 0         # << 30; the rest are mirrors of it
:G3_SI_L
  D K 257 L N G3_SI_E *
  G3_S0 F K 8192 A K 14 SAR K 65536 MIN       # ( i s )
  D K 2 ' G3_SI_P C
  D K 512 K 3 ' S G3_SI_P C
  D ~ K 2 ' K 512 A G3_SI_P C
  ~ K 1024 K 2 ' S G3_SI_P C
  G3_S1 F D K 2147443222 M K 536870912 A K 30 SAR G3_S0 F S  G3_S1 T G3_S0 T
  K 1 A G3_SI_L B
:G3_SI_E
  ! R
:G3_SI_P                            # (s i --)
  K 1023 P K 3 < G3_SINT F A T R

:G3_BALLT                           # 128 x 128: how far it bulges (1..255) * 256 + its colour (0..15)
  K 0
:G3_BL_L                            # ( i )
  D K 16384 L N G3_BL_E *
  D K 127 P K 1 < K 127 S G3_QX T
  D K 7 > K 1 < K 127 S G3_QY T
  K 0
  K 16384 G3_QX F D M S G3_QY F D M S         # ( i 0 n )
  D K 1 L G3_BL_0 *
  G3_SQRT C                                   # ( i 0 h )
  Z ! D K 1 < K 1 MAX K 255 MIN K 8 < Z       # ( i bulge h )
  K 6 M G3_QX F K 5 M S G3_QY F K 6 M S       # the light: left 5, up 6, toward you 6
  D K 1190 G G3_BL_S *
  K 0 MAX K 10 M K 1261 V K 4 A O G3_BL_P B
:G3_BL_S
  ! K 15 O G3_BL_P B
:G3_BL_0
  !
:G3_BL_P
  U K 2 < G3_BT F A STORE32
  K 1 A G3_BL_L B
:G3_BL_E
  ! R

.align 8
:G3_TOP   .quad 0x101030            # yours to set
:G3_LOW   .quad 0x303060
:G3_KEEP  .quad 0
:G3_AMB   .quad 80
:G3_BOTH  .quad 0
:G3_LENS  .quad 205
:G3_NEW   .quad 0
:G3_FNEAR .quad 0
:G3_FFAR  .quad 0
:G3_FC    .quad 0
:G3_W     .quad 0
:G3_H     .quad 0
:G3_VIEW  .quad 0
:G3_MW    .quad 0
:G3_MH    .quad 0
:G3_SINT  .quad 0
:G3_BT    .quad 0
:G3_ROWB  .quad 0
:G3_VT    .quad 0
:G3_ZB    .quad 0
:G3_OFF   .quad 0
:G3_SW    .quad 0
:G3_SH    .quad 0
:G3_SC    .quad 1
:G3_XO    .quad 0
:G3_YO    .quad 0
:G3_PIT   .quad 0
:G3_CX    .quad 0
:G3_CY    .quad 0
:G3_P     .quad 0
:G3_SRP   .quad 0
:G3_SRE   .quad 0
:G3_CM    .zero 72                  # the camera: right, up, ahead
:G3_OM    .zero 72                  # the thing's
:G3_M     .zero 72                  # both
:G3_TX    .quad 0
:G3_TY    .quad 0
:G3_TZ    .quad 0
:G3_EX    .quad 0
:G3_EY    .quad 0
:G3_EZ    .quad 0
:G3_SIZE  .quad 0
:G3_NV    .quad 0
:G3_BM    .quad 0
:G3_SR    .quad 0
:G3_CR    .quad 0
:G3_SP    .quad 0
:G3_CP    .quad 0
:G3_SY    .quad 0
:G3_CY1   .quad 0
:G3_UX    .quad 0
:G3_UZ    .quad 0
:G3_R     .quad 0
:G3_PX    .quad 0
:G3_PY    .quad 0
:G3_PZ    .quad 0
:G3_QX    .quad 0
:G3_QY    .quad 0
:G3_QZ    .quad 0
:G3_NX    .quad 0                   # (these three stay together)
:G3_NY    .quad 0
:G3_NZ    .quad 0
:G3_LW    .zero 24
:G3_LX1   .quad 0
:G3_LY1   .quad 0
:G3_LZ1   .quad 0
:G3_SIDEV .zero 24
:G3_MN    .quad 0
:G3_MF    .quad 0
:G3_C     .quad 0
:G3_COL   .quad 0
:G3_LIT   .quad 0
:G3_Z     .quad 0
:G3_V0    .quad 0
:G3_V1    .quad 0
:G3_V2    .quad 0
:G3_K     .zero 32
:G3_KN    .quad 0
:G3_KS    .quad 0
:G3_KA    .quad 0
:G3_KB    .quad 0
:G3_KD    .quad 0
:G3_R0    .quad 0
:G3_R1    .quad 0
:G3_R2    .quad 0
:G3_X0    .quad 0
:G3_Y0    .quad 0
:G3_Z0    .quad 0
:G3_DX1   .quad 0
:G3_DY1   .quad 0
:G3_DZ1   .quad 0
:G3_DX2   .quad 0
:G3_DY2   .quad 0
:G3_DZ2   .quad 0
:G3_AR    .quad 0
:G3_ZX    .quad 0
:G3_ZY    .quad 0
:G3_ZR    .quad 0
:G3_ZP    .quad 0
:G3_ROW   .quad 0
:G3_END   .quad 0
:G3_LS    .quad 0
:G3_LX    .quad 0
:G3_SS    .quad 0
:G3_SX    .quad 0
:G3_PE    .quad 0
:G3_BR    .quad 0
:G3_BP    .quad 0
:G3_BX    .quad 0
:G3_BY    .quad 0
:G3_BXA   .quad 0
:G3_BXE   .quad 0
:G3_BU    .quad 0
:G3_BTR   .quad 0
:G3_RB    .quad 0
:G3_S0    .quad 0
:G3_S1    .quad 0
:G3_BPAL  .zero 64
:G3_LO    .quad 0                   # the first row to fill (the last is G3_H - 1)
:G3_JOBS  .quad 0                   # the list; 0: fill at once
:G3_JN    .quad 0                   # how many are in it
:G3_JEND  .quad 0
:G3_JH    .quad 0
:G3_BANDS .quad 0
:G3_LAST
