; ---------------------------------------------------------------------------
; Tables and strings
; ---------------------------------------------------------------------------
frow_lo:
  .repeat FH, i
    .byte <(fld + i * 32)
  .endrepeat
frow_hi:
  .repeat FH, i
    .byte >(fld + i * 32)
  .endrepeat
row40_lo:
  .repeat 25, i
    .byte <(i * 40)
  .endrepeat
row40_hi:
  .repeat 25, i
    .byte >(i * 40)
  .endrepeat

qbit:       .byte 1, 2, 4, 8
dir_dx:     .byte 0, 1, 0, $FF
dir_dy:     .byte $FF, 0, 1, 0
dir_frame:  .byte 0, 2, 0, 2
dir_flip:   .byte 0, 0, 2, 1
dir_rev:    .byte DIR_DOWN, DIR_LEFT, DIR_UP, DIR_RIGHT

; per tank kind (0-3 the player's levels, 4-7 enemies)
kind_speed: .byte 13, 13, 14, 14, 8, 20, 11, 9      ; 1/16 px per frame
kind_pts:   .byte 0, 0, 0, 0, $01, $02, $03, $04     ; BCD hundreds
kind_fire:  .byte 0, 0, 0, 0, 4, 4, 7, 5             ; chance per frame /256
kind_fast:  .byte 0, 1, 1, 1, 0, 0, 1, 0             ; fast shells
kind_hp:    .byte 1, 1, 1, 1, 1, 1, 1, 4

; block code -> four field cells TL, TR, BL, BR
blk_cells:
  .byte 0, 0, 0, 0                                   ; 0 empty
  .byte C_BRICK, C_BRICK, C_BRICK, C_BRICK           ; 1 brick
  .byte 0, C_BRICK, 0, C_BRICK                       ; 2 right half
  .byte 0, 0, C_BRICK, C_BRICK                       ; 3 bottom half
  .byte C_BRICK, 0, C_BRICK, 0                       ; 4 left half
  .byte C_BRICK, C_BRICK, 0, 0                       ; 5 top half
  .byte C_STEEL, C_STEEL, C_STEEL, C_STEEL           ; 6 steel
  .byte 0, C_STEEL, 0, C_STEEL
  .byte 0, 0, C_STEEL, C_STEEL
  .byte C_STEEL, 0, C_STEEL, 0
  .byte C_STEEL, C_STEEL, 0, 0
  .byte $3F, $3F, $3F, $3F                           ; 11 water
  .byte $4F, $4F, $4F, $4F                           ; 12 trees
  .byte $5F, $5F, $5F, $5F                           ; 13 ice
  .byte 0, 0, 0, 0
  .byte 0, 0, 0, 0

; per cell type: 0 passable, 1 solid where the mask says, 2 solid
solid_tank:  .byte 0, 1, 1, 2, 0, 0, 2, 0
solid_shell: .byte 0, 1, 1, 0, 0, 0, 2, 0
type_tile:   .byte T_FLOOR, T_BRICK, T_STEEL, T_WATER, T_TREES, T_ICE, T_BASE, T_FLOOR
type_pal:    .byte PAL_BRICK, PAL_BRICK, PAL_STEEL, PAL_WATER, PAL_TREES | PRIO, PAL_ICE, PAL_BASE, PAL_BRICK

; the Beacon's fence (tile column, row)
fence_c:    .byte 11, 11, 11, 14, 14, 14, 12, 13
fence_r:    .byte 21, 22, 23, 21, 22, 23, 21, 21
NFENCE      = 8

spawn_px:   .byte 96, 192, 0

str_region_lo: .lobytes str_r1, str_r2, str_r3, str_r4, str_r5
str_region_hi: .hibytes str_r1, str_r2, str_r3, str_r4, str_r5
str_r1:     .byte "THE MEADOWS", 0
str_r2:     .byte "THE DESERT", 0
str_r3:     .byte "THE TUNDRA", 0
str_r4:     .byte "THE RUINS", 0
str_r5:     .byte "THE VOLCANO", 0
str_stage:  .byte "STAGE", 0
str_push:   .byte "PUSH START", 0
str_top:    .byte "TOP", 0
str_choose: .byte "LEFT  RIGHT  CHOOSE", 0
str_start:  .byte "START  BATTLE", 0
str_pause:  .byte "PAUSE", 0
str_game:   .byte "GAME", 0
str_over:   .byte "OVER", 0
str_over1:  .byte "GAME OVER", 0
str_over2:  .byte "THE BEACON HAS FALLEN", 0
str_over3:  .byte "THE LEGION ROLLS ON", 0
str_score:  .byte "SCORE", 0
str_hiscore: .byte "TOP SCORE", 0
str_newtop: .byte "NEW TOP SCORE!", 0
str_tanks:  .byte "TANKS", 0
str_pts:    .byte "PTS", 0
str_total:  .byte "TOTAL", 0
str_clear:  .byte "STAGE CLEAR", 0
str_ready:  .byte "ROLL OUT!", 0
str_end1:   .byte "THE LEGION IS BROKEN", 0
str_end2:   .byte "THE BEACON STILL SHINES", 0
str_end3:   .byte "OVER THE VALLEY.", 0
str_end4:   .byte "WREN, YOU HELD THE LINE.", 0
str_end5:   .byte "THANK YOU FOR PLAYING", 0
str_region: .byte "REGION", 0
