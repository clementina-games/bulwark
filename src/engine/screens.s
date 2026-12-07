; ===========================================================================
; Start
; ===========================================================================
game_start:
  sei                                 ; we own the machine
  cld
  ldx #$FF
  txs
  jsr clear_bss
  lda #$FF
  sta pad_prev
  sta cur_region
  lda #$5A
  sta seed
  lda #$C3
  sta seed+1
  lda #'B'
  sta SIGNATURE
  lda #'W'
  sta SIGNATURE+1
  stz SIGNATURE+2
  ; top score 020000
  lda #$02
  sta top+2

  ; assets
  Load PAL_MAIN
  UsePalettes PAL_MAIN
  Load CHR_SPRITES
  UseTileset CHR_SPRITES, #2
  Load CHR_UI
  UseTileset CHR_UI, #3
  Load CHR_TERRAIN1
  Load CHR_TERRAIN2
  Load CHR_TERRAIN3
  Load CHR_TERRAIN4
  Load CHR_TERRAIN5
  Load BG_TITLE
  Load BG_PANEL
  Load SONG_TITLE
  Load SONG_START
  Load SONG_BATTLE1
  Load SONG_BATTLE2
  Load SONG_BATTLE3
  Load SONG_BATTLE4
  Load SONG_BATTLE5
  Load SONG_TALLY
  Load SONG_GAMEOVER
  Load SONG_ENDING
  Load SFX_FIRE
  Load SFX_BRICK
  Load SFX_STEEL
  Load SFX_BOOM
  Load SFX_BIGBOOM
  Load SFX_APPEAR
  Load SFX_PICKUP
  Load SFX_LIFE
  Load SFX_PAUSE
  Load SFX_SELECT
  Load SFX_TICK

  ; video
  SetViewport #0, #0
  SetScroll #0, #0
  SetSpriteCount #SPR_MAX
  jsr setup_indexes
  jsr hide_all_sprites
  jsr clear_overlay
  SetLayers #(MIA_VIDEO_LAYER_BACKGROUND | MIA_VIDEO_LAYER_SPRITES | MIA_VIDEO_LAYER_OVERLAY)

; ===========================================================================
; Title
; ===========================================================================
title:
  lda #MODE_TITLE
  sta SIGNATURE+2
  lda #0
  jsr use_region                      ; terrain 1 for the title's decoration
  stz region
  jsr region_palettes
  jsr screen_view
  DrawScreen BG_TITLE, #0, #0, #0
  jsr setup_indexes
  lda #PAL_HI
  sta text_attr
  ldx #TITLE_TOP_COL
  ldy #TITLE_TOP_ROW
  jsr set_cursor
  jsr put_top
  lda #MUS_TITLE
  jsr play_music
  lda #<-48
  sta tp_x
  lda #>-48
  sta tp_x+1
  stz tp_blink
  lda #$FF
  sta pad_prev
@loop:
  jsr frame_wait
  jsr rand                            ; stir while waiting
  jsr title_parade
  inc tp_blink
  lda tp_blink
  and #31
  bne @keys
  lda tp_blink
  and #32
  jsr title_press
@keys:
  lda pad_new
  and #(CL_PAD_START | CL_PAD_A)
  beq @loop
  lda #SFX_ID_SELECT
  jsr sfx
  jsr stage_select
  jsr new_game
  jmp title

; A = 0: draw PUSH START, else blank it
title_press:
  pha
  jsr setup_indexes
  lda #PAL_HI
  sta text_attr
  ldx #(TITLE_PRESS_COL + (TITLE_PRESS_LEN - 10) / 2)
  ldy #TITLE_PRESS_ROW
  jsr set_cursor
  pla
  bne @blank
  lda #<str_push
  sta ptr
  lda #>str_push
  sta ptr+1
  jmp put_str
@blank:
  ldx #10
: lda #' '
  jsr put_char
  dex
  bne :-
  rts

; The Wren rolls along the lane, three Legion tanks after it.
title_parade:
  inc tp_x
  bne :+
  inc tp_x+1
: lda tp_x+1                          ; wrap at x = 400 (high byte 1)
  cmp #>400
  bne @draw
  lda tp_x
  cmp #<400
  bcc @draw
  lda #<-112
  sta tp_x
  lda #>-112
  sta tp_x+1
@draw:
  jsr begin_sprites
  ldx #0
@one:
  phx
  sec
  lda tp_x
  sbc parade_off,x
  sta s_x
  lda tp_x+1
  sbc #0
  sta s_x+1
  lda #<TITLE_LANE_Y
  sta s_y
  lda #>TITLE_LANE_Y
  sta s_y+1
  lda parade_pal,x
  sta s_a
  lda parade_kind,x
  asl a
  asl a
  asl a
  asl a
  clc
  adc #SP_TANK + 8                    ; facing right
  sta s_t
  lda frames
  and #4
  beq :+
  lda s_t
  clc
  adc #4
  sta s_t
: stz s_f
  jsr emit_meta
  plx
  inx
  cpx #4
  bne @one
  jmp end_sprites

parade_off:  .byte 0, 40, 64, 88
parade_kind: .byte TK_P1, TK_BASIC, TK_FAST, TK_ARMOR
parade_pal:  .byte PAL_PLAYER, PAL_ENEMY, PAL_BONUS, PAL_ARMOR

; ---------------------------------------------------------------------------
; Stage selection (left / right, start)
; ---------------------------------------------------------------------------
stage_select:
  lda #MODE_SELECT
  sta SIGNATURE+2
  jsr panel
  lda #PAL_UI
  sta text_attr
  lda #<str_choose
  sta ptr
  lda #>str_choose
  sta ptr+1
  ldy #17
  jsr print_center
  lda #PAL_HI
  sta text_attr
  lda #<str_start
  sta ptr
  lda #>str_start
  sta ptr+1
  ldy #19
  jsr print_center
  jsr select_show
  lda #$FF
  sta pad_prev
  stz cnt
@loop:
  jsr frame_wait
  jsr rand
  lda pad_new
  and #(CL_PAD_START | CL_PAD_A)
  beq :+
  lda sel_level
  sta level
  lda #SFX_ID_SELECT
  jmp sfx
: ; repeat while held
  lda pad
  and #(CL_PAD_LEFT | CL_PAD_RIGHT | CL_PAD_UP | CL_PAD_DOWN)
  bne :+
  stz cnt
  bra @loop
: lda pad_new
  and #(CL_PAD_LEFT | CL_PAD_RIGHT | CL_PAD_UP | CL_PAD_DOWN)
  bne @step
  inc cnt
  lda cnt
  cmp #20
  bcc @loop
  lda #16
  sta cnt
@step:
  lda pad
  and #(CL_PAD_LEFT | CL_PAD_DOWN)
  beq @up
  lda sel_level
  bne :+
  lda #NUM_LEVELS
: dec a
  sta sel_level
  bra @moved
@up:
  lda sel_level
  inc a
  cmp #NUM_LEVELS
  bcc :+
  lda #0
: sta sel_level
@moved:
  lda #SFX_ID_TICK
  jsr sfx
  jsr select_show
  bra @loop

; "STAGE nn", region and stage name for sel_level
select_show:
  jsr setup_indexes
  ldx #5
  ldy #9
  jsr clear_line
  ldx #5
  ldy #11
  jsr clear_line
  ldx #5
  ldy #13
  jsr clear_line
  lda sel_level
  jmp stage_lines

; X = first column, Y = row: 30 blanks
clear_line:
  jsr set_cursor
  ldx #30
: lda #' '
  jsr put_char
  dex
  bne :-
  rts

; A = level: "< STAGE nn >" on row 9, region on 11, name on 13
stage_lines:
  pha
  lda #PAL_HI
  sta text_attr
  ldx #15
  ldy #9
  jsr set_cursor
  lda #<str_stage
  sta ptr
  lda #>str_stage
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  pla
  pha
  inc a
  jsr put_dec2
  ; region
  pla
  pha
  jsr level_ptr
  lda (ptr)
  tax
  lda str_region_lo,x
  sta ptr
  lda str_region_hi,x
  sta ptr+1
  lda #PAL_UI
  sta text_attr
  ldy #11
  jsr print_center
  ; name
  plx
  lda level_name_lo,x
  sta ptr
  lda level_name_hi,x
  sta ptr+1
  lda #PAL_HI
  sta text_attr
  ldy #13
  jmp print_center

; A = level: ptr = its data
level_ptr:
  tax
  lda level_lo,x
  sta ptr
  lda level_hi,x
  sta ptr+1
  rts

; ===========================================================================
; A game
; ===========================================================================
new_game:
  lda #2
  sta lives
  stz score
  stz score+1
  stz score+2
  stz p_level
  stz life_given
@stage:
  jsr stage_intro
  jsr play_stage
  jsr tally
  lda result
  cmp #1
  bne @over
  inc level
  lda level
  cmp #NUM_LEVELS
  bcc @stage
  jsr ending
  stz sel_level
  rts
@over:
  lda level
  sta sel_level
  jmp game_over

; ---------------------------------------------------------------------------
; Panel screens
; ---------------------------------------------------------------------------
panel:
  jsr stop_music
  jsr hide_all_sprites
  jsr clear_overlay
  jsr screen_view
  DrawScreen BG_PANEL, #0, #0, #0
  jmp setup_indexes

; ptr = string, Y = row: centred, in text_attr
print_center:
  phy
  ldy #0
: lda (ptr),y
  beq :+
  iny
  bra :-
: tya
  eor #$FF
  sec
  adc #40                             ; 40 - len
  lsr a
  tax
  ply
  jsr set_cursor
  jmp put_str

.macro PRINTC str, prow, pal
  lda #pal
  sta text_attr
  lda #<str
  sta ptr
  lda #>str
  sta ptr+1
  ldy #prow
  jsr print_center
.endmacro

stage_intro:
  lda #MODE_INTRO
  sta SIGNATURE+2
  jsr panel
  lda level
  jsr stage_lines
  ; tanks in reserve
  lda #PAL_UI
  sta text_attr
  ldx #16
  ldy #16
  jsr set_cursor
  lda #<str_tanks
  sta ptr
  lda #>str_tanks
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  lda lives
  inc a
  jsr put_dec
  PRINTC str_ready, 19, PAL_HI
  lda #MUS_START
  jsr play_music
  lda #<JINGLE_START_FRAMES
  ldx #>JINGLE_START_FRAMES
  jmp wait_frames

; ---------------------------------------------------------------------------
; Tally: what fell in the stage
; ---------------------------------------------------------------------------
tally:
  lda #MODE_TALLY
  sta SIGNATURE+2
  jsr panel
  ; STAGE nn
  lda #PAL_HI
  sta text_attr
  ldx #16
  ldy #4
  jsr set_cursor
  lda #<str_stage
  sta ptr
  lda #>str_stage
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  lda level
  inc a
  jsr put_dec2
  ; SCORE
  lda #PAL_UI
  sta text_attr
  ldx #13
  ldy #6
  jsr set_cursor
  lda #<str_score
  sta ptr
  lda #>str_score
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  lda #PAL_HI
  sta text_attr
  jsr put_score
  ; four rows of tank icons
  jsr begin_sprites
  ldx #0
@icon:
  phx
  lda #<(22 * 8)
  sta s_x
  stz s_x+1
  lda tally_rowy,x
  sta s_y
  stz s_y+1
  lda #PAL_ENEMY
  sta s_a
  stz s_f
  txa
  clc
  adc #4
  asl a
  asl a
  asl a
  asl a
  adc #SP_TANK
  sta s_t
  jsr emit_meta
  plx
  inx
  cpx #4
  bne @icon
  jsr end_sprites
  jsr setup_indexes
  lda #MUS_TALLY
  jsr play_music
  lda #30
  ldx #0
  jsr wait_frames
  stz tmp+3                           ; total tanks
  ldx #0
@kind:
  phx
  stz cnt                             ; count shown
  stz dtmp                            ; points (BCD hundreds, thousands)
@count:
  plx
  phx
  jsr tally_line
  plx
  phx
  lda cnt
  cmp kills,x
  bcs @done_kind
  inc cnt
  inc tmp+3
  sed
  clc
  lda dtmp
  adc kind_pts + 4,x
  sta dtmp
  cld
  lda #SFX_ID_TICK
  jsr sfx
  lda #8
  ldx #0
  jsr wait_frames
  bra @count
@done_kind:
  lda #16
  ldx #0
  jsr wait_frames
  plx
  inx
  cpx #4
  bne @kind
  ; total
  lda #PAL_UI
  sta text_attr
  ldx #11
  ldy #19
  jsr set_cursor
  lda #<str_total
  sta ptr
  lda #>str_total
  sta ptr+1
  jsr put_str
  ldx #18
  ldy #19
  jsr set_cursor
  lda #PAL_HI
  sta text_attr
  lda tmp+3
  jsr put_dec2
  lda result
  cmp #1
  bne :+
  PRINTC str_clear, 21, PAL_HI
: lda #120
  ldx #0
  jmp wait_frames

tally_rowy: .byte 9 * 8 - 4, 11 * 8 - 4, 13 * 8 - 4, 15 * 8 - 4
tally_row:  .byte 9, 11, 13, 15

; X = kind 0-3: "dd00 PTS  nn" on its row from dtmp and cnt
tally_line:
  phx
  jsr setup_indexes
  plx
  lda #PAL_UI
  sta text_attr
  ldy tally_row,x
  ldx #8
  jsr set_cursor
  lda dtmp
  jsr put_bcd
  lda #'0'
  jsr put_char
  lda #'0'
  jsr put_char
  lda #' '
  jsr put_char
  lda #<str_pts
  sta ptr
  lda #>str_pts
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  jsr put_char
  lda #PAL_HI
  sta text_attr
  lda cnt
  jmp put_dec2

game_over:
  lda #MODE_OVER
  sta SIGNATURE+2
  jsr panel
  PRINTC str_over1, 8, PAL_HI
  PRINTC str_over2, 10, PAL_UI
  PRINTC str_over3, 11, PAL_UI
  jsr show_final_score
  lda #MUS_OVER
  jsr play_music
  lda #<JINGLE_GAMEOVER_FRAMES
  ldx #>JINGLE_GAMEOVER_FRAMES
  jsr wait_frames
  jmp wait_start

ending:
  lda #MODE_END
  sta SIGNATURE+2
  jsr panel
  PRINTC str_end1, 6, PAL_HI
  PRINTC str_end2, 8, PAL_UI
  PRINTC str_end3, 9, PAL_UI
  PRINTC str_end4, 11, PAL_HI
  PRINTC str_end5, 20, PAL_UI
  jsr show_final_score
  lda #MUS_ENDING
  jsr play_music
  lda #180
  ldx #0
  jsr wait_frames
  jmp wait_start

; score on row 14, top on 16; updates the top score
show_final_score:
  lda #PAL_UI
  sta text_attr
  ldx #13
  ldy #14
  jsr set_cursor
  lda #<str_score
  sta ptr
  lda #>str_score
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  lda #PAL_HI
  sta text_attr
  jsr put_score
  ; new top?
  lda score+2
  cmp top+2
  bne :+
  lda score+1
  cmp top+1
  bne :+
  lda score
  cmp top
: bcc @show
  beq @show
  lda score
  sta top
  lda score+1
  sta top+1
  lda score+2
  sta top+2
  PRINTC str_newtop, 16, PAL_HI
  rts
@show:
  lda #PAL_UI
  sta text_attr
  ldx #11
  ldy #16
  jsr set_cursor
  lda #<str_hiscore
  sta ptr
  lda #>str_hiscore
  sta ptr+1
  jsr put_str
  lda #' '
  jsr put_char
  jmp put_top

wait_start:
  lda #$FF
  sta pad_prev
: jsr frame_wait
  lda pad_new
  and #(CL_PAD_START | CL_PAD_A)
  beq :-
  lda #SFX_ID_SELECT
  jmp sfx

; A/X = frames to wait (lo/hi)
wait_frames:
  sta dtmp+1
  stx tmp+2
: lda dtmp+1
  ora tmp+2
  beq :+
  jsr frame_wait
  lda dtmp+1
  bne @lo
  dec tmp+2
@lo:
  dec dtmp+1
  bra :-
: rts
