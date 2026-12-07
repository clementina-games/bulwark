; ===========================================================================
; Sprites: streamed into OAM every frame
; ===========================================================================
spark_seq:  .byte 0, 1, 2, 3, 3, 2, 1, 0
; big explosion frames by (t - 1) / 4: 0-2 small frames, 3-4 large 0-1
big_seq:    .byte 1, 2, 3, 3, 4, 4, 4, 3, 1, 0

draw_sprites:
  jsr begin_sprites
  ldx #0
@tank:
  stx tk
  lda k_state,x
  cmp #KS_SPAWN
  beq @spawn
  cmp #KS_ALIVE
  beq @alive
  jmp @next
@spawn:
  jsr tank_xy
  lda k_timer,x
  lsr a
  lsr a
  and #7
  tay
  lda spark_seq,y
  asl a
  asl a
  clc
  adc #SP_SPAWN
  sta s_t
  lda #PAL_FX
  sta s_a
  stz s_f
  jsr emit_meta
  jmp @next
@alive:
  jsr tank_xy
  ldy k_dir,x
  lda dir_flip,y
  sta s_f
  lda k_anim,x
  lsr a
  lsr a
  and #1
  clc
  adc dir_frame,y
  asl a
  asl a
  sta s_t
  lda k_kind,x
  asl a
  asl a
  asl a
  asl a
  clc
  adc s_t
  adc #SP_TANK
  sta s_t
  ; palette
  cpx #0
  bne @enemy
  lda #PAL_PLAYER
  sta s_a
  jsr emit_meta
  lda p_shield
  ora p_shield+1
  beq @next
  lda frames
  lsr a
  and #4
  clc
  adc #SP_SHIELD
  sta s_t
  lda #PAL_FX
  sta s_a
  stz s_f
  jsr emit_meta
  bra @next
@enemy:
  lda #PAL_ENEMY
  sta s_a
  lda k_kind,x
  cmp #TK_ARMOR
  bne @bonus
  lda k_hp,x
  cmp #3
  bcs @armor
  cmp #2
  bne @bonus
  lda frames
  and #4
  beq @bonus
@armor:
  lda #PAL_ARMOR
  sta s_a
@bonus:
  lda k_bonus,x
  beq @emit
  lda frames
  and #8
  beq @emit
  lda #PAL_BONUS
  sta s_a
@emit:
  jsr emit_meta
@next:
  ldx tk
  inx
  cpx #NTANK
  beq :+
  jmp @tank
: ; shells
  ldx #0
@shell:
  lda s_on,x
  beq @snext
  lda s_dir,x
  tay
  lda shell_tile,y
  pha
  lda shell_flip,y
  ora #PAL_FX
  sta e_attr
  lda s_cx,x
  clc
  adc #(FPX - 4)
  sta e_x
  stz e_x+1
  lda s_cy,x
  clc
  adc #(FPY - 4)
  sta e_y
  stz e_y+1
  pla
  jsr emit_rec
@snext:
  inx
  cpx #NSHELL
  bne @shell
  ; effects
  ldx #0
@fx:
  stx tk
  lda fx_kind,x
  beq @fnext
  cmp #FX_SMALL
  bne :+
  jsr fx_small
  bra @fnext
: cmp #FX_BIG
  bne :+
  jsr fx_big
  bra @fnext
: jsr fx_points
@fnext:
  ldx tk
  inx
  cpx #NFX
  bne @fx
  ; the power-up
  lda it_on
  beq @done
  lda frames
  and #$18
  cmp #$18
  beq @done
  lda it_x
  clc
  adc #FPX
  sta s_x
  stz s_x+1
  lda it_y
  clc
  adc #FPY
  sta s_y
  stz s_y+1
  lda it_kind
  asl a
  asl a
  clc
  adc #SP_ITEM
  sta s_t
  lda #PAL_ITEM
  sta s_a
  stz s_f
  jsr emit_meta
@done:
  jmp end_sprites

shell_tile: .byte SP_SHELL_UP, SP_SHELL_RIGHT, SP_SHELL_UP, SP_SHELL_RIGHT
shell_flip: .byte 0, 0, SP_FLIPY, SP_FLIPX

; X = tank: s_x, s_y its screen place. Keeps X.
tank_xy:
  lda k_x,x
  clc
  adc #FPX
  sta s_x
  stz s_x+1
  lda k_y,x
  clc
  adc #FPY
  sta s_y
  stz s_y+1
  rts

; X = effect: s_x, s_y its 16 x 16 place
fx_xy:
  lda fx_x,x
  clc
  adc #FPX
  sta s_x
  stz s_x+1
  lda fx_y,x
  clc
  adc #FPY
  sta s_y
  stz s_y+1
  rts

fx_small:
  jsr fx_xy
  lda #12
  sec
  sbc fx_t,x
  lsr a
  lsr a
  cmp #3
  bcc :+
  lda #2
: asl a
  asl a
  clc
  adc #SP_BOOM_S
  sta s_t
  lda #PAL_FX
  sta s_a
  stz s_f
  jmp emit_meta

fx_big:
  lda fx_t,x
  dec a
  lsr a
  lsr a
  tay
  lda big_seq,y
  cmp #3
  bcs @large
  asl a
  asl a
  clc
  adc #SP_BOOM_S
  sta s_t
  jsr fx_xy
  lda #PAL_FX
  sta s_a
  stz s_f
  jmp emit_meta
@large:
  sec
  sbc #3
  asl a
  asl a
  asl a
  asl a
  clc
  adc #SP_BOOM_L
  sta s_t
  lda fx_x,x
  clc
  adc #(FPX - 8)
  sta s_x
  stz s_x+1
  lda fx_y,x
  clc
  adc #<(FPY - 8)
  sta s_y
  lda #0
  adc #$FF
  sta s_y+1
  lda #PAL_FX
  sta e_attr
  ; 4 x 4 tiles, row-major
  stz cnt
@cell:
  lda cnt
  and #3
  asl a
  asl a
  asl a
  clc
  adc s_x
  sta e_x
  lda s_x+1
  adc #0
  sta e_x+1
  lda cnt
  and #$0C
  asl a
  clc
  adc s_y
  sta e_y
  lda s_y+1
  adc #0
  sta e_y+1
  lda cnt
  clc
  adc s_t
  jsr emit_rec
  inc cnt
  lda cnt
  cmp #16
  bne @cell
  rts

fx_points:
  jsr fx_xy
  lda s_y
  clc
  adc #4
  sta e_y
  stz e_y+1
  lda s_x
  sta e_x
  stz e_x+1
  lda #PAL_FX
  sta e_attr
  lda fx_aux,x
  asl a
  clc
  adc #SP_POINTS
  sta s_t
  jsr emit_rec
  lda e_x
  clc
  adc #8
  sta e_x
  lda s_t
  inc a
  jmp emit_rec

; ---------------------------------------------------------------------------
; The emitter
; ---------------------------------------------------------------------------

; Points window A at OAM record 0.
begin_sprites:
  stz spr_n
  lda #IDX_S
  sta IDXA_SELECT
  lda #CFG_IDXA_ADDR_H
  sta CFG_SELECT
  lda #^OAM
  sta CFG_PORT
  lda #CFG_IDXA_ADDR_M
  sta CFG_SELECT
  lda #>OAM
  sta CFG_PORT
  lda #CFG_IDXA_ADDR_L
  sta CFG_SELECT
  lda #<OAM
  sta CFG_PORT
  rts

; Hides the records used last frame but not this one.
end_sprites:
  lda spr_n
  pha
@hide:
  lda spr_n
  cmp spr_prev
  bcs @done
  jsr emit_hidden
  bra @hide
@done:
  pla
  sta spr_prev
  jmp select_ours

emit_hidden:
  stz IDXA_PORT
  stz IDXA_PORT
  stz IDXA_PORT
  stz IDXA_PORT
  lda #MIA_VIDEO_SPRITE_EXT_DISABLE
  sta IDXA_PORT
  inc spr_n
  rts

hide_all_sprites:
  jsr cl_wait
  jsr begin_sprites
  ldx #SPR_MAX
: jsr emit_hidden
  dex
  bne :-
  stz spr_prev
  jmp select_ours

; A = tile: one record at e_x, e_y (16-bit) with e_attr. Keeps X and Y.
emit_rec:
  sta IDXA_PORT
  lda e_x
  sta IDXA_PORT
  lda e_y
  sta IDXA_PORT
  lda e_attr
  sta IDXA_PORT
  lda e_y+1
  and #1
  asl a
  asl a
  sta tmp
  lda e_x+1
  and #3
  ora tmp
  sta IDXA_PORT
  inc spr_n
  rts

; A 16 x 16 metasprite: tiles s_t..+3 (TL TR BL BR) at s_x, s_y (16-bit),
; palette s_a, s_f bit 0 mirror x, bit 1 mirror y. Keeps X.
emit_meta:
  lda s_a
  ldy s_f
  beq :+
  ora meta_flip,y
: sta e_attr
  ldy #0
@q:
  tya
  and #1
  beq :+
  lda #8
: clc
  adc s_x
  sta e_x
  lda s_x+1
  adc #0
  sta e_x+1
  tya
  and #2
  asl a
  asl a
  clc
  adc s_y
  sta e_y
  lda s_y+1
  adc #0
  sta e_y+1
  tya
  eor s_f
  clc
  adc s_t
  jsr emit_rec
  iny
  cpy #4
  bne @q
  rts

meta_flip:  .byte 0, SP_FLIPX, SP_FLIPY, SP_FLIPX | SP_FLIPY
