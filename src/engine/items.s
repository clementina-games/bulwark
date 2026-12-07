; ===========================================================================
; Power-ups and effects
; ===========================================================================
spawn_item:
  lda #1
  sta it_on
  jsr rand
  and #7
  cmp #6
  bcc :+
  and #1                              ; 6, 7 -> star or blast
: sta it_kind
  jsr rand
  and #31
  cmp #24
  bcc :+
  sbc #12
: asl a
  asl a
  asl a
  sta it_x
  jsr rand
  and #31
  cmp #22
  bcc :+
  sbc #12
: asl a
  asl a
  asl a
  sta it_y
  lda #<1200
  sta it_t
  lda #>1200
  sta it_t+1
  lda #SFX_ID_APPEAR
  jmp sfx

check_item:
  lda it_on
  beq @rts
  lda k_state
  cmp #KS_ALIVE
  bne @rts
  lda k_x
  sec
  sbc it_x
  bcs :+
  eor #$FF
  inc a
: cmp #12
  bcs @rts
  lda k_y
  sec
  sbc it_y
  bcs :+
  eor #$FF
  inc a
: cmp #12
  bcs @rts
  jmp take_item
@rts:
  rts

take_item:
  stz it_on
  lda #4                              ; "500"
  sta fx_aux_next
  ldx it_x
  ldy it_y
  lda #FX_POINTS
  jsr fx_add
  lda #$05
  jsr add_points
  lda it_kind
  cmp #IT_STAR
  bne :+
  lda p_level
  cmp #3
  bcs @pickup
  inc p_level
  lda p_level
  sta k_kind
  bra @pickup
: cmp #IT_BLAST
  bne :+
  jsr blast_all
  bra @pickup
: cmp #IT_SHIELD
  bne :+
  lda #<SHIELD_ITEM
  sta p_shield
  lda #>SHIELD_ITEM
  sta p_shield+1
  bra @pickup
: cmp #IT_WALL
  bne :+
  lda #<FENCE_T
  sta fence_t
  lda #>FENCE_T
  sta fence_t+1
  lda #1
  sta fence_state
  lda #C_STEEL
  jsr set_fence
  bra @pickup
: cmp #IT_FREEZE
  bne :+
  lda #<FREEZE_T
  sta freeze_t
  lda #>FREEZE_T
  sta freeze_t+1
  bra @pickup
: ; life
  lda lives
  cmp #9
  bcs :+
  inc lives
: lda #1
  sta hud_dirty
  lda #SFX_ID_LIFE
  jmp sfx
@pickup:
  lda #SFX_ID_PICKUP
  jmp sfx

; A = BCD hundreds: adds them to the score; a tank more at 20,000
add_points:
  sed
  clc
  adc score+1
  sta score+1
  lda score+2
  adc #0
  sta score+2
  cld
  lda #1
  sta hud_dirty
  lda life_given
  bne @rts
  lda score+2
  cmp #$02
  bcc @rts
  inc life_given
  lda lives
  cmp #9
  bcs @rts
  inc lives
  lda #SFX_ID_LIFE
  jmp sfx
@rts:
  rts

; ---------------------------------------------------------------------------
; Effects
; ---------------------------------------------------------------------------

; A = kind, X, Y = field position of its 16 x 16 box, fx_aux_next = aux
fx_add:
  pha
  phx
  ldx #0
: lda fx_kind,x
  beq @slot
  inx
  cpx #NFX
  bne :-
  ldx #0                              ; all busy: take the oldest-ish
@slot:
  pla
  sta fx_x,x
  tya
  sta fx_y,x
  pla
  sta fx_kind,x
  lda fx_aux_next
  sta fx_aux,x
  lda fx_kind,x
  cmp #FX_SMALL
  bne :+
  lda #12
  bra @t
: cmp #FX_BIG
  bne :+
  lda #40
  bra @t
: lda #48
@t:
  sta fx_t,x
  rts

update_fx:
  ldx #NFX - 1
@each:
  lda fx_kind,x
  beq @next
  dec fx_t,x
  bne @next
  lda fx_kind,x
  cmp #FX_BIG
  bne @off
  lda fx_aux,x
  cmp #5
  bcs @off
  lda #FX_POINTS
  sta fx_kind,x
  lda #48
  sta fx_t,x
  bra @next
@off:
  stz fx_kind,x
@next:
  dex
  bpl @each
  rts
