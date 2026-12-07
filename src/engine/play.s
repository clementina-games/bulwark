; ===========================================================================
; A stage. Leaves result = 1 when cleared, 2 when lost.
; ===========================================================================
play_stage:
  lda #MODE_PLAY
  sta SIGNATURE+2
  jsr stop_music
  jsr hide_all_sprites
  jsr clear_overlay
  jsr load_level
  lda region
  jsr use_region
  jsr region_palettes
  jsr play_view
  ; stage state
  ldx #NTANK - 1
: stz k_state,x
  dex
  bpl :-
  ldx #NSHELL - 1
: stz s_on,x
  dex
  bpl :-
  ldx #NFX - 1
: stz fx_kind,x
  dex
  bpl :-
  ldx #3
: stz kills,x
  dex
  bpl :-
  stz en_next
  stz en_killed
  stz en_onfield
  stz freeze_t
  stz freeze_t+1
  stz fence_t
  stz fence_t+1
  stz fence_state
  stz base_dead
  stz end_t
  stz over_t
  stz result
  stz paused
  stz it_on
  stz p_shield
  stz p_shield+1
  stz spawn_pt
  lda #1
  sta spawn_t
  ldx #4
  lda level
  cmp #20
  bcc :+
  inx
: stx en_max
  ; spawn interval: 190 - 4 * level, at least 60
  lda level
  asl a
  asl a
  eor #$FF
  sec
  adc #190
  cmp #60
  bcs :+
  lda #60
: sta spawn_iv
  jsr draw_play_screen
  jsr spawn_player
  lda region
  clc
  adc #MUS_BATTLE
  jsr play_music
  lda #$FF
  sta pad_prev
@loop:
  jsr frame_wait
  jsr game_frame
  lda result
  beq @loop
  rts

; One frame of play.
game_frame:
  lda paused
  beq @run
  lda pad_new
  and #CL_PAD_START
  beq @rts
  stz paused
  lda #SFX_ID_PAUSE
  jsr sfx
  lda region
  clc
  adc #MUS_BATTLE
  jsr play_music_force
  jsr clear_overlay
@rts:
  rts
@run:
  lda pad_new
  and #CL_PAD_START
  beq @nopause
  lda over_t
  bne @nopause
  lda #1
  sta paused
  jsr stop_music
  lda #SFX_ID_PAUSE
  jsr sfx
  jsr ov_pause
  rts
@nopause:
.if CHEATS
  lda pad_new
  and #CL_PAD_SELECT
  beq :+
  jsr cheat_clear
: lda pad_new
  and #CL_PAD_B
  beq :+
  jsr cheat_item
:
.endif
  jsr select_ours
  jsr update_timers
  jsr update_player
  jsr update_enemies
  jsr spawn_enemies
  jsr update_shells
  jsr check_item
  jsr update_fx
  jsr cycle_water
  jsr check_end
  lda hud_dirty
  beq :+
  jsr draw_hud_values
: jmp draw_sprites

.if CHEATS
; B (X key): a power-up under the player, in the order of cheat_items.
cheat_item:
  lda k_state
  cmp #KS_ALIVE
  bne @rts
  ldx cheat_n
  lda cheat_items,x
  sta it_kind
  inx
  cpx #8
  bcc :+
  ldx #0
: stx cheat_n
  lda #1
  sta it_on
  lda k_x
  sta it_x
  lda k_y
  sta it_y
  lda #255
  sta it_t
@rts:
  rts
cheat_items: .byte IT_STAR, IT_STAR, IT_STAR, IT_BLAST, IT_SHIELD, IT_WALL, IT_FREEZE, IT_LIFE

; Select: no more enemies to come, those on the field blown up.
cheat_clear:
  lda #20
  sta en_next
  jsr blast_all
  lda #20
  sta en_killed
  rts
.endif

; ---------------------------------------------------------------------------
; Stage end and game over
; ---------------------------------------------------------------------------
check_end:
  lda over_t
  beq @noover
  dec over_t
  bne :+
  lda #2
  sta result
  rts
: ; the words rise from the bottom of the field to its middle
  lda over_t
  and #3
  bne @rts
  lda over_row
  cmp #12
  beq @rts
  dec over_row
  jmp ov_gameover
@noover:
  lda end_t
  beq @noend
  dec end_t
  bne @rts
  lda #1
  sta result
@rts:
  rts
@noend:
  lda en_killed
  cmp #20
  bcc @rts
  lda #END_T
  sta end_t
  rts

; Starts the game over sequence (once).
game_over_start:
  lda over_t
  bne :+
  lda #OVER_T
  sta over_t
  lda #25
  sta over_row
: rts

; ---------------------------------------------------------------------------
; Timers
; ---------------------------------------------------------------------------
.macro DEC16 v
  lda v
  ora v+1
  beq :++
  lda v
  bne :+
  dec v+1
: dec v
:
.endmacro

update_timers:
  DEC16 p_shield
  DEC16 freeze_t
  lda sfx_t
  beq :+
  dec sfx_t
: ; the power-up's life
  lda it_on
  beq @fence
  DEC16 it_t
  lda it_t
  ora it_t+1
  bne @fence
  stz it_on
@fence:
  lda fence_t
  ora fence_t+1
  beq @rts
  DEC16 fence_t
  lda fence_t
  ora fence_t+1
  beq @restore
  ; last three seconds: blink between steel and brick
  lda fence_t+1
  bne @rts
  lda fence_t
  cmp #180
  bcs @rts
  and #15
  bne @rts
  lda fence_state
  eor #1
  sta fence_state
  beq @brick
  lda #C_STEEL
  jmp set_fence
@restore:
  stz fence_state
@brick:
  lda #C_BRICK
  jmp set_fence
@rts:
  rts

; ---------------------------------------------------------------------------
; Spawning
; ---------------------------------------------------------------------------
spawn_enemies:
  lda en_next
  cmp #20
  bcs @rts
  lda en_onfield
  cmp en_max
  bcs @rts
  dec spawn_t
  bne @rts
  inc spawn_t                         ; retry next frame unless it works
  ; a free slot
  ldx #1
: lda k_state,x
  beq @slot
  inx
  cpx #NTANK
  bne :-
@rts:
  rts
@slot:
  stx tk
  ldy spawn_pt
  lda spawn_px,y
  sta nx
  stz ny
  ; nobody on the spawn point
  ldx #0
@clear:
  lda k_state,x
  beq @next
  cmp #KS_WAIT
  beq @next
  lda nx
  sec
  sbc k_x,x
  bcs :+
  eor #$FF
  inc a
: cmp #16
  bcs @next
  lda k_y,x
  cmp #16
  bcs @next
  ; occupied: try the next point next frame
  jmp next_spawn_pt
@next:
  inx
  cpx #NTANK
  bne @clear
  ; spawn
  ldx tk
  lda #KS_SPAWN
  sta k_state,x
  lda #SPAWN_T
  sta k_timer,x
  lda nx
  sta k_x,x
  stz k_y,x
  stz k_sub,x
  stz k_cool,x
  stz k_block,x
  stz k_anim,x
  lda #DIR_DOWN
  sta k_dir,x
  ldy en_next
  lda en_queue,y
  sta k_kind,x
  tay
  lda kind_hp,y
  sta k_hp,x
  stz k_bonus,x
  lda en_next
  cmp #3
  beq @bonus
  cmp #10
  beq @bonus
  cmp #17
  bne :+
@bonus:
  lda #1
  sta k_bonus,x
: inc en_next
  inc en_onfield
  lda #1
  sta hud_dirty
  lda spawn_iv
  ldy en_next
  cpy #3
  bcs :+
  lda #40                             ; the first three come quickly
: sta spawn_t
next_spawn_pt:
  lda spawn_pt
  inc a
  cmp #3
  bcc :+
  lda #0
: sta spawn_pt
  rts

spawn_player:
  lda #KS_SPAWN
  sta k_state
  lda #SPAWN_T
  sta k_timer
  lda p_level
  sta k_kind
  lda #PSPAWN_X
  sta k_x
  lda #PSPAWN_Y
  sta k_y
  stz k_sub
  stz k_cool
  stz k_anim
  stz p_slide
  lda #DIR_UP
  sta k_dir
  rts

; ---------------------------------------------------------------------------
; The level
; ---------------------------------------------------------------------------
load_level:
  ; empty field
  ldx #0
: stz fld,x
  stz fld + 256,x
  stz fld + 512,x
  inx
  bne :-
  lda level
  jsr level_ptr
  lda (ptr)
  sta region
  ldy #1
: lda (ptr),y
  clc
  adc #4
  sta en_queue - 1,y
  iny
  cpy #21
  bne :-
  clc
  lda ptr
  adc #21
  sta ptr2
  lda ptr+1
  adc #0
  sta ptr2+1
  stz dtmp                            ; byte index
  stz tmp+3                           ; 0: high nibble next
  stz row
@by:
  stz col
@bx:
  ldy dtmp
  lda (ptr2),y
  ldx tmp+3
  bne @lo
  lsr a
  lsr a
  lsr a
  lsr a
  inc tmp+3
  bra @have
@lo:
  and #$0F
  stz tmp+3
  inc dtmp
@have:
  asl a
  asl a
  tax
  lda row
  asl a
  tay
  lda frow_lo,y
  sta fptr
  lda frow_hi,y
  sta fptr+1
  lda col
  asl a
  tay
  lda blk_cells,x
  sta (fptr),y
  iny
  lda blk_cells+1,x
  sta (fptr),y
  lda fptr
  clc
  adc #32
  sta fptr
  dey
  lda blk_cells+2,x
  sta (fptr),y
  iny
  lda blk_cells+3,x
  sta (fptr),y
  inc col
  lda col
  cmp #13
  bne @bx
  inc row
  lda row
  cmp #12
  bne @by
  ; the fence and the Beacon
  ldx #NFENCE - 1
: ldy fence_r,x
  lda frow_lo,y
  sta fptr
  lda frow_hi,y
  sta fptr+1
  ldy fence_c,x
  lda #C_BRICK
  sta (fptr),y
  dex
  bpl :-
  ldy #22
  jsr row_ptr
  lda #C_BASE
  ldy #12
  sta (fptr),y
  iny
  sta (fptr),y
  ldy #23
  jsr row_ptr
  lda #C_BASE
  ldy #12
  sta (fptr),y
  iny
  sta (fptr),y
  rts

; Y = field row: fptr = its first cell
row_ptr:
  lda frow_lo,y
  sta fptr
  lda frow_hi,y
  sta fptr+1
  rts

; A = cell value for every fence tile; redraws them
set_fence:
  sta dtmp+1
  jsr select_ours
  ldx #NFENCE - 1
@each:
  phx
  lda fence_c,x
  sta col
  ldy fence_r,x
  sty row
  jsr row_ptr
  ldy col
  lda dtmp+1
  sta (fptr),y
  jsr draw_tile
  plx
  dex
  bpl @each
  rts
