; ===========================================================================
; HUD, text and the overlay
; ===========================================================================
draw_hud:
  lda #(PAL_HUD | ALT)
  sta text_attr
  ; stage flag
  ldx #32
  ldy #HUD_FLAG_ROW
  jsr set_cursor
  lda #UI_FLAG
  jsr put_char
  lda #UI_FLAG + 1
  jsr put_char
  ldx #32
  ldy #HUD_FLAG_ROW + 1
  jsr set_cursor
  lda #UI_FLAG + 2
  jsr put_char
  lda #UI_FLAG + 3
  jsr put_char
  ldx #33
  ldy #HUD_FLAG_ROW + 2
  jsr set_cursor
  lda level
  inc a
  jsr put_dec2
  ; SCORE label
  ldx #31
  ldy #HUD_SCORE_ROW - 1
  jsr set_cursor
  lda #<str_score
  sta ptr
  lda #>str_score
  sta ptr+1
  jsr put_str
draw_hud_values:
  stz hud_dirty
  lda #(PAL_HUD | ALT)
  sta text_attr
  ; reserve: 20 - en_next icons, two to a row
  lda #20
  sec
  sbc en_next
  sta cnt
  stz dtmp                            ; icon index
@row:
  lda dtmp
  lsr a
  clc
  adc #HUD_ICON_ROW
  tay
  ldx #HUD_ICON_COL
  jsr set_cursor
  jsr @icon
  jsr @icon
  lda dtmp
  cmp #20
  bcc @row
  ; lives
  ldx #32
  ldy #HUD_LIVES_ROW
  jsr set_cursor
  lda #UI_LIFE
  jsr put_char
  lda #UI_BORDER
  jsr put_char
  lda lives
  jsr put_dec
  ; score
  ldx #31
  ldy #HUD_SCORE_ROW
  jsr set_cursor
  jmp put_score
@icon:
  lda #UI_BORDER
  ldx dtmp
  cpx cnt
  bcs :+
  lda #UI_ENEMY
: inc dtmp
  jmp put_char

; ---------------------------------------------------------------------------
; Text through IDX_T / IDX_C on table 0
; ---------------------------------------------------------------------------

; X = column, Y = row: both windows at that cell of table 0.
set_cursor:
  txa
  clc
  adc row40_lo,y
  sta tmp
  lda row40_hi,y
  adc #0
  sta tmp+1
  lda #CFG_IDXA_ADDR_H
  sta CFG_SELECT
  stz CFG_PORT
  lda #CFG_IDXB_ADDR_H
  sta CFG_SELECT
  stz CFG_PORT
  clc
  lda tmp
  adc #<NT0
  tax
  lda tmp+1
  adc #>NT0
  ldy #CFG_IDXA_ADDR_M
  sty CFG_SELECT
  sta CFG_PORT
  lda #CFG_IDXA_ADDR_L
  sta CFG_SELECT
  stx CFG_PORT
  clc
  lda tmp
  adc #<AT0
  tax
  lda tmp+1
  adc #>AT0
  ldy #CFG_IDXB_ADDR_M
  sty CFG_SELECT
  sta CFG_PORT
  lda #CFG_IDXB_ADDR_L
  sta CFG_SELECT
  stx CFG_PORT
  rts

; X = column, Y = row: both windows at that cell of the overlay.
ov_cursor:
  txa
  clc
  adc row40_lo,y
  sta tmp
  lda row40_hi,y
  adc #0
  sta tmp+1
  lda #CFG_IDXA_ADDR_H
  sta CFG_SELECT
  lda #^OVNT
  sta CFG_PORT
  lda #CFG_IDXB_ADDR_H
  sta CFG_SELECT
  lda #^OVAT
  sta CFG_PORT
  clc
  lda tmp
  adc #<OVNT
  tax
  lda tmp+1
  adc #>OVNT
  ldy #CFG_IDXA_ADDR_M
  sty CFG_SELECT
  sta CFG_PORT
  lda #CFG_IDXA_ADDR_L
  sta CFG_SELECT
  stx CFG_PORT
  clc
  lda tmp
  adc #<OVAT
  tax
  lda tmp+1
  adc #>OVAT
  ldy #CFG_IDXB_ADDR_M
  sty CFG_SELECT
  sta CFG_PORT
  lda #CFG_IDXB_ADDR_L
  sta CFG_SELECT
  stx CFG_PORT
  rts

; A = tile, written with text_attr
put_char:
  sta IDXA_PORT
  lda text_attr
  sta IDXB_PORT
  rts

; ptr = zero-terminated string
put_str:
  ldy #0
: lda (ptr),y
  beq :+
  jsr put_char
  iny
  bra :-
: rts

; A = BCD byte: two digits
put_bcd:
  pha
  lsr a
  lsr a
  lsr a
  lsr a
  ora #'0'
  jsr put_char
  pla
  and #$0F
  ora #'0'
  jmp put_char

; A = 0-9: one digit
put_dec:
  cmp #10
  bcc :+
  lda #9
: ora #'0'
  jmp put_char

; A = 0-99: two digits
put_dec2:
  ldx #'0'
: cmp #10
  bcc :+
  sbc #10
  inx
  bra :-
: pha
  txa
  jsr put_char
  pla
  ora #'0'
  jmp put_char

put_score:
  lda score+2
  jsr put_bcd
  lda score+1
  jsr put_bcd
  lda score
  jmp put_bcd

put_top:
  lda top+2
  jsr put_bcd
  lda top+1
  jsr put_bcd
  lda top
  jmp put_bcd

; ---------------------------------------------------------------------------
; Overlay
; ---------------------------------------------------------------------------
clear_overlay:
  jsr select_ours
  ldx #0
  ldy #0
  jsr ov_cursor
  lda #PAL_HI
  sta text_attr
  ldx #250
: lda #' '
  jsr put_char
  jsr put_char_blank
  jsr put_char_blank
  jsr put_char_blank
  dex
  bne :-
  rts
put_char_blank:
  lda #' '
  jmp put_char

; PAUSE in the middle of the field
ov_pause:
  jsr select_ours
  lda #PAL_HI
  sta text_attr
  ldx #12
  ldy #12
  jsr ov_cursor
  lda #<str_pause
  sta ptr
  lda #>str_pause
  sta ptr+1
  jmp put_str

; GAME / OVER at over_row, over_row + 1; clears the row below them
ov_gameover:
  jsr select_ours
  lda #PAL_HI
  sta text_attr
  lda over_row
  clc
  adc #2
  cmp #25
  bcs @words
  tay
  ldx #13
  jsr ov_cursor
  ldx #4
: lda #' '
  jsr put_char
  dex
  bne :-
@words:
  ldy over_row
  ldx #13
  jsr ov_cursor
  lda #<str_game
  sta ptr
  lda #>str_game
  sta ptr+1
  jsr put_str
  lda over_row
  inc a
  cmp #25
  bcs @rts
  tay
  ldx #13
  jsr ov_cursor
  lda #<str_over
  sta ptr
  lda #>str_over
  sta ptr+1
  jmp put_str
@rts:
  rts
